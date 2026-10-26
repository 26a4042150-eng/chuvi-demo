import unittest
from unittest.mock import patch
from session_store import SessionStore,STORE
from app import build_app

class TestRefresh(unittest.TestCase):
    def test_store_recovers_step_and_inputs_without_cross_session_leak(self):
        store=SessionStore()
        s,_=store.restore(None)
        s.update({'step':1,'unlocked_step':1,'consent':True,'ui_front':'front.png','ui_back':'back.png'})
        store.save(s)
        restored,_=store.restore(s['browser_token'])
        self.assertEqual(restored['step'],1)
        self.assertEqual(restored['ui_front'],'front.png')
        restored['step']=6
        self.assertEqual(store.restore(s['browser_token'])[0]['step'],1)
        other,_=store.restore(None)
        self.assertEqual(other['step'],0)
        self.assertNotEqual(other['browser_token'],s['browser_token'])
    def test_expired_session_starts_fresh(self):
        store=SessionStore(ttl=1)
        s,_=store.restore(None)
        with patch('session_store.monotonic',return_value=10**20):
            restored,_=store.restore(s['browser_token'])
        self.assertNotEqual(restored['browser_token'],s['browser_token'])
    def test_load_restore_reset_callbacks_and_event_types(self):
        app=build_app()
        load=next(f for f in app.fns.values() if f.fn and f.fn.__name__=='restore_session')
        s,_=STORE.restore(None)
        s.update({'step':1,'unlocked_step':1,'consent':True,'ui_consent':True,'ui_front':None,'ui_back':None})
        STORE.save(s)
        result=load.fn(s['browser_token'])
        self.assertEqual(len(result),len(load.outputs))
        self.assertEqual(result[0]['step'],1)
        reset=next(f for f in app.fns.values() if f.fn and f.fn.__name__=='reset')
        cleared=reset.fn(s)
        self.assertEqual(len(cleared),len(reset.outputs))
        self.assertEqual(STORE.restore(s['browser_token'])[0]['step'],0)
        self.assertTrue(any(c['type']=='browserstate' for c in app.config['components']))
