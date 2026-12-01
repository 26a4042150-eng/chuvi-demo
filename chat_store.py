"""Persisted, profile-scoped conversations, separate from unsubmitted identity data."""
import time
from case_store import CaseError


class ChatStore:
    def __init__(self, store):
        self.store = store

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
                 AND m.id>COALESCE((SELECT last_id FROM chat_reads WHERE profile_id=t.profile_id AND user_id=?),0)) AS unread
                FROM conversations t JOIN profiles p ON p.id=t.profile_id
                WHERE ''' + ('p.owner_id=?' if user['role'] == 'customer' else
                '(COALESCE(p.assigned_id,t.assigned_id)=? OR COALESCE(p.assigned_id,t.assigned_id) IS NULL)') +
                ' ORDER BY t.updated DESC', (user['id'], user['id'], user['id'])).fetchall()
            # Unassigned support queue contains identifiers only, never document data or message text.
            return [dict(row) for row in rows]

    def messages(self, pid, user, after=0):
        with self.store.connection() as c:
            row = self._get(c, pid, user)
            staff = c.execute('SELECT display_name FROM users WHERE id=?', (row['staff_id'],)).fetchone()
            messages = c.execute('''SELECT m.id,m.sender_id,m.body,m.created,u.display_name,u.role
                FROM chat_messages m JOIN users u ON u.id=m.sender_id
                WHERE m.profile_id=? AND m.id>? ORDER BY m.id LIMIT 101''', (pid, after)).fetchall()
            return {'profile_id': pid, 'staff_name': staff['display_name'] if staff else None,
                    'profile_status': row['status'], 'messages': [dict(m) for m in messages[:100]],
                    'has_more': len(messages) > 100}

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
