"""Authenticated chat over HTTP/SQLite; no fabricated messages or agent replies."""
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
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

    def test_ml_support_assistant_grounded_and_access_controlled(self):
        f=self.f
        # Step 0 draft: unconsented profile explains exact missing consent.
        res0=f.a.post(f'/api/profiles/{self.pid}/assistant',json={'question':'Vì sao nút Tiếp tục bị mờ?'})
        self.assertEqual(res0.status_code,200,res0.text)
        body0=res0.json()
        self.assertEqual(body0['intent'],'consent_disabled')
        self.assertGreater(body0['confidence'],0.5)
        self.assertIn('Bước 1',body0['answer'])
        self.assertEqual(f.a.get(self.base).status_code,404)  # Assistant query must not open or emit chat messages.

        # Completed profile + unaccented/paraphrased question: ML grounds answer with live score & status.
        full_pid=f.complete()
        res_paraphrase=f.a.post(f'/api/profiles/{full_pid}/assistant',json={'question':'sao chua bam gui ho so duoc'})
        self.assertEqual(res_paraphrase.status_code,200,res_paraphrase.text)
        body_full=res_paraphrase.json()
        self.assertEqual(body_full['intent'],'review_submit')
        self.assertIn('Gửi hồ sơ',body_full['answer'])
        self.assertIn('90.00%',body_full['answer'])

        res_ocr=f.a.post(f'/api/profiles/{full_pid}/assistant',json={'question':'Không đọc được thông tin giấy tờ'})
        self.assertEqual(res_ocr.status_code,200)
        self.assertIn('8 MB',res_ocr.json()['answer'])
        self.assertIn('NGƯỜI MẪU',res_ocr.json()['answer'])

        # Submit and request more info from staff -> assistant surfaces live needs_info guidance.
        self.assertEqual(f.cmd(f.a,full_pid,'submit',agreed=True).status_code,200)
        self.assertEqual(f.cmd(f.staff,full_pid,'receive').status_code,200)
        self.assertEqual(f.cmd(f.staff,full_pid,'request_info',note='Ảnh mặt sau bị mờ góc').status_code,200)
        res_needs=f.a.post(f'/api/profiles/{full_pid}/assistant',json={'question':'Nhân viên yêu cầu bổ sung thì làm gì?'})
        self.assertEqual(res_needs.status_code,200)
        self.assertIn('Ảnh mặt sau bị mờ góc',res_needs.json()['answer'])

        # Strict isolation: another customer gets 404, staff gets 403, unauthenticated gets 401.
        self.assertEqual(f.b.post(f'/api/profiles/{full_pid}/assistant',json={'question':'Hồ sơ đã gửi đang ở đâu?'}).status_code,404)
        self.assertEqual(f.staff.post(f'/api/profiles/{full_pid}/assistant',json={'question':'Hồ sơ đã gửi đang ở đâu?'}).status_code,403)
        with TestClient(f.app) as guest:
            self.assertEqual(guest.post(f'/api/profiles/{full_pid}/assistant',json={'question':'Hồ sơ đã gửi đang ở đâu?'}).status_code,401)

    def test_auto_ack_after_delay_and_skips_when_staff_replied(self):
        f=self.f
        self.assertEqual(f.a.post(self.base+'/open').status_code,200)
        t0=time.time()
        with patch('chat_store.time.time',return_value=t0):
            self.assertEqual(self.send(f.a,'Xin chào, tôi cần hỗ trợ.','nonce_ack_first_001').status_code,200)
            # Before delay elapses, no AI auto-reply yet.
            early=f.a.get(self.base).json()['messages']
            self.assertEqual(len(early),1)

        # After delay (>= 6s) without staff reply, AI inserts one confirmation bubble.
        with patch('chat_store.time.time',return_value=t0+7.0):
            later=f.a.get(self.base).json()['messages']
            self.assertEqual(len(later),2)
            ack=later[1]
            self.assertEqual(ack['role'],'assistant')
            self.assertEqual(ack['display_name'],'Trợ lý AI ChủVí')
            self.assertIn('đã được tiếp nhận và chuyển đến',ack['body'])
            # Subsequent polls never duplicate the auto-ack and incremental polling reads smoothly.
            again=f.a.get(self.base+'?after='+str(ack['id'])).json()['messages']
            self.assertEqual(again,[])
            self.assertEqual(len(f.a.get(self.base).json()['messages']),2)

        # Separate profile where staff replies before delay expires -> no AI auto-ack added.
        pid2=f.new();base2=f'/api/profiles/{pid2}/chat'
        self.assertEqual(f.a.post(base2+'/open').status_code,200)
        with patch('chat_store.time.time',return_value=t0):
            self.assertEqual(f.a.post(base2+'/messages',json={'body':'Nhờ kiểm tra sớm','client_id':'nonce_ack_skip_001'}).status_code,200)
            self.assertEqual(f.staff.post(base2+'/claim').status_code,200)
            self.assertEqual(f.staff.post(base2+'/messages',json={'body':'Tôi đã tiếp nhận nhé','client_id':'nonce_ack_skip_002'}).status_code,200)
        with patch('chat_store.time.time',return_value=t0+10.0):
            msgs2=f.a.get(base2).json()['messages']
            self.assertEqual(len(msgs2),2)
            self.assertTrue(all(m['role']!='assistant' for m in msgs2))


if __name__=='__main__':
    unittest.main()
