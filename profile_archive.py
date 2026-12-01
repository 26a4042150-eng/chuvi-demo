"""Local report archive for submitted profiles and saved drafts."""
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
import json
import os
import uuid
import re
import workflow as flow

VALID_STATUSES = ('draft', 'submitted', 'under_review', 'approved', 'rejected', 'needs_supplement')

def save_profile(state, status, directory=None):
    if status not in VALID_STATUSES:
        raise ValueError('Trạng thái lưu không hợp lệ.')
    if state.get('step') != 5 or not state.get('risk') or not flow.matching_passes(state.get('matching')):
        raise flow.FlowError('Hãy hoàn tất hồ sơ trước khi lưu hoặc nộp.')
    updated=deepcopy(state)
    if status=='submitted' and state.get('submission'):
        return updated
    folder=archive_directory(directory)
    folder.mkdir(parents=True, exist_ok=True)
    record_id=uuid.uuid4().hex
    fields=(state.get('document') or {}).get('fields') or {}
    number=str(fields.get('Số định danh') or '')
    doc = state.get('document') or {}
    portrait = state.get('portrait') or {}
    matching = state.get('matching') or {}
    
    record={'id':record_id,'status':status,'saved_at':datetime.now(timezone.utc).isoformat(),
            'identity':{'name':fields.get('Họ và tên'),'date_of_birth':fields.get('Ngày sinh'),
                        'masked_id':'•'*max(0,len(number)-4)+number[-4:] if number else '',
                        'back_fields':doc.get('back_fields',{})},
            'images':{'front':str(doc.get('front') or ''),'back':str(doc.get('back') or ''),'selfie':str(portrait.get('path') or '')},
            'verification':{'ocr_status':doc.get('status'),'pad_signal':portrait.get('pad_signal'),
                            'pad_score':portrait.get('model_score'),'similarity_percent':matching.get('similarity_percent'),
                            'matched':matching.get('matched')},
            'assigned_staff':'NV01 - Nguyễn Văn An',
            'messages':[
                {'id':'msg_init','sender':'Hệ thống','sender_type':'system',
                 'time':datetime.now(timezone.utc).isoformat(),'type':'system',
                 'content':'Hồ sơ được tạo lúc '+datetime.now().strftime('%d/%m/%Y %H:%M')}
            ],
            'history':[
                {'action':'Nộp hồ sơ' if status=='submitted' else 'Lưu bản nháp','by':'Khách hàng',
                 'time':datetime.now(timezone.utc).isoformat(),'note':'Khách hàng gửi yêu cầu eKYC'}
            ],
            'answers':list(state.get('ui_answers') or []),'analysis':flow.public_report(state)}
    temporary=folder/(record_id+'.tmp')
    target=folder/(record_id+'.json')
    try:
        temporary.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        os.replace(temporary,target)
    finally:
        if temporary.exists(): temporary.unlink()
    if status=='submitted':
        updated['submission']={'id':record_id,'saved_at':record['saved_at']}
    return updated


def archive_directory(directory=None):
    if directory:
        return Path(directory)
    if 'CHUVI_ARCHIVE_DIR' in os.environ:
        return Path(os.environ['CHUVI_ARCHIVE_DIR'])
    default_work = Path(__file__).resolve().parents[2]/'work'/'chuvi-saved-profiles'
    if default_work.parent.exists():
        return default_work
    return Path(__file__).resolve().parent/'saved_profiles'

def load_profile(record_id, directory=None):
    if not isinstance(record_id,str) or not re.fullmatch(r'[a-f0-9]{32}',record_id):
        raise ValueError('Mã hồ sơ không hợp lệ.')
    record=json.loads((archive_directory(directory)/(record_id+'.json')).read_text(encoding='utf-8'))
    if record.get('id')!=record_id or record.get('status') not in VALID_STATUSES:
        raise ValueError('Hồ sơ không hợp lệ.')
    return record

def save_updated_record(record, directory=None):
    record_id=record.get('id')
    if not isinstance(record_id,str) or not re.fullmatch(r'[a-f0-9]{32}',record_id):
        raise ValueError('Mã hồ sơ không hợp lệ.')
    folder=archive_directory(directory)
    folder.mkdir(parents=True, exist_ok=True)
    temporary=folder/(record_id+'.tmp')
    target=folder/(record_id+'.json')
    try:
        temporary.write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding='utf-8')
        os.replace(temporary,target)
    finally:
        if temporary.exists(): temporary.unlink()
    return record

def list_profiles(status=None,directory=None):
    folder=archive_directory(directory)
    records=[]
    if not folder.exists(): return records
    for path in folder.glob('*.json'):
        try:
            record=load_profile(path.stem,directory)
        except (OSError,ValueError,TypeError):
            continue
        if status is None or record['status']==status:
            record['unread']=record['status']=='submitted' and not (folder/(record['id']+'.seen')).exists()
            records.append(record)
    return sorted(records,key=lambda r:r.get('saved_at',''),reverse=True)

def mark_received(record_id,directory=None):
    record=load_profile(record_id,directory)
    if record['status']=='submitted':
        (archive_directory(directory)/(record_id+'.seen')).write_text(datetime.now(timezone.utc).isoformat(),encoding='utf-8')
    return record


def report_state(record):
    analysis=record.get('analysis') or {}
    checks=analysis.get('checks') or {}
    timings=analysis.get('timings') or {}
    identity=record.get('identity') or {}
    return {'consent':checks.get('consent',False),'reviewed':checks.get('information_reviewed',False),
        'document':{'status':'complete' if checks.get('ocr_complete') else 'incomplete',
            'front':'received' if checks.get('ocr_complete') else None,'back':'received' if checks.get('back_received') else None,
            'back_rows':['read'] if checks.get('back_ocr_processed') else [],
            'fields':{'Họ và tên':identity.get('name'),'Ngày sinh':identity.get('date_of_birth'),'Số định danh':identity.get('masked_id')},
            'seconds':timings.get('ocr_seconds')},
        'portrait':{'path':'received','pad_signal':checks.get('passive_pad_signal'),'seconds':timings.get('portrait_seconds')},
        'matching':{'status':'processed','matched':checks.get('face_matched'),'similarity_percent':checks.get('face_similarity_percent'),'seconds':timings.get('matching_seconds')},
        'risk':analysis.get('rules'),'ui_answers':record.get('answers') or []}


def submit_draft(record_id,directory=None):
    record=load_profile(record_id,directory)
    if record['status']=='submitted': return record
    updated=deepcopy(record)
    updated['draft_saved_at']=record.get('saved_at')
    updated['saved_at']=datetime.now(timezone.utc).isoformat()
    updated['status']='submitted'
    updated.pop('unread',None)
    return save_updated_record(updated, directory)

