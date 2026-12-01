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
from core import YES,NO,UNKNOWN,display_face_score,DISPLAY_MATCH_THRESHOLD
import staff_portal as sp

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


def process_identity_and_advance(state,selfie):
    """Run portrait/face checks and automatically advance to step 5 (index 4) when matched."""
    updated=flow.process_identity(state,selfie)
    if flow.matching_passes(updated.get('matching')):
        return flow.open_risk(updated)
    return updated

def matching_card(state):
    m=state.get('matching')
    if not m:
        return box('Đối chiếu khuôn mặt',f'Chụp chân dung bằng webcam, rồi bấm “So khớp khuôn mặt”. Điểm quy đổi phải trên {DISPLAY_MATCH_THRESHOLD:g}% mới được tiếp tục.')
    if m['status']=='error':
        p=state.get('portrait') or {}
        if p.get('error')=='ValueError' or m.get('error')=='ValueError':
            msg=('Không xác định được đúng một khuôn mặt phù hợp trong ảnh chân dung hoặc ảnh giấy tờ. '
                 'Hãy kiểm tra ảnh mặt trước và chụp lại một người, đủ sáng, rõ mặt; ảnh căn cước minh họa có thể không nhận diện được.')
        else:
            msg=('Lỗi '+m.get('error','Unknown')+'. Chụp lại ảnh rõ, chỉ một khuôn mặt rồi so khớp lại. Chưa thể tiếp tục.')
        return box('Chưa so khớp được — hãy thử lại',msg,'Thử lại','warn')
    passed=flow.matching_passes(m)
    threshold_label=f'>{DISPLAY_MATCH_THRESHOLD:.2f}'.replace('.',',')+'%'
    return (box('KHỚP KHUÔN MẶT' if passed else 'CHƯA KHỚP — HÃY THỬ LẠI',
                f'Điểm quy đổi đã trên {DISPLAY_MATCH_THRESHOLD:g}%. Bạn có thể chuyển sang kiểm tra quyền chủ động.' if passed else
                f'Điểm quy đổi chưa trên {DISPLAY_MATCH_THRESHOLD:g}%. Hãy chụp lại chân dung, chụp chính diện đủ sáng; nếu dùng ảnh căn cước mẫu có nhân vật minh họa sẽ không khớp với khuôn mặt thật. Chưa thể tiếp tục.',
                'Khớp' if passed else 'Thử lại','done' if passed else 'warn')
            +'<div class="detail-card">'+pairs([('Điểm tương đồng (quy đổi)',f'{display_face_score(m["similarity_percent"]):.2f}%'),('Điều kiện khớp',threshold_label),('Thời gian',f'{m["seconds"]:.2f} giây')])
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
        ('Ngưỡng so khớp',f'Trên {DISPLAY_MATCH_THRESHOLD:g}% trên thang điểm quy đổi'),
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
.gradio-container {width:100%!important;max-width:100%!important;margin:0!important;padding:0!important;background:#f4f7fb!important;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif!important;}
body, html {margin:0!important;padding:0!important;width:100%!important;height:100%!important;}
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

#main-app-tabs > .tab-nav,
.tabs > .tab-nav,
.tab-nav,
[role="tablist"],
nav.tabs {
    display: none !important;
    height: 0 !important;
    max-height: 0 !important;
    padding: 0 !important;
    margin: 0 !important;
    overflow: hidden !important;
    border: none !important;
    opacity: 0 !important;
    visibility: hidden !important;
    pointer-events: none !important;
}

/* Universal Light Theme Enforcement matching SaaS Management Dashboard */
:root, html, body, body.dark, .dark, .gradio-container, .gradio-container.dark {
    color-scheme: light !important;
    --background-fill-primary: #ffffff !important;
    --background-fill-secondary: #f8fafd !important;
    --block-background-fill: #ffffff !important;
    --block-label-background-fill: #ffffff !important;
    --block-label-text-color: #475569 !important;
    --body-background-fill: #f8fafd !important;
    --body-text-color: #0f172a !important;
    --body-text-color-subdued: #64748b !important;
    --border-color-primary: #e2e8f0 !important;
    --border-color-accent: #2563eb !important;
    --input-background-fill: #ffffff !important;
    --input-border-color: #e2e8f0 !important;
    --input-border-width: 1px !important;
    --input-radius: 8px !important;
    --input-placeholder-color: #94a3b8 !important;
    --neutral-50: #f8fafc !important;
    --neutral-100: #f1f5f9 !important;
    --neutral-200: #e2e8f0 !important;
    --neutral-300: #cbd5e1 !important;
    --neutral-700: #334155 !important;
    --neutral-800: #1e293b !important;
    --neutral-900: #0f172a !important;
}

/* Prevent internal staff-portal status trackers from inheriting full height while preserving Customer loading spinners */
#portal-staff div[data-testid="status-tracker"],
#portal-staff div[data-testid="status-tracker"].wrap {
    height: 0 !important;
    min-height: 0 !important;
    max-height: 0 !important;
    padding: 0 !important;
    margin: 0 !important;
    overflow: hidden !important;
    pointer-events: none !important;
}

/* Force full viewport with zero gutters for Gradio 6 layout */
body, html {
    margin: 0 !important;
    padding: 0 !important;
    width: 100vw !important;
    height: 100vh !important;
    overflow: hidden !important;
    background: #f8fafd !important;
}

.gradio-container,
.gradio-container-6-30-0 {
    max-width: 100vw !important;
    width: 100vw !important;
    height: 100vh !important;
    min-height: 100vh !important;
    padding: 0 !important;
    margin: 0 !important;
    overflow: hidden !important;
    background: #f8fafd !important;
    box-sizing: border-box !important;
}

.gradio-container > .main,
.gradio-container > .main > .wrap,
.gradio-container > .main > .wrap > main.contain {
    max-width: 100vw !important;
    width: 100vw !important;
    height: 100vh !important;
    min-height: 100vh !important;
    padding: 0 !important;
    margin: 0 !important;
    overflow: hidden !important;
    box-sizing: border-box !important;
    border: none !important;
    background: #f8fafd !important;
}

footer, .gradio-container footer {
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}

#portal-customer {
    width: 100vw !important;
    height: 100vh !important;
    margin: 0 !important;
    padding: 0 !important;
    border: none !important;
    box-shadow: none !important;
    overflow-y: auto !important;
}

#portal-staff {
    width: 100vw !important;
    height: 100vh !important;
    margin: 0 !important;
    padding: 0 !important;
    border: none !important;
    box-shadow: none !important;
    background: #f8fafd !important;
    overflow: hidden !important;
}

#portal-staff > .styler,
#portal-staff > .gr-group > .styler {
    width: 100% !important;
    height: 100% !important;
    margin: 0 !important;
    padding: 0 !important;
    border: none !important;
    background: #f8fafd !important;
    overflow: hidden !important;
}

.staff-portal-header {background: #0f172a; color: white; padding: 16px 20px; border-radius: 12px; margin-bottom: 16px; border: 1px solid #1e293b;}
.staff-empty-box {padding: 36px; text-align: center; color: #64748b; background: #f8fafc; border: 2px dashed #cbd5e1; border-radius: 12px; font-size: 14px;}
.staff-error-box {padding: 16px; color: #b91c1c; background: #fee2e2; border: 1px solid #fecaca; border-radius: 8px;}
.staff-profile-card {background: #ffffff; border: 1px solid #e2e8f0; border-radius: 12px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); margin-bottom: 20px;}
.staff-action-bar {margin: 14px 0; align-items: flex-end;}
.staff-decision-box {background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 18px; margin-top: 16px;}

/* ChủVí eKYC Full-page Enterprise Management Dashboard Styles */
.kc-portal-container {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    width: 100vw !important;
    height: 100vh !important;
    max-height: 100vh !important;
    overflow: hidden !important;
    margin: 0 !important;
    padding: 0 !important;
    gap: 0 !important;
    border: none !important;
    background: #f8fafd !important;
}

.kc-sidebar {
    background: #143cb8 !important;
    padding: 24px 14px 20px 14px !important;
    width: 250px !important;
    min-width: 250px !important;
    max-width: 250px !important;
    height: 100vh !important;
    max-height: 100vh !important;
    box-sizing: border-box !important;
    display: flex !important;
    flex-direction: column !important;
    flex-wrap: nowrap !important;
    justify-content: space-between !important;
    border-radius: 0 !important;
    flex-shrink: 0 !important;
    margin: 0 !important;
    border: none !important;
    overflow-y: auto !important;
    overflow-x: hidden !important;
}

.kc-brand {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 0 6px 20px 6px;
    border-bottom: 1px solid rgba(255, 255, 255, 0.15);
    margin-bottom: 20px;
}

.kc-brand-icon {
    width: 42px;
    height: 42px;
    border-radius: 50%;
    background: #ffffff;
    display: flex;
    align-items: center;
    justify-content: center;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.18);
    flex-shrink: 0;
}

.kc-brand-text h2 {
    margin: 0;
    font-size: 18px;
    font-weight: 800;
    color: #ffffff !important;
    letter-spacing: -0.3px;
    line-height: 1.2;
}

.kc-brand-text span {
    font-size: 11px;
    color: #a4beff;
    font-weight: 500;
}

.kc-menu-btn {
    display: flex !important;
    align-items: center !important;
    justify-content: flex-start !important;
    gap: 12px !important;
    padding: 12px 16px !important;
    border-radius: 10px !important;
    color: #d1dcff !important;
    background: transparent !important;
    border: none !important;
    font-size: 14px !important;
    font-weight: 600 !important;
    cursor: pointer !important;
    text-align: left !important;
    transition: all 0.15s ease !important;
    width: 100% !important;
    margin-bottom: 6px !important;
}

.kc-menu-btn:hover {
    background: rgba(255, 255, 255, 0.12) !important;
    color: #ffffff !important;
}

.kc-menu-btn.active,
.kc-menu-btn.primary {
    background: #2752e7 !important;
    color: #ffffff !important;
    font-weight: 700 !important;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.18) !important;
}

.kc-sidebar-foot {
    display: flex;
    align-items: center;
    gap: 12px;
    padding-top: 20px;
    border-top: 1px solid rgba(255, 255, 255, 0.15);
    color: #dbeafe !important;
}

.kc-sidebar-foot * {
    color: inherit !important;
}

.kc-sidebar-foot .kc-sidebar-name {
    font-weight: 700 !important;
    color: #ffffff !important;
    font-size: 13px !important;
    line-height: 1.3 !important;
}

.kc-sidebar-foot .kc-sidebar-role {
    color: #bfdbfe !important;
    font-size: 11.5px !important;
    line-height: 1.3 !important;
}

.kc-avatar-circle-black {
    width: 40px;
    height: 40px;
    border-radius: 50%;
    background: #0b132b;
    color: #ffffff !important;
    font-weight: 800;
    font-size: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    border: 2px solid rgba(255, 255, 255, 0.2);
}

/* Unified Staff Portal Button Theme (Blue enterprise primary instead of Customer red) */
#portal-staff button.primary:not(.kc-menu-btn) {
    background: #143cb8 !important;
    border: 1px solid #143cb8 !important;
    color: #ffffff !important;
    font-weight: 600 !important;
    border-radius: 8px !important;
    box-shadow: 0 2px 6px rgba(20, 60, 184, 0.22) !important;
    height: 42px !important;
    min-height: 42px !important;
    white-space: nowrap !important;
}

#portal-staff button.primary:not(.kc-menu-btn):hover {
    background: #1d4ed8 !important;
    border-color: #1d4ed8 !important;
}

#portal-staff button.secondary:not(.kc-menu-btn) {
    background: #ffffff !important;
    border: 1px solid #cbd5e1 !important;
    color: #1e293b !important;
    font-weight: 600 !important;
    border-radius: 8px !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04) !important;
    height: 42px !important;
    min-height: 42px !important;
    white-space: nowrap !important;
}

#portal-staff button.secondary:not(.kc-menu-btn):hover {
    background: #f8fafc !important;
    border-color: #94a3b8 !important;
}

#portal-staff button.stop:not(.kc-menu-btn) {
    background: #dc2626 !important;
    border: 1px solid #dc2626 !important;
    color: #ffffff !important;
    font-weight: 600 !important;
    border-radius: 8px !important;
    height: 42px !important;
    min-height: 42px !important;
    white-space: nowrap !important;
}

.kc-right-pane {
    background: #f8fafd !important;
    padding: 0 !important;
    margin: 0 !important;
    flex: 1 1 auto !important;
    width: calc(100vw - 250px) !important;
    min-width: calc(100vw - 250px) !important;
    max-width: calc(100vw - 250px) !important;
    height: 100vh !important;
    max-height: 100vh !important;
    overflow-y: auto !important;
    overflow-x: hidden !important;
    box-sizing: border-box !important;
    display: flex !important;
    flex-direction: column !important;
    flex-wrap: nowrap !important;
    border: none !important;
}

.kc-right-pane > * {
    max-width: 100% !important;
    width: 100% !important;
    box-sizing: border-box !important;
}

.kc-topbar {
    background: #ffffff !important;
    padding: 10px 32px !important;
    border-bottom: 1px solid #edf2f7 !important;
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    justify-content: space-between !important;
    gap: 16px !important;
    height: 64px !important;
    min-height: 64px !important;
    max-height: 64px !important;
    margin: 0 !important;
    box-sizing: border-box !important;
    flex-shrink: 0 !important;
    width: 100% !important;
    position: sticky !important;
    top: 0 !important;
    z-index: 200 !important;
    overflow: visible !important;
}

.kc-topbar > .column,
.kc-topbar > .form,
.kc-topbar .form {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    height: 44px !important;
    min-height: 44px !important;
    overflow: visible !important;
}

.kc-topbar-search-col {
    flex: 0 0 380px !important;
    width: 380px !important;
    min-width: 340px !important;
    max-width: 420px !important;
}

.kc-topbar-right-col {
    flex: 1 1 auto !important;
    width: auto !important;
    min-width: 0 !important;
    display: flex !important;
    flex-direction: row !important;
    justify-content: flex-end !important;
    align-items: center !important;
    margin-left: auto !important;
    overflow: visible !important;
}

.kc-search-input-top {
    background: #f1f5f9 !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 999px !important;
    padding: 0 16px !important;
    height: 40px !important;
    min-height: 40px !important;
    max-height: 40px !important;
    width: 100% !important;
    display: flex !important;
    align-items: center !important;
    overflow: hidden !important;
    box-sizing: border-box !important;
    box-shadow: none !important;
}

.kc-search-input-top .input-container,
.kc-action-row .block .input-container {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
    width: 100% !important;
    display: flex !important;
    align-items: center !important;
}

.kc-search-input-top label {
    margin: 0 !important;
    padding: 0 !important;
    border: none !important;
    background: transparent !important;
    display: flex !important;
    align-items: center !important;
    width: 100% !important;
    height: 100% !important;
}

.kc-search-input-top input,
.kc-search-input-top textarea {
    background: transparent !important;
    border: none !important;
    font-size: 13.5px !important;
    color: #1e293b !important;
    height: 36px !important;
    line-height: 36px !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    resize: none !important;
    outline: none !important;
    box-shadow: none !important;
    width: 100% !important;
    padding: 0 !important;
}

.kc-topbar-right-row {
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    justify-content: flex-end !important;
    width: 100% !important;
    gap: 18px !important;
    margin: 0 !important;
    overflow: visible !important;
}

.kc-topbar-right-row > .block,
.kc-topbar-right-row .html-container,
.kc-topbar-right-row .prose {
    width: auto !important;
    max-width: none !important;
    margin: 0 0 0 auto !important;
    padding: 0 !important;
    overflow: visible !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
}

.kc-bell-box {
    position: relative;
    font-size: 18px;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    width: 36px;
    height: 36px;
    border-radius: 50%;
    transition: background 0.15s ease;
}

.kc-bell-box:hover {
    background: #f1f5f9;
}

.kc-bell-dot {
    position: absolute;
    top: 4px;
    right: 5px;
    width: 8px;
    height: 8px;
    background: #ef4444;
    border-radius: 50%;
    border: 2px solid #ffffff;
}

.kc-account-menu-wrap {
    position: relative;
    display: inline-flex;
    align-items: center;
}

.kc-user-badge {
    display: flex;
    align-items: center;
    gap: 10px;
    cursor: pointer;
    padding: 4px 10px 4px 4px;
    border-radius: 999px;
    border: 1px solid transparent;
    transition: all 0.15s ease;
    user-select: none;
}

.kc-user-badge:hover,
.kc-user-badge.open {
    background: #f8fafc;
    border-color: #e2e8f0;
}

.kc-account-dropdown {
    position: absolute;
    top: calc(100% + 10px);
    right: 0;
    width: 248px;
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 14px;
    box-shadow: 0 12px 32px rgba(15, 23, 42, 0.14);
    padding: 8px;
    z-index: 999;
}

.kc-account-dropdown[hidden] {
    display: none !important;
}

.kc-account-drop-head {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px 10px 12px;
    border-bottom: 1px solid #f1f5f9;
    margin-bottom: 6px;
}

#portal-staff .kc-account-dropdown .kc-account-item {
    display: flex !important;
    align-items: center !important;
    justify-content: flex-start !important;
    gap: 10px !important;
    width: 100% !important;
    height: 40px !important;
    min-height: 40px !important;
    padding: 0 12px !important;
    border: none !important;
    border-radius: 9px !important;
    background: transparent !important;
    color: #1e293b !important;
    font-size: 13.5px !important;
    font-weight: 600 !important;
    cursor: pointer !important;
    text-align: left !important;
    box-shadow: none !important;
    transition: background 0.15s ease, color 0.15s ease !important;
}

#portal-staff .kc-account-dropdown .kc-account-item:hover {
    background: #eff6ff !important;
    color: #143cb8 !important;
}

#portal-staff .kc-account-dropdown .kc-account-item.danger {
    color: #dc2626 !important;
}

#portal-staff .kc-account-dropdown .kc-account-item.danger:hover {
    background: #fef2f2 !important;
    color: #b91c1c !important;
}

.kc-account-divider {
    height: 1px;
    background: #f1f5f9;
    margin: 6px 4px;
}

.kc-modal-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(15, 23, 42, 0.45);
    backdrop-filter: blur(2px);
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 9999;
    padding: 16px;
}

.kc-modal-backdrop[hidden] {
    display: none !important;
}

.kc-modal-card {
    background: #ffffff;
    border-radius: 16px;
    border: 1px solid #e2e8f0;
    width: 100%;
    max-width: 460px;
    box-shadow: 0 24px 60px rgba(15, 23, 42, 0.22);
    overflow: hidden;
}

.kc-modal-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 18px 22px;
    border-bottom: 1px solid #f1f5f9;
}

.kc-modal-head h3 {
    margin: 0;
    font-size: 17px;
    font-weight: 700;
    color: #0f172a;
}

#portal-staff .kc-modal-close {
    width: 32px !important;
    height: 32px !important;
    min-height: 32px !important;
    border-radius: 8px !important;
    border: 1px solid #e2e8f0 !important;
    background: #f8fafc !important;
    color: #475569 !important;
    font-size: 18px !important;
    padding: 0 !important;
    cursor: pointer !important;
}

.kc-modal-body {
    padding: 20px 22px;
}

.kc-info-grid {
    display: grid;
    grid-template-columns: 140px 1fr;
    gap: 12px 16px;
    font-size: 13.5px;
}

.kc-info-label {
    color: #64748b;
    font-weight: 500;
}

.kc-info-val {
    color: #0f172a;
    font-weight: 600;
}

.kc-pwd-field {
    margin-bottom: 14px;
}

.kc-pwd-field label {
    display: block;
    font-size: 13px;
    font-weight: 600;
    color: #334155;
    margin-bottom: 6px;
}

.kc-pwd-field input {
    width: 100%;
    height: 40px;
    padding: 0 12px;
    border: 1px solid #cbd5e1;
    border-radius: 8px;
    font-size: 13.5px;
    color: #0f172a;
    background: #ffffff;
    box-sizing: border-box;
}

.kc-modal-foot {
    display: flex;
    justify-content: flex-end;
    gap: 10px;
    padding: 14px 22px;
    background: #f8fafc;
    border-top: 1px solid #f1f5f9;
}

#portal-staff .kc-modal-btn-primary {
    height: 40px !important;
    min-height: 40px !important;
    padding: 0 18px !important;
    border-radius: 8px !important;
    background: #143cb8 !important;
    color: #ffffff !important;
    border: none !important;
    font-weight: 600 !important;
    font-size: 13.5px !important;
    cursor: pointer !important;
}

#portal-staff .kc-modal-btn-secondary {
    height: 40px !important;
    min-height: 40px !important;
    padding: 0 16px !important;
    border-radius: 8px !important;
    background: #ffffff !important;
    color: #334155 !important;
    border: 1px solid #cbd5e1 !important;
    font-weight: 600 !important;
    font-size: 13.5px !important;
    cursor: pointer !important;
}

.kc-user-avatar {
    width: 38px;
    height: 38px;
    border-radius: 50%;
    background: #143cb8;
    color: #ffffff;
    font-weight: 800;
    font-size: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
}

.kc-user-name {
    font-size: 13.5px;
    font-weight: 700;
    color: #1e293b;
    line-height: 1.2;
}

.kc-user-role {
    font-size: 11px;
    color: #64748b;
}

.kc-main {
    padding: 24px 32px 80px 32px !important;
    background: #f8fafd !important;
    width: 100% !important;
    max-width: 100% !important;
    box-sizing: border-box !important;
    display: flex !important;
    flex-direction: column !important;
    flex-wrap: nowrap !important;
    flex: 1 0 auto !important;
    margin: 0 !important;
    border: none !important;
    overflow: visible !important;
}

.kc-view-group {
    border: none !important;
    background: transparent !important;
    padding: 0 !important;
    margin: 0 !important;
    box-shadow: none !important;
    width: 100% !important;
    max-width: 100% !important;
    display: flex !important;
    flex-direction: column !important;
    flex-wrap: nowrap !important;
    overflow: visible !important;
}

.kc-view-group > .styler,
.kc-view-group .styler {
    display: flex !important;
    flex-direction: column !important;
    flex-wrap: nowrap !important;
    width: 100% !important;
    height: auto !important;
    min-height: auto !important;
    max-height: none !important;
    overflow: visible !important;
    background: transparent !important;
    border: none !important;
    padding: 0 !important;
    margin: 0 !important;
    gap: 16px !important;
}

.kc-title-box h1 {
    margin: 0;
    font-size: 24px;
    font-weight: 800;
    color: #0f172a;
}

.kc-title-box p {
    margin: 4px 0 20px 0;
    font-size: 13.5px;
    color: #64748b;
}

.kc-metric-row {
    display: grid !important;
    grid-template-columns: repeat(4, 1fr) !important;
    gap: 16px !important;
    margin-bottom: 24px !important;
}

@media (max-width: 1024px) {
    .kc-metric-row {
        grid-template-columns: repeat(2, 1fr) !important;
    }
}

.kc-metric-card {
    background: #ffffff;
    border: 1px solid #edf2f7;
    border-radius: 14px;
    padding: 18px 22px;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.02);
    width: auto;
    margin-bottom: 0;
}

.kc-metric-label {
    font-size: 13px;
    color: #64748b;
    font-weight: 500;
}

.kc-metric-val {
    font-size: 32px;
    font-weight: 800;
    color: #0f172a;
    line-height: 1.1;
    margin-top: 6px;
}

#ekyc_table_action_trigger {
    position: fixed !important;
    top: -9999px !important;
    left: -9999px !important;
    width: 1px !important;
    height: 1px !important;
    opacity: 0 !important;
    pointer-events: none !important;
    z-index: -999 !important;
}

.kc-action-row {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    justify-content: space-between !important;
    margin-bottom: 18px !important;
    gap: 12px !important;
    width: 100% !important;
    height: 44px !important;
    min-height: 44px !important;
}

.kc-action-row > .form {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 12px !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    height: 44px !important;
    min-height: 44px !important;
    max-height: 44px !important;
    flex: 1 1 auto !important;
    padding: 0 !important;
    overflow: visible !important;
}

.kc-action-row .block {
    background: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 10px !important;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.03) !important;
    padding: 0 14px !important;
    margin: 0 !important;
    height: 44px !important;
    min-height: 44px !important;
    max-height: 44px !important;
    display: flex !important;
    align-items: center !important;
    overflow: hidden !important;
    box-sizing: border-box !important;
}

.kc-action-row .kc-search-input {
    flex: 2.6 1 300px !important;
    min-width: 280px !important;
}

.kc-action-row .block:not(.kc-search-input) {
    flex: 1.2 1 170px !important;
    min-width: 165px !important;
}

.kc-action-row .block .wrap,
.kc-subbar .block .wrap,
.kc-action-bar-interactive .block .wrap {
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
    width: 100% !important;
    height: 40px !important;
    min-height: 40px !important;
    display: flex !important;
    align-items: center !important;
}

.kc-action-row .block .container,
.kc-subbar .block .container,
.kc-action-bar-interactive .block .container {
    width: 100% !important;
    height: 40px !important;
    display: flex !important;
    align-items: center !important;
    margin: 0 !important;
    padding: 0 !important;
}

.kc-action-row .block label,
.kc-subbar .block label {
    margin: 0 !important;
    padding: 0 !important;
    width: 100% !important;
    height: 100% !important;
    display: flex !important;
    align-items: center !important;
    border: none !important;
    background: transparent !important;
    box-shadow: none !important;
}

.kc-action-row .block input,
.kc-action-row .block textarea,
.kc-action-row .block select,
.kc-subbar .block input,
.kc-subbar .block select,
.kc-action-bar-interactive .block input {
    background: transparent !important;
    border: none !important;
    font-size: 13.5px !important;
    color: #0f172a !important;
    height: 40px !important;
    line-height: 40px !important;
    white-space: nowrap !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    resize: none !important;
    padding: 0 !important;
    outline: none !important;
    box-shadow: none !important;
    width: 100% !important;
}

.kc-action-row .block .wrap-inner,
.kc-action-row .block .secondary-wrap,
.kc-subbar .block .wrap-inner,
.kc-subbar .block .secondary-wrap,
.kc-action-bar-interactive .block .wrap-inner,
.kc-action-bar-interactive .block .secondary-wrap {
    display: flex !important;
    align-items: center !important;
    height: 40px !important;
    min-height: 40px !important;
    width: 100% !important;
    border: none !important;
    background: transparent !important;
    padding: 0 !important;
}

.kc-btn-create,
.kc-action-row button {
    height: 44px !important;
    min-height: 44px !important;
    max-height: 44px !important;
    border-radius: 10px !important;
    background: #143cb8 !important;
    color: #ffffff !important;
    font-weight: 600 !important;
    font-size: 13.5px !important;
    padding: 0 20px !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 8px !important;
    border: none !important;
    cursor: pointer !important;
    box-shadow: 0 2px 6px rgba(20, 60, 184, 0.25) !important;
    white-space: nowrap !important;
    flex-shrink: 0 !important;
    width: auto !important;
}

.kc-btn-create:hover,
.kc-action-row button:hover {
    background: #1d4ed8 !important;
}

/* Unified Sub-Header Toolbar across Detail, Chat, and Reports views */
.kc-subbar {
    background: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 12px !important;
    padding: 12px 16px !important;
    margin-bottom: 16px !important;
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    justify-content: space-between !important;
    gap: 12px !important;
    width: 100% !important;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.03) !important;
    box-sizing: border-box !important;
}

.kc-subbar > .form {
    display: flex !important;
    flex-direction: row !important;
    align-items: center !important;
    flex: 1 1 auto !important;
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
    height: 42px !important;
    min-height: 42px !important;
    overflow: visible !important;
}

.kc-subbar .block {
    background: #f8fafc !important;
    border: 1px solid #cbd5e1 !important;
    border-radius: 8px !important;
    padding: 0 12px !important;
    margin: 0 !important;
    height: 42px !important;
    min-height: 42px !important;
    max-height: 42px !important;
    display: flex !important;
    align-items: center !important;
    flex: 1 1 auto !important;
    box-sizing: border-box !important;
}

.kc-subbar .block.kc-subbar-title {
    background: transparent !important;
    border: none !important;
    padding: 0 6px !important;
    box-shadow: none !important;
}

.kc-subbar button {
    height: 42px !important;
    min-height: 42px !important;
    max-height: 42px !important;
    padding: 0 18px !important;
    white-space: nowrap !important;
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: fit-content !important;
    margin: 0 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 6px !important;
}

@media (max-width: 1100px) {
    .kc-report-kpi-grid {
        grid-template-columns: repeat(3, minmax(0, 1fr)) !important;
    }
}
@media (max-width: 720px) {
    .kc-report-kpi-grid {
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
    }
}

.kc-table-box {
    background: #ffffff;
    border: 1px solid #edf2f7;
    border-radius: 14px;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.02);
    overflow-x: auto !important;
    overflow-y: hidden;
    margin-bottom: 20px;
    width: 100% !important;
}

.kc-table {
    width: 100% !important;
    border-collapse: collapse !important;
    border-spacing: 0 !important;
    border: none !important;
}

.kc-table th {
    text-align: left;
    padding: 13px 10px !important;
    font-size: 11px;
    font-weight: 700;
    color: #8c9ba5;
    letter-spacing: 0.4px;
    text-transform: uppercase;
    border-top: none !important;
    border-left: none !important;
    border-right: none !important;
    border-bottom: 1px solid #edf2f7 !important;
    background: #ffffff;
}

.kc-table td {
    padding: 11px 10px !important;
    font-size: 13px;
    border-top: none !important;
    border-left: none !important;
    border-right: none !important;
    border-bottom: 1px solid #f1f5f9 !important;
    vertical-align: middle;
}

.kc-table-row:hover {
    background: #fbfcfe;
}

.kc-action-cell {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 8px;
}

.kc-soft-action-btn {
    background: #f8fafc;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    width: 31px;
    height: 31px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    transition: all 0.15s ease;
    padding: 0;
}

.kc-soft-action-btn:hover {
    background: #ffffff;
    transform: translateY(-1px);
    box-shadow: 0 2px 6px rgba(0, 0, 0, 0.08);
}

.kc-btn-view:hover { border-color: #93c5fd; background: #eff6ff; }
.kc-btn-chat:hover { border-color: #fde68a; background: #fffbeb; }
.kc-btn-approve:hover { border-color: #bbf7d0; background: #f0fdf4; }
.kc-btn-reject:hover { border-color: #fecaca; background: #fef2f2; }

.kc-action-bar-interactive {
    background: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 12px !important;
    padding: 12px 16px !important;
    margin-top: 14px !important;
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: center !important;
    gap: 8px !important;
    width: 100% !important;
    overflow: hidden !important;
    box-sizing: border-box !important;
}

.kc-action-bar-interactive > .form {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    padding: 0 !important;
    margin: 0 !important;
    flex: 1 1 200px !important;
    min-width: 180px !important;
}

.kc-action-bar-interactive .block {
    background: #f8fafc !important;
    border: 1px solid #cbd5e1 !important;
    border-radius: 8px !important;
    padding: 0 10px !important;
    margin: 0 !important;
    height: 40px !important;
    min-height: 40px !important;
    max-height: 40px !important;
    display: flex !important;
    align-items: center !important;
    box-sizing: border-box !important;
}

#portal-staff .kc-action-bar-interactive button {
    height: 40px !important;
    min-height: 40px !important;
    max-height: 40px !important;
    padding: 0 12px !important;
    white-space: nowrap !important;
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: fit-content !important;
    margin: 0 !important;
    display: inline-flex !important;
    align-items: center !important;
    justify-content: center !important;
    font-size: 12.5px !important;
}

.staff-decision-box {
    background: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    border-radius: 12px !important;
    padding: 20px !important;
    margin-top: 16px !important;
}

.staff-decision-box .kc-decision-row,
.staff-decision-box .kc-decision-btns {
    display: flex !important;
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    align-items: flex-end !important;
    gap: 12px !important;
    margin-top: 12px !important;
}

.staff-decision-box .kc-decision-row button,
.staff-decision-box .kc-decision-btns button {
    height: 42px !important;
    min-height: 42px !important;
    max-height: 42px !important;
    white-space: nowrap !important;
    padding: 0 16px !important;
}

.kc-chat-compose-row {
    display: flex !important;
    flex-direction: row !important;
    align-items: stretch !important;
    gap: 16px !important;
    margin-top: 12px !important;
}

.kc-chat-compose-row button {
    height: 42px !important;
    min-height: 42px !important;
    white-space: nowrap !important;
}

.customer-top-banner {
    background: #eff6ff;
    border: 1px solid #bfdbfe;
    border-radius: 10px;
    padding: 10px 16px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 14px;
}

'''

HEAD_JS = """
<script>
(function() {
    function enforceLight() {
        if (document.documentElement.classList.contains('dark')) document.documentElement.classList.remove('dark');
        if (document.body && document.body.classList.contains('dark')) document.body.classList.remove('dark');
    }
    enforceLight();
    window.addEventListener('DOMContentLoaded', enforceLight);
    const observer = new MutationObserver(enforceLight);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });

    window.toggleKcAccountMenu = function(e) {
        if (e) e.stopPropagation();
        const dd = document.getElementById('kc-account-dropdown');
        const badge = document.querySelector('.kc-user-badge');
        if (!dd) return;
        const willOpen = dd.hidden;
        dd.hidden = !willOpen;
        if (badge) badge.classList.toggle('open', willOpen);
    };

    window.closeKcAccountMenu = function() {
        const dd = document.getElementById('kc-account-dropdown');
        const badge = document.querySelector('.kc-user-badge');
        if (dd) dd.hidden = true;
        if (badge) badge.classList.remove('open');
    };

    document.addEventListener('click', function(e) {
        const wrap = document.querySelector('.kc-account-menu-wrap');
        if (wrap && !wrap.contains(e.target)) {
            window.closeKcAccountMenu();
        }
    });

    window.openKcAccountModal = function(mode) {
        window.closeKcAccountMenu();
        const modal = document.getElementById('kc-account-modal');
        const profileSec = document.getElementById('kc-modal-profile');
        const pwdSec = document.getElementById('kc-modal-password');
        const titleEl = document.getElementById('kc-modal-title');
        const msgEl = document.getElementById('kc-pwd-msg');
        const actionBtn = document.getElementById('kc-modal-action-btn');
        if (!modal) return;
        if (msgEl) { msgEl.textContent = ''; msgEl.style.color = '#dc2626'; }
        if (mode === 'password') {
            if (titleEl) titleEl.textContent = 'Đổi mật khẩu tài khoản';
            if (actionBtn) actionBtn.textContent = 'Lưu mật khẩu mới';
            if (profileSec) profileSec.hidden = true;
            if (pwdSec) pwdSec.hidden = false;
            ['kc-pwd-current', 'kc-pwd-new', 'kc-pwd-confirm'].forEach(id => {
                const inp = document.getElementById(id);
                if (inp) inp.value = '';
            });
        } else {
            if (titleEl) titleEl.textContent = 'Thông tin chi tiết tài khoản';
            if (actionBtn) actionBtn.textContent = 'Đổi mật khẩu';
            if (profileSec) profileSec.hidden = false;
            if (pwdSec) pwdSec.hidden = true;
        }
        modal.hidden = false;
    };

    window.closeKcAccountModal = function() {
        const modal = document.getElementById('kc-account-modal');
        if (modal) modal.hidden = true;
    };

    window.submitKcChangePassword = function() {
        const cur = (document.getElementById('kc-pwd-current')?.value || '').trim();
        const nw = (document.getElementById('kc-pwd-new')?.value || '').trim();
        const cf = (document.getElementById('kc-pwd-confirm')?.value || '').trim();
        const msgEl = document.getElementById('kc-pwd-msg');
        if (!msgEl) return;
        if (!cur || !nw || !cf) {
            msgEl.style.color = '#dc2626';
            msgEl.textContent = 'Vui lòng nhập đầy đủ các trường mật khẩu.';
            return;
        }
        if (nw.length < 6) {
            msgEl.style.color = '#dc2626';
            msgEl.textContent = 'Mật khẩu mới cần ít nhất 6 ký tự.';
            return;
        }
        if (nw !== cf) {
            msgEl.style.color = '#dc2626';
            msgEl.textContent = 'Xác nhận mật khẩu mới không khớp.';
            return;
        }
        msgEl.style.color = '#15803d';
        msgEl.textContent = 'Đã cập nhật mật khẩu thành công cho tài khoản NV01.';
        setTimeout(() => { window.closeKcAccountModal(); }, 1000);
    };

    window.kcStaffLogout = function() {
        window.closeKcAccountMenu();
        const overlay = document.getElementById('kc-logout-overlay');
        const err = document.getElementById('kc-login-err');
        if (err) err.textContent = '';
        if (overlay) overlay.hidden = false;
    };

    window.kcStaffLogin = function() {
        const user = (document.getElementById('kc-login-user')?.value || '').trim();
        const pass = (document.getElementById('kc-login-pass')?.value || '').trim();
        const err = document.getElementById('kc-login-err');
        if (!user || !pass) {
            if (err) err.textContent = 'Vui lòng nhập tên đăng nhập và mật khẩu.';
            return;
        }
        const overlay = document.getElementById('kc-logout-overlay');
        if (overlay) overlay.hidden = true;
    };
})();
</script>
"""

def build_app():
    with gr.Blocks(title=TITLE,delete_cache=(600,600)) as app:
        session=gr.State(flow.fresh_session,time_to_live=8*60*60)
        browser_token=gr.BrowserState(None,storage_key='chuvi-session-token-v1')
        with gr.Group(visible=False, elem_id="portal-customer") as portal_customer:
                with gr.Row(elem_id='shell'):
                    with gr.Column(scale=1,min_width=245,elem_id='sidebar'):
                        nav=gr.HTML(sidebar(flow.fresh_session()))
                        my_profiles=gr.Button('▤',elem_id='my-profiles-button',scale=0,min_width=40)
                        nav_buttons=[gr.Button(**item,elem_classes=['step-nav-button'],elem_id=f'step-nav-{i+1}')
                                     for i,item in enumerate(menu_items(flow.fresh_session()))]
                    with gr.Column(scale=4,min_width=540,elem_id='main'):
                        with gr.Row(elem_classes=['customer-top-banner']):
                            gr.HTML('<span style="font-size:13px;color:#1d4ed8;font-weight:600;">🛡️ Cổng Khách hàng eKYC · Tự định danh & cảnh báo dẫn dụ</span>')
                            btn_switch_to_staff = gr.Button("👉 Vào Cổng Quản lý eKYC (Staff Portal)", variant="primary", scale=0, min_width=260)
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

        with gr.Group(visible=True, elem_id="portal-staff") as portal_staff:
                with gr.Row(elem_classes=['kc-portal-container']):
                    # SIDEBAR (LEFT) - FIXED 250PX NAVIGATION COMPONENT
                    with gr.Column(scale=1, min_width=240, elem_classes=['kc-sidebar']):
                        gr.HTML(f'''
                        <div class="kc-brand">
                            <div class="kc-brand-icon">{sp.SVG_SHIELD_LOGO}</div>
                            <div class="kc-brand-text">
                                <h2>ChủVí eKYC</h2>
                                <span>Cổng Nghiệp vụ & Thẩm định</span>
                            </div>
                        </div>
                        ''')
                        nav_btn_records = gr.Button("📋  Danh sách hồ sơ", elem_classes=['kc-menu-btn'], variant='primary')
                        nav_btn_chat = gr.Button("💬  Hỗ trợ & Chat bổ sung", elem_classes=['kc-menu-btn'], variant='secondary')
                        nav_btn_reports = gr.Button("📊  Báo cáo & Thống kê", elem_classes=['kc-menu-btn'], variant='secondary')
                        nav_btn_customer = gr.Button("🔄  Cổng Khách hàng eKYC", elem_classes=['kc-menu-btn'], variant='secondary')

                        gr.HTML('''
                        <div class="kc-sidebar-foot">
                            <div class="kc-avatar-circle-black">NV</div>
                            <div>
                                <div class="kc-sidebar-name">Nguyễn Văn An</div>
                                <div class="kc-sidebar-role">Cán bộ thẩm định eKYC</div>
                            </div>
                        </div>
                        ''')

                    # RIGHT PANE (SCROLLABLE COMPONENT: TOPBAR + MAIN CONTENT)
                    with gr.Column(scale=4, min_width=750, elem_classes=['kc-right-pane']):
                        with gr.Row(elem_classes=['kc-topbar']):
                            with gr.Column(scale=0, min_width=380, elem_classes=['kc-topbar-search-col']):
                                staff_search_global = gr.Textbox(placeholder="🔍 Tìm kiếm hồ sơ tại đây...", label="", show_label=False, lines=1, max_lines=1, elem_classes=['kc-search-input-top'])
                            with gr.Column(scale=1, min_width=320, elem_classes=['kc-topbar-right-col']):
                                with gr.Row(elem_classes=['kc-topbar-right-row']):
                                    gr.HTML(f'''
                                    <div style="display:flex;align-items:center;justify-content:flex-end;gap:16px;white-space:nowrap;">
                                        <div style="background:#eff6ff;color:#1d4ed8;padding:6px 14px;border-radius:20px;font-size:12px;font-weight:600;border:1px solid #bfdbfe;">
                                            Hệ thống Thẩm định Định danh
                                        </div>
                                        <div class="kc-bell-box" title="Thông báo hệ thống">
                                            {sp.SVG_BELL}
                                            <span class="kc-bell-dot"></span>
                                        </div>
                                        <div class="kc-account-menu-wrap">
                                            <div class="kc-user-badge" onclick="window.toggleKcAccountMenu && window.toggleKcAccountMenu(event)" title="Tài khoản cán bộ">
                                                <div class="kc-user-avatar">NV</div>
                                                <div class="kc-user-info">
                                                    <div class="kc-user-name">Nguyễn Văn An</div>
                                                    <div class="kc-user-role">Cán bộ thẩm định</div>
                                                </div>
                                                <span style="color:#64748b;font-size:13px;margin-left:2px;">▾</span>
                                            </div>
                                            <div id="kc-account-dropdown" class="kc-account-dropdown" hidden>
                                                <div class="kc-account-drop-head">
                                                    <div class="kc-user-avatar" style="width:36px;height:36px;font-size:13px;">NV</div>
                                                    <div>
                                                        <div style="font-size:13.5px;font-weight:700;color:#0f172a;">Nguyễn Văn An</div>
                                                        <div style="font-size:11.5px;color:#64748b;">NV01 · Trưởng bộ phận</div>
                                                    </div>
                                                </div>
                                                <button type="button" class="kc-account-item" onclick="window.openKcAccountModal && window.openKcAccountModal('profile')">
                                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/></svg>
                                                    <span>Thông tin chi tiết</span>
                                                </button>
                                                <button type="button" class="kc-account-item" onclick="window.openKcAccountModal && window.openKcAccountModal('password')">
                                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/></svg>
                                                    <span>Đổi mật khẩu</span>
                                                </button>
                                                <div class="kc-account-divider"></div>
                                                <button type="button" class="kc-account-item danger" onclick="window.kcStaffLogout && window.kcStaffLogout()">
                                                    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
                                                    <span>Đăng xuất</span>
                                                </button>
                                            </div>
                                        </div>
                                    </div>
                                    ''')

                        with gr.Column(elem_classes=['kc-main']):
                            init_choices = sp.get_profile_choices()
                            init_selected = init_choices[0][1] if init_choices else None
                            status_filter_choices = [
                                ("Trạng thái: Tất cả", "Tất cả"),
                                ("Trạng thái: Chờ thẩm định", "Chờ thẩm định"),
                                ("Trạng thái: Đang xử lý", "Đang xử lý"),
                                ("Trạng thái: Yêu cầu bổ sung", "Yêu cầu bổ sung"),
                                ("Trạng thái: Đã phê duyệt", "Đã phê duyệt"),
                                ("Trạng thái: Đã từ chối", "Đã từ chối"),
                            ]
                            risk_filter_choices = [
                                ("Mức rủi ro: Tất cả", "Tất cả"),
                                ("Mức rủi ro: Cao", "Cao"),
                                ("Mức rủi ro: Trung bình", "Trung bình"),
                                ("Mức rủi ro: Thấp", "Thấp"),
                            ]

                            def _build_search_input():
                                return gr.Textbox(placeholder="🔍 Tìm mã HS, họ tên, số CCCD...", label="", show_label=False, lines=1, max_lines=1, scale=3, elem_classes=['kc-search-input'])

                            # View 1: Danh sách hồ sơ (The requested primary table view)
                            with gr.Group(visible=True, elem_classes=['kc-view-group']) as view_records:
                                gr.HTML('''
                                <div class="kc-title-box">
                                    <h1>Danh sách hồ sơ</h1>
                                    <p>Quản lý và thẩm định hồ sơ định danh điện tử eKYC trong hệ thống</p>
                                </div>
                                ''')
                                kc_metric_display = gr.HTML(value=sp.render_metric_cards_html())

                                with gr.Row(elem_classes=['kc-action-row']):
                                    staff_search = _build_search_input()
                                    staff_status_filter = gr.Dropdown(choices=status_filter_choices, value="Tất cả", label="", show_label=False, scale=1)
                                    staff_risk_filter = gr.Dropdown(choices=risk_filter_choices, value="Tất cả", label="", show_label=False, scale=1)
                                    btn_refresh_table = gr.Button("🔄 Làm mới dữ liệu", variant="primary", scale=0, elem_classes=['kc-btn-create'])

                                kc_table_view = gr.HTML(value=sp.render_screenshot_table_html())
                                ekyc_table_action_trigger = gr.Textbox(visible=True, elem_id="ekyc_table_action_trigger")

                            # View 2: Chi tiết hồ sơ eKYC
                            with gr.Group(visible=False, elem_classes=['kc-view-group']) as view_detail:
                                with gr.Row(elem_classes=['kc-subbar']):
                                    staff_detail_select = gr.Dropdown(
                                        choices=init_choices,
                                        value=init_selected,
                                        label="",
                                        show_label=False,
                                        scale=1
                                    )
                                staff_detail_view = gr.HTML(value=sp.render_profile_detail_html(init_selected))

                                with gr.Group(elem_classes=['staff-decision-box']):
                                    gr.Markdown("### ⚖️ Quyết định thẩm định của Cán bộ phụ trách")
                                    with gr.Row(elem_classes=['kc-decision-row']):
                                        staff_note_input = gr.Textbox(placeholder="Nhập lý do phê duyệt, căn cứ từ chối hoặc hướng dẫn khách hàng...", label="Ghi chú nghiệp vụ của thẩm định viên", lines=1, max_lines=1, scale=3)
                                        reassign_select = gr.Dropdown(choices=[s['display'] for s in sp.STAFF_ACCOUNTS], value=sp.STAFF_ACCOUNTS[0]['display'], label="Phân công lại cán bộ", scale=2)
                                        btn_reassign_action = gr.Button("Chuyển phụ trách", variant="secondary", scale=0)
                                    with gr.Row(elem_classes=['kc-decision-btns']):
                                        btn_approve_action = gr.Button("✅ Phê duyệt eKYC", variant="primary", scale=1)
                                        btn_goto_supplement = gr.Button("⚠️ Yêu cầu bổ sung", variant="secondary", scale=1)
                                        btn_review_action = gr.Button("⏳ Tiếp nhận xử lý", variant="secondary", scale=1)
                                        btn_reject_action = gr.Button("❌ Từ chối eKYC", variant="stop", scale=1)

                            # View 3: Hỗ trợ & Chat bổ sung
                            with gr.Group(visible=False, elem_classes=['kc-view-group']) as view_chat:
                                with gr.Row(elem_classes=['kc-action-row']):
                                    chat_search = _build_search_input()
                                with gr.Row(elem_classes=['kc-subbar']):
                                    chat_id_select = gr.Dropdown(
                                        choices=init_choices,
                                        value=init_selected,
                                        label="",
                                        show_label=False,
                                        scale=1
                                    )
                                    btn_refresh_chat = gr.Button("🔄 Tải lại hội thoại", variant="primary", scale=0)

                                chat_stream_view = gr.HTML(value=sp.render_chat_html(init_selected))

                                with gr.Accordion("⚠️ Soạn Yêu cầu Bổ sung giấy tờ / Thông tin cho Khách hàng", open=True):
                                    supp_category = gr.Radio(
                                        choices=["Ảnh CCCD mờ / lóa / mất góc", "Ảnh chân dung chưa rõ / nghiêng", "Nghi vấn bị dẫn dụ (Cần giải trình)", "Khác"],
                                        value="Ảnh CCCD mờ / lóa / mất góc",
                                        label="Danh mục lý do yêu cầu bổ sung"
                                    )
                                    supp_detail = gr.Textbox(
                                        value="Ảnh mặt sau CCCD bị lóa ánh đèn ở góc chứa mã QR/chip. Đề nghị bạn chụp lại mặt sau trong điều kiện ánh sáng tự nhiên.",
                                        label="Nội dung yêu cầu chi tiết gửi khách hàng",
                                        lines=2
                                    )
                                    btn_send_supplement_action = gr.Button("🚀 Gửi yêu cầu bổ sung tới Khách hàng", variant="primary")

                                with gr.Row(elem_classes=['kc-chat-compose-row']):
                                    with gr.Column(scale=3):
                                        staff_direct_msg = gr.Textbox(placeholder="Nhập nội dung trao đổi hoặc hướng dẫn khách hàng...", label="Tin nhắn từ cán bộ thẩm định", lines=2)
                                        is_internal_chk = gr.Checkbox(label="Ghi chú nội bộ (Khách hàng không nhìn thấy)", value=False)
                                        btn_send_direct_msg = gr.Button("Gửi trao đổi", variant="primary")
                                    with gr.Column(scale=2):
                                        with gr.Accordion("👤 Khách hàng phản hồi (Giả lập tương tác)", open=True):
                                            cust_reply_txt = gr.Textbox(value="Tôi đã chụp lại ảnh CCCD và gửi lại rồi, nhờ cán bộ kiểm tra giúp tôi ạ.", label="Khách hàng trả lời", lines=2)
                                            btn_cust_reply_action = gr.Button("Gửi phản hồi với tư cách Khách hàng", variant="secondary")

                            # View 4: Báo cáo & Thống kê rủi ro
                            with gr.Group(visible=False, elem_classes=['kc-view-group']) as view_reports:
                                with gr.Row(elem_classes=['kc-subbar']):
                                    gr.HTML('<div style="font-size:14px;font-weight:700;color:#0f172a;white-space:nowrap;">📊 Báo cáo & Thống kê nghiệp vụ eKYC</div>', elem_classes=['kc-subbar-title'])
                                    btn_refresh_reports = gr.Button("🔄 Cập nhật số liệu", variant="primary", scale=0)
                                    export_csv_btn = gr.Button("📥 Xuất báo cáo CSV", variant="secondary", scale=0)
                                export_file_out = gr.File(label="Tải về tệp báo cáo", visible=False)

                                reports_view = gr.HTML(value=sp.render_reports_dashboard_html())

                gr.HTML('''
                <div id="kc-account-modal" class="kc-modal-backdrop" hidden onclick="if(event.target===this) window.closeKcAccountModal && window.closeKcAccountModal()">
                    <div class="kc-modal-card" role="dialog" aria-modal="true" aria-labelledby="kc-modal-title">
                        <div class="kc-modal-head">
                            <h3 id="kc-modal-title">Thông tin chi tiết tài khoản</h3>
                            <button type="button" class="kc-modal-close" onclick="window.closeKcAccountModal && window.closeKcAccountModal()" aria-label="Đóng">×</button>
                        </div>
                        <div class="kc-modal-body">
                            <div id="kc-modal-profile">
                                <div style="display:flex;align-items:center;gap:14px;padding-bottom:16px;margin-bottom:16px;border-bottom:1px solid #f1f5f9;">
                                    <div class="kc-user-avatar" style="width:50px;height:50px;font-size:18px;">NV</div>
                                    <div>
                                        <div style="font-size:16px;font-weight:800;color:#0f172a;">Nguyễn Văn An</div>
                                        <div style="font-size:12.5px;color:#143cb8;font-weight:600;margin-top:2px;">Trưởng bộ phận Thẩm định eKYC</div>
                                    </div>
                                </div>
                                <div class="kc-info-grid">
                                    <div class="kc-info-label">Mã cán bộ</div><div class="kc-info-val">NV01</div>
                                    <div class="kc-info-label">Phòng ban</div><div class="kc-info-val">Ban Thẩm định &amp; Giám sát Định danh</div>
                                    <div class="kc-info-label">Tên đăng nhập</div><div class="kc-info-val">nguyenvanan.ekyc</div>
                                    <div class="kc-info-label">Quyền nghiệp vụ</div><div class="kc-info-val">Tiếp nhận, Thẩm định, Yêu cầu bổ sung, Phê duyệt / Từ chối</div>
                                    <div class="kc-info-label">Trạng thái</div><div class="kc-info-val" style="color:#15803d;">● Đang hoạt động</div>
                                </div>
                            </div>
                            <div id="kc-modal-password" hidden>
                                <div class="kc-pwd-field">
                                    <label for="kc-pwd-current">Mật khẩu hiện tại</label>
                                    <input id="kc-pwd-current" type="password" placeholder="Nhập mật khẩu hiện tại...">
                                </div>
                                <div class="kc-pwd-field">
                                    <label for="kc-pwd-new">Mật khẩu mới</label>
                                    <input id="kc-pwd-new" type="password" placeholder="Ít nhất 6 ký tự...">
                                </div>
                                <div class="kc-pwd-field">
                                    <label for="kc-pwd-confirm">Xác nhận mật khẩu mới</label>
                                    <input id="kc-pwd-confirm" type="password" placeholder="Nhập lại mật khẩu mới...">
                                </div>
                                <div id="kc-pwd-msg" style="font-size:13px;font-weight:600;min-height:18px;margin-top:4px;"></div>
                            </div>
                        </div>
                        <div class="kc-modal-foot">
                            <button type="button" class="kc-modal-btn-secondary" onclick="window.closeKcAccountModal && window.closeKcAccountModal()">Đóng</button>
                            <button id="kc-modal-action-btn" type="button" class="kc-modal-btn-primary" onclick="if(document.getElementById('kc-modal-password').hidden){window.openKcAccountModal('password')}else{window.submitKcChangePassword()}">Đổi mật khẩu</button>
                        </div>
                    </div>
                </div>

                <div id="kc-logout-overlay" class="kc-modal-backdrop" hidden style="background:#f8fafd;backdrop-filter:none;">
                    <div class="kc-modal-card" style="max-width:400px;">
                        <div class="kc-modal-head" style="background:#143cb8;color:#ffffff;border-bottom:none;">
                            <h3 style="color:#ffffff;">ChủVí eKYC · Đăng nhập Cán bộ</h3>
                        </div>
                        <div class="kc-modal-body">
                            <p style="margin:0 0 14px;font-size:13.5px;color:#475569;">Bạn đã đăng xuất khỏi phiên làm việc. Vui lòng đăng nhập lại để tiếp tục thẩm định hồ sơ.</p>
                            <div class="kc-pwd-field">
                                <label for="kc-login-user">Tên đăng nhập</label>
                                <input id="kc-login-user" type="text" value="nguyenvanan.ekyc">
                            </div>
                            <div class="kc-pwd-field">
                                <label for="kc-login-pass">Mật khẩu</label>
                                <input id="kc-login-pass" type="password" value="••••••">
                            </div>
                            <div id="kc-login-err" style="font-size:13px;color:#dc2626;font-weight:600;min-height:18px;"></div>
                        </div>
                        <div class="kc-modal-foot">
                            <button type="button" class="kc-modal-btn-primary" style="width:100%;" onclick="window.kcStaffLogin && window.kcStaffLogin()">Đăng nhập Cổng Quản lý</button>
                        </div>
                    </div>
                </div>
                ''')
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
        process_match.click(action(process_identity_and_advance),[session,selfie],common,**event_options)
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
                rec_status = record.get('status')
                staff_banner = ''
                if rec_status == 'needs_supplement':
                    staff_banner = '<div style="padding:14px;background:#fff7ed;border:1px solid #fed7aa;border-radius:8px;color:#c2410c;margin-bottom:12px;font-size:13px;"><b>⚠️ CÁN BỘ THẨM ĐỊNH YÊU CẦU BỔ SUNG:</b> Vui lòng kiểm tra yêu cầu và bổ sung lại ảnh/thông tin để được phê duyệt.</div>'
                elif rec_status == 'approved':
                    staff_banner = '<div style="padding:14px;background:#f0fdf4;border:1px solid #bbf7d0;border-radius:8px;color:#15803d;margin-bottom:12px;font-size:13px;"><b>✅ HỒ SƠ ĐÃ ĐƯỢC PHÊ DUYỆT:</b> Định danh eKYC thành công.</div>'
                elif rec_status == 'rejected':
                    staff_banner = '<div style="padding:14px;background:#fef2f2;border:1px solid #fecaca;border-radius:8px;color:#b91c1c;margin-bottom:12px;font-size:13px;"><b>❌ HỒ SƠ BỊ TỪ CHỐI:</b> Do có cảnh báo nguy cơ bị dẫn dụ hoặc thông tin chưa phù hợp.</div>'
                return staff_banner+status+summary_card(report_state(record)),gr.update(value=path,visible=True),gr.update(visible=bool(delivery and delivery['status']!='sent'))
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
            window.triggerEkycAction = function(pid, action) {
                const trigger = document.getElementById('ekyc_table_action_trigger');
                if (!trigger) return;
                const el = trigger.querySelector('textarea') || trigger.querySelector('input');
                if (el) {
                    el.value = pid + '::' + action + '::' + Date.now();
                    el.dispatchEvent(new Event('input', { bubbles: true }));
                    el.dispatchEvent(new Event('change', { bubbles: true }));
                }
            };
        }""")
        all_views = [view_records, view_detail, view_chat, view_reports]
        menu_nav_btns = [nav_btn_records, nav_btn_chat, nav_btn_reports]

        def nav_to_records(search, status, risk):
            return (
                gr.update(visible=True), gr.update(visible=False), gr.update(visible=False), gr.update(visible=False),
                gr.update(variant='primary'), gr.update(variant='secondary'), gr.update(variant='secondary'),
                sp.render_screenshot_table_html(status, risk, search),
                sp.render_metric_cards_html()
            )

        nav_btn_records.click(
            nav_to_records,
            inputs=[staff_search, staff_status_filter, staff_risk_filter],
            outputs=[*all_views, *menu_nav_btns, kc_table_view, kc_metric_display],
            **event_options
        )

        def _resolve_chat_state(c_search, curr_pid=None):
            choices = sp.get_profile_choices(search_text=c_search or "")
            if not choices:
                return (
                    gr.update(choices=[], value=None),
                    '<div class="staff-empty-box">Không tìm thấy hồ sơ phù hợp với bộ lọc hiện tại.</div>'
                )
            valid_ids = [c[1] for c in choices]
            selected = curr_pid if curr_pid in valid_ids else valid_ids[0]
            return gr.update(choices=choices, value=selected), sp.render_chat_html(selected)

        def nav_to_chat(c_search, curr_pid):
            chat_dd_upd, chat_html = _resolve_chat_state(c_search, curr_pid)
            return (
                gr.update(visible=False), gr.update(visible=False), gr.update(visible=True), gr.update(visible=False),
                gr.update(variant='secondary'), gr.update(variant='primary'), gr.update(variant='secondary'),
                chat_dd_upd,
                chat_html
            )

        nav_btn_chat.click(
            nav_to_chat,
            inputs=[chat_search, chat_id_select],
            outputs=[*all_views, *menu_nav_btns, chat_id_select, chat_stream_view],
            **event_options
        )

        def nav_to_reports():
            return (
                gr.update(visible=False), gr.update(visible=False), gr.update(visible=False), gr.update(visible=True),
                gr.update(variant='secondary'), gr.update(variant='secondary'), gr.update(variant='primary'),
                sp.render_reports_dashboard_html()
            )

        nav_btn_reports.click(
            nav_to_reports,
            outputs=[*all_views, *menu_nav_btns, reports_view],
            **event_options
        )

        nav_btn_customer.click(
            lambda: (gr.update(visible=True), gr.update(visible=False)),
            outputs=[portal_customer, portal_staff],
            **event_options
        )
        btn_switch_to_staff.click(
            lambda: (gr.update(visible=False), gr.update(visible=True)),
            outputs=[portal_customer, portal_staff],
            **event_options
        )

        def handle_goto_chat(pid):
            choices = sp.get_profile_choices()
            p = pid or (choices[0][1] if choices else None)
            return (
                gr.update(visible=False), gr.update(visible=False), gr.update(visible=True), gr.update(visible=False),
                gr.update(variant='secondary'), gr.update(variant='primary'), gr.update(variant='secondary'),
                gr.update(value=""),
                gr.update(choices=choices, value=p),
                sp.render_chat_html(p)
            )

        btn_goto_supplement.click(
            handle_goto_chat,
            inputs=[staff_detail_select],
            outputs=[*all_views, *menu_nav_btns, chat_search, chat_id_select, chat_stream_view],
            **event_options
        )

        def handle_filter_table(search, status, risk):
            return (
                sp.render_screenshot_table_html(status, risk, search),
                sp.render_metric_cards_html()
            )

        staff_search.change(
            handle_filter_table,
            inputs=[staff_search, staff_status_filter, staff_risk_filter],
            outputs=[kc_table_view, kc_metric_display],
            **event_options
        )
        staff_search_global.change(
            lambda s: handle_filter_table(s, "Tất cả", "Tất cả"),
            inputs=[staff_search_global],
            outputs=[kc_table_view, kc_metric_display],
            **event_options
        )
        staff_status_filter.change(
            handle_filter_table,
            inputs=[staff_search, staff_status_filter, staff_risk_filter],
            outputs=[kc_table_view, kc_metric_display],
            **event_options
        )
        staff_risk_filter.change(
            handle_filter_table,
            inputs=[staff_search, staff_status_filter, staff_risk_filter],
            outputs=[kc_table_view, kc_metric_display],
            **event_options
        )
        btn_refresh_table.click(
            handle_filter_table,
            inputs=[staff_search, staff_status_filter, staff_risk_filter],
            outputs=[kc_table_view, kc_metric_display],
            **event_options
        )

        chat_search.change(
            _resolve_chat_state,
            inputs=[chat_search, chat_id_select],
            outputs=[chat_id_select, chat_stream_view],
            **event_options
        )

        def handle_table_action(trigger_val, search, status, risk, current_pid, c_search):
            pid_fallback = current_pid or (init_choices[0][1] if init_choices else None)
            if not trigger_val or '::' not in str(trigger_val):
                return (
                    gr.update(visible=True), gr.update(visible=False), gr.update(visible=False), gr.update(visible=False),
                    gr.update(variant='primary'), gr.update(variant='secondary'), gr.update(variant='secondary'),
                    gr.update(), gr.update(),
                    gr.update(),
                    gr.update(), gr.update(),
                    sp.render_screenshot_table_html(status, risk, search),
                    sp.render_metric_cards_html()
                )
            parts = str(trigger_val).split('::')
            pid = parts[0] or pid_fallback
            action = parts[1] if len(parts) > 1 else 'view_detail'

            if action == 'view_detail':
                return (
                    gr.update(visible=False), gr.update(visible=True), gr.update(visible=False), gr.update(visible=False),
                    gr.update(variant='secondary'), gr.update(variant='secondary'), gr.update(variant='secondary'),
                    gr.update(value=pid),
                    sp.render_profile_detail_html(pid),
                    gr.update(),
                    gr.update(value=pid),
                    sp.render_chat_html(pid),
                    sp.render_screenshot_table_html(status, risk, search),
                    sp.render_metric_cards_html()
                )
            elif action == 'chat':
                all_choices = sp.get_profile_choices()
                return (
                    gr.update(visible=False), gr.update(visible=False), gr.update(visible=True), gr.update(visible=False),
                    gr.update(variant='secondary'), gr.update(variant='primary'), gr.update(variant='secondary'),
                    gr.update(value=pid),
                    sp.render_profile_detail_html(pid),
                    gr.update(value=""),
                    gr.update(choices=all_choices, value=pid),
                    sp.render_chat_html(pid),
                    sp.render_screenshot_table_html(status, risk, search),
                    sp.render_metric_cards_html()
                )
            elif action == 'approve':
                sp.change_status_action(pid, 'approved', 'NV01', 'Phê duyệt nhanh từ bảng hồ sơ')
                gr.Info("Đã phê duyệt eKYC thành công cho hồ sơ!")
                new_choices = sp.get_profile_choices()
                chat_dd_upd, chat_html = _resolve_chat_state(c_search, pid)
                return (
                    gr.update(visible=True), gr.update(visible=False), gr.update(visible=False), gr.update(visible=False),
                    gr.update(variant='primary'), gr.update(variant='secondary'), gr.update(variant='secondary'),
                    gr.update(choices=new_choices, value=pid),
                    sp.render_profile_detail_html(pid),
                    gr.update(),
                    chat_dd_upd,
                    chat_html,
                    sp.render_screenshot_table_html(status, risk, search),
                    sp.render_metric_cards_html()
                )
            elif action == 'reject':
                sp.change_status_action(pid, 'rejected', 'NV01', 'Từ chối eKYC từ bảng hồ sơ')
                gr.Warning("Đã từ chối eKYC cho hồ sơ!")
                new_choices = sp.get_profile_choices()
                chat_dd_upd, chat_html = _resolve_chat_state(c_search, pid)
                return (
                    gr.update(visible=True), gr.update(visible=False), gr.update(visible=False), gr.update(visible=False),
                    gr.update(variant='primary'), gr.update(variant='secondary'), gr.update(variant='secondary'),
                    gr.update(choices=new_choices, value=pid),
                    sp.render_profile_detail_html(pid),
                    gr.update(),
                    chat_dd_upd,
                    chat_html,
                    sp.render_screenshot_table_html(status, risk, search),
                    sp.render_metric_cards_html()
                )
            return (
                gr.update(visible=True), gr.update(visible=False), gr.update(visible=False), gr.update(visible=False),
                gr.update(variant='primary'), gr.update(variant='secondary'), gr.update(variant='secondary'),
                gr.update(), gr.update(),
                gr.update(),
                gr.update(), gr.update(),
                sp.render_screenshot_table_html(status, risk, search),
                sp.render_metric_cards_html()
            )

        ekyc_table_action_trigger.change(
            handle_table_action,
            inputs=[ekyc_table_action_trigger, staff_search, staff_status_filter, staff_risk_filter, staff_detail_select, chat_search],
            outputs=[*all_views, *menu_nav_btns, staff_detail_select, staff_detail_view, chat_search, chat_id_select, chat_stream_view, kc_table_view, kc_metric_display],
            **event_options
        )

        staff_detail_select.change(
            lambda pid: sp.render_profile_detail_html(pid),
            inputs=[staff_detail_select],
            outputs=[staff_detail_view],
            **event_options
        )

        def handle_chat_select(pid, c_search):
            if not pid:
                if not sp.get_profile_choices(search_text=c_search or ""):
                    return '<div class="staff-empty-box">Không tìm thấy hồ sơ phù hợp với bộ lọc hiện tại.</div>'
            return sp.render_chat_html(pid)

        chat_id_select.change(
            handle_chat_select,
            inputs=[chat_id_select, chat_search],
            outputs=[chat_stream_view],
            **event_options
        )
        btn_refresh_chat.click(
            _resolve_chat_state,
            inputs=[chat_search, chat_id_select],
            outputs=[chat_id_select, chat_stream_view],
            **event_options
        )

        def handle_staff_approve(pid, note, search, status, risk):
            if not pid:
                gr.Warning("Chưa chọn hồ sơ.")
                return gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip()
            sp.change_status_action(pid, 'approved', 'NV01', note)
            gr.Info("Đã phê duyệt eKYC thành công!")
            new_choices = sp.get_profile_choices()
            return (
                sp.render_screenshot_table_html(status, risk, search),
                sp.render_metric_cards_html(),
                gr.update(choices=new_choices, value=pid),
                sp.render_profile_detail_html(pid),
                sp.render_chat_html(pid),
                ""
            )

        btn_approve_action.click(
            handle_staff_approve,
            inputs=[staff_detail_select, staff_note_input, staff_search, staff_status_filter, staff_risk_filter],
            outputs=[kc_table_view, kc_metric_display, staff_detail_select, staff_detail_view, chat_stream_view, staff_note_input],
            **event_options
        )

        def handle_staff_reject(pid, note, search, status, risk):
            if not pid:
                gr.Warning("Chưa chọn hồ sơ.")
                return gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip()
            sp.change_status_action(pid, 'rejected', 'NV01', note)
            gr.Warning("Đã từ chối eKYC cho hồ sơ!")
            new_choices = sp.get_profile_choices()
            return (
                sp.render_screenshot_table_html(status, risk, search),
                sp.render_metric_cards_html(),
                gr.update(choices=new_choices, value=pid),
                sp.render_profile_detail_html(pid),
                sp.render_chat_html(pid),
                ""
            )

        btn_reject_action.click(
            handle_staff_reject,
            inputs=[staff_detail_select, staff_note_input, staff_search, staff_status_filter, staff_risk_filter],
            outputs=[kc_table_view, kc_metric_display, staff_detail_select, staff_detail_view, chat_stream_view, staff_note_input],
            **event_options
        )

        def handle_staff_review(pid, note, search, status, risk):
            if not pid:
                gr.Warning("Chưa chọn hồ sơ.")
                return gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip()
            sp.change_status_action(pid, 'under_review', 'NV01', note)
            gr.Info("Đã tiếp nhận xử lý hồ sơ!")
            new_choices = sp.get_profile_choices()
            return (
                sp.render_screenshot_table_html(status, risk, search),
                sp.render_metric_cards_html(),
                gr.update(choices=new_choices, value=pid),
                sp.render_profile_detail_html(pid),
                sp.render_chat_html(pid),
                ""
            )

        btn_review_action.click(
            handle_staff_review,
            inputs=[staff_detail_select, staff_note_input, staff_search, staff_status_filter, staff_risk_filter],
            outputs=[kc_table_view, kc_metric_display, staff_detail_select, staff_detail_view, chat_stream_view, staff_note_input],
            **event_options
        )

        def handle_reassign(pid, target_disp, search, status, risk):
            if not pid:
                gr.Warning("Chưa chọn hồ sơ.")
                return gr.skip(), gr.skip()
            target_id = target_disp.split(' - ')[0] if target_disp else 'NV01'
            sp.assign_staff_action(pid, target_id, 'NV01')
            gr.Info(f"Đã phân công hồ sơ cho {target_disp}.")
            return (
                sp.render_screenshot_table_html(status, risk, search),
                sp.render_profile_detail_html(pid)
            )

        btn_reassign_action.click(
            handle_reassign,
            inputs=[staff_detail_select, reassign_select, staff_search, staff_status_filter, staff_risk_filter],
            outputs=[kc_table_view, staff_detail_view],
            **event_options
        )

        def handle_send_supplement_ui(pid, category, details, search, status, risk, c_search):
            if not pid:
                gr.Warning("Chưa chọn hồ sơ.")
                return gr.skip(), gr.skip(), gr.skip(), gr.skip(), gr.skip()
            sp.request_supplement_action(pid, 'NV01', category, details)
            gr.Info("Đã gửi yêu cầu bổ sung tới khách hàng.")
            chat_dd_upd, chat_html = _resolve_chat_state(c_search, pid)
            return (
                sp.render_screenshot_table_html(status, risk, search),
                sp.render_metric_cards_html(),
                sp.render_profile_detail_html(pid),
                chat_dd_upd,
                chat_html
            )

        btn_send_supplement_action.click(
            handle_send_supplement_ui,
            inputs=[chat_id_select, supp_category, supp_detail, staff_search, staff_status_filter, staff_risk_filter, chat_search],
            outputs=[kc_table_view, kc_metric_display, staff_detail_view, chat_id_select, chat_stream_view],
            **event_options
        )

        def handle_send_msg_ui(pid, msg, is_internal):
            if not pid or not msg.strip():
                gr.Warning("Nội dung tin nhắn trống.")
                return gr.skip(), gr.skip()
            sp.add_chat_message(pid, 'NV01', msg, "internal_note" if is_internal else "chat")
            return sp.render_chat_html(pid), ""

        btn_send_direct_msg.click(
            handle_send_msg_ui,
            inputs=[chat_id_select, staff_direct_msg, is_internal_chk],
            outputs=[chat_stream_view, staff_direct_msg],
            **event_options
        )

        def handle_cust_reply_ui(pid, reply):
            if not pid or not reply.strip():
                gr.Warning("Nội dung phản hồi trống.")
                return gr.skip(), gr.skip()
            sp.customer_reply_action(pid, reply)
            gr.Info("Khách hàng đã phản hồi.")
            return sp.render_chat_html(pid), ""

        btn_cust_reply_action.click(
            handle_cust_reply_ui,
            inputs=[chat_id_select, cust_reply_txt],
            outputs=[chat_stream_view, cust_reply_txt],
            **event_options
        )

        btn_refresh_reports.click(
            lambda: sp.render_reports_dashboard_html(),
            outputs=[reports_view],
            **event_options
        )

        def handle_export_csv():
            path = sp.export_profiles_csv()
            return gr.update(value=path, visible=True)

        export_csv_btn.click(
            handle_export_csv,
            outputs=[export_file_out],
            **event_options
        )

        app.load(restore_session,inputs=browser_token,
                 outputs=common+[browser_token,front,back,selfie,consent,review,q1,q2,q3,q4,q5,preview],**event_options)
    return app

if __name__=='__main__':
    import threading
    from engines import warmup_ocr, warmup_identity
    print('Đang chuẩn bị OCR. Chờ thông báo địa chỉ web trước khi sử dụng...',flush=True)
    warmup_ocr()
    def _bg_warmup_identity():
        try:
            warmup_identity()
            print('Mô hình chân dung và so khớp khuôn mặt đã sẵn sàng.',flush=True)
        except Exception as exc:
            print('Chưa nạp sẵn mô hình so khớp: '+type(exc).__name__,flush=True)
    threading.Thread(target=_bg_warmup_identity,name='app-identity-warmup',daemon=True).start()
    build_app().queue().launch(server_name='127.0.0.1',server_port=int(os.environ.get('CHUVI_PORT','7860')),inbrowser=False,share=False,css=CSS,head=HEAD_JS,allowed_paths=[str(ROOT)])
