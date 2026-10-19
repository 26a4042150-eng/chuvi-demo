"""Local-only OCR and face engines; no identity cache or external uploads."""
from functools import lru_cache
import os
from pathlib import Path
from time import perf_counter
CPU_THREADS = max(1, min(4, os.cpu_count() or 1))
for variable in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS', 'TF_NUM_INTRAOP_THREADS'):
    os.environ.setdefault(variable, str(CPU_THREADS))
os.environ.setdefault('TF_NUM_INTEROP_THREADS', '1')
import cv2
import numpy as np
from PIL import Image, ImageOps
from core import parse_fields, face_similarity
cv2.setNumThreads(1)
MODEL_DIR = Path(os.environ.get('CHUVI_MODEL_DIR', str(Path(__file__).resolve().parent / '.models')))
MODEL_DIR.mkdir(parents=True, exist_ok=True)
os.environ.setdefault('DEEPFACE_HOME', str(MODEL_DIR))
os.environ.setdefault('EASYOCR_MODULE_PATH', str(MODEL_DIR / 'easyocr'))
os.environ.setdefault('KERAS_HOME', str(MODEL_DIR / 'keras'))

def rgb_array(path, max_side=1800):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGB')
        image.thumbnail((max_side, max_side))
        return np.array(image)

def _card_crop(rgb):
    """Conservative rectangle proposal, not a trained card/forgery detector."""
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 45, 140)
    edges = cv2.morphologyEx(edges, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    image_area = rgb.shape[0] * rgb.shape[1]
    for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:8]:
        approx = cv2.approxPolyDP(contour, .02 * cv2.arcLength(contour, True), True)
        if len(approx) != 4 or not cv2.isContourConvex(approx):
            continue
        if not .18 < cv2.contourArea(approx) / image_area < .97:
            continue
        points = approx.reshape(4, 2).astype('float32')
        center = points.mean(axis=0)
        points = points[np.argsort(np.arctan2(points[:, 1]-center[1], points[:, 0]-center[0]))]
        points = np.roll(points, -np.argmin(points.sum(axis=1)), axis=0)
        tl, tr, br, bl = points
        width = int(max(np.linalg.norm(tr-tl), np.linalg.norm(br-bl)))
        height = int(max(np.linalg.norm(bl-tl), np.linalg.norm(br-tr)))
        if min(width, height) < 200 or not 1.35 < max(width, height)/min(width, height) < 1.95:
            continue
        destination = np.float32([[0,0],[width-1,0],[width-1,height-1],[0,height-1]])
        matrix = cv2.getPerspectiveTransform(points, destination)
        return cv2.warpPerspective(rgb, matrix, (width, height)), True
    return rgb, False

def prepare_document(path, rotation=0, autocrop=True):
    rgb = rgb_array(path)
    if int(rotation) not in (0,90,180,270):
        raise ValueError('Góc xoay phải là 0, 90, 180 hoặc 270 độ.')
    if int(rotation):
        rgb = np.rot90(rgb, -(int(rotation)//90)).copy()
    notes = []
    if autocrop:
        rgb, cropped = _card_crop(rgb)
        notes.append('Đã cắt/căn phối cảnh theo viền hình chữ nhật; kiểm tra ảnh xem trước.' if cropped
                     else 'Không tìm thấy viền thẻ chắc chắn; giữ nguyên ảnh. Nên chụp sát thẻ.')
    h,w = rgb.shape[:2]
    if max(h,w)>1280:
        scale=1280/max(h,w)
        rgb=cv2.resize(rgb,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_AREA)
    if min(h,w)<350:
        notes.append('Ảnh có cạnh ngắn dưới 350 px; chữ nhỏ có thể không đọc được. Hãy chụp lại.')
    if h>w:
        notes.append('Ảnh đang dọc. Nếu chữ bị quay nghiêng, chọn góc xoay trước khi chạy lại.')
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    if float(cv2.Laplacian(gray,cv2.CV_64F).var())<45:
        notes.append('Ảnh có thể mờ/ít chi tiết; chụp rõ chữ và tránh rung tay.')
    if float(np.mean(gray>250))>.4:
        notes.append('Nhiều vùng rất sáng; kiểm tra chói trên vùng chữ. Đây chỉ là gợi ý.')
    return rgb,notes

@lru_cache(maxsize=1)
def ocr_reader():
    import torch
    torch.set_num_threads(CPU_THREADS)
    import easyocr
    return easyocr.Reader(['vi','en'],gpu=False,model_storage_directory=str(MODEL_DIR/'ocr'),verbose=False)

def group_text(results):
    """Restore reading order from boxes and discard isolated character noise."""
    boxes=[]
    for box,text,confidence in results:
        text=str(text).strip()
        if len(text)<2 or float(confidence)<.25:
            continue
        coords=np.asarray(box)
        boxes.append((float(coords[:,0].min()),float(coords[:,1].mean()),
                      max(1.,float(np.ptp(coords[:,1]))),text,float(confidence)))
    lines=[]
    for item in sorted(boxes,key=lambda b:b[1]):
        candidates=[line for line in lines if abs(item[1]-np.median([b[1] for b in line]))
                    <.5*min(item[2],np.median([b[2] for b in line]))]
        if candidates:
            min(candidates,key=lambda line:abs(item[1]-np.median([b[1] for b in line]))).append(item)
        else:
            lines.append([item])
    rows=[]
    for line in lines:
        line.sort(key=lambda b:b[0])
        text=' '.join(b[3] for b in line)
        confidence=sum(len(b[3])*b[4] for b in line)/sum(len(b[3]) for b in line)
        rows.append([text,round(confidence,3)])
    return rows

def inspect_document(path,rotation=0,autocrop=True,thorough=False):
    start=perf_counter()
    rgb,notes=prepare_document(path,rotation,autocrop)
    loading=perf_counter()
    reader=ocr_reader()
    load_seconds=round(perf_counter()-loading,2)
    def run(image):
        return reader.readtext(image,detail=1,paragraph=False,decoder='greedy',batch_size=4,
                               workers=0,canvas_size=1280,mag_ratio=1.,min_size=12,
                               text_threshold=.75,low_text=.4,link_threshold=.4,width_ths=.7,add_margin=.08)
    rows=group_text(run(rgb))
    fields=parse_fields([row[0] for row in rows])
    passes=1
    if thorough and not all(fields.values()):
        gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
        enhanced=cv2.createCLAHE(clipLimit=2.,tileGridSize=(8,8)).apply(gray)
        retry_rows=group_text(run(enhanced))
        retry_fields=parse_fields([row[0] for row in retry_rows])
        passes=2
        # Select one pass; do not splice contradictory readings into an identity.
        if sum(bool(v) for v in retry_fields.values())>sum(bool(v) for v in fields.values()):
            fields,rows=retry_fields,retry_rows
            notes.append('Dùng lượt tăng tương phản vì đọc được nhiều trường hơn.')
    if len(rows)<3:
        notes.append('Rất ít dòng chữ đáng tin cậy. Chụp lại sát mặt trước thẻ, đủ bốn góc, đúng chiều, tránh lóa.')
    return {'fields':fields,'rows':rows,'preview':rgb,'notes':notes,
            'seconds':round(perf_counter()-start,2),'passes':passes,'model_load_seconds':load_seconds}

def read_document(path):
    result=inspect_document(path)
    return result['fields'],result['rows']

def compare_faces(document_path,selfie_path,reference_path=None,rotation=0,autocrop=True):
    from deepface import DeepFace
    reference=(rgb_array(reference_path,1280) if reference_path else
               prepare_document(document_path,rotation,autocrop)[0])
    selfie=rgb_array(selfie_path,1280)
    crops=[]
    for rgb in (reference,selfie):
        faces=DeepFace.extract_faces(img_path=rgb[:,:,::-1].copy(),detector_backend='opencv',
                                    enforce_detection=True,align=True,color_face='bgr',normalize_face=False)
        if len(faces)!=1:
            raise ValueError('Cần ảnh chỉ có một khuôn mặt rõ.')
        crops.append(faces[0]['face'])
    # Detect/align just once; retain the single-face requirement.
    result=DeepFace.verify(img1_path=crops[0],img2_path=crops[1],model_name='Facenet512',
                           detector_backend='skip',enforce_detection=True,align=False,distance_metric='cosine')
    return {**face_similarity(result['distance']),'distance':float(result['distance']),
            'library_distance_threshold':float(result['threshold']),'model':'Facenet512',
            'reference':'Ảnh chân dung riêng do người dùng cung cấp' if reference_path else 'Khuôn mặt trên ảnh giấy tờ'}


def inspect_portrait(path):
    """Passive image PAD experiment, never proof of a live camera session."""
    start = perf_counter()
    from deepface import DeepFace
    rgb = rgb_array(path, 1280)
    faces = DeepFace.extract_faces(
        img_path=rgb[:, :, ::-1].copy(), detector_backend='opencv',
        enforce_detection=True, align=True, anti_spoofing=True,
    )
    if len(faces) != 1:
        raise ValueError('Cần đúng một khuôn mặt trong ảnh chân dung.')
    face = faces[0]
    if 'is_real' not in face or 'antispoof_score' not in face:
        raise RuntimeError('Mô hình chống giả mạo chưa trả kết quả.')
    score = float(face['antispoof_score'])
    if not np.isfinite(score):
        raise ValueError('Điểm mô hình không hợp lệ.')
    return {'face_count': 1, 'pad_signal': bool(face['is_real']),
            'model_score': score, 'model': 'MiniFASNet / DeepFace',
            'seconds': round(perf_counter() - start, 2),
            'live_capture_verified': False}
