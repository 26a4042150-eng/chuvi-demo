"""Local engines. Models are downloaded by upstream libraries on first use."""
from functools import lru_cache
import os
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps
from core import parse_fields

MODEL_DIR = Path(os.environ.get('CHUVI_MODEL_DIR', str(Path(__file__).resolve().parent / '.models')))
MODEL_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault('DEEPFACE_HOME', str(MODEL_DIR))
os.environ.setdefault('EASYOCR_MODULE_PATH', str(MODEL_DIR / 'easyocr'))
os.environ.setdefault('KERAS_HOME', str(MODEL_DIR / 'keras'))

def rgb_array(path):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGB')
        image.thumbnail((2200, 2200))
        return np.array(image)

@lru_cache(maxsize=1)
def ocr_reader():
    import easyocr
    return easyocr.Reader(['vi', 'en'], gpu=False, model_storage_directory=str(MODEL_DIR / 'ocr'), verbose=False)

def read_document(path):
    results = ocr_reader().readtext(rgb_array(path), detail=1, paragraph=False)
    lines = [str(item[1]) for item in results]
    fields = parse_fields(lines)
    rows = [[str(item[1]), round(float(item[2]), 3)] for item in results]
    return fields, rows

def compare_faces(document_path, selfie_path, reference_path=None):
    from deepface import DeepFace
    # DeepFace accepts OpenCV-style BGR arrays; PIL arrays are RGB.
    reference = rgb_array(reference_path or document_path)[:, :, ::-1].copy()
    selfie = rgb_array(selfie_path)[:, :, ::-1].copy()
    for image in (reference, selfie):
        faces = DeepFace.extract_faces(img_path=image, detector_backend='opencv', enforce_detection=True)
        if len(faces) != 1:
            raise ValueError('Can dung anh chi co mot khuon mat.')
    result = DeepFace.verify(
        img1_path=reference, img2_path=selfie,
        model_name='Facenet512', detector_backend='opencv',
        enforce_detection=True, align=True, distance_metric='cosine',
    )
    return {
        'matched': bool(result['verified']),
        'distance': float(result['distance']),
        'threshold': float(result['threshold']),
        'model': 'Facenet512',
        'reference': 'Ảnh chân dung riêng do người dùng cung cấp' if reference_path else 'Khuôn mặt trên ảnh giấy tờ',
    }
