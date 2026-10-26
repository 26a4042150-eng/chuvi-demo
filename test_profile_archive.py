import json
import tempfile
import unittest
from functools import partial
from pathlib import Path
from unittest.mock import patch
from app import build_app
from core import NO, evaluate_rules
from profile_archive import save_profile
from session_store import STORE
import workflow as flow

class TestProfileArchive(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.s,_=STORE.restore(None)
        self.s.update({'step':5,'unlocked_step':5,'consent':True,'reviewed':True,
            'document':{'status':'complete','front':'front','back':'back','fields':{'Họ và tên':'NGƯỜI MẪU','Ngày sinh':'01/01/2000','Số định danh':'999123456789'}},
            'portrait':{'path':'selfie','pad_signal':True},
            'matching':{'status':'processed','matched':True,'similarity_percent':80,'seconds':.2},
            'risk':evaluate_rules(*([NO]*5)),'ui_answers':[NO]*5})
        mail_patch=patch('app.notify_submission',return_value={'status':'pending','message':'Chưa cấu hình email.'})
        mail_patch.start();self.addCleanup(mail_patch.stop)
        for message_tool in ('app.gr.Info','app.gr.Warning'):
            mocked=patch(message_tool);mocked.start();self.addCleanup(mocked.stop)
        settings_patch=patch('app.read_settings',return_value={'sender':'test@gmail.com','password':'test'})
        settings_patch.start();self.addCleanup(settings_patch.stop)
        self.app=build_app()
    def callback(self,name):
        return next(f for f in self.app.fns.values() if f.fn and f.fn.__name__==name)
    def test_submission_is_durable_masked_and_idempotent(self):
        s=save_profile(self.s,'submitted',self.temp.name)
        self.assertIn('submission',s)
        save_profile(s,'submitted',self.temp.name)
        files=list(Path(self.temp.name).glob('*.json'))
        self.assertEqual(len(files),1)
        text=files[0].read_text(encoding='utf-8')
        self.assertNotIn('999123456789',text)
        record=json.loads(text)
        self.assertEqual(record['status'],'submitted')
        self.assertEqual(record['answers'],[NO]*5)
        self.assertEqual(record['analysis']['rules']['score'],0)
        self.assertNotIn('submission',self.s)
    def test_unsubmitted_plus_preserves_data_and_shows_prompt(self):
        fn=self.callback('request_new');result=fn.fn(self.s)
        self.assertEqual(len(result),len(fn.outputs))
        self.assertEqual(result[0]['step'],5)
        self.assertEqual(result[0]['document'],self.s['document'])
        self.assertTrue(result[len(result)-14-2]['visible'])
    def test_discard_and_submitted_plus_clear_all_inputs_and_session(self):
        for name,state in [('reset',self.s),('request_new',{**self.s,'submission':{'id':'saved'}})]:
            fn=self.callback(name);result=fn.fn(state)
            self.assertEqual(len(result),len(fn.outputs))
            self.assertEqual(result[0]['step'],0)
            for key in ['document','portrait','matching','risk']:
                self.assertIsNone(result[0][key])
            self.assertEqual(result[-14:],[None,None,None,False,False,None,None,None,None,None,0,True,False,None])
            restored,_=STORE.restore(self.s['browser_token'])
            self.assertEqual(restored['step'],0)
    def test_save_draft_then_reset_and_save_error_keeps_data(self):
        fn=self.callback('save_and_new')
        with patch('app.save_profile',side_effect=partial(save_profile,directory=self.temp.name)):
            result=fn.fn(self.s)
        self.assertEqual(result[0]['step'],0)
        record=json.loads(next(Path(self.temp.name).glob('*.json')).read_text(encoding='utf-8'))
        self.assertEqual(record['status'],'draft')
        with patch('app.save_profile',side_effect=OSError('disk full')):
            failed=fn.fn(self.s)
        self.assertEqual(failed[0]['step'],5)
        self.assertEqual(failed[0]['document'],self.s['document'])
    def test_edit_invalidates_submission_and_incomplete_cannot_submit(self):
        s={**self.s,'submission':{'id':'saved'}}
        self.assertNotIn('submission',flow.invalidate(s,4))
        with self.assertRaises(flow.FlowError):
            save_profile(flow.fresh_session(),'submitted',self.temp.name)

    def test_modal_submit_saves_then_resets_and_failure_keeps_profile(self):
        fn=self.callback('submit_and_new')
        with patch('app.save_profile',side_effect=partial(save_profile,directory=self.temp.name)):
            result=fn.fn(self.s)
        self.assertEqual(len(result),len(fn.outputs))
        self.assertEqual(result[0]['step'],0)
        record=json.loads(next(Path(self.temp.name).glob('*.json')).read_text(encoding='utf-8'))
        self.assertEqual(record['status'],'submitted')
        with patch('app.save_profile',side_effect=OSError('disk full')):
            failed=fn.fn(self.s)
        self.assertEqual(failed[0]['step'],5)
        self.assertEqual(failed[0]['document'],self.s['document'])
        self.assertTrue(failed[len(failed)-14-2]['visible'])

    def test_manager_lists_and_displays_saved_draft_without_changing_active_profile(self):
        save_profile(self.s,'draft',self.temp.name)
        from profile_archive import list_profiles
        record=list_profiles('draft',self.temp.name)[0]
        opener=self.callback('open_archive')
        with patch('app.list_profiles',return_value=[record]):
            result=opener.fn(self.s)
        self.assertEqual(len(result),len(opener.outputs))
        self.assertEqual(result[0]['document'],self.s['document'])
        view=self.callback('view_archive')
        with patch('app.mark_received',return_value=record):
            details=view.fn(record['id'])
        self.assertIn('NGƯỜI MẪU',details[0])
        self.assertNotIn('999123456789',details[0])
        self.assertTrue(details[1]['visible'])


    def test_retry_email_is_available_for_submitted_pending_profiles(self):
        submitted=save_profile(self.s,'submitted',self.temp.name)
        from profile_archive import load_profile
        record=load_profile(submitted['submission']['id'],self.temp.name)
        view=self.callback('view_archive')
        with patch('app.mark_received',return_value=record),patch('app.delivery_status',return_value={'status':'pending','message':'Chưa kết nối Gmail'}):
            result=view.fn(record['id'])
        self.assertTrue(result[2]['visible'])
        self.assertIn('Chưa kết nối Gmail',result[0])
        with patch('app.mark_received',return_value=record),patch('app.delivery_status',return_value={'status':'sent','message':'Đã gửi'}):
            self.assertFalse(view.fn(record['id'])[2]['visible'])
    def test_manager_does_not_show_email_configuration(self):
        config=self.app.config
        values=[c.get('props',{}).get('value') for c in config['components']]
        self.assertNotIn('Lưu cấu hình email',values)
        self.assertNotIn('Gửi email kiểm tra',values)
        self.assertFalse(any(c.get('props',{}).get('type')=='password' for c in config['components']))

    def test_missing_sender_authorization_preserves_draft(self):
        with patch('app.read_settings',return_value=None),patch('app.submit_draft') as submit,patch('app.notify_submission') as send:
            import inspect
            render=next(r.fn for r in self.app.renderables if r.fn.__name__=='render_drafts')
            inspect.getclosurevars(render).nonlocals['submit_archived']('unused-id')
        submit.assert_not_called()
        send.assert_not_called()

    def test_missing_sender_authorization_preserves_active_profile(self):
        with patch('app.read_settings',return_value=None),patch('app.save_profile') as save,patch('app.notify_submission') as send:
            result=self.callback('submit_profile').fn(self.s)
        save.assert_not_called()
        send.assert_not_called()
        self.assertNotIn('submission',result[0])
