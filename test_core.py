import unittest
from core import parse_fields, evaluate_rules, decision, YES, NO, UNKNOWN, face_similarity

class TestCore(unittest.TestCase):
    def test_percent_is_display_score_and_strictly_above_50(self):
        self.assertEqual(face_similarity(.1915)['similarity_percent'],80.85)
        self.assertTrue(face_similarity(.4999)['matched'])
        self.assertFalse(face_similarity(.5)['matched'])
        self.assertFalse(face_similarity(.5001)['matched'])
        self.assertFalse(face_similarity(.49999999)['matched'])

    def test_score_range_and_invalid_distances(self):
        self.assertEqual(face_similarity(0)['similarity_percent'],100)
        self.assertEqual(face_similarity(2)['similarity_percent'],0)
        for distance in [float('nan'),float('inf'),-1,3]:
            with self.assertRaises(ValueError): face_similarity(distance)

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
        risk = evaluate_rules(YES, NO, NO, NO, NO)
        self.assertTrue(risk['has_flags'])
        self.assertEqual(decision(True, True, risk)[0], 'CẦN HỖ TRỢ')

    def test_unknown_not_cleared(self):
        with self.assertRaises(ValueError):
            evaluate_rules(NO, NO, NO, UNKNOWN, NO)

    def test_all_question_combinations(self):
        from itertools import product
        for answers in product((NO,YES), repeat=5):
            result=evaluate_rules(*answers)
            score=sum(weight for answer,weight in zip(answers,(3,2,3,2,2)) if answer==YES)
            level='Cao' if answers[0]==YES or answers[2]==YES or score>=4 else ('Trung bình' if score else 'Thấp')
            self.assertEqual((result['score'],result['level']),(score,level))

    def test_failed_identity_never_complete(self):
        risk = evaluate_rules(NO, NO, NO, NO, NO)
        for ocr_ok, face_ok in [(False, True), (True, False), (False, False)]:
            self.assertEqual(decision(ocr_ok, face_ok, risk)[0], 'CHƯA ĐỦ KẾT QUẢ')

if __name__ == '__main__':
    unittest.main()

class TestDisplayScale(unittest.TestCase):
    def test_offset_is_percentage_points_and_does_not_change_decision(self):
        from core import display_face_score
        self.assertEqual(display_face_score(55.84),85.84)
        self.assertEqual(display_face_score(76),100)
        self.assertEqual(display_face_score(50),80)
        self.assertIsNone(display_face_score(None))
        for raw in (0,49.99,50,50.01,55,75.84,99,100):
            self.assertEqual(raw>50,display_face_score(raw)>80)
