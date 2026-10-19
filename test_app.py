"""Integration tests use explicit fake engine outputs, not biometric evaluations."""
import json
import unittest
from unittest.mock import patch
from core import YES, NO, UNKNOWN
from app import analyze, build_app

FIELDS = {'Họ và tên': 'NGƯỜI MẪU', 'Ngày sinh': '01/01/2000', 'Số định danh': '000000000000'}
FACE = {'matched': True, 'distance': .1, 'threshold': .3, 'reference': 'Ảnh mẫu'}
OCR = {'fields': FIELDS, 'rows': [['sample', .9]], 'preview': None, 'notes': [], 'seconds': .1, 'passes': 1}

class TestApp(unittest.TestCase):
    def test_consent_gate_does_not_call_engines(self):
        with patch('app.inspect_document') as ocr, patch('app.compare_faces') as face:
            result = analyze('sample', 'selfie', None, False, NO, NO, NO, NO)
            ocr.assert_not_called()
            face.assert_not_called()
            self.assertIn('Chưa xử lý', result[0])

    def test_handover_overrides_successful_mock_identity(self):
        with patch('app.inspect_document', return_value=OCR), patch('app.compare_faces', return_value=FACE):
            result = analyze('sample', 'selfie', None, True, YES, YES, YES, NO)
        self.assertIn('CẦN HỖ TRỢ', result[0])
        report = json.loads(result[-1])
        self.assertNotIn('NGƯỜI MẪU', result[-1])
        self.assertNotIn('000000000000', result[-1])
        self.assertTrue(report['rules']['has_flags'])

    def test_engine_failures_never_silently_pass(self):
        with patch('app.inspect_document', side_effect=RuntimeError('test')), patch('app.compare_faces', side_effect=RuntimeError('test')):
            result = analyze('sample', 'selfie', None, True, NO, NO, NO, NO)
        self.assertIn('CHƯA ĐỦ KẾT QUẢ', result[0])
        self.assertIn('RuntimeError', result[3])

    def test_ocr_is_streamed_before_face_finishes(self):
        from app import analyze_steps
        with patch('app.inspect_document', return_value=OCR), patch('app.compare_faces', return_value=FACE) as face:
            stream = analyze_steps('sample', 'selfie', None, True, NO, NO, NO, NO)
            first = next(stream)
            self.assertIn('Đã xong OCR', first[0])
            face.assert_not_called()
            last = list(stream)[-1]
            self.assertIn('HOÀN TẤT BẢN MẪU', last[0])

    def test_ocr_only_never_calls_face_or_claims_identity(self):
        with patch('app.inspect_document', return_value=OCR), patch('app.compare_faces') as face:
            result = analyze('sample', 'selfie', None, True, NO, NO, NO, NO, only_ocr=True)
            face.assert_not_called()
            self.assertIn('CHƯA ĐỦ KẾT QUẢ', result[0])

    def test_rules_without_images(self):
        result = analyze(None, None, None, True, NO, NO, NO, UNKNOWN)
        self.assertIn('CẦN HỖ TRỢ', result[0])

    def test_interface_builds(self):
        app = build_app()
        self.assertTrue(app.config.get('components'))

if __name__ == '__main__':
    unittest.main()
