"""Real HTTP/SQLite checks; biometric engines are explicitly mocked."""
import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from PIL import Image
import io
from portal import create_app
from case_store import CaseStore, CaseError
from core import face_similarity

PASSWORD='Only-for-tests!123'
FIELDS={'Họ và tên':'NGƯỜI MẪU','Ngày sinh':'01/01/2000','Số định danh':'999123456789'}
OCR={'fields':FIELDS,'rows':[['CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM',.9],['CĂN CƯỚC CÔNG DÂN',.9],['Họ và tên',.9],['Ngày sinh',.9]],'preview':None,'notes':[],'seconds':.1}
BACK={**OCR,'rows':[['Đặc điểm nhận dạng',.9],['CỤC TRƯỞNG CỤC CẢNH SÁT',.9]]}
PORTRAIT={'face_count':1,'pad_signal':True,'model_score':.8,'model':'test double','seconds':.1,'live_capture_verified':False}

class TestPortal(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.app=create_app(self.tmp.name);self.store=self.app.state.store
        self.a=self.client('customer_a');self.b=self.client('customer_b')
        self.staff=self.client('staff_a','staff');self.staff2=self.client('staff_b','staff')

    def client(self,name,role='customer'):
        self.store.create_user(name,PASSWORD,name,role)
        c=TestClient(self.app);self.addCleanup(c.close)
        self.assertEqual(c.post('/api/login',json={'username':name,'password':PASSWORD}).status_code,200)
        c.headers['X-CSRF-Token']=c.get('/api/me').json()['csrf']
        return c

    def actor(self,c):
        return c.get('/api/me').json()

    def new(self):
        return self.a.post('/api/profiles').json()['id']

    def cmd(self,c,pid,action,**extra):
        detail=c.get('/api/profiles/'+pid)
        revision=detail.json().get('revision',0)
        if action=='receive' and detail.status_code==404:
            revision=next(p['revision'] for p in c.get('/api/profiles').json()['profiles'] if p['id']==pid)
        return c.post('/api/profiles/'+pid+'/action',json={'action':action,'revision':revision,**extra})

    def image(self,color):
        out=io.BytesIO();Image.new('RGB',(800,500),color).save(out,'PNG');return out.getvalue()

    def complete(self):
        pid=self.new()
        self.assertEqual(self.cmd(self.a,pid,'consent',agreed=True).status_code,200)
        with patch('workflow.inspect_document',side_effect=[OCR,BACK]):
            r=self.a.post(f'/api/profiles/{pid}/images/documents',data={'revision':1},
                files={'front':('front.png',self.image('white'),'image/png'),'back':('back.png',self.image('gray'),'image/png')})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['draft']['step'],2)
        self.assertNotIn(FIELDS['Số định danh'],r.text)
        self.assertEqual(self.cmd(self.a,pid,'review',agreed=True).status_code,200)
        with patch('workflow.inspect_portrait',return_value=PORTRAIT),patch('workflow.compare_faces',return_value={**face_similarity(.1),'seconds':.1}):
            r=self.a.post(f'/api/profiles/{pid}/images/portrait',data={'revision':3},files={'selfie':('face.png',self.image('black'),'image/png')})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(self.cmd(self.a,pid,'risk',answers=['Không']*7).status_code,200)
        return pid

    def submitted(self):
        pid=self.complete()
        r=self.cmd(self.a,pid,'submit',agreed=True)
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()['status'],'submitted')
        return pid

    def test_auth_csrf_and_registration_cannot_create_staff(self):
        guest=TestClient(self.app);self.addCleanup(guest.close)
        self.assertEqual(guest.get('/api/profiles').status_code,401)
        self.assertEqual(guest.post('/api/register',json={'username':'evil','password':PASSWORD,'name':'Test','role':'staff'}).status_code,422)
        self.assertEqual(guest.post('/api/register',json={'username':'valid','password':PASSWORD,'name':'Test'}).status_code,200)
        self.assertEqual(self.a.post('/api/profiles',headers={'X-CSRF-Token':'wrong'}).status_code,403)
        self.assertEqual(self.a.post('/api/profiles',headers={'Origin':'https://other.example'}).status_code,403)
        self.assertEqual(guest.post('/api/login',json={'username':'valid','password':'wrong'}).status_code,401)
        self.assertEqual(self.a.post('/api/logout').status_code,200)
        self.assertEqual(self.a.get('/api/me').status_code,401)

    def test_login_throttled(self):
        c=TestClient(self.app);self.addCleanup(c.close)
        for _ in range(10):
            self.assertEqual(c.post('/api/login',json={'username':'missing','password':'wrong'}).status_code,401)
        self.assertEqual(c.post('/api/login',json={'username':'missing','password':'wrong'}).status_code,429)

    def test_customer_isolation_and_staff_cannot_edit(self):
        pid=self.new()
        self.assertEqual(self.b.get('/api/profiles/'+pid).status_code,404)
        self.assertEqual(self.b.get('/api/profiles').json()['profiles'],[])
        self.assertEqual(self.cmd(self.b,pid,'withdraw').status_code,404)
        self.assertEqual(self.staff.get('/api/profiles/'+pid).status_code,404)
        self.assertEqual(self.staff.post('/api/profiles').status_code,403)
        self.assertEqual(self.cmd(self.a,pid,'close',note='bypass').status_code,403)

    def test_incomplete_cannot_submit_or_skip(self):
        pid=self.new()
        self.assertEqual(self.cmd(self.a,pid,'submit',agreed=True).status_code,400)
        self.assertEqual(self.cmd(self.a,pid,'back',step=5).status_code,400)
        self.assertEqual(self.cmd(self.a,pid,'review',agreed=True).status_code,400)

    def test_new_ocr_requires_confirmation_before_portrait(self):
        pid=self.complete()
        row=self.a.get('/api/profiles/'+pid).json()
        with patch('workflow.inspect_document',side_effect=[OCR,BACK]):
            response=self.a.post(f'/api/profiles/{pid}/images/documents',
                data={'revision':row['revision']},files={
                    'front':('front.png',self.image('yellow'),'image/png'),
                    'back':('back.png',self.image('blue'),'image/png')})
        self.assertEqual(response.status_code,200,response.text)
        draft=response.json()['draft']
        self.assertEqual(draft['document_status'],'complete')
        self.assertFalse(draft['analysis']['checks']['information_reviewed'])
        self.assertIsNone(draft['matching'])
        self.assertIsNone(draft['risk'])
        self.assertEqual(self.cmd(self.a,pid,'review',agreed=False).status_code,400)
        with patch('workflow.inspect_portrait') as portrait:
            blocked=self.a.post(f'/api/profiles/{pid}/images/portrait',
                data={'revision':response.json()['revision']},
                files={'selfie':('selfie.png',self.image('black'),'image/png')})
            self.assertEqual(blocked.status_code,400)
            portrait.assert_not_called()
        self.assertEqual(self.cmd(self.a,pid,'risk',answers=['Không']*7).status_code,400)
        self.assertEqual(self.cmd(self.a,pid,'submit',agreed=True).status_code,400)
        confirmed=self.cmd(self.a,pid,'review',agreed=True)
        self.assertEqual(confirmed.status_code,200)
        self.assertEqual(confirmed.json()['draft']['step'],3)
        self.assertTrue(confirmed.json()['draft']['analysis']['checks']['information_reviewed'])

    def test_full_review_loop_versions_notifications_no_email(self):
        with patch('profile_mail._send') as smtp:
            pid=self.complete()
            self.assertEqual(self.cmd(self.a,pid,'submit').status_code,400)
            self.assertEqual(self.cmd(self.a,pid,'submit',agreed=True).status_code,200)
            self.assertEqual(self.cmd(self.a,pid,'submit',agreed=True).json()['version'],1)
            self.assertEqual(self.cmd(self.staff,pid,'receive').status_code,200)
            self.assertEqual(self.staff2.get('/api/profiles/'+pid).status_code,404)
            self.assertEqual(self.cmd(self.staff,pid,'risk',answers=['Không']*7).status_code,403)
            self.assertEqual(self.cmd(self.staff,pid,'request_info',note='Kiểm tra lại hoàn cảnh mở tài khoản.').status_code,200)
            self.assertEqual(self.cmd(self.a,pid,'back',step=4).status_code,200)
            self.assertEqual(self.cmd(self.a,pid,'risk',answers=['Không']*5+['Có','Không']).status_code,200)
            self.assertEqual(self.cmd(self.a,pid,'submit',agreed=True).json()['version'],2)
            self.assertEqual(self.cmd(self.staff,pid,'receive').status_code,200)
            self.assertEqual(self.cmd(self.staff,pid,'close',note='Đã xem xét, đề nghị liên hệ kênh chính thức để kiểm tra thêm.').status_code,200)
            final=self.a.get('/api/profiles/'+pid).json()
            self.assertEqual(final['status'],'closed')
            self.assertIn('kênh chính thức',final['result'])
            self.assertEqual(self.cmd(self.a,pid,'consent',agreed=True).status_code,403)
            with self.store.connection() as c:
                versions=c.execute('SELECT snapshot FROM versions WHERE profile_id=? ORDER BY version',(pid,)).fetchall()
            self.assertEqual(json.loads(versions[0]['snapshot'])['analysis']['rules']['level'],'Thấp')
            self.assertEqual(json.loads(versions[1]['snapshot'])['analysis']['rules']['level'],'Cao')
            n=self.a.get('/api/notifications').json()[-1]['id']
            self.assertEqual(self.b.post('/api/notifications/'+n+'/read').status_code,404)
            self.assertEqual(self.a.post('/api/notifications/'+n+'/read').status_code,200)
            smtp.assert_not_called()

    def test_stale_revision_and_withdraw(self):
        pid=self.new();self.cmd(self.a,pid,'consent',agreed=True)
        r=self.a.post('/api/profiles/'+pid+'/action',json={'action':'withdraw','revision':0})
        self.assertEqual(r.status_code,409)
        self.assertEqual(self.cmd(self.a,pid,'withdraw').json()['status'],'withdrawn')
        self.assertEqual(self.cmd(self.a,pid,'consent',agreed=True).status_code,403)

    def test_concurrent_staff_claim_only_one_wins(self):
        pid=self.submitted();row=self.store.get(pid,self.actor(self.a))
        actors=[self.actor(self.staff),self.actor(self.staff2)]
        def receive(actor):
            try:self.store.transition(pid,actor,row['revision'],'receive');return True
            except CaseError:return False
        with ThreadPoolExecutor(max_workers=2) as executor:
            result=list(executor.map(receive,actors))
        self.assertEqual(sum(result),1)

    def test_restart_retains_draft_and_password_is_hashed(self):
        pid=self.new();self.cmd(self.a,pid,'consent',agreed=True)
        restarted=CaseStore(Path(self.tmp.name)/'chuvi.sqlite3')
        token=restarted.login('customer_a',PASSWORD)
        actor=restarted.authenticate(token)
        self.assertEqual(json.loads(restarted.get(pid,actor)['state_json'])['step'],1)
        with restarted.connection() as c:
            hashes=[r['password_hash'] for r in c.execute('SELECT password_hash FROM users')]
        self.assertTrue(all(PASSWORD not in p for p in hashes))
        self.assertEqual(len(set(hashes)),4)

    def test_files_and_raw_database_not_public(self):
        for path in ['/private_data/chuvi.sqlite3','/file=private_data/chuvi.sqlite3','/static/../case_store.py','/docs']:
            self.assertEqual(self.a.get(path).status_code,404)
        pid=self.new();self.cmd(self.a,pid,'consent',agreed=True)
        r=self.a.post(f'/api/profiles/{pid}/images/documents',data={'revision':1},files={'front':('bad.png',b'not image','image/png')})
        self.assertEqual(r.status_code,400)
        r=self.b.post(f'/api/profiles/{pid}/images/documents',data={'revision':1},files={'front':('bad.png',b'not image','image/png')})
        self.assertEqual(r.status_code,404)

    def test_http_headers_and_static_shell(self):
        r=self.a.get('/')
        self.assertEqual(r.status_code,200)
        self.assertIn('ChủVí',r.text)
        self.assertEqual(r.headers['x-frame-options'],'DENY')
        self.assertEqual(self.a.get('/static/portal.js').status_code,200)

    def test_context_catalog_and_reject_invalid_or_legacy_payloads(self):
        import risk_rules
        catalog=self.a.get('/api/questionnaire').json()
        self.assertEqual(catalog['version'],risk_rules.VERSION)
        self.assertEqual([q['id'] for q in catalog['questions']],['H1.1','H1.2','H2.1','H2.2','H3.1','H3.2','H3.3'])
        pid=self.complete()
        before=self.a.get('/api/profiles/'+pid).json()
        for payload in [dict(answers=['Không']*5),dict(answers=['Không']*6+['']),
                        dict(answers=['Không']*7,questionnaire_version='old'),
                        dict(answers=['Không']*7,essays={'T1':'x'*501}),
                        dict(answers=['Không']*7,essays={'T4':'not active'})]:
            self.assertEqual(self.cmd(self.a,pid,'risk',**payload).status_code,400)
        self.assertEqual(self.a.get('/api/profiles/'+pid).json()['revision'],before['revision'])

    def test_context_submission_snapshot_privacy_ack_and_resubmit(self):
        import risk_rules
        pid=self.complete()
        answers=['Có','Không','Không','Có','Không','Có','Không']
        essays={'T2':'<script>alert(1)</script>', 'T3':'Người quen nhờ mở hộ', 'T4':'Yêu cầu giao SIM'}
        response=self.cmd(self.a,pid,'risk',answers=answers,essays=essays)
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['draft']['risk']['score'],8)
        self.assertNotIn('Người quen nhờ mở hộ',json.dumps(response.json()['draft']['analysis'],ensure_ascii=False))
        self.assertEqual(self.cmd(self.a,pid,'submit',agreed=False).status_code,400)
        submitted=self.cmd(self.a,pid,'submit',agreed=True).json()
        snapshot=submitted['snapshot']
        self.assertEqual(snapshot['assessment']['essays'],essays)
        self.assertEqual(snapshot['acknowledgement']['text'],risk_rules.ACKNOWLEDGEMENTS['Cao'])
        self.assertEqual(snapshot['acknowledgement']['actor_id'],self.actor(self.a)['id'])
        self.assertGreater(snapshot['acknowledgement']['at'],0)
        restarted=CaseStore(self.store.path)
        self.assertEqual(restarted.detail(pid,self.actor(self.a))['snapshot'],snapshot)
        self.assertEqual(self.staff.get('/api/profiles/'+pid).status_code,404)
        queue=self.staff.get('/api/profiles').json()['profiles']
        self.assertEqual(queue[0]['risk_level'],'Cao')
        self.assertNotIn('SIM',json.dumps(queue))
        claimed=self.cmd(self.staff,pid,'receive').json()
        self.assertEqual(claimed['snapshot'],snapshot)
        self.assertEqual(self.staff2.get('/api/profiles/'+pid).status_code,404)
        self.cmd(self.staff,pid,'request_info',note='Làm rõ mục đích.')
        old_revision=self.a.get('/api/profiles/'+pid).json()['revision']
        self.cmd(self.a,pid,'risk',answers=['Không']*7,essays={'T1':'Chi tiêu cá nhân'})
        stale=self.a.post('/api/profiles/'+pid+'/action',json={'action':'submit','revision':old_revision,'agreed':True})
        self.assertEqual(stale.status_code,409)
        self.assertEqual(self.cmd(self.a,pid,'submit').status_code,400)
        new=self.cmd(self.a,pid,'submit',agreed=True).json()
        self.assertEqual(new['version'],2)
        self.assertEqual(new['snapshot']['assessment']['essays'],{'T1':'Chi tiêu cá nhân'})
        self.assertEqual(new['snapshot']['acknowledgement']['level'],'Thấp')
        with self.store.connection() as c:
            first=c.execute('SELECT snapshot FROM versions WHERE profile_id=? AND version=1',(pid,)).fetchone()
        self.assertEqual(json.loads(first['snapshot']),snapshot)
        self.cmd(self.staff,pid,'receive')
        self.assertEqual(self.cmd(self.staff,pid,'close',note='Đã tư vấn.').json()['status'],'closed')

    def test_legacy_draft_requires_new_answers_but_old_snapshot_stays_readable(self):
        from core import evaluate_rules
        from workflow import public_report
        pid=self.complete()
        with self.store.connection() as c:
            row=c.execute('SELECT state_json FROM profiles WHERE id=?',(pid,)).fetchone()
            state=json.loads(row['state_json']);state.pop('risk_assessment')
            state['ui_answers']=['Không']*5;state['risk']=evaluate_rules(*state['ui_answers'])
            c.execute('UPDATE profiles SET state_json=? WHERE id=?',(json.dumps(state),pid))
        self.assertTrue(self.a.get('/api/profiles/'+pid).json()['draft']['questionnaire_outdated'])
        self.assertEqual(self.cmd(self.a,pid,'submit',agreed=True).status_code,400)
        old_snapshot={'identity':{'name':'Mẫu cũ','date_of_birth':'01/01/2000','masked_id':'••••6789'},
                      'answers':state['ui_answers'],'analysis':public_report(state)}
        # Simulate a submitted record created by the released five-question portal.
        with self.store.connection() as c:
            c.execute('INSERT INTO versions VALUES(?,?,?,?,?)',(pid,1,json.dumps(old_snapshot),'Cảnh báo cũ',1))
            c.execute("UPDATE profiles SET status='submitted',version=1 WHERE id=?",(pid,))
        received=self.cmd(self.staff,pid,'receive')
        self.assertEqual(received.status_code,200,received.text)
        self.assertEqual(received.json()['snapshot'],old_snapshot)
        self.assertIsNone(received.json()['acknowledgement'])
        self.assertEqual(self.cmd(self.staff,pid,'request_info',note='Bổ sung câu hỏi mới.').status_code,200)
        self.cmd(self.a,pid,'risk',answers=['Không']*7)
        resubmitted=self.cmd(self.a,pid,'submit',agreed=True)
        self.assertEqual(resubmitted.status_code,200,resubmitted.text)
        self.assertEqual(resubmitted.json()['version'],2)
        with self.store.connection() as c:
            preserved=c.execute('SELECT snapshot FROM versions WHERE profile_id=? AND version=1',(pid,)).fetchone()
        self.assertEqual(json.loads(preserved['snapshot']),old_snapshot)

    def test_high_risk_withdraw_requires_and_records_acknowledgement(self):
        pid=self.complete()
        self.cmd(self.a,pid,'risk',answers=['Không']*5+['Có','Không'],essays={'T4':'Có người yêu cầu OTP'})
        self.assertEqual(self.cmd(self.a,pid,'withdraw').status_code,400)
        result=self.cmd(self.a,pid,'withdraw',agreed=True).json()
        self.assertEqual(result['status'],'withdrawn')
        self.assertEqual(result['acknowledgement']['action'],'withdraw')
        self.assertEqual(result['acknowledgement']['level'],'Cao')

    def test_staff_queue_prioritizes_high_risk(self):
        high=self.complete()
        self.cmd(self.a,high,'risk',answers=['Không']*3+['Có']+['Không']*3)
        self.cmd(self.a,high,'submit',agreed=True)
        low=self.submitted()
        queue=self.staff.get('/api/profiles').json()['profiles']
        self.assertEqual([r['id'] for r in queue],[high,low])

if __name__=='__main__':unittest.main()
