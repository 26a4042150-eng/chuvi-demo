"""Session-scoped eKYC orchestration. No real bank approval or persistent records."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from pathlib import Path
from time import perf_counter
from core import evaluate_rules, MATCH_PERCENT_THRESHOLD
from engines import inspect_document, inspect_portrait, compare_faces, prepare_document

STEPS = ['Đồng ý & bắt đầu', 'Giấy tờ tùy thân', 'Đối chiếu thông tin',
         'Chân dung & người thật', 'So khớp khuôn mặt', 'Cảnh báo ChủVí', 'Kết quả hồ sơ']
REQUIRED = ('Họ và tên', 'Ngày sinh', 'Số định danh')
LIMITATIONS = ['Chưa xác thực giấy tờ thật/giả hoặc chip NFC',
               'Điểm tương đồng % là điểm quy đổi, không phải xác suất xác minh đúng danh tính',
               'Chưa đối chiếu dữ liệu dân cư/ngân hàng',
               'PAD ảnh tĩnh chưa xác nhận người thật đang hiện diện',
               'Chưa có liveness/video chống deepfake đạt chuẩn',
               'Cảnh báo dẫn dụ dựa trên câu trả lời tự khai']

class FlowError(ValueError):
    pass

def fresh_session():
    return {'step':0, 'consent':False, 'document':None, 'reviewed':False,
            'portrait':None, 'matching':None, 'risk':None}

def require(state, condition, message):
    if not state or not state.get('consent'):
        raise FlowError('Bạn cần đồng ý xử lý ảnh ở bước 1 trước.')
    if not condition:
        raise FlowError(message)

def invalidate(state, from_step):
    s = deepcopy(state or fresh_session())
    for threshold, key, empty in [(1,'document',None),(2,'reviewed',False),
                                  (3,'portrait',None),(4,'matching',None),(5,'risk',None)]:
        if from_step <= threshold:
            s[key] = empty
    s['step'] = min(s['step'], from_step)
    return s

def image_key(path):
    # Never expose filenames or hashes through the shareable report.
    digest=hashlib.sha256()
    with Path(path).open('rb') as file:
        for chunk in iter(lambda:file.read(65536),b''):
            digest.update(chunk)
    return digest.hexdigest()

def accept_consent(state, agreed):
    if not agreed:
        raise FlowError('Vui lòng xác nhận quyền sử dụng ảnh và đồng ý xử lý cục bộ.')
    s=deepcopy(state or fresh_session())
    s['consent']=True
    s['step']=1
    return s

def process_documents(state, front, back, rotation=0, autocrop=True, thorough=False):
    require(state, bool(front and back), 'Cần ảnh mặt trước và mặt sau. Dữ liệu mẫu cũng phải có đủ hai mặt.')
    s=invalidate(state,1)
    s['document']={'status':'error','fields':{},'rows':[], 'notes':[], 'key':None}
    # Do not keep private array previews in global caches or report JSON.
    preview=None
    try:
        if image_key(front)==image_key(back):
            raise FlowError('Hai ảnh giống nhau. Vui lòng chọn đúng mặt trước và mặt sau.')
        ocr=inspect_document(front,rotation,autocrop,thorough)
        _,back_notes=prepare_document(back,0,False)
        preview=ocr['preview']
        s['document']={
            'status':'complete' if all(ocr['fields'].get(k) for k in REQUIRED) else 'incomplete',
            'fields':ocr['fields'], 'rows':ocr['rows'], 'notes':ocr['notes'],
            'back_notes':back_notes, 'seconds':ocr['seconds'],
            'front':str(front),'back':str(back), 'rotation':int(rotation),'autocrop':bool(autocrop),
            'key':(image_key(front),image_key(back)),
            'back_check':'Đã nhận ảnh mặt sau; chưa xác thực loại thẻ, tính thật hay đối chiếu hai mặt.',
            'authenticity':'not_integrated'}
    except Exception as exc:
        if isinstance(exc,FlowError):
            raise
        s['document']['error']=type(exc).__name__
    return s,preview

def open_review(state):
    d=(state or {}).get('document') or {}
    require(state,d.get('status')=='complete','Chưa đọc đủ ba trường. Hãy chụp lại hoặc dùng bộ dữ liệu mẫu; không tự điền kết quả đạt.')
    s=deepcopy(state)
    s['step']=2
    return s

def confirm_review(state, agreed):
    d=(state or {}).get('document') or {}
    require(state,d.get('status')=='complete' and agreed,'Hãy đối chiếu đủ thông tin với ảnh và tích xác nhận. Nếu sai, quay lại chụp lại.')
    if (image_key(d['front']),image_key(d['back'])) != tuple(d['key']):
        raise FlowError('Ảnh đã thay đổi. Vui lòng xử lý giấy tờ lại.')
    s=deepcopy(state)
    s['reviewed']=True
    s['step']=3
    return s

def process_portrait(state, selfie):
    require(state,state.get('reviewed') and selfie,'Cần đối chiếu giấy tờ ở bước 3 và cung cấp ảnh chân dung.')
    s=invalidate(state,3)
    try:
        result=inspect_portrait(selfie)
        result.update({'status':'processed','path':str(selfie),'key':image_key(selfie)})
        s['portrait']=result
    except Exception as exc:
        s['portrait']={'status':'error','error':type(exc).__name__,'pad_signal':None,
                       'live_capture_verified':False}
    return s

def open_matching(state):
    require(state,bool(state.get('portrait')), 'Cần chạy kiểm tra chân dung trước. Nếu công cụ lỗi, hồ sơ sẽ được đánh dấu cần kiểm tra thêm.')
    s=deepcopy(state)
    s['step']=4
    return s

def process_matching(state):
    require(state,state.get('reviewed') and bool(state.get('portrait')),'Chưa hoàn thành các bước giấy tờ/chân dung.')
    s=invalidate(state,4)
    p=s['portrait']
    if p.get('status')!='processed':
        s['matching']={'status':'error','error':'PortraitUnavailable','matched':None}
        return s
    d=s['document']
    try:
        if image_key(p['path'])!=p['key'] or image_key(d['front'])!=d['key'][0]:
            raise FlowError('Ảnh đã thay đổi. Chạy lại bước tương ứng.')
        start=perf_counter()
        result=compare_faces(d['front'],p['path'],None,d['rotation'],d['autocrop'])
        result.update({'status':'processed','seconds':round(perf_counter()-start,2)})
        s['matching']=result
    except Exception as exc:
        if isinstance(exc,FlowError):
            raise
        s['matching']={'status':'error','error':type(exc).__name__,'matched':None}
    return s

def matching_passes(result):
    return bool(result and result.get('status')=='processed' and result.get('matched') is True
                and result.get('similarity_percent',0)>MATCH_PERCENT_THRESHOLD)

def open_risk(state):
    require(state,matching_passes(state.get('matching')),'Điểm tương đồng phải trên 75% mới được tiếp tục. Hãy chụp lại ảnh rõ, chính diện rồi so khớp lại.')
    s=deepcopy(state)
    s['step']=5
    return s

def finish_risk(state,reward,handover,stranger,unsure):
    require(state,matching_passes(state.get('matching')),'Chưa đạt điểm tương đồng trên 75%. Hãy thử lại bước so khớp.')
    s=deepcopy(state)
    s['risk']=evaluate_rules(reward,handover,stranger,unsure)
    s['step']=6
    return s

def back_to(state,step):
    s=deepcopy(state or fresh_session())
    if not 0<=step<=s['step']:
        raise FlowError('Không thể bỏ qua bước xử lý.')
    s['step']=step
    return s

def public_report(state):
    """Explicit allowlist: no OCR text, identity, images, paths, hashes or model crops."""
    s=state or fresh_session()
    d=s.get('document') or {}
    p=s.get('portrait') or {}
    m=s.get('matching') or {}
    r=s.get('risk')
    if not r:
        title='CHƯA HOÀN TẤT LUỒNG'
    elif r['has_flags']:
        title='CẦN HỖ TRỢ VỀ QUYỀN CHỦ ĐỘNG'
    elif p.get('pad_signal') is not True or m.get('matched') is not True:
        title='CẦN KIỂM TRA ĐỊNH DANH BỔ SUNG'
    else:
        title='HOÀN THÀNH LUỒNG MINH HỌA — CHỜ XÁC MINH BỔ SUNG'
    return {'prototype':'ChủVí eKYC 2.0','time_utc':datetime.now(timezone.utc).isoformat(),
            'result':title,'bank_account_opened':False,'ekyc_approved':False,
            'checks':{'consent':bool(s.get('consent')),'ocr_complete':d.get('status')=='complete',
                      'back_received':bool(d.get('back')),'information_reviewed':bool(s.get('reviewed')),
                      'document_authenticity':'not_integrated',
                      'passive_pad_signal':p.get('pad_signal'),
                      'live_presence_verified':False,'face_matched':m.get('matched'),
                      'face_similarity_percent':m.get('similarity_percent'),
                      'required_similarity_percent':MATCH_PERCENT_THRESHOLD,
                      'bank_database_check':'not_integrated'},
            'timings':{'ocr_seconds':d.get('seconds'),'portrait_seconds':p.get('seconds'),'matching_seconds':m.get('seconds')},
            'rules':r,'limitations':LIMITATIONS}
