import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageDraw
import numpy as np
from core import parse_fields
from engines import group_text, prepare_document, inspect_document

class TestDocument(unittest.TestCase):
    def test_bilingual_card_labels(self):
        fields=parse_fields(['Số / No.: 999123456789','Họ và tên / Full name:',
                             'NGUYỄN VĂN MẪU','Ngày sinh / Date of birth: 02 / 03 / 2000'])
        self.assertEqual(fields,{'Họ và tên':'NGUYỄN VĂN MẪU','Ngày sinh':'02/03/2000','Số định danh':'999123456789'})

    def test_invalid_date_and_letter_in_number_are_not_repaired(self):
        fields=parse_fields(['Ngày sinh: 31/02/2000','Số / No.: 999I23456789','Họ và tên:','Giới tính / Sex: Nam'])
        self.assertFalse(any(fields.values()))

    def test_noise_filter_and_reading_order(self):
        box=lambda x,y,w=60:[[x,y],[x+w,y],[x+w,y+20],[x,y+20]]
        rows=group_text([(box(200,40),'VĂN MẪU',.8),(box(0,0),'g',.99),
                         (box(0,40),'NGUYỄN',.9),(box(0,80),'No.: 999123456789',.9),
                         (box(100,100),'nhiễu',.1)])
        self.assertEqual([r[0] for r in rows],['NGUYỄN VĂN MẪU','No.: 999123456789'])

    def test_rotation_and_maximum_size(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'sample.png'
            Image.new('RGB',(2400,1600),'white').save(path)
            image,_=prepare_document(path,rotation=90,autocrop=False)
            self.assertLessEqual(max(image.shape[:2]),1280)
            self.assertGreater(image.shape[0],image.shape[1])

    def test_card_crop_keeps_rectangle(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'sample.png'
            image=Image.new('RGB',(1400,1000),'#333333')
            ImageDraw.Draw(image).rectangle((180,180,1220,820),fill='#eeeedd')
            image.save(path)
            cropped,notes=prepare_document(path)
            self.assertLess(cropped.shape[0],800)
            self.assertIn('Đã cắt',notes[0])

    def test_empty_ocr_does_not_invent_fields(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'sample.png'
            Image.new('RGB',(800,500),'gray').save(path)
            with patch('engines.ocr_reader') as reader:
                reader.return_value.readtext.return_value=[]
                result=inspect_document(path,thorough=True)
                self.assertEqual(reader.return_value.readtext.call_count,2)
                self.assertFalse(any(result['fields'].values()))
                self.assertEqual(result['passes'],2)

if __name__=='__main__':
    unittest.main()
