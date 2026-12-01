"""Workflow tests use explicitly mocked models, not biometric accuracy claims."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import workflow as flow
from core import YES,NO,UNKNOWN,face_similarity,display_face_score
from app import build_app,document_card,matching_card,menu_items,forward_enabled,process_identity_and_advance

FIELDS={'Họ và tên':'NGƯỜI MẪU','Ngày sinh':'01/01/2000','Số định danh':'999123456789'}
OCR={'fields':FIELDS,'rows':[['CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM',.9],['CĂN CƯỚC CÔNG DÂN',.9],['Họ và tên',.9],['Ngày sinh',.9]],'preview':None,'notes':[],'seconds':.1}
BACK_OCR={**OCR,'rows':[['Đặc điểm nhận dạng',.9],['CỤC TRƯỞNG CỤC CẢNH SÁT',.9]]}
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
        with patch('workflow.inspect_document',side_effect=[OCR,BACK_OCR]):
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
        return flow.finish_risk(flow.open_risk(s),NO,NO,NO,NO,NO)

    def test_document_status_colors_and_optional_identifying_marks(self):
        s=self.documents()
        out=document_card(s)
        self.assertIn('result-card done',out)
        self.assertIn('Đủ thông tin',out)
        self.assertIn('Đặc điểm nhận dạng',out)
        self.assertIn('Không có',out)
        self.assertNotIn('Thời gian OCR',out)
        s['document']['status']='incomplete'
        self.assertIn('result-card warn',document_card(s))
        self.assertIn('Thiếu thông tin',document_card(s))

    def test_combined_identity_button_runs_both_checks_and_unlocks_only_on_match(self):
        for score in [.2,.5]:
            with patch('workflow.inspect_portrait',return_value=PORTRAIT) as portrait, patch('workflow.compare_faces',return_value={**FACE,**face_similarity(score)} ) as match:
                s=flow.process_identity(self.ready_portrait(),self.selfie)
            portrait.assert_called_once()
            match.assert_called_once()
            self.assertEqual(s['step'],3)
            self.assertEqual(s['unlocked_step'],3)
            self.assertEqual(forward_enabled(s)[3],score<.5)
        with patch('workflow.inspect_portrait',side_effect=RuntimeError('model unavailable')),patch('workflow.compare_faces') as match:
            s=flow.process_identity(self.ready_portrait(),self.selfie)
        match.assert_not_called()
        self.assertFalse(forward_enabled(s)[3])

    def test_process_identity_and_advance_jumps_to_step_5_only_on_match(self):
        with patch('workflow.inspect_portrait',return_value=PORTRAIT), patch('workflow.compare_faces',return_value={**FACE,**face_similarity(.2)}):
            passed=process_identity_and_advance(self.ready_portrait(),self.selfie)
        self.assertEqual(passed['step'],4)
        self.assertEqual(passed['unlocked_step'],4)

        with patch('workflow.inspect_portrait',return_value=PORTRAIT), patch('workflow.compare_faces',return_value={**FACE,**face_similarity(.6)}):
            failed=process_identity_and_advance(self.ready_portrait(),self.selfie)
        self.assertEqual(failed['step'],3)
        self.assertEqual(failed['unlocked_step'],3)

    def test_forward_button_requirements(self):
        s=flow.fresh_session()
        self.assertEqual(forward_enabled(s),[False]*5)
        s['ui_consent']=True
        self.assertTrue(forward_enabled(s)[0])
        s=self.documents()
        self.assertTrue(forward_enabled(s)[1])
        self.assertFalse(forward_enabled(s)[2])
        s['ui_review']=True
        self.assertTrue(forward_enabled(s)[2])
        s=self.completed()
        s['ui_answers']=[NO]*4+[None]
        self.assertFalse(forward_enabled(s)[4])
        s['ui_answers']=[NO]*5
        self.assertTrue(forward_enabled(s)[4])
        s=flow.invalidate(s,3)
        self.assertFalse(any(forward_enabled(s)[3:]))

    def test_non_card_and_reversed_sides_block_progress(self):
        s=flow.accept_consent(flow.fresh_session(),True)
        for outputs in ([{**OCR,'rows':[['Phong cảnh',.99]]},BACK_OCR], [BACK_OCR,OCR]):
            with patch('workflow.inspect_document',side_effect=outputs):
                result,_=flow.process_documents(s,self.front,self.back)
            self.assertEqual(result['document']['status'],'invalid')
            self.assertFalse(forward_enabled(result)[1])
            with self.assertRaises(flow.FlowError): flow.open_review(result)

    def test_back_identity_conflict_blocks_progress(self):
        s=flow.accept_consent(flow.fresh_session(),True)
        back={**BACK_OCR,'rows':BACK_OCR['rows']+[['123456789012',.99]]}
        with patch('workflow.inspect_document',side_effect=[OCR,back]):
            result,_=flow.process_documents(s,self.front,self.back)
        self.assertEqual(result['document']['status'],'invalid')

    def test_both_sides_are_read(self):
        result=self.documents()['document']
        self.assertTrue(result['back_rows'])
        self.assertEqual(result['seconds'],.2)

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
        for distance,expected in [(.4999,True),(.5,False),(.5001,False),(.6,False)]:
            with self.subTest(distance=distance), patch('workflow.compare_faces',return_value={**FACE,**face_similarity(distance),'distance':distance}):
                s=flow.process_matching(self.ready_matching())
                card=matching_card(s)
                self.assertIn(f'{display_face_score(s["matching"]["similarity_percent"]):.2f}%',card)
                if expected:
                    self.assertEqual(flow.open_risk(s)['step'],4)
                else:
                    self.assertIn('HÃY THỬ LẠI',card)
                    with self.assertRaises(flow.FlowError): flow.open_risk(s)
                    with self.assertRaises(flow.FlowError): flow.finish_risk(s,NO,NO,NO,NO,NO)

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
        s=flow.finish_risk(flow.back_to(s,4),YES,YES,YES,NO,YES)
        self.assertIn('QUYỀN CHỦ ĐỘNG',flow.public_report(s)['result'])
        self.assertEqual(len(s['risk']['reasons']),4)

    def test_unknown_answers_require_support(self):
        s=self.completed()
        with self.assertRaises(flow.FlowError):
            flow.finish_risk(flow.back_to(s,4),NO,NO,NO,UNKNOWN,NO)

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

    def test_menu_enables_all_opened_steps_and_marks_current(self):
        for current in range(6):
            items=menu_items({'step':current,'unlocked_step':current})
            self.assertEqual([item['interactive'] for item in items],[i<=current for i in range(6)])
            self.assertEqual([item['variant']=='primary' for item in items],[i==current for i in range(6)])

    def test_navigation_preserves_results_and_allows_later_opened_steps(self):
        original=self.completed()
        previous=flow.back_to(original,1)
        self.assertEqual(previous['step'],1)
        for key in ['document','reviewed','portrait','matching','risk']:
            self.assertEqual(previous[key],original[key])
        self.assertEqual(original['step'],5)
        self.assertEqual(flow.back_to(previous,5)['step'],5)
        self.assertEqual(previous['unlocked_step'],5)
        items=menu_items(previous)
        self.assertTrue(all(item['interactive'] for item in items))
        self.assertTrue(items[0]['icon'].endswith('step_complete.png'))
        self.assertTrue(items[1]['icon'].endswith('step_complete.png'))

    def test_document_changes_relock_later_steps_even_after_viewing_earlier_step(self):
        state=flow.back_to(self.completed(),0)
        state=flow.invalidate(state,1)
        self.assertEqual(state['unlocked_step'],1)
        self.assertEqual([x['interactive'] for x in menu_items(state)],[True,True,False,False,False,False])
        with self.assertRaises(flow.FlowError): flow.back_to(state,2)
        self.assertEqual(flow.accept_consent(state,True)['unlocked_step'],1)

    def test_step_three_can_revisit_one_two_three_but_not_four(self):
        state=flow.open_review(self.documents())
        state=flow.back_to(state,0)
        for target in (0,1,2):
            self.assertEqual(flow.back_to(state,target)['step'],target)
        for target in (3,4,5,6):
            with self.assertRaises(flow.FlowError): flow.back_to(state,target)

    def test_completed_step_stays_green_when_revisited(self):
        state=flow.accept_consent(flow.fresh_session(),True)
        state=flow.back_to(state,0)
        items=menu_items(state)
        self.assertTrue(items[0]['icon'].endswith('step_complete.png'))
        self.assertEqual(items[0]['variant'],'primary')
        self.assertTrue(items[1]['icon'].endswith('step_current.png'))
        self.assertTrue(items[0]['interactive'])
        self.assertTrue(items[1]['interactive'])
        self.assertFalse(items[2]['interactive'])

    def test_interface_builds(self):
        app=build_app()
        self.assertTrue(app.config['components'])
        self.assertIn('eKYC',app.config['title'])

if __name__=='__main__': unittest.main()
