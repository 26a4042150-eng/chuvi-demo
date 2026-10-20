"""ChủVí eKYC 2.0: a gated, session-scoped educational onboarding flow."""
import html
import json
import os
from pathlib import Path
os.environ.setdefault('GRADIO_ANALYTICS_ENABLED','False')
import gradio as gr
import workflow as flow
from core import YES,NO,UNKNOWN

ROOT=Path(__file__).resolve().parent
TITLE='ChủVí — eKYC và cảnh báo nguy cơ bị dẫn dụ'

def esc(value):
    return html.escape(str(value))

def box(title,text,badge='Đang chờ',kind='pending'):
    return f'<div class="result-card {esc(kind)}"><span class="status-tag">{esc(badge)}</span><h3>{esc(title)}</h3><p>{esc(text)}</p></div>'

def pairs(items):
    return '<div class="kv-grid">'+''.join(f'<div><small>{esc(k)}</small><strong>{esc(v or "Chưa có kết quả")}</strong></div>' for k,v in items)+'</div>'

def document_card(state):
    d=state.get('document')
    if not d:
        return box('Thông tin giấy tờ','Thêm ảnh hai mặt và bấm Xử lý giấy tờ. OCR là một phần trong eKYC.')
    if d['status']=='error':
        return box('Chưa đọc được giấy tờ','Lỗi '+d.get('error','Unknown')+'. Hãy kiểm tra ảnh, mô hình và thử lại. Không có dữ liệu thay thế.','Cần thử lại','warn')
    status='Đọc đủ 3 trường' if d['status']=='complete' else 'Còn thiếu thông tin'
    notes=' '.join(d.get('notes',[]))
    return ('<div class="result-card"><span class="status-tag">'+esc(status)+'</span><h3>Kết quả đọc giấy tờ</h3>'
            +pairs([(k,d['fields'].get(k)) for k in flow.REQUIRED])
            +f'<p>Thời gian OCR: {d["seconds"]:.2f} giây. Hãy kiểm tra với ảnh gốc.</p>'
            +f'<p>{esc(d["back_check"])}</p><details><summary>Gợi ý chất lượng ảnh</summary><p>{esc(notes)}</p></details>'
            +'<div class="result-note">Chưa xác thực căn cước thật/giả, NFC hoặc dữ liệu dân cư.</div></div>')

def portrait_card(state):
    p=state.get('portrait')
    if not p:
        return box('Kiểm tra chân dung','Chụp một ảnh chính diện rõ. Bước này kiểm tra số khuôn mặt và tín hiệu chống ảnh giả mạo.')
    if p['status']=='error':
        return box('Chưa kiểm tra được chân dung','Lỗi '+p.get('error','Unknown')+'. Có thể ảnh không có đúng một khuôn mặt hoặc mô hình chưa sẵn sàng. Hồ sơ sẽ cần kiểm tra thêm.','Chưa có kết quả','warn')
    signal='Chưa thấy tín hiệu giả mạo theo mô hình' if p['pad_signal'] else 'Có tín hiệu ảnh giả mạo theo mô hình'
    return (box(signal,'Đây là kiểm tra ảnh tĩnh thử nghiệm. Kết quả không chứng minh người thật đang hiện diện và có thể sai.',
                'Cần xác minh bổ sung','warn')+f'<div class="detail-card">'+pairs([('Khuôn mặt',str(p['face_count'])),('Thời gian',f'{p["seconds"]:.2f} giây')])
            +f'<details><summary>Chi tiết mô hình</summary><p>{esc(p["model"])} · Điểm tín hiệu: {p["model_score"]:.4f}. Không phải xác suất danh tính đúng. Chưa đo hiệu quả trên tập kiểm thử độc lập.</p></details></div>')

def matching_card(state):
    m=state.get('matching')
    if not m:
        return box('Đối chiếu khuôn mặt','So sánh khuôn mặt trên mặt trước giấy tờ với ảnh chân dung đã dùng ở bước 4.')
    if m['status']=='error':
        return box('Chưa so khớp được — hãy thử lại','Lỗi '+m.get('error','Unknown')+'. Chụp lại ảnh rõ, chỉ một khuôn mặt rồi so khớp lại. Chưa thể tiếp tục.','Thử lại','warn')
    passed=flow.matching_passes(m)
    return (box('KHỚP KHUÔN MẶT' if passed else 'CHƯA KHỚP — HÃY THỬ LẠI',
                'Điểm tương đồng đã trên 75%. Bạn có thể chuyển sang kiểm tra quyền chủ động.' if passed else
                'Điểm tương đồng chưa trên 75%. Bấm Chụp lại chân dung, chụp chính diện đủ sáng; nếu ảnh trên giấy tờ mờ, quay lại bước giấy tờ. Chưa thể tiếp tục.',
                'Khớp' if passed else 'Thử lại','done' if passed else 'warn')
            +'<div class="detail-card">'+pairs([('Điểm tương đồng',f'{m["similarity_percent"]:.2f}%'),('Điều kiện khớp','Trên 75,00%'),('Thời gian',f'{m["seconds"]:.2f} giây')])
            +'<p>Đây là điểm tương đồng quy đổi, không phải xác suất xác minh đúng danh tính.</p>'
            +f'<details><summary>Cách tính điểm</summary><p>Điểm = 100 × (1 − khoảng cách cosine), giới hạn 0–100 và làm tròn 2 chữ số. Khoảng cách: {m["distance"]:.4f}. Đúng 75,00% vẫn yêu cầu thử lại. Không tương đương điểm của CVS.</p></details></div>')

def summary_card(state):
    report=flow.public_report(state)
    checks=report['checks']
    rows=[('Quyền sử dụng ảnh','Đã đồng ý' if checks['consent'] else 'Chưa đồng ý'),
          ('Đọc thông tin mặt trước','Đủ 3 trường' if checks['ocr_complete'] else 'Chưa đủ'),
          ('Ảnh mặt sau','Đã nhận, chưa xác thực' if checks['back_received'] else 'Chưa nhận'),
          ('Đối chiếu thông tin','Người dùng đã đối chiếu' if checks['information_reviewed'] else 'Chưa đối chiếu'),
          ('Chống ảnh giả mạo','Chưa thấy tín hiệu' if checks['passive_pad_signal'] is True else 'Cần kiểm tra thêm'),
          ('Người thật đang hiện diện','Chưa xác nhận'),
          ('So khớp khuôn mặt',f'Khớp · {checks["face_similarity_percent"]:.2f}%' if checks['face_matched'] is True and checks['face_similarity_percent'] is not None else 'Chưa khớp / chưa có kết quả'),
          ('Giấy tờ thật, NFC, dữ liệu dân cư','Chưa tích hợp')]
    risk=report.get('rules') or {}
    reasons=''.join('<li>'+esc(reason)+'</li>' for reason in risk.get('reasons',[]))
    return ('<div class="result-card"><span class="status-tag">Hồ sơ minh họa</span><h3>'+esc(report['result'])+'</h3>'
            +pairs(rows)+'<ul>'+reasons+'</ul><div class="result-note">Chưa phê duyệt eKYC, chưa mở tài khoản ngân hàng. Kết quả cần được người có thẩm quyền kiểm tra.</div></div>')

def sidebar(state):
    return '<div class="brand">ChủVí<span>ĐỊNH DANH CÓ CHỦ ĐỘNG</span></div><div class="side-caption">QUY TRÌNH eKYC</div>'

def menu_items(step):
    """Only steps strictly before the current screen may be opened from the menu."""
    return [{'value':f'{"✓  " if i<step else ""}{i+1}. {label}',
             'interactive':i<step,'variant':'primary' if i==step else 'secondary'}
            for i,label in enumerate(flow.STEPS)]

CSS='''
:root {--navy:#071e30;--red:#ec253e;--muted:#607186;--border:#e2e8ef;}
.gradio-container {max-width:1500px!important;margin:auto!important;background:#f4f7fb!important;font-family:Arial,sans-serif!important;}
footer {display:none!important;} #shell{gap:0!important;align-items:stretch!important;}
#sidebar {background:var(--navy)!important;border-radius:16px 0 0 16px!important;padding:0!important;min-width:245px!important;}
#sidebar .html-container{padding:0!important;} .brand{font-size:32px;font-weight:800;color:white;padding:32px 25px;border-bottom:3px solid var(--red);letter-spacing:-1px;}
#sidebar{gap:0!important;}
.gradio-container #sidebar .step-nav-button{display:block;text-align:left!important;justify-content:flex-start!important;border:0!important;border-radius:0!important;background:transparent!important;color:#adc1d0!important;padding:18px 22px!important;min-height:60px!important;font-size:13px!important;opacity:1!important;}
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
@media(max-width:800px){#sidebar{border-radius:12px!important;min-width:100%!important;}.brand{padding:18px 22px;}.side-caption,.side-foot{display:none;}.step-item{display:inline-flex;padding:8px 10px;font-size:11px;}.step-item.active{padding-left:10px;}.step-item span{width:22px;height:22px;}#main{padding:18px!important;}.kv-grid{grid-template-columns:1fr;}.topbar{gap:12px;}}
'''

def build_app():
    with gr.Blocks(title=TITLE,delete_cache=(600,600)) as app:
        session=gr.State(flow.fresh_session,time_to_live=3600)
        with gr.Row(elem_id='shell'):
            with gr.Column(scale=1,min_width=245,elem_id='sidebar'):
                nav=gr.HTML(sidebar(flow.fresh_session()))
                nav_buttons=[gr.Button(**item,elem_classes=['step-nav-button'],elem_id=f'step-nav-{i+1}')
                             for i,item in enumerate(menu_items(0))]
                gr.HTML('<div class="side-foot">Bản thực hành 2.0<br>Bấm bước trước để quay lại.<br>Đi tiếp bằng nút trong từng bước.</div>')
            with gr.Column(scale=4,min_width=540,elem_id='main'):
                gr.HTML('<div class="topbar"><b>ChủVí / Định danh trực tuyến</b><span class="pill">Bản thực hành · Chạy cục bộ</span></div>')
                progress=gr.HTML()
                notice=gr.HTML()
                panels=[]
                with gr.Group(visible=True,elem_classes=["stage-panel"]) as p0:
                    gr.Markdown('## Bạn hiểu rõ trước khi bắt đầu\nChủVí kết hợp quy trình định danh điện tử với cảnh báo nguy cơ bị dẫn dụ khi mở tài khoản ngân hàng trực tuyến.')
                    gr.HTML('<div class="helpbox"><b>Quy trình gồm 7 bước</b><br>Đồng ý → Giấy tờ hai mặt & OCR → Đối chiếu thông tin → Chân dung & chống giả mạo ảnh → So khớp khuôn mặt → Cảnh báo ChủVí → Tổng hợp hồ sơ.</div>')
                    gr.Markdown('Ảnh chỉ xử lý trên máy, có tệp tạm của Gradio. Chỉ dùng ảnh bạn có quyền sử dụng. Không gửi ảnh tới CVS hay ngân hàng. Bản mẫu chưa thể xác thực căn cước thật/giả, dữ liệu dân cư hoặc chứng minh người thật đang hiện diện.')
                    consent=gr.Checkbox(label='Tôi có quyền sử dụng ảnh và đồng ý xử lý cục bộ cho bài thực hành.',value=False)
                    start=gr.Button('Bắt đầu định danh',variant='primary')
                panels.append(p0)
                with gr.Group(visible=False,elem_classes=["stage-panel"]) as p1:
                    gr.Markdown('## Ảnh giấy tờ tùy thân\nChọn mặt trước và mặt sau CCCD/căn cước. Chụp sát thẻ, đủ bốn góc, tránh lóa và để chữ đúng chiều.')
                    with gr.Row():
                        with gr.Column(scale=1):
                            with gr.Row():
                                front=gr.Image(type='filepath',label='Mặt trước',sources=['upload'],height=220)
                                back=gr.Image(type='filepath',label='Mặt sau',sources=['upload'],height=220)
                            sample_docs=gr.Button('Dùng phiếu mẫu hai mặt (không phải căn cước)')
                            with gr.Accordion('Chỉnh ảnh mặt trước',open=False):
                                rotation=gr.Dropdown([('Giữ nguyên',0),('Xoay 90°',90),('Xoay 180°',180),('Xoay 270°',270)],value=0,label='Xoay theo chiều kim đồng hồ')
                                autocrop=gr.Checkbox(value=True,label='Tự cắt/căn thẻ — tắt nếu ảnh xem trước bị mất chữ')
                                thorough=gr.Checkbox(value=False,label='Thử thêm lượt tăng tương phản nếu thiếu trường')
                            process_doc=gr.Button('Xử lý giấy tờ',variant='primary')
                        with gr.Column(scale=1):
                            doc_result=gr.HTML(document_card(flow.fresh_session()))
                            with gr.Accordion('Ảnh mặt trước sau xử lý',open=False):
                                preview=gr.Image(interactive=False,label='Kiểm tra còn đủ chữ và đúng chiều',height=230)
                    gr.Markdown('**Mặt sau:** bản cục bộ mới nhận ảnh và gợi ý chất lượng, chưa OCR mặt sau hay kiểm tra hai ảnh thuộc cùng một thẻ. Lần đầu nạp mô hình có thể mất vài phút.')
                    with gr.Row():
                        back1=gr.Button('Quay lại')
                        next1=gr.Button('Đối chiếu thông tin →',variant='primary')
                panels.append(p1)
                with gr.Group(visible=False,elem_classes=["stage-panel"]) as p2:
                    gr.Markdown('## Đối chiếu thông tin trên giấy tờ\nSo sánh từng trường với ảnh gốc. OCR đọc được không có nghĩa giấy tờ là thật.')
                    review_result=gr.HTML()
                    review=gr.Checkbox(label='Tôi đã đối chiếu họ tên, ngày sinh và số định danh với ảnh gốc; thông tin đang đúng.',value=False)
                    with gr.Row():
                        back2=gr.Button('Thông tin sai / chụp lại')
                        next2=gr.Button('Xác nhận & chụp chân dung →',variant='primary')
                panels.append(p2)
                with gr.Group(visible=False,elem_classes=["stage-panel"]) as p3:
                    gr.Markdown('## Chân dung & kiểm tra người thật\nNhìn thẳng, bỏ khẩu trang/kính tối, đủ sáng và chỉ có một người. Ưu tiên chụp bằng camera.')
                    with gr.Row():
                        with gr.Column():
                            selfie=gr.Image(type='filepath',sources=['webcam','upload'],label='Chụp chân dung / tải ảnh được phép sử dụng',height=310)
                            sample_selfie=gr.Button('Dùng ảnh chân dung mẫu có sẵn')
                            gr.Markdown('Ảnh mẫu là ảnh NASA có sẵn, không dùng để chứng minh người thật. Chụp qua camera ở đây cũng chưa xác nhận nguồn video đáng tin cậy.')
                            process_live=gr.Button('Kiểm tra chân dung & chống ảnh giả mạo',variant='primary')
                        with gr.Column():
                            live_result=gr.HTML(portrait_card(flow.fresh_session()))
                    gr.HTML('<div class="helpbox"><b>Phạm vi liveness:</b> dùng mô hình chống giả mạo ảnh tĩnh thử nghiệm. Chưa có thử thách quay đầu/ngẫu nhiên, video chống phát lại hoặc phát hiện deepfake đạt chuẩn. Kết quả luôn cần xác minh bổ sung.</div>')
                    with gr.Row():
                        back3=gr.Button('Quay lại thông tin')
                        next3=gr.Button('Tiếp tục so khớp →',variant='primary')
                panels.append(p3)
                with gr.Group(visible=False,elem_classes=["stage-panel"]) as p4:
                    gr.Markdown('## So khớp khuôn mặt\nSo sánh khuôn mặt trên giấy tờ với chính ảnh chân dung ở bước trước. Điểm tương đồng phải **trên 75%** mới được tiếp tục; từ 75% trở xuống cần thử lại. Đây không phải xác suất xác minh đúng danh tính.')
                    match_result=gr.HTML(matching_card(flow.fresh_session()))
                    process_match=gr.Button('So khớp giấy tờ và chân dung',variant='primary')
                    with gr.Row():
                        back4=gr.Button('Chụp lại chân dung')
                        next4=gr.Button('Kiểm tra quyền chủ động →',variant='primary')
                panels.append(p4)
                with gr.Group(visible=False,elem_classes=["stage-panel"]) as p5:
                    gr.Markdown('## ChủVí · Bạn có đang tự quyết định?\nNgay cả khi khuôn mặt khớp, người mở tài khoản vẫn có thể bị dẫn dụ. Câu trả lời giúp xác định nội dung hỗ trợ, không kết luận gian lận.')
                    with gr.Row():
                        with gr.Column(scale=3):
                            choices=[NO,YES,UNKNOWN]
                            reward=gr.Radio(choices,value=UNKNOWN,label='Có ai hứa trả tiền hoặc tặng quà để bạn mở tài khoản?')
                            handover=gr.Radio(choices,value=UNKNOWN,label='Bạn có dự định giao mật khẩu, OTP hoặc quyền sử dụng tài khoản?')
                            stranger=gr.Radio(choices,value=UNKNOWN,label='Bạn có đang làm theo yêu cầu của người lạ?')
                            unsure=gr.Radio(choices,value=UNKNOWN,label='Bạn có chưa hiểu hoặc chưa tự quyết định mục đích mở tài khoản?')
                            with gr.Row():
                                normal=gr.Button('Minh họa: tự sử dụng',size='sm')
                                induced=gr.Button('Minh họa: giao tài khoản',size='sm')
                        with gr.Column(scale=2):
                            gr.HTML(box('Quyền chủ động là của bạn','Không cung cấp OTP, mật khẩu hoặc giao quyền điều khiển tài khoản. Nếu bị thúc ép, hãy tạm dừng và liên hệ ngân hàng qua kênh chính thức.','ChủVí đồng hành','warn'))
                    with gr.Row():
                        back5=gr.Button('Quay lại so khớp')
                        finish=gr.Button('Tổng hợp hồ sơ →',variant='primary')
                panels.append(p5)
                with gr.Group(visible=False,elem_classes=["stage-panel"]) as p6:
                    gr.Markdown('## Kết quả hồ sơ eKYC minh họa\nTổng hợp những bước đã chạy và những kiểm tra còn thiếu. Không tự phê duyệt tài khoản.')
                    summary=gr.HTML()
                    with gr.Accordion('Báo cáo dùng cho thuyết trình — không chứa thông tin định danh',open=False):
                        report=gr.Code(language='json',label='Báo cáo trạng thái')
                    with gr.Row():
                        back6=gr.Button('Xem lại cảnh báo')
                        restart=gr.Button('Bắt đầu hồ sơ mới',variant='primary')
                panels.append(p6)
                with gr.Accordion('Bạn cần hỗ trợ ngay?',open=False):
                    gr.Markdown('Bạn có thể dừng ở bất kỳ bước nào. Không giao OTP/mật khẩu cho người khác. Liên hệ ngân hàng bằng ứng dụng, website hoặc số điện thoại chính thức bạn tự kiểm tra. ChủVí không gọi điện hay gửi hồ sơ của bạn cho bất kỳ ai.')
        common=[session,nav,progress,notice]+panels+[doc_result,review_result,live_result,match_result,summary,report,next4]+nav_buttons
        def draw(s,message=''):
            step=s['step']
            bar=f'<div class="progress-label"><b>{step+1:02d} · {esc(flow.STEPS[step])}</b><span>Bước {step+1} / 7</span></div><div class="progress-track"><i style="width:{(step+1)/7*100:.2f}%"></i></div>'
            warning=f'<div class="notice">{esc(message)}</div>' if message else ''
            return [s,sidebar(s),bar,warning]+[gr.update(visible=i==step) for i in range(7)]+[
                document_card(s),document_card(s),portrait_card(s),matching_card(s),summary_card(s),
                json.dumps(flow.public_report(s),ensure_ascii=False,indent=2) if step==6 else '',
                gr.update(interactive=flow.matching_passes(s.get('matching')))]+[gr.update(**item) for item in menu_items(step)]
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
                return draw(changed)+[image]
            except flow.FlowError as exc:
                return draw(s,str(exc))+[None]
        process_doc.click(run_documents,[session,front,back,rotation,autocrop,thorough],common+[preview],**event_options)
        next1.click(action(flow.open_review),session,common,**event_options)
        next2.click(action(flow.confirm_review),[session,review],common,**event_options)
        process_live.click(action(flow.process_portrait),[session,selfie],common,**event_options)
        next3.click(action(flow.open_matching),session,common,**event_options)
        process_match.click(action(flow.process_matching),session,common,**event_options)
        next4.click(action(flow.open_risk),session,common,**event_options)
        finish.click(action(flow.finish_risk),[session,reward,handover,stranger,unsure],common,**event_options)
        for button,destination in [(back1,0),(back2,1),(back3,2),(back4,3),(back5,4),(back6,5)]:
            button.click(action(lambda s,target=destination:flow.back_to(s,target)),session,common,**event_options)
        for destination,button in enumerate(nav_buttons):
            button.click(action(lambda s,target=destination:flow.back_to(s,target)),session,common,**event_options)
        def changed_doc(s):
            return draw(flow.invalidate(s,1),'Ảnh hoặc cách xử lý giấy tờ đã đổi. Hãy xử lý lại; kết quả các bước sau đã được xóa.')+[None,False]
        for component in (front,back,rotation,autocrop,thorough):
            component.change(changed_doc,session,common+[preview,review],**event_options)
        def changed_selfie(s):
            return draw(flow.invalidate(s,3),'Ảnh chân dung đã đổi. Hãy kiểm tra lại chân dung và so khớp.')
        selfie.change(changed_selfie,session,common,**event_options)
        def changed_review(s):
            return draw(flow.invalidate(s,2))
        review.change(changed_review,session,common,**event_options)
        for answer in (reward,handover,stranger,unsure):
            answer.change(lambda s:draw(flow.invalidate(s,5)),session,common,**event_options)
        consent.change(lambda s:draw(flow.fresh_session()),session,common,**event_options)
        sample_docs.click(lambda:(str(ROOT/'samples/front_ekyc_demo.png'),str(ROOT/'samples/back_ekyc_demo.png')),
                          outputs=[front,back],**event_options)
        sample_selfie.click(lambda:str(ROOT/'samples/selfie_mau.png'),outputs=selfie,**event_options)
        normal.click(lambda:[NO,NO,NO,NO],outputs=[reward,handover,stranger,unsure],**event_options)
        induced.click(lambda:[YES,YES,YES,NO],outputs=[reward,handover,stranger,unsure],**event_options)
        def reset():
            return draw(flow.fresh_session())+[None,None,None,False,False,UNKNOWN,UNKNOWN,UNKNOWN,UNKNOWN,0,True,False,None]
        restart.click(reset,outputs=common+[front,back,selfie,consent,review,reward,handover,stranger,unsure,rotation,autocrop,thorough,preview],**event_options)
        app.load(lambda:draw(flow.fresh_session()),outputs=common,**event_options)
    return app

if __name__=='__main__':
    build_app().queue().launch(server_name='127.0.0.1',server_port=int(os.environ.get('CHUVI_PORT','7860')),inbrowser=True,share=False,css=CSS)

