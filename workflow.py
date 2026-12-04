"""Session-scoped eKYC orchestration. No real bank approval or persistent records."""
from copy import deepcopy
from datetime import datetime, timezone
import hashlib
from pathlib import Path
from time import perf_counter
from core import evaluate_rules, MATCH_PERCENT_THRESHOLD, display_face_score, DISPLAY_MATCH_THRESHOLD
from id_document import inspect_card_text
from engines import inspect_document_auto as inspect_document, inspect_portrait, compare_faces, prepare_document

STEPS = ['Đồng ý & bắt đầu', 'Giấy tờ tùy thân', 'Đối chiếu thông tin',
         'Chân dung & so khớp', 'Cảnh báo ChủVí', 'Kết quả hồ sơ']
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
    return {'step':0, 'unlocked_step':0, 'consent':False, 'document':None, 'reviewed':False,
            'portrait':None, 'matching':None, 'risk':None}

def require(state, condition, message):
    if not state or not state.get('consent'):
        raise FlowError('Bạn cần đồng ý xử lý ảnh ở bước 1 trước.')
    if not condition:
        raise FlowError(message)

def invalidate(state, from_step):
    s = deepcopy(state or fresh_session())
    if from_step<=3:
        s.pop('camera_test_skip',None)
    s.pop('submission',None)
    s.pop('acknowledgement',None)
    for threshold, key, empty in [(1,'document',None),(2,'reviewed',False),
                                  (3,'portrait',None),(3,'matching',None),(4,'risk',None)]:
        if from_step <= threshold:
            s[key] = empty
    s['step'] = min(s['step'], from_step)
    s['unlocked_step'] = min(s.get('unlocked_step',s['step']),from_step)
    return s


def visit(state, step):
    state['step']=step
    state['unlocked_step']=max(state.get('unlocked_step',0),step)
    return state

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
    return visit(s,1)

def process_documents(state, front, back, rotation=0, autocrop=True, thorough=False):
    require(state, bool(front and back), 'Cần ảnh mặt trước và mặt sau. Dữ liệu mẫu cũng phải có đủ hai mặt.')
    s=invalidate(state,1)
    s['document']={'status':'error','fields':{},'rows':[], 'notes':[], 'key':None,
                   'front':str(front),'back':str(back)}
    # Do not keep private array previews in global caches or report JSON.
    preview=None
    try:
        if image_key(front)==image_key(back):
            raise FlowError('Hai ảnh giống nhau. Vui lòng chọn đúng mặt trước và mặt sau.')
        ocr=inspect_document(front,rotation,autocrop,thorough)
        back_ocr=inspect_document(back,side='back')
        front_type=inspect_card_text(ocr['rows'],'front')
        back_type=inspect_card_text(back_ocr['rows'],'back')
        errors=[]
        if not front_type['looks_like_card']:
            errors.append('Ảnh mặt trước không có đủ dấu hiệu nhận diện CCCD/căn cước. Vui lòng chọn đúng ảnh, rõ chữ, đủ bốn góc và tránh lóa.')
        if not back_type['looks_like_card']:
            errors.append('Ảnh mặt sau không có đủ dấu hiệu nhận diện CCCD/căn cước. Vui lòng chọn đúng mặt sau, rõ chữ, đủ bốn góc và tránh lóa.')
        front_id=ocr['fields'].get('Số định danh')
        back_ids=back_type['identity_numbers']
        if front_id and back_ids and front_id not in back_ids:
            errors.append('Số định danh đọc được ở hai mặt không nhất quán. Hãy kiểm tra và chọn lại ảnh.')
        missing=[field for field in REQUIRED if not ocr['fields'].get(field)]
        status='invalid' if errors else ('incomplete' if missing else 'complete')
        if status=='incomplete':
            errors.append('Chưa đọc được ở mặt trước: '+', '.join(missing)+'. Vui lòng kiểm tra lại ảnh mặt trước.')
        back_notes=back_ocr['notes']
        preview=[(ocr['preview'],'Mặt trước sau xử lý'),(back_ocr['preview'],'Mặt sau sau xử lý')]
        s['document']={
            'status':status,
            'validation_errors':errors,'front_type':front_type,'back_type':back_type,
            'back_rows':back_ocr['rows'],'back_fields':back_type['extra_fields'],
            'fields':ocr['fields'], 'rows':ocr['rows'], 'notes':ocr['notes'],
            'back_notes':back_notes, 'seconds':round(ocr['seconds']+back_ocr['seconds'],2),
            'front_seconds':ocr['seconds'],'back_seconds':back_ocr['seconds'],
            'front':str(front),'back':str(back), 'rotation':ocr.get('rotation_applied',0),'autocrop':ocr.get('autocrop_applied',True),
            'back_rotation':back_ocr.get('rotation_applied',0),
            'key':(image_key(front),image_key(back)),
            'back_check':'Đã OCR hai mặt và kiểm tra dấu hiệu nhận diện theo nội dung đọc được. Chưa xác thực căn cước thật/giả hoặc xác minh hai ảnh cùng thẻ.',
            'authenticity':'not_integrated'}
    except Exception as exc:
        if isinstance(exc,FlowError):
            raise
        s['document']['error']=type(exc).__name__
        s['document']['validation_errors']=[
            'Bộ đọc giấy tờ gặp lỗi xử lý. Hai ảnh đã được giữ lại để bạn thử lại.'
        ]
    return s,preview

def open_review(state):
    d=(state or {}).get('document') or {}
    require(state,d.get('status')=='complete','Cần đúng ảnh căn cước hai mặt và đọc đủ ba trường mặt trước. Hãy kiểm tra lỗi, chọn lại ảnh và xử lý lại.')
    s=deepcopy(state)
    return visit(s,2)

def confirm_review(state, agreed):
    d=(state or {}).get('document') or {}
    require(state,d.get('status')=='complete' and agreed,'Hãy đối chiếu đủ thông tin với ảnh và tích xác nhận. Nếu sai, quay lại chụp lại.')
    if (image_key(d['front']),image_key(d['back'])) != tuple(d['key']):
        raise FlowError('Ảnh đã thay đổi. Vui lòng xử lý giấy tờ lại.')
    s=deepcopy(state)
    s['reviewed']=True
    return visit(s,3)

def process_portrait(state, selfie, *, face_context=None):
    require(state,state.get('reviewed') and selfie,'Cần đối chiếu giấy tờ ở bước 3 và cung cấp ảnh chân dung.')
    s=invalidate(state,3)
    try:
        result=inspect_portrait(selfie,include_face=True) if face_context is not None else inspect_portrait(selfie)
        crop=result.pop('_face_crop',None)
        if face_context is not None and crop is not None:
            face_context['selfie_face']=crop
        result.update({'status':'processed','path':str(selfie),'key':image_key(selfie)})
        s['portrait']=result
    except Exception as exc:
        s['portrait']={'status':'error','path':str(selfie),'error':type(exc).__name__,'pad_signal':None,
                       'live_capture_verified':False}
    return s

def open_matching(state):
    require(state,bool(state.get('portrait')), 'Cần chạy kiểm tra chân dung trước. Nếu công cụ lỗi, hồ sơ sẽ được đánh dấu cần kiểm tra thêm.')
    s=deepcopy(state)
    return visit(s,3)

def process_matching(state, *, face_context=None):
    require(state,state.get('reviewed') and bool(state.get('portrait')),'Chưa hoàn thành các bước giấy tờ/chân dung.')
    s=deepcopy(state)
    s['matching']=None
    s['risk']=None
    s['step']=3
    s['unlocked_step']=min(s.get('unlocked_step',3),3)
    p=s['portrait']
    if p.get('status')!='processed':
        s['matching']={'status':'error','error':'PortraitUnavailable','matched':None}
        return s
    d=s['document']
    try:
        if image_key(p['path'])!=p['key'] or image_key(d['front'])!=d['key'][0]:
            raise FlowError('Ảnh đã thay đổi. Chạy lại bước tương ứng.')
        start=perf_counter()
        options={'selfie_face':face_context['selfie_face']} if face_context and 'selfie_face' in face_context else {}
        result=compare_faces(d['front'],p['path'],None,d['rotation'],d['autocrop'],**options)
        result.update({'status':'processed','seconds':round(perf_counter()-start,2)})
        s['matching']=result
    except Exception as exc:
        if isinstance(exc,FlowError):
            raise
        s['matching']={'status':'error','error':type(exc).__name__,'matched':None}
    return s

def process_identity(state,selfie):
    """Reuse the detected selfie face only within this request, never persist/cache it."""
    context={}
    checked=process_portrait(state,selfie,face_context=context)
    return process_matching(checked,face_context=context)


def matching_passes(result):
    return bool(result and result.get('status')=='processed' and result.get('matched') is True
                and result.get('similarity_percent',0)>MATCH_PERCENT_THRESHOLD)

def identity_feedback(state):
    """Customer-safe outcome; never expose engine exceptions, paths or image data."""
    matching=state.get('matching') or {}
    portrait=state.get('portrait') or {}
    if not matching and not portrait:
        return None
    if matching_passes(matching):
        return {'status':'passed','title':'So khớp đạt điều kiện',
                'message':f'Điểm tương đồng hiển thị: {display_face_score(matching.get("similarity_percent"))}%. '
                'Chọn “Tiếp tục” để hoàn thiện hồ sơ.'}
    if matching.get('status')=='processed':
        return {'status':'no_match','title':'Khuôn mặt chưa khớp',
                'message':f'Điểm tương đồng hiển thị: {display_face_score(matching.get("similarity_percent"))}%. '
                f'Cần trên {DISPLAY_MATCH_THRESHOLD:g}% theo thang hiển thị để tiếp tục. '
                'Hãy dùng ảnh giấy tờ của cùng người đang chụp, chụp rõ và chính diện rồi so khớp lại. '
                'Ảnh căn cước mẫu có nhân vật minh họa không dùng để so khớp với khuôn mặt thật của bạn.'}
    source=portrait if portrait.get('status')=='error' else matching
    if source.get('error')=='ValueError':
        message=('Không xác định được đúng một khuôn mặt phù hợp trong ảnh chân dung hoặc ảnh giấy tờ. '
                 'Hãy kiểm tra ảnh mặt trước và chụp lại một người, đủ sáng, rõ mặt; ảnh minh họa có thể không nhận diện được.')
    else:
        message=('Công cụ kiểm tra chân dung hoặc so khớp gặp lỗi và chưa trả được kết quả. '
                 'Hãy thử so khớp lại; nếu vẫn lỗi, cần kiểm tra mô hình trên máy chủ.')
    return {'status':'error','title':'Chưa thể đối chiếu khuôn mặt','message':message}


def questionnaire_access(state):
    # Test-only flag is set locally by maintenance, never accepted by a public API.
    return matching_passes(state.get('matching')) or bool(state.get('camera_test_skip') is True
        and state.get('reviewed') and (state.get('document') or {}).get('status')=='complete')


def open_risk(state):
    require(state,questionnaire_access(state),f'Điểm tương đồng hiển thị phải trên {DISPLAY_MATCH_THRESHOLD:g}% mới được tiếp tục. Hãy chụp lại ảnh rõ, chính diện rồi so khớp lại.')
    s=deepcopy(state)
    return visit(s,4)

def finish_risk(state,q1,q2,q3,q4,q5):
    require(state,matching_passes(state.get('matching')),f'Chưa đạt điểm tương đồng hiển thị trên {DISPLAY_MATCH_THRESHOLD:g}%. Hãy thử lại bước so khớp.')
    s=deepcopy(state)
    try:
        s['risk']=evaluate_rules(q1,q2,q3,q4,q5)
    except ValueError as exc:
        raise FlowError(str(exc)) from exc
    return visit(s,5)


def has_read_safety_notice(state):
    from risk_rules import SAFETY_NOTICE
    return (state.get('safety_notice_ack') or {}).get('version') == SAFETY_NOTICE['version']


def acknowledge_safety_notice(state, agreed, actor_id):
    from risk_rules import SAFETY_NOTICE
    require(state, questionnaire_access(state), 'Cần hoàn tất bước đối chiếu trước khi tiếp tục.')
    require(state, agreed is True, 'Vui lòng xác nhận đã đọc và hiểu các lưu ý an toàn.')
    s=deepcopy(state)
    if not has_read_safety_notice(s):
        s['safety_notice_ack']={**deepcopy(SAFETY_NOTICE), 'actor_id':actor_id,
                                'at':datetime.now(timezone.utc).isoformat()}
    return visit(s,4)


def finish_context_risk(state, answers, essays, version):
    from risk_rules import assessment
    require(state, questionnaire_access(state),
            'Chưa đạt điều kiện so khớp. Hãy thử lại bước chân dung.')
    require(state, has_read_safety_notice(state), 'Vui lòng đọc và xác nhận các lưu ý an toàn trước khi trả lời câu hỏi.')
    s = deepcopy(state)
    try:
        s['risk'], s['risk_assessment'] = assessment(answers, essays, version)
    except ValueError as exc:
        raise FlowError(str(exc)) from exc
    s['ui_answers'] = list(answers)
    s.pop('pending_assessment', None)
    s.pop('acknowledgement', None)
    return visit(s, 5)

def back_to(state,step):
    s=deepcopy(state or fresh_session())
    if not isinstance(step,int) or not 0<=step<=s.get('unlocked_step',s['step']):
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
    elif p.get('pad_signal') is not True or not matching_passes(m):
        title='CẦN KIỂM TRA ĐỊNH DANH BỔ SUNG'
    else:
        title='HOÀN THÀNH LUỒNG MINH HỌA — CHỜ XÁC MINH BỔ SUNG'
    return {'prototype':'ChủVí eKYC 2.0','time_utc':datetime.now(timezone.utc).isoformat(),
            'result':title,'bank_account_opened':False,'ekyc_approved':False,
            'camera_skipped_for_test':s.get('camera_test_skip') is True,
            'checks':{'consent':bool(s.get('consent')),'ocr_complete':d.get('status')=='complete',
                      'back_received':bool(d.get('back')),'back_ocr_processed':bool(d.get('back_rows')),'information_reviewed':bool(s.get('reviewed')),
                      'document_authenticity':'not_integrated',
                      'passive_pad_signal':p.get('pad_signal'),
                      'live_presence_verified':False,'face_matched':matching_passes(m) if m.get('matched') is not None else None,
                      'face_similarity_percent':m.get('similarity_percent'),
                      'required_similarity_percent':MATCH_PERCENT_THRESHOLD,
                      'display_similarity_percent':display_face_score(m.get('similarity_percent')),
                      'display_match_threshold':DISPLAY_MATCH_THRESHOLD,
                      'display_score_mapping':'raw similarity percent',
                      'bank_database_check':'not_integrated'},
            'timings':{'ocr_seconds':d.get('seconds'),'portrait_seconds':p.get('seconds'),'matching_seconds':m.get('seconds')},
            'rules':r,'limitations':LIMITATIONS}
