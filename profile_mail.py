"""Gmail SMTP delivery; app passwords remain only in server memory."""
from datetime import datetime, timezone
from email.message import EmailMessage
import html
import json
import os
import smtplib
import ssl
import uuid
import re
from threading import RLock
from core import DISPLAY_MATCH_THRESHOLD
from profile_archive import archive_directory, load_profile

RECIPIENT='26a4042150@hvnh.edu.vn'
_LOCK=RLock()

_SESSION_SETTINGS={}

def _settings_path(directory=None):
    return archive_directory(directory).parent/'chuvi-mail-settings.json'

def read_settings(directory=None):
    settings=_SESSION_SETTINGS.get(str(_settings_path(directory).resolve()))
    if settings: return dict(settings)
    sender=os.environ.get('CHUVI_MAIL_SENDER','').strip()
    password=os.environ.get('CHUVI_MAIL_APP_PASSWORD','').replace(' ','')
    return {'sender':sender,'password':password} if sender and password else None

def save_settings(sender,password,directory=None):
    sender=(sender or '').strip()
    password=''.join((password or '').split())
    if not sender.lower().endswith(('@gmail.com','@hvnh.edu.vn')) or any(c in sender for c in '\r\n '):
        raise ValueError('Hãy nhập địa chỉ Gmail gửi hợp lệ.')
    if not password:
        old=read_settings(directory)
        if old and old['sender']==sender: return
        raise ValueError('Hãy nhập Mật khẩu ứng dụng Gmail.')
    if len(password)!=16 or not password.isascii() or not password.isalpha():
        raise ValueError('Mật khẩu ứng dụng Gmail gồm 16 chữ cái. Không nhập mật khẩu đăng nhập Gmail.')
    payload={'sender':sender}
    cache_key=str(_settings_path(directory).resolve())
    path=_settings_path(directory)
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix('.tmp')
    temporary.write_text(json.dumps(payload),encoding='utf-8')
    os.replace(temporary,path)
    _SESSION_SETTINGS[cache_key]={'sender':sender,'password':password}

def delivery_status(record_id,directory=None):
    path=archive_directory(directory)/(record_id+'.mail.json')
    try: return json.loads(path.read_text(encoding='utf-8'))
    except (OSError,ValueError): return {'status':'pending','message':'Chưa gửi email'}

def report_message(record):
    ident=record.get('identity') or {}
    analysis=record.get('analysis') or {}
    rules=analysis.get('rules') or {}
    checks=analysis.get('checks') or {}
    answers=record.get('answers') or []
    questions=['Mở rồi giao tài khoản/thẻ','Nhận tiền công để mở tài khoản','Cung cấp mật khẩu, OTP hoặc SIM','Tuyển dụng online/Telegram và làm nhiệm vụ','Làm theo hướng dẫn của người lạ']
    lines=['CHỦVÍ – THÔNG BÁO NHẬN HỒ SƠ MỚI',f"Mã hồ sơ: {record['id']}",f"Thời điểm nộp (UTC): {record.get('saved_at','')}",
        f"Họ và tên: {ident.get('name') or 'Chưa có'}",f"Ngày sinh: {ident.get('date_of_birth') or 'Chưa có'}",f"Số định danh (ẩn bớt): {ident.get('masked_id') or 'Chưa có'}",
        f"Mức cảnh báo: {rules.get('level','Chưa có')}",f"Điểm cảnh báo: {rules.get('score','—')}/12",f"Điểm khuôn mặt (quy đổi): {checks.get('display_similarity_percent','—')}%",'', 'CÂU TRẢ LỜI']
    timings=analysis.get('timings') or {}
    def seconds(value): return f'{value:.2f} giây' if isinstance(value,(int,float)) else 'Chưa có dữ liệu'
    technical=['', 'DỮ LIỆU ĐÃ TIẾP NHẬN VÀ KẾT QUẢ XỬ LÝ',
        'Đồng ý xử lý dữ liệu: '+('Đã xác nhận' if checks.get('consent') else 'Chưa xác nhận'),
        'Ảnh mặt trước: '+('Đã nhận' if checks.get('ocr_complete') else 'Chưa đủ dữ liệu'),
        'Ảnh mặt sau: '+('Đã nhận' if checks.get('back_received') else 'Chưa nhận'),
        'Ảnh chân dung: Đã tiếp nhận ảnh chụp webcam',
        'Câu hỏi cảnh báo: '+str(len(answers))+'/5 câu đã trả lời',
        'Đối chiếu thông tin: '+('Người dùng đã xác nhận' if checks.get('information_reviewed') else 'Chưa xác nhận'),
        'OCR mặt trước: '+('Đủ 3 trường thông tin' if checks.get('ocr_complete') else 'Thông tin chưa đầy đủ'),
        'OCR mặt sau: '+('Đã xử lý' if checks.get('back_ocr_processed') else 'Chưa có kết quả'),
        'Phân tích ảnh chân dung: '+{True:'Chưa phát hiện tín hiệu ảnh giả mạo',False:'Phát hiện tín hiệu ảnh giả mạo'}.get(checks.get('passive_pad_signal'),'Chưa có kết quả'),
        'So khớp khuôn mặt: '+('Đạt điều kiện so khớp' if checks.get('face_matched') else 'Chưa đạt / chưa có kết quả'),
        f'Ngưỡng so khớp: Trên {DISPLAY_MATCH_THRESHOLD:g}% trên thang điểm quy đổi',
        'Thời gian xử lý giấy tờ: '+seconds(timings.get('ocr_seconds')),
        'Thời gian phân tích chân dung: '+seconds(timings.get('portrait_seconds')),
        'Thời gian so khớp: '+seconds(timings.get('matching_seconds'))]
    lines=lines[:-2]+technical+['','PHÂN TÍCH NGUY CƠ BỊ DẪN DỤ']
    weights=(3,2,3,2,2)
    lines += [f'Q{i+1}. {question}: {answers[i] if i<len(answers) else "Chưa có"} – {weights[i] if i<len(answers) and answers[i]=="Có" else 0} điểm' for i,question in enumerate(questions)]
    lines += ['', 'LÝ DO CẢNH BÁO']+(rules.get('reasons') or ['Không có câu trả lời Có trong năm tình huống.'])
    message=EmailMessage()
    message['To']=RECIPIENT
    message['Subject']='[ChủVí] Hồ sơ mới – '+record['id'][:8].upper()
    message['Message-ID']='<chuvi-'+record['id']+'@local.chuvi>'
    message.set_content('\n'.join(lines))
    message.add_alternative('<html><body><h2>ChủVí – Báo cáo thu thập và phân tích hồ sơ</h2>'+''.join('<p>'+html.escape(line)+'</p>' for line in lines)+'</body></html>',subtype='html')
    message.add_attachment(json.dumps(record,ensure_ascii=False,indent=2).encode('utf-8'),maintype='application',subtype='json',filename='ChuVi_'+record['id'][:8]+'.json')
    return message

def _send(message,settings):
    message['From']=settings['sender']
    with smtplib.SMTP_SSL('smtp.gmail.com',465,timeout=20,context=ssl.create_default_context()) as client:
        client.login(settings['sender'],settings['password'])
        rejected=client.send_message(message)
        if rejected: raise smtplib.SMTPException('Recipient rejected')

def notify_submission(record_id,directory=None,force=False):
    with _LOCK:
        record=load_profile(record_id,directory)
        if record['status']!='submitted': raise ValueError('Chỉ gửi email cho hồ sơ đã nộp.')
        previous=delivery_status(record_id,directory)
        if previous.get('status')=='sent' and not force: return previous
        settings=read_settings(directory)
        if not settings:
            result={'status':'failed','message':'Chưa gửi được email: máy chủ chưa được cấp quyền gửi thư. Hồ sơ đã lưu; có thể thử gửi lại sau.'}
        else:
            try:
                _send(report_message(record),settings)
                result={'status':'sent','message':'Đã gửi hồ sơ tới '+RECIPIENT,'sent_at':datetime.now(timezone.utc).isoformat()}
            except smtplib.SMTPAuthenticationError:
                result={'status':'failed','message':'Gmail từ chối đăng nhập. Hãy kiểm tra địa chỉ gửi và Mật khẩu ứng dụng.'}
            except (OSError,smtplib.SMTPException):
                result={'status':'failed','message':'Chưa gửi được email. Hồ sơ đã lưu; có thể thử gửi lại trong Quản lý hồ sơ.'}
        path=archive_directory(directory)/(record_id+'.mail.json')
        temporary=path.with_suffix('.tmp')
        temporary.write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8')
        os.replace(temporary,path)
        return result

def send_test(directory=None):
    settings=read_settings(directory)
    if not settings: raise ValueError('Hãy lưu cấu hình Gmail trước.')
    message=EmailMessage();message['To']=RECIPIENT;message['Subject']='[ChủVí] Kiểm tra thông báo email'
    message.set_content('ChủVí đã kết nối tài khoản gửi. Hồ sơ nộp mới sẽ được gửi tới địa chỉ này.')
    try: _send(message,settings)
    except smtplib.SMTPAuthenticationError: raise ValueError('Gmail từ chối đăng nhập. Kiểm tra Mật khẩu ứng dụng.') from None
    except (OSError,smtplib.SMTPException): raise ValueError('Chưa gửi được email kiểm tra. Kiểm tra kết nối rồi thử lại.') from None


def demo_outbox(directory=None):
    return archive_directory(directory).parent/'chuvi-email-outbox'

def queue_demo_report(record,directory=None):
    folder=demo_outbox(directory);folder.mkdir(parents=True,exist_ok=True)
    request_id=uuid.uuid4().hex
    event={'id':request_id,'record_id':record['id'],'to':RECIPIENT,'status':'queued',
        'requested_at':datetime.now(timezone.utc).isoformat(),'report':record}
    temporary=folder/(request_id+'.tmp')
    temporary.write_text(json.dumps(event,ensure_ascii=False),encoding='utf-8')
    os.replace(temporary,folder/(request_id+'.json'))
    return request_id

def pending_demo_reports(directory=None):
    events=[]
    folder=demo_outbox(directory)
    if not folder.exists(): return events
    for path in folder.glob('*.json'):
        try:
            event=json.loads(path.read_text(encoding='utf-8'))
            if event.get('status')=='queued' and event.get('to')==RECIPIENT and event.get('id')==path.stem and re.fullmatch(r'[a-f0-9]{32}',path.stem):
                events.append(event)
        except (OSError,ValueError,TypeError):continue
    return sorted(events,key=lambda e:e.get('requested_at',''))

def confirm_demo_delivery(request_id,message_id,directory=None):
    if not re.fullmatch(r'[a-f0-9]{32}',request_id) or not message_id:
        raise ValueError('Thiếu xác nhận gửi thư.')
    with _LOCK:
        path=demo_outbox(directory)/(request_id+'.json')
        event=json.loads(path.read_text(encoding='utf-8'))
        if event.get('id')!=request_id or event.get('to')!=RECIPIENT:
            raise ValueError('Yêu cầu gửi không hợp lệ.')
        event.update({'status':'sent','message_id':message_id,'sent_at':datetime.now(timezone.utc).isoformat()})
        temporary=path.with_suffix('.tmp');temporary.write_text(json.dumps(event,ensure_ascii=False),encoding='utf-8');os.replace(temporary,path)
        current=delivery_status(event['record_id'],directory)
        if current.get('request_id')==request_id:
            current.update({'status':'sent','message':'Đã gửi báo cáo tới '+RECIPIENT,'sent_at':event['sent_at'],'message_id':message_id,'channel':'demo_connected_gmail'})
            target=archive_directory(directory)/(event['record_id']+'.mail.json')
            temporary=target.with_suffix('.tmp');temporary.write_text(json.dumps(current,ensure_ascii=False),encoding='utf-8');os.replace(temporary,target)
    return event
