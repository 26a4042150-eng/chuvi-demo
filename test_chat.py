"""Authenticated chat over HTTP/SQLite; no fabricated messages or agent replies."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
import test_portal as fixtures
from chat_store import ChatStore
from case_store import CaseStore


class TestChat(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.TestPortal();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.pid=self.f.new();self.base=f'/api/profiles/{self.pid}/chat'

    def send(self,client,text='Nội dung hỗ trợ',nonce='message_nonce_0001'):
        return client.post(self.base+'/messages',json={'body':text,'client_id':nonce})

    def test_draft_support_scoped_and_independent_of_profile_review(self):
        f=self.f
        self.assertEqual(f.a.post(self.base+'/open').status_code,200)
        self.assertEqual(self.send(f.a).status_code,200)
        self.assertEqual(f.staff.get('/api/chats').json()['conversations'][0]['unread'],1)
        self.assertEqual(f.staff.get(self.base).status_code,404)
        self.assertEqual(f.staff.post(self.base+'/claim').status_code,200)
        self.assertEqual(f.staff.get('/api/profiles/'+self.pid).status_code,404)
        self.assertEqual(f.staff.get('/api/profiles').json()['profiles'],[])
        self.assertEqual(f.staff.get(self.base).json()['messages'][0]['body'],'Nội dung hỗ trợ')
        self.assertEqual(self.send(f.staff,'Nhân viên đã nhận tin.').status_code,200)
        self.assertEqual(len(f.a.get(self.base).json()['messages']),2)
        for client in [f.b,f.staff2]:
            self.assertEqual(client.get(self.base).status_code,404)
            self.assertEqual(self.send(client).status_code,404)
            self.assertEqual(client.post(self.base+'/open').status_code,404)
        self.assertEqual(f.staff2.post(self.base+'/claim').status_code,404)
        self.assertEqual(f.a.post(self.base+'/claim').status_code,403)

    def test_claim_is_atomic(self):
        f=self.f;f.a.post(self.base+'/open')
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda client:client.post(self.base+'/claim').status_code,[f.staff,f.staff2]))
        self.assertEqual(sorted(results),[200,404])

    def test_retry_persistence_validation_and_read_cursor(self):
        f=self.f;f.a.post(self.base+'/open');f.staff.post(self.base+'/claim')
        first=self.send(f.a).json()['id'];revision=f.a.get('/api/profiles/'+self.pid).json()['revision']
        self.assertEqual(self.send(f.a).json()['id'],first)
        self.assertEqual(len(f.staff.get(self.base).json()['messages']),1)
        self.assertEqual(f.a.get('/api/profiles/'+self.pid).json()['revision'],revision)
        self.assertEqual(self.send(f.a,'Nội dung khác').status_code,409)
        self.assertEqual(self.send(f.a,'   ','nonce_blank_0001').status_code,400)
        self.assertEqual(self.send(f.a,'x'*2001).status_code,422)
        self.assertEqual(f.a.post(self.base+'/messages',json={'body':'x','client_id':'nonce_forged_0001','sender_id':f.actor(f.staff)['id']}).status_code,422)
        self.assertEqual(f.staff.post(self.base+'/read',json={'last_id':first}).status_code,200)
        self.assertEqual(f.staff.get('/api/chats').json()['conversations'][0]['unread'],0)
        self.assertEqual(f.staff.get(self.base+'?after='+str(first)).json()['messages'],[])
        restored=ChatStore(CaseStore(f.store.path))
        self.assertEqual(restored.messages(self.pid,f.actor(f.staff))['messages'][0]['body'],'Nội dung hỗ trợ')

    def test_auth_csrf_and_expired_session(self):
        f=self.f;f.a.post(self.base+'/open')
        with TestClient(f.app) as guest:
            self.assertEqual(guest.get(self.base).status_code,401)
        self.assertEqual(f.a.post(self.base+'/messages',json={'body':'test','client_id':'nonce_csrf_00001'},headers={'X-CSRF-Token':'wrong'}).status_code,403)
        f.a.post('/api/logout')
        self.assertEqual(f.a.get(self.base).status_code,401)

    def test_submission_reaches_staff_and_review_assignment_controls_chat(self):
        f=self.f;self.pid=f.complete();self.base=f'/api/profiles/{self.pid}/chat'
        f.a.post(self.base+'/open');f.staff.post(self.base+'/claim');self.send(f.a)
        submitted=f.cmd(f.a,self.pid,'submit',agreed=True)
        self.assertEqual(submitted.status_code,200,submitted.text)
        for staff in [f.staff,f.staff2]:
            self.assertIn(self.pid,[r['id'] for r in staff.get('/api/profiles').json()['profiles']])
            self.assertTrue(any(n['profile_id']==self.pid for n in staff.get('/api/notifications').json()))
        self.assertEqual(f.cmd(f.staff2,self.pid,'receive').status_code,200)
        self.assertEqual(f.staff2.get(self.base).status_code,200)
        self.assertEqual(f.staff.get(self.base).status_code,404)
        self.assertEqual(self.send(f.staff2,'Đã nhận hồ sơ của bạn.').status_code,200)
        self.assertEqual(f.a.get(self.base).json()['messages'][-1]['body'],'Đã nhận hồ sơ của bạn.')

    def test_delete_and_discard_remove_conversation(self):
        f=self.f;f.a.post(self.base+'/open');self.send(f.a)
        self.assertEqual(f.cmd(f.a,self.pid,'discard_draft').status_code,200)
        self.assertEqual(f.a.get(self.base).status_code,404)
        with f.store.connection() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM chat_messages WHERE profile_id=?',(self.pid,)).fetchone()[0],0)
        self.pid=f.complete();self.base=f'/api/profiles/{self.pid}/chat'
        f.a.post(self.base+'/open');self.send(f.a)
        f.cmd(f.a,self.pid,'submit',agreed=True)
        revision=f.a.get('/api/profiles/'+self.pid).json()['revision']
        self.assertEqual(f.a.post('/api/profiles/delete',json={'profiles':[{'id':self.pid,'revision':revision}]}).status_code,200)
        self.assertEqual(f.staff.get('/api/chats').json()['conversations'],[])

    def test_message_pagination_and_read_cursor_cannot_cross_profiles(self):
        f=self.f;f.a.post(self.base+'/open');f.staff.post(self.base+'/claim')
        for i in range(103):
            self.assertEqual(self.send(f.a,str(i),f'nonce_paging_{i:04d}').status_code,200)
        first=f.staff.get(self.base).json()
        self.assertEqual(len(first['messages']),100);self.assertTrue(first['has_more'])
        last=f.staff.get(self.base+'?after='+str(first['messages'][-1]['id'])).json()
        self.assertEqual([m['body'] for m in last['messages']],['100','101','102'])
        other=f.new();other_base=f'/api/profiles/{other}/chat'
        f.a.post(other_base+'/open')
        self.assertEqual(f.a.post(other_base+'/read',json={'last_id':first['messages'][0]['id']}).status_code,400)


if __name__=='__main__':
    unittest.main()
