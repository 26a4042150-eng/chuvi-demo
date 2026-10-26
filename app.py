"""ChủVí eKYC 2.0: a gated, session-scoped educational onboarding flow."""
import html
import json
import os
from pathlib import Path
os.environ.setdefault('GRADIO_ANALYTICS_ENABLED','False')
import gradio as gr
import workflow as flow
from session_store import STORE
from profile_archive import save_profile,list_profiles,load_profile,mark_received,report_state,submit_draft
from profile_mail import RECIPIENT,notify_submission,delivery_status,read_settings
from datetime import datetime,timedelta,timezone
from id_document import clean_identifying_marks
from core import YES,NO,UNKNOWN,display_face_score

ROOT=Path(__file__).resolve().parent
TITLE='ChủVí — eKYC và cảnh báo nguy cơ bị dẫn dụ'

def esc(value):
    return html.escape(str(value))

def box(title,text,badge='Đang chờ',kind='pending'):
    return f'<div class="result-card {esc(kind)}"><span class="status-tag">{esc(badge)}</span><h3>{esc(title)}</h3><p>{esc(text)}</p></div>'

def pairs(items):
    return '<div class="kv-grid">'+''.join(f'<div><small>{esc(k)}</small><strong>{esc(v or "Chưa có kết quả")}</strong></div>' for k,v in items)+'</div>'

def document_card(state,show_note=True):
    d=state.get('document')
    if not d:
        return box('Thông tin giấy tờ','Vui lòng ấn “Xử lý giấy tờ” để đọc thông tin và kiểm tra ảnh mặt trước, mặt sau căn cước bạn đã cung cấp.')
    if d['status']=='invalid':
        return box('Ảnh giấy tờ chưa đạt yêu cầu',' '.join(d.get('validation_errors',[])),'Cần chọn lại ảnh','warn')
    if d['status']=='error':
        return box('Chưa đọc được giấy tờ','Lỗi '+d.get('error','Unknown')+'. Hãy kiểm tra ảnh, mô hình và thử lại. Không có dữ liệu thay thế.','Cần thử lại','warn')
    status='Đủ thông tin' if d['status']=='complete' else 'Thiếu thông tin'
    kind='done' if d['status']=='complete' else 'warn'
    back_fields={'Đặc điểm nhận dạng':'Không có',**d.get('back_fields',{})}
    back_fields['Đặc điểm nhận dạng']=clean_identifying_marks(back_fields.get('Đặc điểm nhận dạng','')) or 'Không có'
    items=[(k,d['fields'].get(k)) for k in flow.REQUIRED]+list(back_fields.items())
    notes=' '.join(d.get('notes',[]))
    return ('<div class="result-card '+kind+'"><span class="status-tag">'+esc(status)+'</span><h3>Kết quả đọc giấy tờ</h3>'
            +pairs(items)
            +('<div class="result-note">Chưa xác thực căn cước thật/giả, NFC hoặc dữ liệu dân cư.</div>' if show_note else '')+'</div>')

def portrait_card(state):
    p=state.get('portrait')
    if not p:
        return box('Kiểm tra chân dung','Chụp một ảnh chính diện rõ. Bước này kiểm tra số khuôn mặt và tín hiệu chống ảnh giả mạo.')
    if p['status']=='error':
        return box('Chưa kiểm tra được chân dung','Lỗi '+p.get('error','Unknown')+'. Có thể ảnh không có đúng một khuôn mặt hoặc mô hình chưa sẵn sàng. Hồ sơ sẽ cần kiểm tra thêm.','Chưa có kết quả','warn')
    signal='Chưa thấy tín hiệu giả mạo theo mô hình' if p['pad_signal'] else 'Có tín hiệu ảnh giả mạo theo mô hình'
    return (box(signal,'Đây là kiểm tra ảnh tĩnh thử nghiệm. Kết quả không chứng minh người thật đang hiện diện và có thể sai.',
                'Cần xác minh bổ sung','warn')
            +'<div class="detail-card"><h4>Chi tiết mô hình</h4>'
            +pairs([('Mô hình',p['model']),('Điểm tín hiệu',f"{p['model_score']:.4f}")])
            +'<p><b>MiniFASNet:</b> phân tích ảnh khuôn mặt để tìm dấu hiệu giả mạo, chẳng hạn ảnh chụp lại từ màn hình hoặc ảnh in. DeepFace hỗ trợ phát hiện khuôn mặt và gọi mô hình.</p>'
            +'<p><b>Điểm tín hiệu:</b> điểm đầu ra đi kèm phân loại của mô hình. Cần đọc cùng kết quả phía trên; điểm cao không tự đồng nghĩa ảnh thật. Đây không phải điểm so khớp khuôn mặt hay tỷ lệ xác minh đúng danh tính.</p>'
            +'<p><b>Giới hạn:</b> chỉ phân tích ảnh tĩnh, chưa xác nhận người thật đang hiện diện và chưa được nhóm đánh giá trên tập kiểm thử độc lập.</p></div>')


def matching_card(state):
    m=state.get('matching')
    if not m:
        return box('Đối chiếu khuôn mặt','Chụp chân dung bằng webcam, rồi bấm “So khớp khuôn mặt”. Điểm quy đổi phải trên 70% mới được tiếp tục.')
    if m['status']=='error':
        return box('Chưa so khớp được — hãy thử lại','Lỗi '+m.get('error','Unknown')+'. Chụp lại ảnh rõ, chỉ một khuôn mặt rồi so khớp lại. Chưa thể tiếp tục.','Thử lại','warn')
    passed=flow.matching_passes(m)
    return (box('KHỚP KHUÔN MẶT' if passed else 'CHƯA KHỚP — HÃY THỬ LẠI',
                'Điểm quy đổi đã trên 70%. Bạn có thể chuyển sang kiểm tra quyền chủ động.' if passed else
                'Điểm quy đổi chưa trên 70%. Hãy chụp lại chân dung, chụp chính diện đủ sáng; nếu ảnh trên giấy tờ mờ, quay lại bước giấy tờ. Chưa thể tiếp tục.',
                'Khớp' if passed else 'Thử lại','done' if passed else 'warn')
            +'<div class="detail-card">'+pairs([('Điểm tương đồng (quy đổi)',f'{display_face_score(m["similarity_percent"]):.2f}%'),('Điều kiện khớp','>70,00%'),('Thời gian',f'{m["seconds"]:.2f} giây')])
            +'<p>Điểm quy đổi phục vụ minh họa, không phải xác suất xác minh đúng danh tính.</p>'
            +'</div>')

def summary_card(state):
    d=state.get('document') or {}
    p=state.get('portrait') or {}
    m=state.get('matching') or {}
    risk=state.get('risk') or {}
    fields=d.get('fields') or {}
    answers=state.get('ui_answers') or []
    weights=(3,2,3,2,2)
    labels=('Mở rồi giao tài khoản/thẻ cho người khác',
            'Được hứa trả công để mở tài khoản',
            'Bị yêu cầu cung cấp mật khẩu, OTP hoặc SIM',
            'Tham gia tuyển dụng online/Telegram và làm nhiệm vụ',
            'Mở tài khoản theo hướng dẫn trực tiếp của người lạ')
    level=risk.get('level','Chưa đánh giá')
    tone={'Thấp':'low','Trung bình':'medium','Cao':'high'}.get(level,'medium')
    score=risk.get('score')
    def section(number,title,content):
        return f'<section class="report-section"><h3><span>{number}</span>{esc(title)}</h3>{content}</section>'
    def duration(value):
        return f'{value:.2f} giây' if isinstance(value,(int,float)) else 'Chưa có dữ liệu'
    number=str(fields.get('Số định danh') or '')
    masked='•' * max(0,len(number)-4)+number[-4:] if number else 'Chưa đọc được'
    collected=pairs([
        ('Đồng ý xử lý dữ liệu','Đã xác nhận' if state.get('consent') else 'Chưa xác nhận'),
        ('Ảnh giấy tờ',f"Mặt trước: {'đã nhận' if d.get('front') else 'chưa nhận'} · Mặt sau: {'đã nhận' if d.get('back') else 'chưa nhận'}"),
        ('Ảnh chân dung','Đã tiếp nhận ảnh chụp webcam' if p.get('path') else 'Chưa có ảnh'),
        ('Câu hỏi cảnh báo',f'{sum(a in (YES,NO) for a in answers)}/5 câu đã trả lời'),
        ('Họ và tên',fields.get('Họ và tên') or 'Chưa đọc được'),
        ('Ngày sinh',fields.get('Ngày sinh') or 'Chưa đọc được'),
        ('Số định danh (ẩn bớt)',masked),
        ('Đối chiếu thông tin','Người dùng đã xác nhận' if state.get('reviewed') else 'Chưa xác nhận')])
    face=display_face_score(m.get('similarity_percent'))
    matched=flow.matching_passes(m)
    pad={True:'Chưa phát hiện tín hiệu ảnh giả mạo',False:'Phát hiện tín hiệu ảnh giả mạo'}.get(p.get('pad_signal'),'Chưa có kết quả')
    technical=pairs([
        ('OCR mặt trước','Đủ 3 trường thông tin' if d.get('status')=='complete' else 'Thông tin chưa đầy đủ'),
        ('OCR mặt sau','Đã xử lý' if d.get('back_rows') else 'Chưa có kết quả'),
        ('Phân tích ảnh chân dung',pad),
        ('So khớp khuôn mặt','Đạt điều kiện so khớp' if matched else 'Chưa đạt / chưa có kết quả'),
        ('Điểm tương đồng (quy đổi)',f'{face:.2f}%' if face is not None else 'Chưa có kết quả'),
        ('Ngưỡng so khớp','Trên 70% trên thang điểm quy đổi'),
        ('Thời gian xử lý giấy tờ',duration(d.get('seconds'))),
        ('Thời gian phân tích chân dung / so khớp',duration(p.get('seconds'))+' / '+duration(m.get('seconds')))])
    rows=''
    for i,(label,weight) in enumerate(zip(labels,weights)):
        answer=answers[i] if i<len(answers) and answers[i] in (YES,NO) else 'Chưa trả lời'
        points=str(weight if answer==YES else 0) if answer in (YES,NO) else '—'
        rows+=f'<tr><td>Q{i+1}. {esc(label)}</td><td>{esc(answer)}</td><td>{points}</td></tr>'
    table='<div class="report-table-wrap"><table class="report-table"><thead><tr><th>Dấu hiệu được hỏi</th><th>Trả lời</th><th>Điểm</th></tr></thead><tbody>'+rows+'</tbody></table></div>'
    reasons=risk.get('reasons') or []
    explanation=('<ul>'+''.join('<li>'+esc(r)+'</li>' for r in reasons)+'</ul>') if reasons else '<p>Không có câu trả lời “Có” trong 5 tình huống được hỏi.</p>' if risk else '<p>Chưa đủ dữ liệu để phân tích cảnh báo.</p>'
    rule_note='<p class="report-caption">Câu trả lời “Có” cộng điểm tương ứng 3–2–3–2–2. Mức Thấp: 0 điểm; Trung bình: 2 điểm; Cao: từ 4 điểm hoặc trả lời “Có” ở Q1/Q3.</p>'
    score_text=f'{score}/12' if score is not None else '—'
    header=f'<div class="report-overview {tone}"><div><span class="report-eyebrow">KẾT QUẢ PHÂN TÍCH CHỦVÍ</span><h3>Mức cảnh báo: {esc(level)}</h3></div><div class="report-score"><strong>{score_text}</strong><span>Điểm cảnh báo</span></div></div>'
    return ('<div class="profile-report">'+header
            +section('01','Dữ liệu đã tiếp nhận',collected)
            +section('02','Kết quả xử lý giấy tờ và khuôn mặt',technical)
            +section('03','Phân tích nguy cơ bị dẫn dụ',table+explanation+rule_note)
            +'</div>')


def forward_enabled(state):
    d=state.get('document') or {}
    p=state.get('portrait') or {}
    answers=state.get('ui_answers',[])
    return [bool(state.get('ui_consent',state.get('consent',False))),
            d.get('status')=='complete',
            d.get('status')=='complete' and bool(state.get('ui_review',state.get('reviewed',False))),
            flow.matching_passes(state.get('matching')),
            flow.matching_passes(state.get('matching')) and len(answers)==5 and all(a in (YES,NO) for a in answers)]

def sidebar(state):
    return '<div class="brand">ChủVí<span>ĐỊNH DANH CÓ CHỦ ĐỘNG</span></div><div class="side-caption">QUY TRÌNH eKYC</div>'

def menu_items(state):
    """Opened steps remain accessible until their prerequisites change."""
    current=state['step']
    unlocked=state.get('unlocked_step',current)
    items=[]
    for i,label in enumerate(flow.STEPS):
        status='complete' if i<unlocked else 'current' if i==unlocked else 'locked'
        items.append({'value':f'{i+1}. {label}', 'interactive':i<=unlocked,
                      'variant':'primary' if i==current else 'secondary',
                      'icon':str(ROOT/'assets'/f'step_{status}.png')})
    return items

CSS='''
.archive-head{display:grid;grid-template-columns:44px minmax(140px,1fr) 150px;gap:16px;padding:13px 16px;background:#f4f7fb;border-bottom:1px solid #dfe6ee;color:#607186;font-size:12px;font-weight:600;}.archive-head.drafts{grid-template-columns:44px minmax(140px,1fr) 150px 120px;}.archive-row{display:grid!important;grid-template-columns:44px minmax(140px,1fr) 150px!important;align-items:center!important;gap:16px!important;border-bottom:1px solid #e2e8ef!important;padding:8px 16px!important;}.archive-row.draft-row{grid-template-columns:44px minmax(140px,1fr) 150px 120px!important;}.archive-row>*{min-width:0!important;width:100%!important;}.archive-row .html-container{white-space:nowrap;font-size:13px;color:#526579;}.gradio-container #main .archive-title{background:transparent!important;border:0!important;text-align:left!important;justify-content:flex-start!important;color:#183247!important;font-size:13px!important;font-weight:500!important;padding:8px 0!important;}.gradio-container #main .archive-title:hover{color:#ec253e!important;text-decoration:underline!important;}

.profile-report{color:#183247;}.report-overview{display:flex;justify-content:space-between;align-items:center;gap:18px;padding:22px 24px;border:1px solid #cce6df;border-radius:12px;background:#eff9f5;}.report-overview h3{margin:8px 0 0!important;color:#185c49!important;font-size:22px!important;}.report-eyebrow{font-size:10px;letter-spacing:1px;color:#526c69;}.report-score{text-align:center;min-width:90px;}.report-score strong{display:block;font-size:27px;}.report-score span{font-size:11px;}.report-section{padding:22px 0;border-bottom:1px solid #e2e8ef;}.report-section:last-child{border-bottom:0;}.report-section h3{display:flex;align-items:center;gap:10px;color:#183247!important;font-size:17px!important;margin:0 0 16px!important;}.report-section h3>span{background:#edf2f7;color:#607186;border-radius:7px;padding:6px 8px;font-size:11px;}.profile-report .kv-grid{margin:0;gap:18px 24px;}.profile-report .kv-grid small{color:#64748b;}.profile-report .kv-grid strong{color:#183247;font-size:13px;line-height:1.6;}.report-table-wrap{overflow-x:auto;}.report-table{width:100%;border-collapse:collapse;font-size:12px;}.report-table th{text-align:left;background:#f3f6fa;color:#526579;}.report-table th,.report-table td{padding:12px 10px;border-bottom:1px solid #e2e8ef;line-height:1.6;}.report-table th:nth-child(n+2),.report-table td:nth-child(n+2){text-align:center;white-space:nowrap;}.report-section p,.report-section li{font-size:13px;line-height:1.8;color:#526579;}.report-caption{font-size:11px!important;background:#f5f8fb;padding:12px 14px;border-radius:8px;}.report-advice{padding:16px 18px;border-left:4px solid #299879;background:#f0f9f5;border-radius:8px;}.report-advice p{margin:6px 0 0;}.report-overview.medium,.report-advice.medium{background:#fff8eb;border-color:#e8c477;}.report-overview.high,.report-advice.high{background:#fff1f1;border-color:#e89797;}.report-overview.high h3{color:#a12737!important;}.report-overview.medium h3{color:#8a5c13!important;}

:root {--navy:#071e30;--red:#ec253e;--muted:#607186;--border:#e2e8ef;}
.gradio-container {width:100%!important;max-width:1500px!important;margin:auto!important;background:#f4f7fb!important;font-family:Arial,sans-serif!important;}
footer {display:none!important;} #shell{gap:0!important;align-items:stretch!important;}
#sidebar {background:var(--navy)!important;border-radius:16px 0 0 16px!important;padding:0!important;min-width:245px!important;}
#sidebar .html-container{padding:0!important;} .brand{font-size:32px;font-weight:800;color:white;padding:32px 25px;border-bottom:3px solid var(--red);letter-spacing:-1px;}
#sidebar{gap:0!important;position:relative!important;}
#my-profiles-button{position:absolute!important;top:31px!important;right:17px!important;width:40px!important;min-width:40px!important;height:40px!important;padding:0!important;background:#173346!important;border:1px solid #345064!important;color:white!important;font-size:24px!important;z-index:2;}
#profile-manager{background:white!important;border:0!important;}

.gradio-container #sidebar .step-nav-button{display:flex!important;text-align:left!important;justify-content:space-between!important;border:0!important;border-radius:8px!important;background:transparent!important;color:#adc1d0!important;padding:18px 22px!important;min-height:60px!important;font-size:13px!important;opacity:1!important;}
.gradio-container #sidebar .step-nav-button img{width:28px!important;height:28px!important;order:2;flex-shrink:0;margin-left:12px!important;}
.gradio-container #sidebar .step-nav-button:disabled{color:#647e90!important;}
.gradio-container #sidebar .step-nav-button:enabled{cursor:pointer;}
.gradio-container #sidebar .step-nav-button:enabled:hover{background:#203f52!important;color:#fff!important;}
.gradio-container #sidebar .step-nav-button:focus-visible{outline:2px solid #8ce1cd!important;outline-offset:-4px;}
.gradio-container #sidebar .step-nav-button:disabled{cursor:default;}
.gradio-container #sidebar .step-nav-button.primary{background:#173346!important;color:white!important;border-left:4px solid var(--red)!important;padding-left:18px!important;}
.brand span{display:block;font-size:9px;letter-spacing:1.5px;font-weight:500;margin-top:8px;color:#a7c8d7;}
.side-caption{font-size:10px;letter-spacing:1.5px;color:#82a7ba;padding:28px 24px 12px;}
.step-item{display:flex;gap:12px;align-items:center;color:#9fb5c5;padding:17px 22px;font-size:13px;line-height:1.4;}
.step-item span{border:1px solid #345064;width:28px;height:28px;border-radius:50%;display:grid;place-items:center;flex-shrink:0;font-size:12px;}
.step-item div{color:inherit!important;}.step-item{color:#adc1d0!important;}.step-item.active{color:#fff!important;}
.stage-panel{--block-background-fill:#fff;--background-fill-secondary:#fff;--panel-background-fill:#fff;background:#fff!important;border:none!important;}
.stage-panel>.styler{background:#fff!important;}.result-card details,.result-card details summary{color:#c1ccda!important;}
.step-item.active{background:#173346;color:white;border-left:4px solid var(--red);padding-left:18px;}.step-item.active span{background:var(--red);border-color:var(--red);color:white;}
.step-item.past span{color:#8ce1cd;border-color:#417c79;}.side-foot{color:#91aabb;font-size:11px;padding:32px 25px;line-height:1.7;}
#main{padding:26px 30px!important;background:white;border-radius:0 16px 16px 0!important;}
.topbar{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--border);padding-bottom:18px;margin-bottom:12px;color:#66778a;font-size:12px;}
.topbar b{font-size:16px;color:#102b3d;}.pill{border:1px solid #d8e7e4;background:#f0faf6;padding:7px 11px;border-radius:30px;color:#186659;}
.progress-label{display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#63758b;margin:10px 0;}.progress-label b{color:#183247;font-size:17px;}.progress-track{height:5px;background:#eef1f5;border-radius:10px;margin-bottom:20px;}.progress-track i{display:block;height:5px;background:var(--red);border-radius:10px;}
.result-card{background:#17212d;color:#f3f6fb;padding:24px;border-radius:12px;min-height:290px;box-sizing:border-box;}.result-card h3{color:white!important;font-size:20px!important;margin:16px 0!important;line-height:1.5;}
.result-card p,.result-card li{color:#c1ccda;font-size:13px;line-height:1.8;}.status-tag{display:inline-block;background:#334458;border-radius:24px;padding:6px 11px;font-size:11px;color:#deebf6;}.done .status-tag{background:#164f44;color:#b3f4d3;}.warn .status-tag{background:#62451e;color:#ffe2ac;}
.kv-grid{display:grid;grid-template-columns:1fr 1fr;gap:16px 24px;margin:18px 0;}.kv-grid small{display:block;font-size:11px;color:#92a3b8;margin-bottom:7px;}.kv-grid strong{display:block;font-size:14px;color:#f2f6fc;overflow-wrap:anywhere;}.result-note{font-size:12px;color:#ffdfb4;border-top:1px solid #374557;margin-top:20px;padding-top:16px;line-height:1.7;}
.detail-card{padding:18px 22px;border:1px solid #dde4ec;border-radius:12px;margin-top:12px;}.detail-card .kv-grid small{color:#66768a;}.detail-card .kv-grid strong{color:#1c3449;}.detail-card p,.detail-card details{font-size:12px;color:#64748b;line-height:1.7;}
.result-card details{font-size:12px;color:#c1ccda;line-height:1.7;}.result-card summary{cursor:pointer;}
.notice{padding:12px 16px;border:1px solid #f0d2ab;border-radius:9px;color:#8b4e13;background:#fffbf2;font-size:13px;line-height:1.6;}
.gradio-container button.primary{background:var(--red)!important;border-color:var(--red)!important;color:white!important;}.helpbox{font-size:12px;line-height:1.8;color:#607186;background:#f5f8fb;padding:15px 18px;border-radius:10px;}
.gradio-container #main button{border-radius:8px!important;}
#new-profile-button{font-size:25px!important;font-weight:600!important;height:40px!important;min-height:40px!important;padding:0 12px!important;}
#new-profile-prompt{position:fixed!important;top:50%!important;left:50%!important;transform:translate(-50%,-50%)!important;width:min(560px,calc(100vw - 32px))!important;max-width:560px!important;max-height:calc(100dvh - 40px)!important;overflow:visible!important;z-index:10000!important;border:0!important;border-radius:16px!important;background:white!important;box-shadow:0 18px 70px #071e3055!important;padding:24px!important;box-sizing:border-box!important;isolation:isolate;}
#new-profile-prompt::before{content:"";position:fixed;inset:-100vh -100vw;background:rgba(7,22,35,.55);z-index:-2;}
#new-profile-prompt::after{content:"";position:absolute;inset:0;background:white;border-radius:16px;z-index:-1;}
#new-profile-prompt>.styler{background:white!important;border:0!important;padding:0!important;overflow:auto!important;max-height:calc(100dvh - 88px)!important;}
#new-profile-prompt .block,#new-profile-prompt .form{background:white!important;border:0!important;}
#new-profile-prompt h3{color:#183247!important;font-size:20px!important;margin:0 28px 12px 0!important;}
#new-profile-prompt p{white-space:normal!important;overflow-wrap:anywhere;line-height:1.7!important;color:#607186!important;font-size:14px!important;}
#new-profile-prompt button{min-width:110px!important;}
#new-profile-prompt #close-profile-prompt{position:absolute!important;right:4px!important;top:0!important;width:28px!important;min-width:28px!important;height:28px!important;padding:0!important;border:0!important;background:white!important;font-size:24px!important;color:#607186!important;}

button:disabled{opacity:0.45!important;cursor:not-allowed!important;pointer-events:none!important;}
@media(max-width:800px){#sidebar{border-radius:12px!important;min-width:100%!important;}.brand{padding:18px 22px;}.side-caption,.side-foot{display:none;}.step-item{display:inline-flex;padding:8px 10px;font-size:11px;}.step-item.active{padding-left:10px;}.step-item span{width:22px;height:22px;}#main{padding:18px!important;}.kv-grid{grid-template-columns:1fr;}.topbar{gap:12px;}}
'''

def build_app():
    with gr.Blocks(title=TITLE,delete_cache=(600,600)) as app:
        session=gr.State(flow.fresh_session,time_to_live=8*60*60)
        browser_token=gr.BrowserState(None,storage_key='chuvi-session-token-v1')
        with gr.Row(elem_id='shell'):
            with gr.Column(scale=1,min_width=245,elem_id='sidebar'):
                nav=gr.HTML(sidebar(flow.fresh_session()))
                my_profiles=gr.Button('▤',elem_id='my-profiles-button',scale=0,min_width=40)
                nav_buttons=[gr.Button(**item,elem_classes=['step-nav-button'],elem_id=f'step-nav-{i+1}')
                             for i,item in enumerate(menu_items(flow.fresh_session()))]
            with gr.Column(scale=4,min_width=540,elem_id='main'):
                gr.HTML('<div class="topbar"><b>ChủVí / Định danh trực tuyến</b></div>')
                progress=gr.HTML()
                notice=gr.HTML()
                panels=[]
                with gr.Group(visible=True,elem_classes=["stage-panel"]) as p0:
                    gr.Markdown('## Bắt đầu định danh cùng ChủVí\nChủVí hướng dẫn bạn thực hiện các bước định danh điện tử, đồng thời nhận biết nguy cơ bị dẫn dụ mở hoặc giao tài khoản cho người khác. Hãy tự thực hiện và luôn giữ quyền kiểm soát thông tin của mình.')
                    gr.HTML('<div class="helpbox"><b>6 bước thực hiện</b><br>Đồng ý → Cung cấp giấy tờ → Đối chiếu thông tin → Chân dung & so khớp → Trả lời câu hỏi ChủVí → Xem kết quả.</div>')
                    gr.Markdown('**Trước khi tiếp tục:** Hãy chuẩn bị ảnh giấy tờ và chân dung rõ nét, chỉ sử dụng ảnh bạn có quyền sử dụng. Ảnh được xử lý trên máy và có thể được lưu tạm trong quá trình sử dụng.\n\n**Phạm vi trải nghiệm:** Đây là bản minh họa, chưa xác thực giấy tờ thật/giả, đối chiếu dữ liệu dân cư hay xác nhận người thật đang hiện diện. Kết quả chưa phải phê duyệt mở tài khoản ngân hàng.')
                    consent=gr.Checkbox(label='Tôi có quyền sử dụng ảnh và đồng ý xử lý cục bộ cho bài thực hành.',value=False)
                    start=gr.Button('Bắt đầu định danh',variant='primary',interactive=False)
                    with gr.Accordion('Bạn cần hỗ trợ ngay?',open=False):
                        gr.Markdown('Bạn có thể dừng ở bất kỳ bước nào. Không giao OTP/mật khẩu cho người khác. Liên hệ ngân hàng bằng ứng dụng, website hoặc số điện thoại chính thức bạn tự kiểm tra. Khi chọn Nộp hồ sơ, báo cáo ở bước 6 sẽ được lưu trên máy và gửi tới 26a4042150@hvnh.edu.vn khi máy chủ đã được cấp quyền gửi email. Lưu nháp chỉ lưu trên máy.')
                panels.append(p0)
                with gr.Group(visible=False,elem_classes=["stage-panel"]) as p1:
                    gr.Markdown('## Ảnh giấy tờ tùy thân\nChọn mặt trước và mặt sau CCCD/căn cước.  Vui lòng chụp sát thẻ, đủ bốn góc và tránh lóa.')
                    with gr.Row():
                        with gr.Column(scale=1):
                            with gr.Row():
                                front=gr.Image(type='filepath',label='Mặt trước',sources=['upload'],height=220)
                                back=gr.Image(type='filepath',label='Mặt sau',sources=['upload'],height=220)
                            sample_docs=gr.Button('Thử phiếu không phải căn cước (sẽ báo lỗi)')
                            rotation=gr.State(0)
                            autocrop=gr.State(True)
                            thorough=gr.State(False)
                            with gr.Accordion('Ảnh sau khi xử lý',open=False) as preview_section:
                                preview=gr.Gallery(label='Mặt trước và mặt sau sau khi xử lý',columns=2,rows=1,height=260,object_fit='contain',interactive=False)
                        with gr.Column(scale=1):
                            doc_result=gr.HTML(document_card(flow.fresh_session()))
                            process_doc=gr.Button('Xử lý giấy tờ',variant='primary',visible=False)
                    with gr.Row():
                        back1=gr.Button('Quay lại')
                        next1=gr.Button('Đối chiếu thông tin →',variant='primary',interactive=False)
                panels.append(p1)
                with gr.Group(visible=False,elem_classes=["stage-panel"]) as p2:
                    gr.Markdown('## Đối chiếu thông tin trên giấy tờ\nSo sánh từng trường với ảnh gốc. OCR đọc được không có nghĩa giấy tờ là thật.')
                    review_result=gr.HTML()
                    review=gr.Checkbox(label='Tôi đã đối chiếu họ tên, ngày sinh và số định danh với ảnh gốc; thông tin đang đúng.',value=False)
                    with gr.Row():
                        back2=gr.Button('Thông tin sai / chụp lại')
                        next2=gr.Button('Xác nhận & chụp chân dung →',variant='primary',interactive=False)
                panels.append(p2)
                with gr.Group(visible=False,elem_classes=["stage-panel"]) as p3:
                    gr.Markdown('## Chân dung & so khớp khuôn mặt\nChụp bằng webcam, nhìn chính diện, đủ sáng và chỉ có một người. Sau đó bấm “So khớp khuôn mặt” để đối chiếu với ảnh trên căn cước.')
                    with gr.Row():
                        with gr.Column():
                            selfie=gr.Image(type='filepath',sources=['webcam'],label='Chụp chân dung bằng webcam',height=310)
                        with gr.Column():
                            match_result=gr.HTML(matching_card(flow.fresh_session()))
                            process_match=gr.Button('So khớp khuôn mặt',variant='primary')
                    with gr.Row():
                        back3=gr.Button('Quay lại thông tin')
                        next4=gr.Button('Kiểm tra quyền chủ động →',variant='primary',interactive=False)
                panels.append(p3)
                with gr.Group(visible=False,elem_classes=["stage-panel"]) as p5:
                    gr.Markdown('## ChủVí · Bạn có đang tự quyết định?')
                    with gr.Row():
                        with gr.Column(scale=3):
                            choices=[NO,YES]
                            q1=gr.Radio(choices,value=None,label='Q1. Có ai đề nghị bạn mở tài khoản rồi đưa tài khoản/thẻ cho họ dùng không?')
                            q2=gr.Radio(choices,value=None,label='Q2. Bạn có được hứa trả tiền (công) chỉ vì mở tài khoản không?')
                            q3=gr.Radio(choices,value=None,label='Q3. Có ai yêu cầu bạn gửi mật khẩu, mã OTP hoặc SIM đăng ký ngân hàng không?')
                            q4=gr.Radio(choices,value=None,label='Q4. Bạn được giới thiệu qua nhóm tuyển dụng online/Telegram và đang làm “nhiệm vụ”?')
                            q5=gr.Radio(choices,value=None,label='Q5. Bạn có đang mở tài khoản theo hướng dẫn trực tiếp của người khác (người lạ ngồi cạnh/qua video call)?')
                            with gr.Row():
                                normal=gr.Button('Minh họa: tự sử dụng',size='sm')
                                induced=gr.Button('Minh họa: giao tài khoản',size='sm')
                        with gr.Column(scale=2):
                            gr.HTML('<div class="result-card warn"><span class="status-tag">Cảnh báo ChủVí</span><h3>Nhắc nhở và lưu ý</h3><ul><li>Không mở hộ, cho thuê hoặc giao tài khoản cho người khác.</li><li>Không chia sẻ mật khẩu, mã OTP hoặc SIM đăng ký ngân hàng.</li><li>Cảnh giác với lời hứa trả công chỉ để mở tài khoản.</li><li>Nếu bị thúc ép hoặc có dấu hiệu bất thường, hãy tạm dừng và liên hệ ngân hàng qua kênh chính thức.</li></ul></div>')
                    with gr.Row():
                        back5=gr.Button('Quay lại so khớp')
                        finish=gr.Button('Tổng hợp hồ sơ →',variant='primary',interactive=False)
                panels.append(p5)
                with gr.Group(visible=False,elem_classes=["stage-panel"]) as p6:
                    gr.Markdown('## Báo cáo thu thập và phân tích hồ sơ')
                    summary=gr.HTML()
                    report=gr.Code(language='json',label='Báo cáo trạng thái',visible=False)
                    with gr.Row():
                        back6=gr.Button('Xem lại cảnh báo')
                        submit=gr.Button('Nộp hồ sơ',variant='primary')
                        restart=gr.Button('＋',scale=0,min_width=48,elem_id='new-profile-button')
                    submission_notice=gr.HTML()
                    with gr.Group(visible=False,elem_id='new-profile-prompt') as new_profile_prompt:
                        gr.Markdown('### Bạn muốn xử lý hồ sơ hiện tại thế nào?\nHồ sơ này chưa được nộp. Chọn nộp hồ sơ, lưu nháp hoặc không lưu trước khi bắt đầu hồ sơ mới. Sau khi chọn, dữ liệu các bước sẽ được xóa và quay về bước 1.')
                        cancel_new=gr.Button('×',elem_id='close-profile-prompt',scale=0,min_width=28)
                        with gr.Row():
                            submit_new=gr.Button('Nộp hồ sơ',variant='primary')
                            save_new=gr.Button('Lưu nháp')
                            discard_new=gr.Button('Không lưu')
                panels.append(p6)
                with gr.Group(visible=False,elem_id='profile-manager',elem_classes=['stage-panel']) as manager:
                    with gr.Row():
                        gr.Markdown('## Quản lý hồ sơ của tôi')
                        close_manager=gr.Button('Quay lại định danh',scale=0,min_width=170)
                    submitted_records=gr.State([])
                    draft_records=gr.State([])
                    selected_record=gr.State(None)
                    with gr.Tabs() as archive_tabs:
                        with gr.Tab('Các hồ sơ đã nộp',id='submitted'):
                            @gr.render(inputs=submitted_records)
                            def render_submitted(records):
                                gr.HTML('<div class="archive-head"><span>STT</span><span>Nội dung</span><span>Ngày nộp</span></div>')
                                if not records: gr.Markdown('Chưa có hồ sơ đã nộp.')
                                for index,record in enumerate(records,1):
                                    with gr.Row(elem_classes=['archive-row']):
                                        gr.HTML(str(index),scale=1,min_width=44)
                                        view=gr.Button(brief_record(record),scale=6,min_width=150,elem_classes=['archive-title'])
                                        gr.HTML(esc(local_time(record.get('saved_at'))),scale=3,min_width=140)
                                    view.click(lambda record_id=record['id']:record_id,outputs=selected_record,**event_options)
                        with gr.Tab('Hồ sơ nháp',id='drafts'):
                            @gr.render(inputs=draft_records)
                            def render_drafts(records):
                                gr.HTML('<div class="archive-head drafts"><span>STT</span><span>Nội dung</span><span>Ngày lưu</span><span></span></div>')
                                if not records: gr.Markdown('Chưa có hồ sơ nháp.')
                                for index,record in enumerate(records,1):
                                    with gr.Row(elem_classes=['archive-row','draft-row']):
                                        gr.HTML(str(index),scale=1,min_width=44)
                                        view=gr.Button(brief_record(record),scale=6,min_width=150,elem_classes=['archive-title'])
                                        gr.HTML(esc(local_time(record.get('saved_at'))),scale=3,min_width=140)
                                        submit_saved=gr.Button('Nộp hồ sơ',variant='primary',scale=2,min_width=120)
                                    view.click(lambda record_id=record['id']:record_id,outputs=selected_record,**event_options)
                                    submit_saved.click(lambda record_id=record['id']:submit_archived(record_id),outputs=archive_outputs+[archive_tabs],**event_options)
                    gr.Markdown('Email nhận hồ sơ: **'+RECIPIENT+'**')
                    archive_detail=gr.HTML()
                    archive_download=gr.DownloadButton('Tải báo cáo',visible=False)
                    resend_email=gr.Button('Gửi lại email',variant='primary',visible=False)
        common=[session,nav,progress,notice]+panels+[doc_result,review_result,match_result,summary,report,start,next1,next2,next4,finish,process_doc]+nav_buttons+[manager,submit,new_profile_prompt,submission_notice]
        def draw(s,message='',confirm_new=False):
            STORE.save(s)
            step=s['step']
            bar=f'<div class="progress-label"><b>{step+1:02d} · {esc(flow.STEPS[step])}</b><span>Bước {step+1} / 6</span></div><div class="progress-track"><i style="width:{(step+1)/6*100:.2f}%"></i></div>'
            warning=f'<div class="notice">{esc(message)}</div>' if message else ''
            return [s,sidebar(s),gr.update(value=bar,visible=True),warning]+[gr.update(visible=i==step) for i in range(6)]+[
                document_card(s),document_card(s,show_note=False),matching_card(s),summary_card(s),
                json.dumps(flow.public_report(s),ensure_ascii=False,indent=2) if step==5 else '',
                *[gr.update(interactive=enabled) for enabled in forward_enabled(s)],gr.update(visible=bool(s.get('ui_docs_ready')))]+[gr.update(**item) for item in menu_items(s)]+[gr.update(visible=False),gr.update(value='Đã nộp hồ sơ' if s.get('submission') else 'Nộp hồ sơ',interactive=not bool(s.get('submission')) and s.get('step')==5 and bool(s.get('risk'))),gr.update(visible=confirm_new),'<div class="helpbox">Đã lưu hồ sơ. '+esc((s.get('mail_delivery') or {}).get('message','Xem trạng thái email trong Quản lý hồ sơ của tôi.'))+' Bạn có thể bấm ＋ để bắt đầu hồ sơ mới.</div>' if s.get('submission') else '']
        def action(method):
            def callback(s,*args):
                try:
                    return draw(method(s,*args))
                except flow.FlowError as exc:
                    return draw(s,str(exc))
            return callback
        event_options={'concurrency_id':'ekyc','concurrency_limit':1}
        start.click(action(flow.accept_consent),[session,consent],common,**event_options)
        def run_documents(s,*args):
            try:
                changed,image=flow.process_documents(s,*args)
                STORE.save(changed,image)
                return draw(changed)+[image]
            except flow.FlowError as exc:
                return draw(s,str(exc))+[None]
        process_doc.click(run_documents,[session,front,back,rotation,autocrop,thorough],common+[preview],**event_options)
        next1.click(action(flow.open_review),session,common,**event_options)
        next2.click(action(flow.confirm_review),[session,review],common,**event_options)
        process_match.click(action(flow.process_identity),[session,selfie],common,**event_options)
        next4.click(action(flow.open_risk),session,common,**event_options)
        finish.click(action(flow.finish_risk),[session,q1,q2,q3,q4,q5],common,**event_options)
        for button,destination in [(back1,0),(back2,1),(back3,2),(back5,3),(back6,4)]:
            button.click(action(lambda s,target=destination:flow.back_to(s,target)),session,common,**event_options)
        for destination,button in enumerate(nav_buttons):
            button.click(action(lambda s,target=destination:flow.back_to(s,target)),session,common,**event_options)
        def changed_doc(s,angle,crop,contrast,front_path,back_path):
            show_preview=bool(angle or crop or contrast)
            updated=flow.invalidate(s,1)
            updated['ui_review']=False
            updated['ui_docs_ready']=bool(front_path and back_path)
            updated['ui_front']=front_path
            updated['ui_back']=back_path
            return draw(updated,'Ảnh hoặc cách xử lý giấy tờ đã đổi. Hãy xử lý lại; kết quả các bước sau đã được xóa.')+[None,False,gr.update(visible=show_preview,open=False)]
        for component in (front,back):
            component.input(changed_doc,[session,rotation,autocrop,thorough,front,back],common+[preview,review,preview_section],**event_options)
        def changed_selfie(s,path):
            updated=flow.invalidate(s,3)
            updated['ui_selfie']=path
            return draw(updated,'Ảnh chân dung đã đổi. Hãy kiểm tra lại chân dung và so khớp.')
        selfie.input(changed_selfie,[session,selfie],common,**event_options)
        def changed_review(s,checked):
            updated=flow.invalidate(s,2)
            updated['ui_review']=bool(checked)
            return draw(updated)
        review.input(changed_review,[session,review],common,**event_options)
        def changed_answers(s,*answers):
            updated=flow.invalidate(s,4)
            updated['ui_answers']=list(answers)
            return draw(updated)
        for answer in (q1,q2,q3,q4,q5):
            answer.input(changed_answers,[session,q1,q2,q3,q4,q5],common,**event_options)
        def changed_consent(s,checked):
            updated=flow.fresh_session()
            updated['ui_consent']=bool(checked)
            updated['browser_token']=s.get('browser_token')
            return draw(updated)
        consent.input(changed_consent,[session,consent],common,**event_options)
        sample_docs.click(lambda:(str(ROOT/'samples/front_ekyc_demo.png'),str(ROOT/'samples/back_ekyc_demo.png')),
                          outputs=[front,back],**event_options).then(changed_doc,[session,rotation,autocrop,thorough,front,back],common+[preview,review,preview_section],**event_options)
        normal.click(lambda:[NO,NO,NO,NO,NO],outputs=[q1,q2,q3,q4,q5],**event_options).then(changed_answers,[session,q1,q2,q3,q4,q5],common,**event_options)
        induced.click(lambda:[YES,YES,YES,NO,YES],outputs=[q1,q2,q3,q4,q5],**event_options).then(changed_answers,[session,q1,q2,q3,q4,q5],common,**event_options)
        def reset(s):
            fresh=flow.fresh_session()
            fresh['browser_token']=s.get('browser_token')
            return draw(fresh)+[None,None,None,False,False,None,None,None,None,None,0,True,False,None]
        reset_outputs=common+[front,back,selfie,consent,review,q1,q2,q3,q4,q5,rotation,autocrop,thorough,preview]
        def request_new(s):
            if s.get('submission'):
                return reset(s)
            return draw(s,confirm_new=True)+[gr.skip() for _ in range(14)]
        def save_and_new(s):
            try:
                save_profile(s,'draft')
            except (OSError,flow.FlowError) as exc:
                gr.Warning('Chưa lưu được bản nháp. Dữ liệu vẫn được giữ để bạn thử lại.')
                return draw(s,confirm_new=True)+[gr.skip() for _ in range(14)]
            gr.Info('Đã lưu bản nháp. Mở Quản lý hồ sơ của tôi để xem lại.')
            return reset(s)
        def deliver_profile(s):
            if not read_settings():
                raise flow.FlowError('Chưa được cấp quyền gửi email. Hồ sơ chưa được nộp; dữ liệu vẫn được giữ.')
            updated=save_profile(s,'submitted')
            delivery=notify_submission(updated['submission']['id'])
            updated['mail_delivery']=delivery
            if delivery['status']=='sent':
                gr.Info('Đã gửi báo cáo hồ sơ tới '+RECIPIENT)
            elif delivery['status']=='queued':
                gr.Info(delivery['message'])
            else:
                gr.Warning(delivery['message'])
            return updated
        def submit_and_new(s):
            try:
                deliver_profile(s)
            except (OSError,flow.FlowError):
                gr.Warning('Chưa nộp được hồ sơ. Dữ liệu vẫn được giữ để bạn thử lại.')
                return draw(s,confirm_new=True)+[gr.skip() for _ in range(14)]
            return reset(s)
        def submit_profile(s):
            try:
                return draw(deliver_profile(s))
            except (OSError,flow.FlowError) as exc:
                return draw(s,str(exc) if isinstance(exc,flow.FlowError) else 'Chưa nộp được hồ sơ. Dữ liệu vẫn được giữ để bạn thử lại.')
        submit.click(submit_profile,inputs=session,outputs=common,**event_options)
        restart.click(request_new,inputs=session,outputs=reset_outputs,**event_options)
        submit_new.click(submit_and_new,inputs=session,outputs=reset_outputs,**event_options)
        save_new.click(save_and_new,inputs=session,outputs=reset_outputs,**event_options)
        discard_new.click(reset,inputs=session,outputs=reset_outputs,**event_options)
        cancel_new.click(lambda s:draw(s),inputs=session,outputs=common,**event_options)
        def local_time(value):
            try: return datetime.fromisoformat(value).astimezone(timezone(timedelta(hours=7))).strftime('%d/%m/%Y %H:%M')
            except (ValueError,TypeError): return value or ''
        def brief_record(record):
            name=str((record.get('identity') or {}).get('name') or '').strip()
            return 'Hồ sơ '+name if name else 'Hồ sơ '+record['id'][:8].upper()
        def archive_list():
            records=list_profiles()
            return [r for r in records if r['status']=='submitted'],[r for r in records if r['status']=='draft'],'',gr.update(visible=False),None,gr.update(visible=False)
        archive_outputs=[submitted_records,draft_records,archive_detail,archive_download,selected_record,resend_email]
        def open_archive(s):
            values=draw(s)
            for i in range(4,10): values[i]=gr.update(visible=False)
            values[2]=gr.update(visible=False)
            values[len(common)-4]=gr.update(visible=True)
            return values+list(archive_list())
        my_profiles.click(open_archive,inputs=session,outputs=common+archive_outputs,**event_options)
        close_manager.click(lambda s:draw(s),inputs=session,outputs=common,**event_options)
        def view_archive(record_id):
            if not record_id: return '',gr.update(visible=False),gr.update(visible=False)
            try:
                record=mark_received(record_id)
                from profile_archive import archive_directory
                path=str(archive_directory()/(record_id+'.json'))
                delivery=delivery_status(record_id) if record['status']=='submitted' else None
                status='<div class="helpbox">'+esc(delivery['message'])+'</div>' if delivery else ''
                return status+summary_card(report_state(record)),gr.update(value=path,visible=True),gr.update(visible=bool(delivery and delivery['status']!='sent'))
            except (OSError,ValueError,KeyError,TypeError):
                return '<div class="notice">Không đọc được hồ sơ.</div>',gr.update(visible=False),gr.update(visible=False)
        selected_record.change(view_archive,inputs=selected_record,outputs=[archive_detail,archive_download,resend_email],**event_options)
        def retry_delivery(record_id):
            if record_id:
                delivery=notify_submission(record_id)
                if delivery['status']=='sent': gr.Info(delivery['message'])
                elif delivery['status']=='queued': gr.Info(delivery['message'])
                else: gr.Warning(delivery['message'])
            return view_archive(record_id)
        resend_email.click(retry_delivery,inputs=selected_record,outputs=[archive_detail,archive_download,resend_email],**event_options)
        def submit_archived(record_id):
            try:
                if not read_settings():
                    gr.Warning('Chưa được cấp quyền gửi email. Hồ sơ vẫn ở bản nháp, chưa gửi thư.')
                    return list(archive_list())+[gr.update(selected='drafts')]
                existing=load_profile(record_id)
                record=submit_draft(record_id)
                delivery=notify_submission(record['id'],force=existing['status']=='submitted')
                if delivery['status']=='sent': gr.Info('Đã nộp và gửi email hồ sơ.')
                elif delivery['status']=='queued': gr.Info(delivery['message'])
                else: gr.Warning('Đã nộp hồ sơ. '+delivery['message'])
            except (OSError,ValueError):
                gr.Warning('Chưa nộp được hồ sơ. Bản nháp vẫn được giữ.')
            return list(archive_list())+[gr.update(selected='submitted')]
        def restore_session(token):
            saved,images=STORE.restore(token)
            doc=saved.get('document') or {}
            portrait=saved.get('portrait') or {}
            answers=saved.get('ui_answers',[None]*5)
            return draw(saved)+[saved['browser_token'],saved.get('ui_front',doc.get('front')),
                saved.get('ui_back',doc.get('back')),saved.get('ui_selfie',portrait.get('path')),
                bool(saved.get('ui_consent',saved.get('consent'))),
                bool(saved.get('ui_review',saved.get('reviewed')))]+answers+[images]
        app.load(fn=None,inputs=None,outputs=None,js="""() => {
            const archiveButton=document.getElementById('my-profiles-button');
            if(archiveButton){archiveButton.setAttribute('aria-label','Quản lý hồ sơ của tôi');archiveButton.title='Quản lý hồ sơ của tôi';}
            let opened=false, previous=null, oldOverflow='';
            const dialog=()=>document.getElementById('new-profile-prompt');
            const visible=()=>{const d=dialog();return !!d && d.getClientRects().length>0 && getComputedStyle(d).display!=='none';};
            const buttons=()=>Array.from(dialog()?.querySelectorAll('button')||[]).filter(b=>!b.disabled && b.getClientRects().length);
            const sync=()=>{
                const d=dialog();
                if(!d){if(opened){opened=false;document.body.style.overflow=oldOverflow;if(previous?.isConnected)previous.focus();}return;}
                if(!d.dataset.modalReady){
                    d.dataset.modalReady='true';
                    d.setAttribute('role','dialog');d.setAttribute('aria-modal','true');
                    d.setAttribute('aria-label','Xử lý hồ sơ trước khi bắt đầu mới');
                }
                const now=visible();
                if(now&&!opened&&buttons().length){
                    previous=document.activeElement;oldOverflow=document.body.style.overflow;
                    document.body.style.overflow='hidden';opened=true;
                    requestAnimationFrame(()=>buttons().find(b=>b.textContent.trim()==='Nộp hồ sơ')?.focus());
                }
                if(!now&&opened){opened=false;document.body.style.overflow=oldOverflow;if(previous?.isConnected)previous.focus();}
            };
            new MutationObserver(sync).observe(document.body,{subtree:true,attributes:true,attributeFilter:['class','style'],childList:true});
            document.addEventListener('keydown',e=>{
                if(!visible()) return;
                if(e.key==='Escape'){e.preventDefault();document.getElementById('close-profile-prompt')?.click();}
                if(e.key==='Tab'){
                    const list=buttons(),first=list[0],last=list[list.length-1];
                    if(e.shiftKey&&(document.activeElement===first||!dialog().contains(document.activeElement))){e.preventDefault();last?.focus();}
                    else if(!e.shiftKey&&(document.activeElement===last||!dialog().contains(document.activeElement))){e.preventDefault();first?.focus();}
                }
            });
            sync();
        }""")
        app.load(restore_session,inputs=browser_token,
                 outputs=common+[browser_token,front,back,selfie,consent,review,q1,q2,q3,q4,q5,preview],**event_options)
    return app

if __name__=='__main__':
    from engines import warmup_ocr
    print('Đang chuẩn bị OCR. Chờ thông báo địa chỉ web trước khi sử dụng...',flush=True)
    warmup_ocr()
    build_app().queue().launch(server_name='127.0.0.1',server_port=int(os.environ.get('CHUVI_PORT','7860')),inbrowser=True,share=False,css=CSS)

