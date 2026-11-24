"""SQLite accounts, ownership and transactional case handling for the local demo."""
import hashlib
import hmac
import json
import secrets
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path

STATUSES = {'draft':'Nháp', 'submitted':'Đã gửi', 'in_review':'Đang xem xét',
            'needs_info':'Cần bổ sung', 'closed':'Đã có kết quả', 'withdrawn':'Đã rút'}

class CaseError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status

def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)

class CaseStore:
    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS users(
              id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, display_name TEXT NOT NULL,
              password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('customer','staff')));
            CREATE TABLE IF NOT EXISTS sessions(
              token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
              csrf TEXT NOT NULL, expires REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS profiles(
              id TEXT PRIMARY KEY, owner_id TEXT NOT NULL REFERENCES users(id),
              assigned_id TEXT REFERENCES users(id), status TEXT NOT NULL DEFAULT 'draft',
              revision INTEGER NOT NULL DEFAULT 0, version INTEGER NOT NULL DEFAULT 0,
              state_json TEXT NOT NULL, result TEXT NOT NULL DEFAULT '',
              created REAL NOT NULL, updated REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS versions(
              profile_id TEXT REFERENCES profiles(id), version INTEGER NOT NULL,
              snapshot TEXT NOT NULL, warning TEXT NOT NULL, acknowledged REAL NOT NULL,
              PRIMARY KEY(profile_id,version));
            CREATE TABLE IF NOT EXISTS events(
              id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id),
              actor_id TEXT NOT NULL REFERENCES users(id), kind TEXT NOT NULL,
              note TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS notifications(
              id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id),
              profile_id TEXT NOT NULL REFERENCES profiles(id), text TEXT NOT NULL,
              created REAL NOT NULL, read_at REAL);
            CREATE TABLE IF NOT EXISTS assets(
              id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id),
              filename TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS payments(
              id TEXT PRIMARY KEY, profile_id TEXT NOT NULL REFERENCES profiles(id),
              txn_ref TEXT NOT NULL UNIQUE, amount INTEGER NOT NULL,
              status TEXT NOT NULL DEFAULT 'pending', transaction_no TEXT NOT NULL DEFAULT '',
              bank_code TEXT NOT NULL DEFAULT '', response_code TEXT NOT NULL DEFAULT '',
              pay_date TEXT NOT NULL DEFAULT '', created REAL NOT NULL, updated REAL NOT NULL);
            CREATE INDEX IF NOT EXISTS profile_owner ON profiles(owner_id);
            CREATE INDEX IF NOT EXISTS notification_user ON notifications(user_id,created);
            ''')

    @contextmanager
    def connection(self):
        c = sqlite3.connect(self.path, timeout=20)
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON')
        try:
            yield c
            c.commit()
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def create_user(self, username, password, name, role='customer'):
        import re
        username = username.strip().lower()
        if not re.fullmatch(r'[a-z0-9_.@+-]{3,80}', username):
            raise CaseError('Tên đăng nhập gồm 3–80 ký tự: chữ không dấu, số, _ . @ + -')
        if not 10 <= len(password) <= 128 or not 1 <= len(name.strip()) <= 80:
            raise CaseError('Mật khẩu cần 10–128 ký tự; tên hiển thị cần 1–80 ký tự.')
        if role not in ('customer','staff'):
            raise CaseError('Vai trò không hợp lệ.')
        salt = secrets.token_hex(16)
        digest = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 600000).hex()
        uid = uuid.uuid4().hex
        try:
            with self.connection() as c:
                c.execute('INSERT INTO users VALUES(?,?,?,?,?)',
                          (uid, username, name.strip(), f'600000${salt}${digest}', role))
        except sqlite3.IntegrityError:
            raise CaseError('Tên đăng nhập đã được sử dụng.',409) from None
        return uid

    def login(self, username, password):
        with self.connection() as c:
            row = c.execute('SELECT * FROM users WHERE username=?',(username.strip().lower(),)).fetchone()
            value = row['password_hash'] if row else '600000$missing$' + '0'*64
            iterations,salt,expected = value.split('$')
            actual = hashlib.pbkdf2_hmac('sha256',password.encode(),salt.encode(),int(iterations)).hex()
            if not row or not hmac.compare_digest(actual,expected):
                raise CaseError('Tên đăng nhập hoặc mật khẩu chưa đúng.',401)
            token,csrf = secrets.token_urlsafe(32),secrets.token_urlsafe(32)
            c.execute('DELETE FROM sessions WHERE expires<?',(time.time(),))
            c.execute('INSERT INTO sessions VALUES(?,?,?,?)',
                      (hashlib.sha256(token.encode()).hexdigest(),row['id'],csrf,time.time()+8*3600))
        return token

    def authenticate(self, token):
        if not token:
            raise CaseError('Vui lòng đăng nhập.',401)
        with self.connection() as c:
            row=c.execute('''SELECT u.id,u.username,u.display_name,u.role,s.csrf FROM sessions s
                JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?''',
                (hashlib.sha256(token.encode()).hexdigest(),time.time())).fetchone()
        if not row:
            raise CaseError('Phiên đã hết hạn. Vui lòng đăng nhập lại.',401)
        return dict(row)

    def logout(self, token):
        with self.connection() as c:
            c.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(token.encode()).hexdigest(),))

    def _get(self,c,pid,user,edit=False):
        row=c.execute('SELECT * FROM profiles WHERE id=?',(pid,)).fetchone()
        if not row or (row['owner_id'] != user['id'] and
                       not (user['role']=='staff' and row['assigned_id']==user['id'])):
            raise CaseError('Không tìm thấy hồ sơ hoặc bạn không có quyền truy cập.',404)
        if edit and (user['role']!='customer' or row['status'] not in ('draft','needs_info')):
            raise CaseError('Chỉ sửa bản nháp hoặc bổ sung theo yêu cầu.',403)
        return dict(row)

    def get(self,pid,user,edit=False):
        with self.connection() as c:
            return self._get(c,pid,user,edit)

    def event(self,c,pid,user,kind,note):
        c.execute('INSERT INTO events VALUES(?,?,?,?,?,?)',
                  (uuid.uuid4().hex,pid,user['id'],kind,note,time.time()))

    def notify(self,c,uid,pid,note):
        c.execute('INSERT INTO notifications VALUES(?,?,?,?,?,NULL)',
                  (uuid.uuid4().hex,uid,pid,note,time.time()))

    def create_profile(self,user):
        import workflow
        if user['role']!='customer':
            raise CaseError('Chức năng dành cho khách hàng.',403)
        pid=uuid.uuid4().hex
        with self.connection() as c:
            c.execute('INSERT INTO profiles(id,owner_id,state_json,created,updated) VALUES(?,?,?,?,?)',
                      (pid,user['id'],encode(workflow.fresh_session()),time.time(),time.time()))
            self.event(c,pid,user,'draft','Tạo hồ sơ nháp.')
        return pid

    def save_state(self,pid,user,revision,state):
        with self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            row=self._get(c,pid,user,True)
            if row['revision']!=revision:
                raise CaseError('Hồ sơ đã thay đổi. Hãy tải lại trước khi tiếp tục.',409)
            c.execute('UPDATE profiles SET state_json=?,revision=revision+1,updated=? WHERE id=?',
                      (encode(state),time.time(),pid))

    def list_profiles(self,user):
        with self.connection() as c:
            if user['role']=='customer':
                rows=c.execute('SELECT id,status,revision,version,updated FROM profiles WHERE owner_id=? ORDER BY updated DESC',(user['id'],)).fetchall()
            else:
                # Unassigned queue intentionally contains no identity or case answers.
                rows=c.execute('''SELECT id,status,revision,version,updated,assigned_id FROM profiles
                    WHERE assigned_id=? OR (status='submitted' AND assigned_id IS NULL) ORDER BY updated DESC''',(user['id'],)).fetchall()
        return [dict(r) for r in rows]

    def submit(self,pid,user,revision,ack):
        import workflow
        import core
        with self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            row=self._get(c,pid,user)
            if user['role']!='customer':
                raise CaseError('Chỉ chủ hồ sơ được nộp.',403)
            if row['status']=='submitted':
                return  # Safe retry; no duplicate version/event.
            if row['revision']!=revision:
                raise CaseError('Hồ sơ đã đổi. Tải lại và đọc kết quả mới.',409)
            if row['status'] not in ('draft','needs_info'):
                raise CaseError('Không thể nộp ở trạng thái này.',409)
            state=json.loads(row['state_json'])
            if not (state.get('consent') and state.get('reviewed') and
                    (state.get('document') or {}).get('status')=='complete' and
                    workflow.matching_passes(state.get('matching')) and state.get('risk')):
                raise CaseError('Cần hoàn thành các bước eKYC và đánh giá cảnh báo trước khi nộp.')
            if ack is not True:
                raise CaseError('Hãy xác nhận đã đọc kết quả và cảnh báo.')
            state['risk']=core.evaluate_rules(*state['ui_answers'])
            fields=state['document']['fields']
            number=str(fields.get('Số định danh',''))
            snapshot={'identity':{'name':fields.get('Họ và tên'), 'date_of_birth':fields.get('Ngày sinh'),
                                  'masked_id':'•'*max(0,len(number)-4)+number[-4:]},
                      'answers':state['ui_answers'], 'analysis':workflow.public_report(state)}
            version=row['version']+1
            c.execute('INSERT INTO versions VALUES(?,?,?,?,?)',(pid,version,encode(snapshot),state['risk']['guidance'],time.time()))
            c.execute("UPDATE profiles SET status='submitted',version=?,revision=revision+1,updated=? WHERE id=?",(version,time.time(),pid))
            self.event(c,pid,user,'submitted',f'Khách đã đọc cảnh báo và gửi phiên bản {version}.')
            self.notify(c,user['id'],pid,'Đã gửi hồ sơ. Đang chờ nhân viên xem xét.')
            staff=c.execute("SELECT id FROM users WHERE role='staff'"+(' AND id=?' if row['assigned_id'] else ''),
                            (row['assigned_id'],) if row['assigned_id'] else ()).fetchall()
            for r in staff:
                self.notify(c,r['id'],pid,'Có hồ sơ cần tiếp nhận hoặc xem xét lại.')

    def transition(self,pid,user,revision,action,note=''):
        note=note.strip()
        if len(note)>2000:
            raise CaseError('Nội dung tối đa 2.000 ký tự.')
        with self.connection() as c:
            c.execute('BEGIN IMMEDIATE')
            if action=='receive':
                row=c.execute('SELECT * FROM profiles WHERE id=?',(pid,)).fetchone()
                if user['role']!='staff' or not row or row['status']!='submitted' or row['assigned_id'] not in (None,user['id']):
                    raise CaseError('Hồ sơ không còn trong hàng đợi của bạn.',409)
                row=dict(row); target='in_review'
            else:
                row=self._get(c,pid,user)
                if action=='withdraw':
                    if user['role']!='customer' or row['status'] in ('closed','withdrawn'):
                        raise CaseError('Không thể rút hồ sơ này.',403)
                    target='withdrawn'
                elif action in ('request_info','close'):
                    if user['role']!='staff' or row['status']!='in_review' or not note:
                        raise CaseError('Nhân viên phụ trách cần nhận xử lý và nhập nội dung phản hồi.',403)
                    target='needs_info' if action=='request_info' else 'closed'
                else:
                    raise CaseError('Thao tác không hợp lệ.')
            if row['revision']!=revision:
                raise CaseError('Hồ sơ đã được cập nhật. Vui lòng tải lại.',409)
            c.execute('UPDATE profiles SET status=?,assigned_id=?,result=?,revision=revision+1,updated=? WHERE id=?',
                      (target,user['id'] if action=='receive' else row['assigned_id'],note if action=='close' else row['result'],time.time(),pid))
            text=note or STATUSES[target]
            self.event(c,pid,user,target,text)
            self.notify(c,row['owner_id'],pid,STATUSES[target]+': '+text)
            if action=='withdraw' and row['assigned_id']:
                self.notify(c,row['assigned_id'],pid,'Khách hàng đã rút hồ sơ.')

    def detail(self,pid,user):
        row=self.get(pid,user)
        state=json.loads(row.pop('state_json'))
        with self.connection() as c:
            row['events']=[dict(r) for r in c.execute('SELECT kind,note,created FROM events WHERE profile_id=? ORDER BY created',(pid,))]
            v=c.execute('SELECT snapshot FROM versions WHERE profile_id=? AND version=?',(pid,row['version'])).fetchone()
            row['snapshot']=json.loads(v['snapshot']) if v else None
            payment=c.execute('SELECT txn_ref,amount,status,transaction_no,bank_code,response_code,pay_date,updated FROM payments WHERE profile_id=? ORDER BY created DESC LIMIT 1',(pid,)).fetchone()
            row['payment']=dict(payment) if payment else None
        if user['role']=='customer':
            import workflow
            fields=(state.get('document') or {}).get('fields',{}).copy()
            number=str(fields.get('Số định danh',''))
            fields['Số định danh']='•'*max(0,len(number)-4)+number[-4:]
            row['draft']={'step':state.get('step',0),'unlocked_step':state.get('unlocked_step',0),
                          'fields':fields,'risk':state.get('risk'),'matching':state.get('matching'),
                          'document_status':(state.get('document') or {}).get('status'),
                          'document_errors':(state.get('document') or {}).get('validation_errors',[]),
                          'answers':state.get('ui_answers',[])}
            row['draft']['analysis']=workflow.public_report(state)
        return row

    def create_payment(self,pid,user):
        with self.connection() as c:
            row=self._get(c,pid,user,True)
            state=json.loads(row['state_json'])
            if not state.get('risk'):
                raise CaseError('Cần hoàn thành kết quả cảnh báo trước khi thanh toán.',400)
            existing=c.execute('SELECT * FROM payments WHERE profile_id=? ORDER BY created DESC LIMIT 1',(pid,)).fetchone()
            if existing and existing['status']=='success':
                return dict(existing)
            now=time.time()
            txn_ref='CV'+time.strftime('%Y%m%d%H%M%S')+secrets.token_hex(4).upper()
            c.execute('INSERT INTO payments VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                      (uuid.uuid4().hex,pid,txn_ref,10000,'pending','', '', '', '',now,now))
            payment=c.execute('SELECT * FROM payments WHERE txn_ref=?',(txn_ref,)).fetchone()
            self.event(c,pid,user,'payment_pending','Tạo giao dịch thanh toán sandbox 10.000 VNĐ.')
            return dict(payment)

    def payment_for_profile(self,pid,user):
        with self.connection() as c:
            self._get(c,pid,user)
            row=c.execute('SELECT * FROM payments WHERE profile_id=? ORDER BY created DESC LIMIT 1',(pid,)).fetchone()
            return dict(row) if row else None

    def update_payment(self,pid,txn_ref,status,transaction_no='',bank_code='',response_code='',pay_date=''):
        with self.connection() as c:
            row=c.execute('''SELECT p.*, pr.owner_id FROM payments p
                             JOIN profiles pr ON pr.id=p.profile_id
                             WHERE p.profile_id=? AND p.txn_ref=?''',(pid,txn_ref)).fetchone()
            if not row:
                raise CaseError('Không tìm thấy giao dịch thanh toán.',404)
            c.execute('''UPDATE payments SET status=?,transaction_no=?,bank_code=?,response_code=?,pay_date=?,updated=?
                         WHERE id=?''',(status,transaction_no,bank_code,response_code,pay_date,time.time(),row['id']))
            note='Thanh toán sandbox thành công.' if status=='success' else 'Thanh toán sandbox thất bại.'
            c.execute('INSERT INTO events(id,profile_id,actor_id,kind,note,created) VALUES(?,?,?,?,?,?)',
                      (uuid.uuid4().hex,pid,row['owner_id'],'payment_'+status,note,time.time()))

    def payment_by_txn_ref(self,txn_ref):
        with self.connection() as c:
            row=c.execute('SELECT profile_id,txn_ref,amount,status FROM payments WHERE txn_ref=?',(txn_ref,)).fetchone()
            return dict(row) if row else None

    def notifications(self,user):
        with self.connection() as c:
            return [dict(r) for r in c.execute('SELECT id,profile_id,text,created,read_at FROM notifications WHERE user_id=? ORDER BY created DESC LIMIT 100',(user['id'],))]

    def read_notification(self,nid,user):
        with self.connection() as c:
            result=c.execute('UPDATE notifications SET read_at=? WHERE id=? AND user_id=?',(time.time(),nid,user['id']))
            if not result.rowcount:
                raise CaseError('Không tìm thấy thông báo.',404)
