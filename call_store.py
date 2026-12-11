"""Authenticated WebRTC signaling. Media never passes through this store."""
import json
import time
import uuid
from case_store import CaseError


class CallStore:
    RING_SECONDS = 45
    LEASE_SECONDS = 35

    def __init__(self, chats):
        self.chats = chats
        self.store = chats.store
        with self.store.connection() as c:
            c.executescript('''
                CREATE TABLE IF NOT EXISTS calls(
                  id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES conversations(profile_id) ON DELETE CASCADE,
                  caller_id TEXT NOT NULL, callee_id TEXT NOT NULL, caller_device TEXT NOT NULL,
                  callee_device TEXT, mode TEXT NOT NULL, status TEXT NOT NULL,
                  created REAL NOT NULL, caller_seen REAL NOT NULL, callee_seen REAL NOT NULL,
                  reason TEXT, accepted_at REAL, ended_at REAL, UNIQUE(caller_id,caller_device));
                CREATE INDEX IF NOT EXISTS calls_active ON calls(status,caller_id,callee_id);
                CREATE INDEX IF NOT EXISTS calls_profile_created ON calls(profile_id,created);
                CREATE TABLE IF NOT EXISTS call_signals(
                  id INTEGER PRIMARY KEY AUTOINCREMENT, call_id TEXT NOT NULL REFERENCES calls(id) ON DELETE CASCADE,
                  sender_id TEXT NOT NULL, nonce TEXT NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL,
                  UNIQUE(call_id,sender_id,nonce));
            ''')
            cols = {r['name'] for r in c.execute('PRAGMA table_info(calls)')}
            if cols and 'accepted_at' not in cols:
                c.execute('ALTER TABLE calls ADD COLUMN accepted_at REAL')
            if cols and 'ended_at' not in cols:
                c.execute('ALTER TABLE calls ADD COLUMN ended_at REAL')

    def _expire(self, c):
        now = time.time()
        c.execute("""UPDATE calls SET status='ended',reason='no_answer',ended_at=COALESCE(ended_at,?)
            WHERE status='ringing' AND created<?""", (now, now-self.RING_SECONDS))
        c.execute("""UPDATE calls SET status='ended',reason='disconnected',ended_at=COALESCE(ended_at,?)
            WHERE status='accepted' AND (caller_seen<? OR callee_seen<?)""",
            (now, now-self.LEASE_SECONDS, now-self.LEASE_SECONDS))
        c.execute("""UPDATE calls SET status='ended',reason='access_changed',ended_at=COALESCE(ended_at,?) WHERE status!='ended' AND NOT EXISTS(
            SELECT 1 FROM conversations t JOIN profiles p ON p.id=t.profile_id
            WHERE t.profile_id=calls.profile_id AND
            ((p.owner_id=calls.caller_id AND COALESCE(p.assigned_id,t.assigned_id)=calls.callee_id) OR
             (p.owner_id=calls.callee_id AND COALESCE(p.assigned_id,t.assigned_id)=calls.caller_id)))""", (now,))
        # SDP and network candidates are transient; do not retain them after a call.
        c.execute("DELETE FROM call_signals WHERE call_id IN (SELECT id FROM calls WHERE status='ended')")
        c.execute("DELETE FROM calls WHERE status='ended' AND created<?", (now-86400*30,))

    def _get(self, c, cid, user):
        self._expire(c)
        row = c.execute('SELECT * FROM calls WHERE id=?', (cid,)).fetchone()
        if not row or user['id'] not in (row['caller_id'], row['callee_id']):
            raise CaseError('Không tìm thấy cuộc gọi.', 404)
        self.chats._get(c, row['profile_id'], user)
        return dict(row)

    @staticmethod
    def _device(row, user, device):
        key = 'caller_device' if row['caller_id'] == user['id'] else 'callee_device'
        if row[key] != device:
            raise CaseError('Cuộc gọi đang được sử dụng ở cửa sổ khác.', 409)

    @staticmethod
    def _duration_seconds(row, now=None):
        accepted = row.get('accepted_at')
        if accepted is None:
            return 0
        end_ts = row['ended_at'] if row['status'] == 'ended' and row.get('ended_at') is not None else (
            time.time() if now is None else now)
        return int(max(0.0, round(end_ts - accepted)))

    @classmethod
    def _public(cls, c, row, user, now=None):
        peer = row['callee_id'] if row['caller_id'] == user['id'] else row['caller_id']
        name = c.execute('SELECT display_name FROM users WHERE id=?', (peer,)).fetchone()
        duration = cls._duration_seconds(row, now)
        return {k: row[k] for k in ('id', 'profile_id', 'mode', 'status', 'created', 'reason', 'accepted_at', 'ended_at')} | {
            'incoming': row['callee_id'] == user['id'], 'peer_name': name['display_name'] if name else '',
            'device': row['callee_device'] if row['callee_id'] == user['id'] else row['caller_device'],
            'duration_seconds': duration, 'duration_minutes': round(duration / 60.0, 2)}

    def active(self, user):
        with self.store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            self._expire(c)
            rows = c.execute("SELECT * FROM calls WHERE status!='ended' AND (caller_id=? OR callee_id=?)",
                             (user['id'], user['id'])).fetchall()
            now = time.time()
            return [self._public(c, dict(r), user, now) for r in rows]

    def history(self, pid, user):
        with self.store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            self._expire(c)
            self.chats._get(c, pid, user)
            rows = c.execute(
                'SELECT * FROM calls WHERE profile_id=? ORDER BY created DESC LIMIT 50',
                (pid,),
            ).fetchall()
            now = time.time()
            items = [self._public(c, dict(r), user, now) for r in rows]
            audio_seconds = sum(item['duration_seconds'] for item in items if item['mode'] == 'audio')
            video_seconds = sum(item['duration_seconds'] for item in items if item['mode'] == 'video')
            total_seconds = audio_seconds + video_seconds
            return {
                'profile_id': pid,
                'calls': items,
                'audio_duration_seconds': audio_seconds,
                'audio_duration_minutes': round(audio_seconds / 60.0, 2),
                'video_duration_seconds': video_seconds,
                'video_duration_minutes': round(video_seconds / 60.0, 2),
                'total_duration_seconds': total_seconds,
                'total_duration_minutes': round(total_seconds / 60.0, 2),
            }

    def start(self, pid, user, mode, device):
        with self.store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            self._expire(c)
            thread = self.chats._get(c, pid, user)
            peer = thread['staff_id'] if user['role'] == 'customer' else thread['owner_id']
            if not peer:
                raise CaseError('Vui lòng chờ nhân viên tiếp nhận hỗ trợ trước khi gọi.', 409)
            old = c.execute('SELECT * FROM calls WHERE caller_id=? AND caller_device=?', (user['id'], device)).fetchone()
            if old:
                if old['profile_id'] != pid or old['mode'] != mode:
                    raise CaseError('Mã cuộc gọi đã được sử dụng.', 409)
                return self._public(c, dict(old), user)
            if c.execute("SELECT 1 FROM calls WHERE status!='ended' AND (caller_id IN (?,?) OR callee_id IN (?,?))",
                         (user['id'], peer, user['id'], peer)).fetchone():
                raise CaseError('Bạn hoặc người nhận đang có cuộc gọi khác. Vui lòng thử lại sau.', 409)
            cid, now = uuid.uuid4().hex, time.time()
            c.execute(
                'INSERT INTO calls(id,profile_id,caller_id,callee_id,caller_device,callee_device,mode,status,created,caller_seen,callee_seen,reason,accepted_at,ended_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (cid, pid, user['id'], peer, device, None, mode, 'ringing', now, now, now, None, None, None),
            )
            self.store.notify(c, peer, pid, 'Có cuộc gọi '+('video' if mode == 'video' else 'thoại')+' từ cuộc trò chuyện hồ sơ.')
            return self._public(c, self._get(c, cid, user), user)

    def poll(self, cid, user, device, after):
        with self.store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            row = self._get(c, cid, user)
            if row['callee_device'] is not None or user['id'] == row['caller_id']:
                self._device(row, user, device)
            result = self._public(c, row, user)
            # An unanswered invitation carries no SDP or candidates.
            signals = c.execute('SELECT id,kind,payload FROM call_signals WHERE call_id=? AND sender_id!=? AND id>? ORDER BY id LIMIT 100',
                                (cid, user['id'], after)).fetchall() if row['status'] == 'accepted' else []
            result['signals'] = [{'id': s['id'], 'kind': s['kind'], 'payload': json.loads(s['payload'])} for s in signals]
            return result

    def action(self, cid, user, device, action):
        with self.store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            row = self._get(c, cid, user)
            recipient = row['callee_id'] == user['id']
            now = time.time()
            if action == 'accept':
                if not recipient or row['status'] == 'ended':
                    raise CaseError('Cuộc gọi không còn có thể tiếp nhận.', 409)
                if row['status'] == 'accepted':
                    self._device(row, user, device)
                else:
                    c.execute(
                        "UPDATE calls SET status='accepted',callee_device=?,callee_seen=?,accepted_at=COALESCE(accepted_at,?) WHERE id=?",
                        (device, now, now, cid),
                    )
            elif action == 'heartbeat':
                self._device(row, user, device)
                column = 'callee_seen' if recipient else 'caller_seen'
                c.execute(f'UPDATE calls SET {column}=? WHERE id=?', (now, cid))
            elif action == 'end':
                if not (recipient and row['status'] == 'ringing'):
                    self._device(row, user, device)
                if row['status'] != 'ended':
                    reason = ('declined' if recipient else 'cancelled') if row['status'] == 'ringing' else 'hangup'
                    c.execute(
                        "UPDATE calls SET status='ended',reason=?,ended_at=COALESCE(ended_at,?) WHERE id=?",
                        (reason, now, cid),
                    )
                    c.execute('DELETE FROM call_signals WHERE call_id=?', (cid,))
            return self._public(c, dict(c.execute('SELECT * FROM calls WHERE id=?', (cid,)).fetchone()), user, now)

    def signal(self, cid, user, device, nonce, kind, payload):
        encoded = json.dumps(payload, separators=(',', ':'))
        if len(encoded) > 65536:
            raise CaseError('Dữ liệu kết nối quá lớn.')
        with self.store.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            row = self._get(c, cid, user)
            self._device(row, user, device)
            if row['status'] != 'accepted':
                raise CaseError('Cuộc gọi chưa được nhận hoặc đã kết thúc.', 409)
            if (kind == 'offer' and row['caller_id'] != user['id']) or (kind == 'answer' and row['callee_id'] != user['id']):
                raise CaseError('Tín hiệu cuộc gọi không hợp lệ.', 403)
            old = c.execute('SELECT kind,payload FROM call_signals WHERE call_id=? AND sender_id=? AND nonce=?',
                            (cid, user['id'], nonce)).fetchone()
            if old:
                if old['kind'] != kind or old['payload'] != encoded:
                    raise CaseError('Mã tín hiệu đã được sử dụng.', 409)
                return {'ok': True}
            if c.execute('SELECT COUNT(*) FROM call_signals WHERE call_id=?', (cid,)).fetchone()[0] >= 512:
                raise CaseError('Quá nhiều tín hiệu kết nối.', 429)
            if kind in ('offer', 'answer') and c.execute('SELECT 1 FROM call_signals WHERE call_id=? AND kind=?', (cid, kind)).fetchone():
                raise CaseError('Tín hiệu kết nối đã được gửi.', 409)
            c.execute('INSERT INTO call_signals(call_id,sender_id,nonce,kind,payload) VALUES(?,?,?,?,?)',
                      (cid, user['id'], nonce, kind, encoded))
        return {'ok': True}
