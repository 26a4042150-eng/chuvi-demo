import json
from pathlib import Path
import smtplib
import tempfile
import unittest
from unittest.mock import patch
from core import NO,evaluate_rules
import profile_archive as archive
import profile_mail as mail

class TestMailArchive(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name)/'profiles'
        self.state={'step':5,'consent':True,'reviewed':True,'ui_answers':[NO]*5,
            'document':{'status':'complete','front':'f','back':'b','back_rows':['text'],'fields':{'Họ và tên':'NGƯỜI MẪU','Ngày sinh':'01/01/2000','Số định danh':'999123456789'},'seconds':1.2},
            'portrait':{'path':'p','pad_signal':True,'seconds':.3},
            'matching':{'status':'processed','matched':True,'similarity_percent':80,'seconds':.4},
            'risk':evaluate_rules(*([NO]*5))}
    def submit(self):
        return archive.save_profile(self.state,'submitted',self.folder)['submission']['id']
    def test_archive_persists_filters_and_marks_received(self):
        identifier=self.submit();archive.save_profile(self.state,'draft',self.folder)
        (self.folder/'broken.json').write_text('oops')
        self.assertEqual(len(archive.list_profiles(directory=self.folder)),2)
        self.assertEqual(len(archive.list_profiles('draft',self.folder)),1)
        self.assertTrue(archive.list_profiles('submitted',self.folder)[0]['unread'])
        archive.mark_received(identifier,self.folder)
        self.assertFalse(archive.list_profiles('submitted',self.folder)[0]['unread'])
        restored=archive.report_state(archive.load_profile(identifier,self.folder))
        self.assertEqual(restored['risk']['score'],0)
        self.assertEqual(restored['document']['seconds'],1.2)
        with self.assertRaises(ValueError): archive.load_profile('../other',self.folder)
    def test_without_credentials_reports_pending_and_never_sends(self):
        identifier=self.submit()
        with patch('profile_mail.read_settings',return_value=None),patch('profile_mail._send') as send:
            result=mail.notify_submission(identifier,self.folder)
        self.assertEqual(result['status'],'failed');send.assert_not_called()
        self.assertEqual(len(mail.pending_demo_reports(self.folder)),0)
        self.assertTrue((self.folder/(identifier+'.json')).exists())
    def test_smtp_sends_report_to_fixed_recipient_once(self):
        identifier=self.submit()
        with patch('profile_mail.read_settings',return_value={'sender':'sender@gmail.com','password':'test'}),patch('profile_mail._send') as send:
            first=mail.notify_submission(identifier,self.folder)
            again=mail.notify_submission(identifier,self.folder)
        self.assertEqual(first['status'],'sent');self.assertEqual(again['status'],'sent')
        send.assert_called_once()
        message=send.call_args.args[0]
        self.assertEqual(message['To'],'26a4042150@hvnh.edu.vn')
        body=message.get_body(preferencelist=('plain',)).get_content()
        self.assertIn('NGƯỜI MẪU',body);self.assertIn('90.0%',body)
        self.assertIn('Thời gian xử lý giấy tờ: 1.20 giây',body)
        self.assertIn('OCR mặt sau: Đã xử lý',body)
        self.assertNotIn('999123456789',body)
        self.assertEqual(len(list(message.iter_attachments())),1)
    def test_failure_keeps_record_and_can_retry(self):
        identifier=self.submit()
        with patch('profile_mail.read_settings',return_value={'sender':'sender@gmail.com','password':'test'}),patch('profile_mail._send',side_effect=smtplib.SMTPAuthenticationError(535,b'bad auth')):
            result=mail.notify_submission(identifier,self.folder)
        self.assertEqual(result['status'],'failed')
        self.assertTrue((self.folder/(identifier+'.json')).exists())
        with patch('profile_mail.read_settings',return_value={'sender':'sender@gmail.com','password':'test'}),patch('profile_mail._send'):
            self.assertEqual(mail.notify_submission(identifier,self.folder)['status'],'sent')
    def test_drafts_are_never_emailed(self):
        archive.save_profile(self.state,'draft',self.folder)
        record=archive.list_profiles('draft',self.folder)[0]
        with patch('profile_mail._send') as send:
            with self.assertRaises(ValueError):mail.notify_submission(record['id'],self.folder)
        send.assert_not_called()
    def test_password_stays_in_memory_and_not_on_disk(self):
        password='abcdefghijklmnop'
        mail.save_settings('sender@gmail.com',password,self.folder)
        raw=mail._settings_path(self.folder).read_text()
        self.assertNotIn(password,raw)
        self.assertEqual(mail.read_settings(self.folder)['password'],password)
        mail.save_settings('sender@gmail.com','',self.folder)
        self.assertEqual(mail.read_settings(self.folder)['sender'],'sender@gmail.com')

    def test_submit_existing_draft_moves_same_record_and_preserves_report(self):
        archive.save_profile(self.state,'draft',self.folder)
        before=archive.list_profiles('draft',self.folder)[0]
        submitted=archive.submit_draft(before['id'],self.folder)
        self.assertEqual(submitted['id'],before['id'])
        self.assertEqual(submitted['identity'],before['identity'])
        self.assertEqual(submitted['analysis'],before['analysis'])
        self.assertEqual(archive.list_profiles('draft',self.folder),[])
        self.assertEqual(len(archive.list_profiles('submitted',self.folder)),1)
        again=archive.submit_draft(before['id'],self.folder)
        self.assertEqual(again['saved_at'],submitted['saved_at'])

    def test_explicit_resubmit_sends_again_but_does_not_duplicate_record(self):
        identifier=self.submit()
        with patch('profile_mail.read_settings',return_value={'sender':'sender@gmail.com','password':'test'}),patch('profile_mail._send') as send:
            mail.notify_submission(identifier,self.folder)
            mail.notify_submission(identifier,self.folder,force=True)
        self.assertEqual(send.call_count,2)
        self.assertEqual(len(archive.list_profiles('submitted',self.folder)),1)

    def test_old_queued_record_retries_directly(self):
        identifier=self.submit()
        (self.folder/(identifier+'.mail.json')).write_text('{"status":"queued"}')
        with patch('profile_mail.read_settings',return_value={'sender':'sender@gmail.com','password':'test'}),patch('profile_mail._send') as send:
            result=mail.notify_submission(identifier,self.folder)
        self.assertEqual(result['status'],'sent')
        send.assert_called_once()

    def test_server_environment_credentials(self):
        with patch.dict('os.environ',{'CHUVI_MAIL_SENDER':'sender@gmail.com','CHUVI_MAIL_APP_PASSWORD':'abcdefghijklmnop'}):
            self.assertEqual(mail.read_settings(self.folder)['sender'],'sender@gmail.com')
