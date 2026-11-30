import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageDraw
import numpy as np
from core import parse_fields
from engines import group_text, prepare_document, inspect_document, inspect_document_auto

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

    def test_round_corner_card_on_textured_dark_background(self):
        rng=np.random.default_rng(4)
        background=rng.integers(20,80,(1000,1400,3),dtype=np.uint8)
        image=Image.fromarray(background)
        ImageDraw.Draw(image).rounded_rectangle((180,180,1220,820),radius=45,fill=(185,220,225))
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'round_card.png'
            image.save(path)
            cropped,notes=prepare_document(path)
        self.assertTrue(notes[0].startswith('Đã cắt'))
        self.assertLessEqual(cropped.shape[0],650)
        self.assertLessEqual(cropped.shape[1],1050)
        self.assertGreater(cropped.shape[0],600)
        self.assertGreater(cropped.shape[1],1000)

    def test_auto_rotation_keeps_selected_preview_and_angle(self):
        rgb=np.arange(120*80*3,dtype=np.uint8).reshape(120,80,3)
        boxes=[[5,65,5,20],[5,65,25,40]]
        probe=[([], 'noise',.1),([], 'noise',.1),([], 'right',.95),([], 'right',.95)]
        with patch('engines.prepare_document',return_value=(rgb,[])), patch('engines.ocr_reader') as reader, patch('engines._recognize_batch',side_effect=[[],probe,[]]):
            reader.return_value.detect.return_value=([boxes],[[]])
            result=inspect_document_auto('unused.png')
        self.assertEqual(result['rotation_applied'],270)
        np.testing.assert_array_equal(result['preview'],np.rot90(rgb,1))
        self.assertEqual(result['passes'],2)
        self.assertEqual(reader.return_value.detect.call_count,2)

    def test_blank_image_has_one_detection_no_orientation_retry(self):
        with patch('engines.prepare_document',return_value=(np.zeros((80,120,3),dtype=np.uint8),[])), patch('engines.ocr_reader') as reader:
            reader.return_value.detect.return_value=([[]],[[]])
            result=inspect_document_auto('unused.png',side='back')
        self.assertFalse(any(result['fields'].values()))
        self.assertEqual(reader.return_value.detect.call_count,1)
        self.assertEqual(result['orientation_attempts'],0)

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
                calls=reader.return_value.readtext.call_args_list
                self.assertEqual([c.kwargs['canvas_size'] for c in calls],[768,1280])
                self.assertGreater(max(calls[0].args[0].shape[:2]),768)

if __name__=='__main__':
    unittest.main()
