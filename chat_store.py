"""Persisted, profile-scoped conversations, separate from unsubmitted identity data."""
import os
import time
from case_store import CaseError


class ChatStore:
    def __init__(self, store, auto_ack_delay=None):
        self.store = store
        if auto_ack_delay is None:
            raw = os.environ.get('CHUVI_AUTO_ACK_SECONDS', '6').strip()
            try:
                auto_ack_delay = max(0.0, float(raw))
            except ValueError:
                auto_ack_delay = 6.0
        self.auto_ack_delay = float(auto_ack_delay)
        with self.store.connection() as c:
            cols = {r['name'] for r in c.execute('PRAGMA table_info(chat_messages)')}
            if cols and 'kind' not in cols:
                c.execute("ALTER TABLE chat_messages ADD COLUMN kind TEXT NOT NULL DEFAULT 'user'")

    def _get(self, c, pid, user, claim=False):
        row = c.execute('''SELECT t.*,p.owner_id,p.status,
            COALESCE(p.assigned_id,t.assigned_id) AS staff_id
            FROM conversations t JOIN profiles p ON p.id=t.profile_id WHERE p.id=?''', (pid,)).fetchone()
        if not row or not (row['owner_id'] == user['id'] or
                user['role'] == 'staff' and (row['staff_id'] == user['id'] or claim and row['staff_id'] is None)):
            raise CaseError('Cuộc trò chuyện không còn tồn tại hoặc bạn không có quyền truy cập.', 404)
        return dict(row)

    def open(self, pid, user):
        with self.store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            profile = self.store._get(c, pid, user)
            created = c.execute('INSERT OR IGNORE INTO conversations VALUES(?,?,?,?)',
                (pid, profile['assigned_id'], time.time(), time.time())).rowcount
            if created and user['role'] == 'customer':
                staff = c.execute("SELECT id FROM users WHERE role='staff'" +
                    (' AND id=?' if profile['assigned_id'] else ''),
                    (profile['assigned_id'],) if profile['assigned_id'] else ()).fetchall()
                for person in staff:
                    self.store.notify(c, person['id'], pid, 'Khách hàng yêu cầu trao đổi với nhân viên.')
        return {'profile_id': pid}

    def claim(self, pid, user):
        if user['role'] != 'staff':
            raise CaseError('Chỉ nhân viên được tiếp nhận hỗ trợ.', 403)
        with self.store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            row = self._get(c, pid, user, claim=True)
            if row['staff_id'] is None:
                c.execute('UPDATE conversations SET assigned_id=?,updated=? WHERE profile_id=?',
                    (user['id'], time.time(), pid))
                self.store.notify(c, row['owner_id'], pid, 'Nhân viên đã tiếp nhận yêu cầu hỗ trợ của bạn.')
        return {'profile_id': pid}

    def list(self, user):
        with self.store.connection() as c:
            rows = c.execute('''SELECT t.profile_id,p.status,t.updated,
                COALESCE(p.assigned_id,t.assigned_id) AS staff_id,
                (SELECT COUNT(*) FROM chat_messages m WHERE m.profile_id=t.profile_id AND m.sender_id!=?
                 AND COALESCE(m.kind,'user')!='ai_ack'
                 AND m.id>COALESCE((SELECT last_id FROM chat_reads WHERE profile_id=t.profile_id AND user_id=?),0)) AS unread
                FROM conversations t JOIN profiles p ON p.id=t.profile_id
                WHERE ''' + ('p.owner_id=?' if user['role'] == 'customer' else
                '(COALESCE(p.assigned_id,t.assigned_id)=? OR COALESCE(p.assigned_id,t.assigned_id) IS NULL)') +
                ' ORDER BY t.updated DESC', (user['id'], user['id'], user['id'])).fetchall()
            # Unassigned support queue contains identifiers only, never document data or message text.
            return [dict(row) for row in rows]

    def _maybe_insert_auto_ack(self, c, row, staff_name):
        """Send one automated AI confirmation after customer's first message if staff has not replied."""
        pid = row['profile_id']
        if c.execute("SELECT 1 FROM chat_messages WHERE profile_id=? AND kind='ai_ack' LIMIT 1", (pid,)).fetchone():
            return
        first_cust = c.execute('''SELECT m.created FROM chat_messages m JOIN users u ON u.id=m.sender_id
            WHERE m.profile_id=? AND u.role='customer' AND COALESCE(m.kind,'user')='user'
            ORDER BY m.id ASC LIMIT 1''', (pid,)).fetchone()
        if not first_cust:
            return
        now = time.time()
        if now - float(first_cust['created']) < self.auto_ack_delay:
            return
        staff_replied = c.execute('''SELECT 1 FROM chat_messages m JOIN users u ON u.id=m.sender_id
            WHERE m.profile_id=? AND u.role='staff' AND COALESCE(m.kind,'user')='user' LIMIT 1''', (pid,)).fetchone()
        if staff_replied:
            return
        code = 'CV-' + pid[:8].upper()
        if staff_name:
            body = (
                f'Tin nhắn của bạn về hồ sơ {code} đã được chuyển đến nhân viên phụ trách ({staff_name}). '
                'Hệ thống sẽ tự động cập nhật ngay khi nhân viên phản hồi; vui lòng không gửi mật khẩu hay mã OTP.'
            )
        else:
            body = (
                f'Tin nhắn của bạn về hồ sơ {code} đã được tiếp nhận và chuyển đến bộ phận nhân viên hỗ trợ. '
                'Nhân viên sẽ sớm nhận xử lý và phản hồi tại khung chat này; vui lòng không gửi mật khẩu hay mã OTP.'
            )
        c.execute(
            "INSERT OR IGNORE INTO chat_messages(profile_id,sender_id,client_id,body,created,kind) VALUES(?,?,?,?,?,'ai_ack')",
            (pid, row['owner_id'], '__chuvi_ai_ack__', body, now),
        )

    def messages(self, pid, user, after=0):
        with self.store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            row = self._get(c, pid, user)
            staff = c.execute('SELECT display_name FROM users WHERE id=?', (row['staff_id'],)).fetchone()
            staff_name = staff['display_name'] if staff else None
            self._maybe_insert_auto_ack(c, row, staff_name)
            rows = c.execute('''SELECT m.id,m.sender_id,m.body,m.created,COALESCE(m.kind,'user') AS kind,u.display_name,u.role
                FROM chat_messages m JOIN users u ON u.id=m.sender_id
                WHERE m.profile_id=? AND m.id>? ORDER BY m.id LIMIT 101''', (pid, after)).fetchall()
            formatted = []
            for m in rows[:100]:
                item = dict(m)
                kind = item.pop('kind', 'user')
                if kind == 'ai_ack':
                    item['sender_id'] = 'chuvi-ai'
                    item['role'] = 'assistant'
                    item['display_name'] = 'Trợ lý AI ChủVí'
                formatted.append(item)
            return {'profile_id': pid, 'staff_name': staff_name,
                    'profile_status': row['status'], 'messages': formatted,
                    'has_more': len(rows) > 100}

    def send(self, pid, user, body, client_id):
        body = body.strip()
        if not body or len(body) > 2000:
            raise CaseError('Nhập tin nhắn từ 1 đến 2.000 ký tự.')
        with self.store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            row = self._get(c, pid, user)
            old = c.execute('SELECT id,body FROM chat_messages WHERE profile_id=? AND sender_id=? AND client_id=?',
                (pid, user['id'], client_id)).fetchone()
            if old:
                if old['body'] != body:
                    raise CaseError('Mã tin nhắn đã được sử dụng. Hãy gửi lại nội dung mới.', 409)
                return {'id': old['id']}
            now = time.time()
            result = c.execute('INSERT INTO chat_messages(profile_id,sender_id,client_id,body,created) VALUES(?,?,?,?,?)',
                (pid, user['id'], client_id, body, now))
            c.execute('UPDATE conversations SET updated=? WHERE profile_id=?', (now, pid))
            recipient = row['staff_id'] if user['role'] == 'customer' else row['owner_id']
            if recipient:
                self.store.notify(c, recipient, pid, 'Bạn có tin nhắn mới trong cuộc trò chuyện về hồ sơ.')
            return {'id': result.lastrowid}

    def read(self, pid, user, last_id):
        with self.store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            self._get(c, pid, user)
            if last_id and not c.execute('SELECT 1 FROM chat_messages WHERE profile_id=? AND id=?', (pid, last_id)).fetchone():
                raise CaseError('Tin nhắn không thuộc cuộc trò chuyện.')
            c.execute('''INSERT INTO chat_reads VALUES(?,?,?) ON CONFLICT(profile_id,user_id)
                DO UPDATE SET last_id=MAX(chat_reads.last_id,excluded.last_id)''', (pid, user['id'], last_id))
        return {'ok': True}
