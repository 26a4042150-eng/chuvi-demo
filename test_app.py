"""Workflow tests use explicitly mocked models, not biometric accuracy claims."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import workflow as flow
from core import YES,NO,UNKNOWN,face_similarity
from app import build_app,document_card,matching_card,menu_items

FIELDS={'Họ và tên':'NGƯỜI MẪU','Ngày sinh':'01/01/2000','Số định danh':'999123456789'}
OCR={'fields':FIELDS,'rows':[['sample',.9]],'preview':None,'notes':[],'seconds':.1}
PORTRAIT={'face_count':1,'pad_signal':True,'model_score':.8,'model':'test double',
          'seconds':.1,'live_capture_verified':False}
FACE={**face_similarity(.1),'distance':.1,'reference':'Ảnh giấy tờ','seconds':.1}

class TestWorkflow(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.paths=[]
        for i,color in enumerate(['white','gray','black']):
            p=Path(self.tmp.name)/f'{i}.png'
            Image.new('RGB',(800,500),color).save(p)
            self.paths.append(str(p))
        self.front,self.back,self.selfie=self.paths

    def documents(self):
        s=flow.accept_consent(flow.fresh_session(),True)
        with patch('workflow.inspect_document',return_value=OCR):
            s,_=flow.process_documents(s,self.front,self.back)
        return s

    def ready_portrait(self):
        return flow.confirm_review(flow.open_review(self.documents()),True)

    def ready_matching(self,signal=True):
        with patch('workflow.inspect_portrait',return_value={**PORTRAIT,'pad_signal':signal}):
            s=flow.process_portrait(self.ready_portrait(),self.selfie)
        return flow.open_matching(s)

    def completed(self,signal=True,matched=True):
        with patch('workflow.compare_faces',return_value={**FACE,'matched':matched}):
            s=flow.process_matching(self.ready_matching(signal))
        return flow.finish_risk(flow.open_risk(s),NO,NO,NO,NO)

    def test_no_engine_without_consent(self):
        with patch('workflow.inspect_document') as ocr:
            with self.assertRaises(flow.FlowError):
                flow.process_documents(flow.fresh_session(),self.front,self.back)
            ocr.assert_not_called()

    def test_both_sides_required_and_cannot_be_same_image(self):
        s=flow.accept_consent(flow.fresh_session(),True)
        for back in [None,self.front]:
            with self.assertRaises(flow.FlowError):
                flow.process_documents(s,self.front,back)

    def test_no_skipping_ocr_or_review(self):
        s=flow.accept_consent(flow.fresh_session(),True)
        with self.assertRaises(flow.FlowError): flow.open_review(s)
        with self.assertRaises(flow.FlowError): flow.open_matching(s)
        with self.assertRaises(flow.FlowError): flow.open_risk(s)
        with self.assertRaises(flow.FlowError): flow.confirm_review(self.documents(),False)

    def test_missing_ocr_fields_blocks_review(self):
        s=flow.accept_consent(flow.fresh_session(),True)
        with patch('workflow.inspect_document',return_value={**OCR,'fields':{}}):
            s,_=flow.process_documents(s,self.front,self.back)
        with self.assertRaises(flow.FlowError): flow.open_review(s)

    def test_document_change_clears_every_dependent_result(self):
        s=self.completed()
        changed=flow.invalidate(s,1)
        self.assertEqual(changed['step'],1)
        for key in ['document','portrait','matching','risk']:
            self.assertIsNone(changed[key])
        self.assertFalse(changed['reviewed'])
        self.assertIsNotNone(s['document'])

    def test_selfie_change_preserves_document_but_clears_match_and_risk(self):
        s=flow.invalidate(self.completed(),3)
        self.assertTrue(s['reviewed'])
        self.assertIsNotNone(s['document'])
        for key in ['portrait','matching','risk']: self.assertIsNone(s[key])

    def test_photo_mutation_requires_reprocessing(self):
        s=flow.open_review(self.documents())
        Image.new('RGB',(800,500),'red').save(self.front)
        with self.assertRaises(flow.FlowError): flow.confirm_review(s,True)

    def test_even_all_local_signals_do_not_approve_ekyc(self):
        report=flow.public_report(self.completed())
        self.assertFalse(report['ekyc_approved'])
        self.assertFalse(report['bank_account_opened'])
        self.assertFalse(report['checks']['live_presence_verified'])
        self.assertIn('CHỜ XÁC MINH',report['result'])

    def test_spoof_signal_routes_to_review(self):
        self.assertIn('KIỂM TRA ĐỊNH DANH',flow.public_report(self.completed(False,True))['result'])

    def test_percent_boundary_gates_navigation_and_final_submission(self):
        for distance,expected in [(.2499,True),(.25,False),(.2501,False),(.3,False)]:
            with self.subTest(distance=distance), patch('workflow.compare_faces',return_value={**FACE,**face_similarity(distance),'distance':distance}):
                s=flow.process_matching(self.ready_matching())
                card=matching_card(s)
                self.assertIn(f'{s["matching"]["similarity_percent"]:.2f}%',card)
                if expected:
                    self.assertEqual(flow.open_risk(s)['step'],5)
                else:
                    self.assertIn('HÃY THỬ LẠI',card)
                    with self.assertRaises(flow.FlowError): flow.open_risk(s)
                    with self.assertRaises(flow.FlowError): flow.finish_risk(s,NO,NO,NO,NO)

    def test_model_failure_not_replaced_with_success(self):
        with patch('workflow.inspect_portrait',side_effect=RuntimeError('private text not for report')):
            s=flow.process_portrait(self.ready_portrait(),self.selfie)
        self.assertIsNone(s['portrait']['pad_signal'])
        s=flow.process_matching(flow.open_matching(s))
        self.assertIsNone(s['matching']['matched'])
        self.assertFalse(flow.public_report(s)['ekyc_approved'])
        with self.assertRaises(flow.FlowError): flow.open_risk(s)

    def test_inducement_warning_overrides_matching_success(self):
        s=self.completed()
        s=flow.finish_risk(flow.back_to(s,5),YES,YES,YES,NO)
        self.assertIn('QUYỀN CHỦ ĐỘNG',flow.public_report(s)['result'])
        self.assertEqual(len(s['risk']['reasons']),3)

    def test_unknown_answers_require_support(self):
        s=self.completed()
        s=flow.finish_risk(flow.back_to(s,5),NO,NO,NO,UNKNOWN)
        self.assertTrue(flow.public_report(s)['rules']['has_flags'])

    def test_report_does_not_leak_identity_paths_or_hashes(self):
        s=self.completed()
        encoded=json.dumps(flow.public_report(s),ensure_ascii=False)
        for private in ['NGƯỜI MẪU','999123456789','01/01/2000',self.front,s['portrait']['key']]:
            self.assertNotIn(private,encoded)

    def test_ocr_content_is_html_escaped(self):
        s=self.documents()
        s['document']['fields']['Họ và tên']='<img src=x onerror=alert(1)>'
        output=document_card(s)
        self.assertNotIn('<img src=x',output)
        self.assertIn('&lt;img',output)

    def test_fresh_sessions_are_isolated(self):
        s=self.completed()
        other=flow.fresh_session()
        self.assertFalse(other['consent'])
        self.assertIsNone(other['document'])
        self.assertIsNotNone(s['document'])

    def test_back_navigation_cannot_jump_forward(self):
        with self.assertRaises(flow.FlowError): flow.back_to(flow.fresh_session(),5)

    def test_menu_only_enables_steps_before_current(self):
        for current in range(7):
            items=menu_items(current)
            self.assertEqual([item['interactive'] for item in items],[i<current for i in range(7)])
            self.assertEqual([item['variant']=='primary' for item in items],[i==current for i in range(7)])

    def test_back_navigation_preserves_results_but_cannot_jump_to_later_visited_step(self):
        original=self.completed()
        previous=flow.back_to(original,1)
        self.assertEqual(previous['step'],1)
        for key in ['document','reviewed','portrait','matching','risk']:
            self.assertEqual(previous[key],original[key])
        self.assertEqual(original['step'],6)
        with self.assertRaises(flow.FlowError): flow.back_to(previous,2)

    def test_interface_builds(self):
        app=build_app()
        self.assertTrue(app.config['components'])
        self.assertIn('eKYC',app.config['title'])

if __name__=='__main__': unittest.main()
