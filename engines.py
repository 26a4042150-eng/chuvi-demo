"""Local-only OCR and face engines; no identity cache or external uploads."""
from functools import lru_cache
import os
from pathlib import Path
from time import perf_counter
CPU_THREADS = max(1, min(2, os.cpu_count() or 1))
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
    """Find card bounds using bright foreground and edge candidates."""
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    smooth=cv2.GaussianBlur(gray,(5,5),0)
    _,bright=cv2.threshold(smooth,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)
    kernel=cv2.getStructuringElement(cv2.MORPH_RECT,(9,9))
    bright=cv2.morphologyEx(bright,cv2.MORPH_CLOSE,kernel)
    bright=cv2.morphologyEx(bright,cv2.MORPH_OPEN,np.ones((5,5),np.uint8))
    edges=cv2.Canny(smooth,45,140)
    edges=cv2.morphologyEx(edges,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
    area=rgb.shape[0]*rgb.shape[1]
    proposals=[]
    for mask in (bright,edges):
        contours,_=cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
        for contour in sorted(contours,key=cv2.contourArea,reverse=True)[:30]:
            contour_area=cv2.contourArea(contour)
            if not .12<contour_area/area<.97:
                continue
            rectangle=cv2.minAreaRect(contour)
            rw,rh=rectangle[1]
            if min(rw,rh)<180 or not 1.35<max(rw,rh)/min(rw,rh)<1.95:
                continue
            fill=contour_area/max(1,rw*rh)
            if fill<.82:
                continue
            approx=cv2.approxPolyDP(contour,.025*cv2.arcLength(contour,True),True)
            points=approx.reshape(4,2).astype('float32') if len(approx)==4 and cv2.isContourConvex(approx) else cv2.boxPoints(rectangle)
            center=points.mean(axis=0)
            points=points[np.argsort(np.arctan2(points[:,1]-center[1],points[:,0]-center[0]))]
            points=np.roll(points,-np.argmin(points.sum(axis=1)),axis=0)
            proposals.append((contour_area*fill,points))
    if not proposals:
        return rgb,False
    _,points=max(proposals,key=lambda p:p[0])
    tl,tr,br,bl=points
    width=round(max(np.linalg.norm(tr-tl),np.linalg.norm(br-bl)))
    height=round(max(np.linalg.norm(bl-tl),np.linalg.norm(br-tr)))
    target=np.float32([[0,0],[width-1,0],[width-1,height-1],[0,height-1]])
    matrix=cv2.getPerspectiveTransform(points.astype('float32'),target)
    return cv2.warpPerspective(rgb,matrix,(width,height)),True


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
    def run(image, canvas=768):
        # Detect on a smaller canvas, but recognize crops from the original
        # prepared image. Do not shrink the text crops to the detector size.
        return reader.readtext(image,detail=1,paragraph=False,decoder='greedy',batch_size=4,
                               workers=0,canvas_size=canvas,mag_ratio=1.,min_size=12,
                               text_threshold=.75,low_text=.4,link_threshold=.4,width_ths=.7,add_margin=.08)
    rows=group_text(run(rgb))
    fields=parse_fields([row[0] for row in rows])
    passes=1
    if thorough and not all(fields.values()):
        gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
        enhanced=cv2.createCLAHE(clipLimit=2.,tileGridSize=(8,8)).apply(gray)
        retry_rows=group_text(run(enhanced,1280))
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


def _recognize_batch(reader, image_list):
    """Run CPU recognition in a batch rather than one network call per box."""
    from easyocr.recognition import get_text
    if not image_list:
        return []
    ignore=''.join(set(reader.character)-set(reader.lang_char))
    ordered=sorted(enumerate(image_list),key=lambda item:item[1][1].shape[1])
    output=[None]*len(image_list)
    cursor=0
    while cursor<len(ordered):
        smallest=ordered[cursor][1][1].shape[1]
        end=cursor+1
        while end<len(ordered) and end-cursor<8 and ordered[end][1][1].shape[1]<=max(128,smallest*1.7):
            end+=1
        batch=ordered[cursor:end]
        width=max(image.shape[1] for _,(_,image) in batch)
        result=get_text(reader.character,64,int(width),reader.recognizer,reader.converter,
                        [item for _,item in batch],ignore,'greedy',5,8,.1,.5,.003,0,reader.device)
        for (index,_),value in zip(batch,result):
            output[index]=value
        cursor=end
    return output



def inspect_document_auto(path, rotation=0, autocrop=True, thorough=False, side='front'):
    """One detection pass, small orientation probes, one full recognition pass."""
    from easyocr.utils import get_image_list
    from id_document import inspect_card_text
    start=perf_counter()
    reader=ocr_reader()
    rgb,notes=prepare_document(path,0,True)
    angle=0
    if rgb.shape[0]>rgb.shape[1]:
        rgb=np.rot90(rgb,-1).copy()
        angle=90
    gray=cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    horizontal,free=reader.detect(gray,canvas_size=512,mag_ratio=1.,min_size=12,
                                  text_threshold=.75,low_text=.4,link_threshold=.4,
                                  width_ths=.7,add_margin=.08)
    boxes,free=horizontal[0],free[0]
    # Run the normal direction once; clear, upright text needs no orientation probes.
    images,_=get_image_list(boxes,free,gray,model_height=64)
    initial_result=_recognize_batch(reader,images)
    initial_rows=group_text(initial_result)
    initial_check=inspect_card_text(initial_rows,side)
    confidence=sum(float(r[2]) for r in initial_result)/max(1,len(initial_result))
    needs_probe=bool(boxes) and not initial_check['looks_like_card'] and confidence<.65
    candidates=sorted(boxes,key=lambda b:(b[1]-b[0])*(b[3]-b[2]),reverse=True)[:2] if needs_probe else []
    probes,_=get_image_list(candidates,[],gray,model_height=64)
    probe_images=probes+[(box,cv2.rotate(img,cv2.ROTATE_180)) for box,img in probes]
    probe_result=_recognize_batch(reader,probe_images)
    count=len(probes)
    upside=False
    if count and len(probe_result)==count*2:
        score0=sum(float(r[2]) for r in probe_result[:count])
        score180=sum(float(r[2]) for r in probe_result[count:])
        upside=score180>score0+.1
    if upside:
        rgb=cv2.rotate(rgb,cv2.ROTATE_180)
        gray=cv2.rotate(gray,cv2.ROTATE_180)
        # Text detected upside down can have missing/merged boxes. Detect again
        # on the corrected image instead of rotating those incomplete boxes.
        horizontal,detected_free=reader.detect(gray,canvas_size=512,mag_ratio=1.,min_size=12,
                                               text_threshold=.75,low_text=.4,link_threshold=.4,
                                               width_ths=.7,add_margin=.08)
        boxes,free=horizontal[0],detected_free[0]
        angle=(angle+180)%360
    if upside:
        images,_=get_image_list(boxes,free,gray,model_height=64)
        rows=group_text(_recognize_batch(reader,images))
    else:
        rows=initial_rows
    fields=parse_fields([row[0] for row in rows])
    notes=[n for n in notes if 'chọn góc xoay' not in n]
    notes.append('Đã tự động chuẩn hóa ảnh; hãy đối chiếu thông tin với ảnh gốc.')
    return {'fields':fields,'rows':rows,'preview':rgb,'notes':notes,
            'seconds':round(perf_counter()-start,2),'passes':2 if upside else 1,
            'rotation_applied':angle,'autocrop_applied':True,
            'orientation_attempts':2 if probes else 0}


def warmup_ocr():
    """Load weights and run a public synthetic form before accepting requests.

    No user's images or OCR results are cached. The first request still runs
    the complete OCR pipeline on its own input.
    """
    sample=Path(__file__).resolve().parent/'samples'/'front_ekyc_demo.png'
    if sample.is_file():
        inspect_document(sample,autocrop=False)
    else:
        ocr_reader()

def read_document(path):
    result=inspect_document(path)
    return result['fields'],result['rows']

_FACE_DETECTORS=('mtcnn','opencv')

def _extract_faces_with_fallback(bgr,*,anti_spoofing=False):
    from deepface import DeepFace
    last_err=None
    for backend in _FACE_DETECTORS:
        try:
            return DeepFace.extract_faces(
                img_path=bgr,detector_backend=backend,
                enforce_detection=True,align=True,anti_spoofing=anti_spoofing,
                color_face='bgr',normalize_face=False,
            )
        except ValueError as exc:
            last_err=exc
    raise last_err

def compare_faces(document_path,selfie_path,reference_path=None,rotation=0,autocrop=True,*,selfie_face=None):
    from deepface import DeepFace
    reference=(rgb_array(reference_path,1280) if reference_path else
               prepare_document(document_path,rotation,autocrop)[0])
    crops=[]
    images=[reference] if selfie_face is not None else [reference,rgb_array(selfie_path,1280)]
    for rgb in images:
        faces=_extract_faces_with_fallback(rgb[:,:,::-1].copy())
        if len(faces)!=1:
            raise ValueError('Cần ảnh chỉ có một khuôn mặt rõ.')
        crops.append(faces[0]['face'])
    if selfie_face is not None:
        crops.append(selfie_face)
    # Compensate for mirrored webcams by taking the closer alignment between original and flipped selfie crops.
    selfie_variants=[crops[1],crops[1][:,::-1,:].copy()]
    results=[DeepFace.verify(img1_path=crops[0],img2_path=variant,model_name='Facenet512',
                             detector_backend='skip',enforce_detection=True,align=False,distance_metric='cosine')
             for variant in selfie_variants]
    result=min(results,key=lambda r:float(r['distance']))
    return {**face_similarity(result['distance']),'distance':float(result['distance']),
            'library_distance_threshold':float(result['threshold']),'model':'Facenet512',
            'reference':'Ảnh chân dung riêng do người dùng cung cấp' if reference_path else 'Khuôn mặt trên ảnh giấy tờ'}


def inspect_portrait(path,*,include_face=False):
    """Passive image PAD experiment, never proof of a live camera session."""
    start = perf_counter()
    rgb = rgb_array(path, 1280)
    faces = _extract_faces_with_fallback(rgb[:, :, ::-1].copy(), anti_spoofing=True)
    if len(faces) != 1:
        raise ValueError('Cần đúng một khuôn mặt trong ảnh chân dung.')
    face = faces[0]
    if 'is_real' not in face or 'antispoof_score' not in face:
        raise RuntimeError('Mô hình chống giả mạo chưa trả kết quả.')
    score = float(face['antispoof_score'])
    if not np.isfinite(score):
        raise ValueError('Điểm mô hình không hợp lệ.')
    result={'face_count': 1, 'pad_signal': bool(face['is_real']),
            'model_score': score, 'model': 'MiniFASNet / DeepFace',
            'seconds': round(perf_counter() - start, 2),
            'live_capture_verified': False}
    if include_face:
        result['_face_crop']=face['face']
    return result


def warmup_identity():
    """Warm model weights/inference with public fixtures, never user images."""
    folder=Path(__file__).resolve().parent/'samples'
    portrait=inspect_portrait(folder/'selfie_mau.png',include_face=True)
    compare_faces(folder/'front_ekyc_demo.png',folder/'selfie_mau.png',selfie_face=portrait['_face_crop'])
