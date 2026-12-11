"""Call authorization, device ownership, state transitions and transient signaling."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
import test_portal as fixtures


class TestCalls(unittest.TestCase):
    def setUp(self):
        self.f=fixtures.TestPortal();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.pid=self.f.new();self.base=f'/api/profiles/{self.pid}'
        self.f.a.post(self.base+'/chat/open')
        self.caller='caller_device_0001';self.callee='callee_device_0001'

    def start(self,mode='video',client=None,device=None):
        return (client or self.f.a).post(self.base+'/calls',json={'mode':mode,'device':device or self.caller})

    def ready(self):
        self.f.staff.post(self.base+'/chat/claim')
        r=self.start();self.assertEqual(r.status_code,200,r.text)
        return r.json()['id']

    def action(self,cid,action,client=None,device=None):
        return (client or self.f.staff).post(f'/api/calls/{cid}/action',json={'action':action,'device':device or self.callee})

    def signal(self,cid,kind='offer',client=None,device=None,nonce='signal_nonce_0001',payload=None):
        return (client or self.f.a).post(f'/api/calls/{cid}/signals',json={
            'device':device or self.caller,'nonce':nonce,'kind':kind,'payload':payload or {'type':kind,'sdp':'v=0\r\n'}})

    def test_requires_claim_and_only_conversation_participants_can_call(self):
        self.assertEqual(self.start().status_code,409)
        cid=self.ready()
        for client in [self.f.b,self.f.staff2]:
            self.assertEqual(self.start(client=client).status_code,404)
            self.assertEqual(client.get('/api/calls').json()['calls'],[])
            self.assertEqual(client.get(f'/api/calls/{cid}?device={self.caller}').status_code,404)
            self.assertEqual(self.action(cid,'accept',client).status_code,404)
            self.assertEqual(self.signal(cid,client=client).status_code,404)
        self.assertEqual(self.f.staff.get(self.base).status_code,404)  # Chat does not expose draft identity.
        incoming=self.f.staff.get('/api/calls').json()['calls'][0]
        self.assertTrue(incoming['incoming']);self.assertEqual(incoming['mode'],'video')

    def test_accept_signal_order_idempotency_and_cleanup(self):
        cid=self.ready()
        self.assertEqual(self.start().json()['id'],cid)
        self.assertEqual(self.signal(cid).status_code,409)
        self.assertEqual(self.action(cid,'accept',self.f.a,self.caller).status_code,409)
        self.assertEqual(self.action(cid,'accept').status_code,200)
        for _ in range(2):self.assertEqual(self.signal(cid).status_code,200)
        self.assertEqual(self.signal(cid,nonce='signal_nonce_0002').status_code,409)
        self.assertEqual(self.signal(cid,kind='answer').status_code,403)
        self.assertEqual(self.signal(cid,kind='answer',client=self.f.staff,device=self.callee).status_code,200)
        poll=self.f.staff.get(f'/api/calls/{cid}?device={self.callee}').json()
        self.assertEqual([s['kind'] for s in poll['signals']],['offer'])
        after=poll['signals'][0]['id']
        self.assertEqual(self.f.staff.get(f'/api/calls/{cid}?device={self.callee}&after={after}').json()['signals'],[])
        self.assertEqual(self.action(cid,'end',self.f.a,self.caller).status_code,200)
        self.assertEqual(self.f.staff.get(f'/api/calls/{cid}?device={self.callee}').json()['status'],'ended')
        with self.f.store.connection() as c:self.assertEqual(c.execute('SELECT COUNT(*) FROM call_signals').fetchone()[0],0)

    def test_busy_across_profiles_and_atomic_multiple_device_accept(self):
        cid=self.ready()
        other=self.f.new();self.f.a.post(f'/api/profiles/{other}/chat/open');self.f.staff.post(f'/api/profiles/{other}/chat/claim')
        self.assertEqual(self.f.a.post(f'/api/profiles/{other}/calls',json={'mode':'audio','device':'caller_other_0001'}).status_code,409)
        with ThreadPoolExecutor(max_workers=2) as pool:
            codes=list(pool.map(lambda device:self.action(cid,'accept',device=device).status_code,[self.callee,'other_device_0001']))
        self.assertEqual(sorted(codes),[200,409])
        self.assertEqual(self.action(cid,'heartbeat',self.f.a,'wrong_device_0001').status_code,409)

    def test_decline_cancel_timeout_and_heartbeat_expiry(self):
        cid=self.ready();self.assertEqual(self.action(cid,'end').json()['reason'],'declined')
        cid=self.start(device='caller_device_0002').json()['id']
        self.assertEqual(self.action(cid,'end',self.f.a,'caller_device_0002').json()['reason'],'cancelled')
        cid=self.start(device='caller_device_0003').json()['id']
        with self.f.store.connection() as c:c.execute('UPDATE calls SET created=created-46 WHERE id=?',(cid,))
        self.assertEqual(self.f.a.get(f'/api/calls/{cid}?device=caller_device_0003').json()['reason'],'no_answer')
        cid=self.start(device='caller_device_0004').json()['id'];self.action(cid,'accept')
        with self.f.store.connection() as c:c.execute('UPDATE calls SET caller_seen=caller_seen-36 WHERE id=?',(cid,))
        self.assertEqual(self.f.staff.get(f'/api/calls/{cid}?device={self.callee}').json()['reason'],'disconnected')
        self.assertEqual(self.f.a.get('/api/calls').json()['calls'],[])

    def test_auth_csrf_and_payload_validation(self):
        cid=self.ready();self.action(cid,'accept')
        with TestClient(self.f.app) as guest:
            for path in ['/api/calls','/api/calls/config',f'/api/calls/{cid}?device={self.caller}']:
                self.assertEqual(guest.get(path).status_code,401)
        self.assertEqual(self.f.a.post(f'/api/calls/{cid}/action',headers={'X-CSRF-Token':'wrong'},json={'action':'end','device':self.caller}).status_code,403)
        self.assertEqual(self.start(mode='screen').status_code,422)
        self.assertEqual(self.signal(cid,payload={'type':'answer','sdp':'v=0'}).status_code,422)
        self.assertEqual(self.signal(cid,payload={'type':'offer','sdp':'x'*60001}).status_code,422)
        self.assertEqual(self.signal(cid,kind='candidate',payload={'candidate':'abc','sdpMLineIndex':-1}).status_code,422)
        self.f.a.post('/api/logout')
        self.assertEqual(self.f.a.get('/api/calls').status_code,401)

    def test_deletion_cascades_and_reassignment_ends_call(self):
        cid=self.ready();self.action(cid,'accept');self.signal(cid)
        self.assertEqual(self.f.cmd(self.f.a,self.pid,'discard_draft').status_code,200)
        self.assertEqual(self.f.staff.get(f'/api/calls/{cid}?device={self.callee}').status_code,404)
        with self.f.store.connection() as c:
            self.assertEqual(c.execute('SELECT COUNT(*) FROM call_signals').fetchone()[0],0)
            self.assertEqual(c.execute('SELECT COUNT(*) FROM calls').fetchone()[0],0)
        self.pid=self.f.complete();self.base=f'/api/profiles/{self.pid}'
        self.f.a.post(self.base+'/chat/open');cid=self.ready();self.action(cid,'accept')
        self.f.cmd(self.f.a,self.pid,'submit',agreed=True);self.f.cmd(self.f.staff2,self.pid,'receive')
        self.assertEqual(self.f.a.get(f'/api/calls/{cid}?device={self.caller}').json()['reason'],'access_changed')
        self.assertEqual(self.f.staff.get(f'/api/calls/{cid}?device={self.callee}').status_code,404)

    def test_localhost_config_uses_direct_ice_candidates(self):
        with TestClient(self.f.app,base_url='http://127.0.0.1:7861') as local_client:
            self.assertEqual(local_client.post('/api/login',json={'username':'customer_a','password':fixtures.PASSWORD}).status_code,200)
            res=local_client.get('/api/calls/config')
            self.assertEqual(res.status_code,200)
            self.assertEqual(res.json(),{'iceServers':[]})

    def test_call_duration_and_history_minutes(self):
        self.f.staff.post(self.base+'/chat/claim')
        with TestClient(self.f.app) as guest:
            self.assertEqual(guest.get(self.base+'/calls').status_code,401)
        for other in [self.f.b,self.f.staff2]:
            self.assertEqual(other.get(self.base+'/calls').status_code,404)
        empty=self.f.a.get(self.base+'/calls').json()
        self.assertEqual(empty['calls'],[])
        self.assertEqual(empty['audio_duration_seconds'],0)
        self.assertEqual(empty['audio_duration_minutes'],0.0)

        # Unanswered audio call stays at 0 seconds.
        cid0=self.start(mode='audio',device='caller_dur_00001').json()['id']
        cancelled=self.action(cid0,'end',self.f.a,'caller_dur_00001').json()
        self.assertEqual(cancelled['duration_seconds'],0)
        self.assertIsNone(cancelled['accepted_at'])
        self.assertIsNotNone(cancelled['ended_at'])

        # Accepted audio call of 125s and video call of 60s aggregate cleanly.
        cid1=self.start(mode='audio',device='caller_dur_00002').json()['id']
        self.assertEqual(self.action(cid1,'accept',device='callee_dur_00002').status_code,200)
        with self.f.store.connection() as c:
            c.execute('UPDATE calls SET accepted_at=accepted_at-125 WHERE id=?',(cid1,))
        live=self.f.a.get(f'/api/calls/{cid1}?device=caller_dur_00002').json()
        self.assertGreaterEqual(live['duration_seconds'],125)
        ended1=self.action(cid1,'end',self.f.a,'caller_dur_00002').json()
        self.assertIn(ended1['duration_seconds'],(125,126))

        cid2=self.start(mode='video',device='caller_dur_00003').json()['id']
        self.assertEqual(self.action(cid2,'accept',device='callee_dur_00003').status_code,200)
        with self.f.store.connection() as c:
            c.execute('UPDATE calls SET accepted_at=accepted_at-60 WHERE id=?',(cid2,))
        ended2=self.action(cid2,'end',self.f.a,'caller_dur_00003').json()
        self.assertIn(ended2['duration_seconds'],(60,61))

        hist=self.f.staff.get(self.base+'/calls').json()
        self.assertEqual(len(hist['calls']),3)
        self.assertEqual(hist['audio_duration_seconds'],ended1['duration_seconds'])
        self.assertEqual(hist['audio_duration_minutes'],round(ended1['duration_seconds']/60.0,2))
        self.assertEqual(hist['video_duration_seconds'],ended2['duration_seconds'])
        self.assertEqual(hist['total_duration_seconds'],ended1['duration_seconds']+ended2['duration_seconds'])


if __name__=='__main__':unittest.main()
