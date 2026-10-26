import unittest
from id_document import inspect_card_text,extract_identifying_marks

class TestDocumentType(unittest.TestCase):
    def rows(self,*lines): return [[line,.9] for line in lines]
    def test_generic_document_rejected(self):
        for side in ('front','back'):
            self.assertFalse(inspect_card_text(self.rows('Hóa đơn bán hàng','Ngày 01/01/2026','Tổng tiền 200000'),side)['looks_like_card'])
    def test_back_fields_and_card_generation_labels(self):
        rows=self.rows('BỘ CÔNG AN','Ngày cấp: 10/10/2024','Nơi cư trú: Hà Nội')
        result=inspect_card_text(rows,'back')
        self.assertTrue(result['looks_like_card'])
        self.assertEqual(result['extra_fields']['Ngày cấp'],'10/10/2024')
    def test_card_title_alone_not_enough(self):
        self.assertFalse(inspect_card_text(self.rows('CĂN CƯỚC CÔNG DÂN'),'front')['looks_like_card'])

class TestIdentifyingMarks(unittest.TestCase):
    def test_same_line_and_bilingual(self):
        self.assertEqual(extract_identifying_marks(['Đặc điểm nhận dạng / Personal identification: Nốt ruồi ở má trái']),'Nốt ruồi ở má trái')
    def test_value_on_next_line(self):
        self.assertEqual(extract_identifying_marks(['Đặc điểm nhận dạng','Personal identification','Sẹo nhỏ trên trán','CỤC TRƯỞNG']),'Sẹo nhỏ trên trán')
    def test_no_value_does_not_take_authority_or_date(self):
        for value in ['CỤC TRƯỞNG CỤC CẢNH SÁT','Ngày 01/01/2024','01/01/2024']:
            self.assertEqual(extract_identifying_marks(['Đặc điểm nhận dạng',value]),'')
        self.assertEqual(inspect_card_text([],'back')['extra_fields']['Đặc điểm nhận dạng'],'Không có')

    def test_multiline_description_stops_before_issue_date(self):
        lines=['Đặc điểm nhận dạng / Personal identification:', 'Sẹo nhỏ 1cm phía trên', 'lông mày phải', 'Ngày, tháng, năm / Date, month, year: 10/08/2021', 'CỤC TRƯỞNG']
        self.assertEqual(extract_identifying_marks(lines),'Sẹo nhỏ 1cm phía trên lông mày phải')
    def test_description_and_date_in_one_ocr_line(self):
        self.assertEqual(extract_identifying_marks(['Đặc điểm nhận dạng: Nốt ruồi trên trán Ngày cấp 10/08/2021']),'Nốt ruồi trên trán')

    def test_misspelled_english_heading_is_not_a_description(self):
        self.assertEqual(extract_identifying_marks(['Đặc điểm nhận dạng / Personal identificatic', 'Sẹo nhỏ trên trán', 'Ngày cấp 10/08/2021']),'Sẹo nhỏ trên trán')
        self.assertEqual(extract_identifying_marks(['Đặc điểm nhận dạng: Personal identificatic Sẹo nhỏ trên trán']),'Sẹo nhỏ trên trán')
