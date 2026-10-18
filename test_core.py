import unittest
from core import parse_fields, evaluate_rules, decision, YES, NO, UNKNOWN

class TestCore(unittest.TestCase):
    def test_unicode_labels(self):
        fields = parse_fields(['Họ và tên: NGUYỄN VĂN MẪU', 'Ngày sinh: 01/01/2000', 'Số định danh: 000000000000'])
        self.assertEqual(fields['Họ và tên'], 'NGUYỄN VĂN MẪU')
        self.assertEqual(fields['Số định danh'], '000000000000')

    def test_missing_and_invalid_number(self):
        fields = parse_fields(['Họ và tên:', 'Ngày sinh: 01/01/2000', 'Số định danh: 1234'])
        self.assertEqual(fields['Họ và tên'], '')
        self.assertEqual(fields['Số định danh'], '')

    def test_multiline(self):
        self.assertEqual(parse_fields(['Họ và tên', 'NGUYỄN VĂN MẪU'])['Họ và tên'], 'NGUYỄN VĂN MẪU')

    def test_handover_always_flags(self):
        risk = evaluate_rules(NO, YES, NO, NO)
        self.assertTrue(risk['has_flags'])
        self.assertEqual(decision(True, True, risk)[0], 'CẦN HỖ TRỢ')

    def test_unknown_not_cleared(self):
        self.assertTrue(evaluate_rules(NO, NO, NO, UNKNOWN)['has_flags'])

    def test_failed_identity_never_complete(self):
        risk = evaluate_rules(NO, NO, NO, NO)
        for ocr_ok, face_ok in [(False, True), (True, False), (False, False)]:
            self.assertEqual(decision(ocr_ok, face_ok, risk)[0], 'CHƯA ĐỦ KẾT QUẢ')

if __name__ == '__main__':
    unittest.main()
