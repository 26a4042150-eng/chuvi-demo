"""Run locally with: python app.py"""
import json
import os
from time import perf_counter
from pathlib import Path
from datetime import datetime, timezone
os.environ.setdefault('GRADIO_ANALYTICS_ENABLED', 'False')
import gradio as gr
from core import YES, NO, UNKNOWN, evaluate_rules, decision
from engines import inspect_document, compare_faces

ROOT = Path(__file__).resolve().parent

def analyze_steps(document, selfie, reference, consent, reward, handover, stranger, unsure,
                  rotation=0, autocrop=True, thorough=False, only_ocr=False, progress=gr.Progress()):
    started = perf_counter()
    empty = [['Họ và tên', ''], ['Ngày sinh', ''], ['Số định danh', '']]
    if not consent:
        yield ('## Chưa xử lý\nVui lòng xác nhận quyền sử dụng ảnh trước khi chạy.',
                empty, [], 'Chưa chạy OCR.', 'Chưa so khớp.', 'Chưa đánh giá.', None, '')
        return
    risk = evaluate_rules(reward, handover, stranger, unsure)
    fields, raw = {}, []
    ocr_ok, face_ok = False, False
    ocr_status, face_status = 'Chưa có ảnh giấy tờ.', 'Chưa có đủ ảnh để so khớp.'
    face_result = None
    preview, timings = None, {}
    if document:
        progress(0.15, desc='Đang đọc ảnh bằng OCR; lần đầu có thể cần tải mô hình')
        try:
            ocr = inspect_document(document, rotation, autocrop, thorough)
            fields, raw, preview = ocr['fields'], ocr['rows'], ocr['preview']
            timings['ocr_seconds'] = ocr['seconds']
            missing = [key for key, value in fields.items() if not value]
            ocr_ok = bool(raw) and not missing
            ocr_status = ('Đã đọc đủ ba trường mẫu. Hãy đối chiếu với ảnh gốc; OCR có thể đọc sai.' if ocr_ok
                          else 'OCR chưa đọc đủ trường: ' + ', '.join(missing) + '. Không coi ký tự nhiễu là thông tin đã xác minh.')
            ocr_status += f"\n\n**OCR: {ocr['seconds']:.2f} giây · {ocr['passes']} lượt.** Điểm OCR không phải xác suất thông tin đúng."
            ocr_status += f" Trong đó nạp mô hình: {ocr.get('model_load_seconds', 0):.2f} giây."
            ocr_status += '\n\n' + '\n'.join('- ' + note for note in ocr['notes'])
        except Exception as exc:
            ocr_status = ('OCR chưa thực hiện được — ' + type(exc).__name__ +
                          '. Kiểm tra thư viện, kết nối tải mô hình và dung lượng; xem HƯỚNG DẪN. Không dùng kết quả giả thay thế.')
        # Show OCR immediately instead of waiting for TensorFlow/face model startup.
        yield ('## Đã xong OCR\nĐang xử lý bước tiếp theo…',
               [[k, fields.get(k, '')] for k, _ in empty], raw, ocr_status,
               'Đang chuẩn bị so khớp…' if not only_ocr else 'Chế độ chỉ OCR.',
               risk['level'] + '\n' + '\n'.join(risk['reasons']), preview, '')
    if only_ocr:
        face_status = 'Bạn đã chọn chỉ OCR; chưa chạy so khớp khuôn mặt.'
    if not only_ocr and selfie and (reference or document):
        progress(0.6, desc='Đang so khớp khuôn mặt; lần đầu có thể cần tải mô hình')
        try:
            face_started = perf_counter()
            face_result = compare_faces(document, selfie, reference, rotation, autocrop)
            timings['face_seconds'] = round(perf_counter() - face_started, 2)
            face_ok = face_result['matched']
            face_status = (
                ('KHỚP theo mô hình' if face_ok else 'KHÔNG KHỚP theo mô hình') +
                f"\n\nKhoảng cách: {face_result['distance']:.4f}; ngưỡng thư viện: {face_result['threshold']:.4f}. "
                'Đây không phải phần trăm chắc chắn.\n\nNguồn đối chiếu: ' + face_result['reference'] +
                '.\n\nChưa kiểm tra người thật/chống ảnh chụp lại. Nếu ảnh có nhiều khuôn mặt, hãy chụp lại chỉ một người.'
            )
            face_status += f"\n\n**So khớp: {timings['face_seconds']:.2f} giây.**"
        except Exception as exc:
            face_status = ('Chưa so khớp được — ' + type(exc).__name__ +
                           '. Có thể không tìm thấy khuôn mặt hoặc chưa tải được mô hình. Hãy dùng ảnh rõ, một khuôn mặt và xem HƯỚNG DẪN.')
    title, explanation = decision(ocr_ok, face_ok, risk)
    progress(0.95, desc='Đang tổng hợp cảnh báo và báo cáo')
    reasons = '\n'.join('- ' + reason for reason in risk['reasons']) or '- Không có câu trả lời kích hoạt quy tắc; điều này không chứng minh an toàn.'
    risk_text = ('### ' + risk['level'] + '\n' + reasons +
                 '\n\nKhông chia sẻ OTP, mật khẩu hoặc quyền điều khiển tài khoản. Nếu chưa rõ mục đích, hãy dừng và hỏi ngân hàng.')
    summary = ('## ' + title + '\n' + explanation +
               '\n\n**Phạm vi:** OCR + đối chiếu hai ảnh + quy tắc minh bạch. Không xác nhận căn cước thật, không kết nối ngân hàng, không đọc chip NFC.')
    timings['total_seconds'] = round(perf_counter() - started, 2)
    summary += f"\n\n**Tổng thời gian: {timings['total_seconds']:.2f} giây.** Lần đầu có thể chậm do nạp/tải mô hình."
    report = {
        'prototype': 'ChuVi 1.1', 'time_utc': datetime.now(timezone.utc).isoformat(),
        'timings': timings,
        'result': title, 'ocr_complete': ocr_ok,
        'missing_fields': [k for k in ('Họ và tên', 'Ngày sinh', 'Số định danh') if not fields.get(k)],
        'face_comparison': face_result,
        'rules': risk,
        'limitations': ['Không kiểm tra người thật', 'Không xác thực giấy tờ hoặc dữ liệu dân cư',
                        'Câu trả lời tự khai, chưa chứng minh khả năng phát hiện lừa đảo'],
    }
    # No names, full identity numbers, answers or images in this report.
    yield summary, [[k, fields.get(k, '')] for k, _ in empty], raw, ocr_status, face_status, risk_text, preview, json.dumps(report, ensure_ascii=False, indent=2)


def analyze(*args, **kwargs):
    """Synchronous entry for tests and scripts; UI streams OCR before face matching."""
    return list(analyze_steps(*args, **kwargs))[-1]

CSS = '''
.gradio-container {max-width: 1160px !important; margin: auto;}
#hero {background: linear-gradient(120deg,#102b46,#126a6a); padding: 28px; border-radius: 18px;}
#hero * {color: white !important;}
footer {display: none !important;}
'''

def build_app():
    with gr.Blocks(title='ChủVí — Bản mẫu học tập', delete_cache=(600, 600)) as demo:
        gr.Markdown('# ChủVí\nMở tài khoản với sự hiểu biết và quyền chủ động của bạn.\n\n**Bản mẫu học tập • Chạy cục bộ • Chưa phải hệ thống eKYC ngân hàng**', elem_id='hero')
        gr.Markdown('**Bản 1.1** · Chỉ dùng ảnh mẫu hoặc ảnh bạn có quyền sử dụng. Xử lý trên máy; lần đầu nạp mô hình có thể mất hàng chục giây, tải mô hình lần đầu cần mạng. Xem thời gian riêng ở từng tab. Kết quả không phải phê duyệt mở tài khoản.')
        with gr.Row():
            with gr.Column():
                gr.Markdown('### 1 · Giấy tờ và khuôn mặt')
                document = gr.Image(type='filepath', label='Ảnh giấy tờ / phiếu dữ liệu mẫu', sources=['upload'], height=220)
                gr.Markdown('**Chụp mặt trước thẻ**, sát khung hình, đủ bốn góc, chữ nằm ngang, tránh lóa. Đọc được chữ khi phóng to ảnh mới có cơ hội OCR tốt.')
                with gr.Accordion('Chỉnh ảnh và tốc độ OCR', open=True):
                    rotation = gr.Dropdown([('Giữ nguyên', 0), ('90° theo chiều kim đồng hồ', 90), ('180°', 180), ('270° theo chiều kim đồng hồ', 270)], value=0, label='Xoay ảnh giấy tờ')
                    autocrop = gr.Checkbox(value=True, label='Tự tìm viền và cắt thẻ — tắt nếu ảnh xem trước bị cắt sai')
                    thorough = gr.Checkbox(value=False, label='Thử thêm lượt tăng tương phản nếu thiếu trường (chậm hơn)')
                    only_ocr = gr.Checkbox(value=False, label='Chỉ thử OCR, bỏ qua so khớp mặt')
                selfie = gr.Image(type='filepath', label='Ảnh selfie (một khuôn mặt rõ)', sources=['upload', 'webcam'], height=220)
                with gr.Accordion('Ảnh đối chiếu riêng (tùy chọn)', open=False):
                    gr.Markdown('Nếu để trống, hệ thống tìm khuôn mặt trên ảnh giấy tờ. Nếu tải ảnh riêng, kết quả chỉ là so khớp hai ảnh, không chứng minh ảnh thuộc giấy tờ.')
                    reference = gr.Image(type='filepath', label='Ảnh chân dung đối chiếu riêng', sources=['upload'], height=220)
                consent = gr.Checkbox(label='Tôi có quyền sử dụng các ảnh và đồng ý xử lý cục bộ cho bài thực hành.', value=False)
                sample_button = gr.Button('Dùng bộ ảnh mẫu để thử chức năng')
                gr.Markdown('Bộ mẫu gồm phiếu giả lập và hai phiên bản của cùng ảnh NASA; chỉ kiểm tra luồng chương trình, không đo độ chính xác nhận dạng.')
            with gr.Column():
                gr.Markdown('### 2 · Bạn có đang chủ động mở tài khoản?\nCâu trả lời dùng để chọn cảnh báo hỗ trợ, không kết luận gian lận.')
                choices = [NO, YES, UNKNOWN]
                reward = gr.Radio(choices, value=UNKNOWN, label='Có ai hứa trả tiền/tặng quà để bạn mở tài khoản?')
                handover = gr.Radio(choices, value=UNKNOWN, label='Bạn có dự định giao mật khẩu, OTP hoặc quyền sử dụng tài khoản?')
                stranger = gr.Radio(choices, value=UNKNOWN, label='Bạn có đang mở tài khoản theo yêu cầu của người lạ?')
                unsure = gr.Radio(choices, value=UNKNOWN, label='Bạn có chưa hiểu hoặc chưa tự quyết định mục đích mở tài khoản?')
                gr.Markdown('**Điền nhanh tình huống minh họa**')
                with gr.Row():
                    normal_case = gr.Button('Tự sử dụng', size='sm')
                    handover_case = gr.Button('Giao tài khoản', size='sm')
                    unsure_case = gr.Button('Chưa hiểu', size='sm')
                normal_case.click(lambda: [NO, NO, NO, NO], outputs=[reward, handover, stranger, unsure])
                handover_case.click(lambda: [YES, YES, YES, NO], outputs=[reward, handover, stranger, unsure])
                unsure_case.click(lambda: [NO, NO, NO, YES], outputs=[reward, handover, stranger, unsure])
                run = gr.Button('Chạy kiểm tra bản mẫu', variant='primary')
                reset = gr.ClearButton(value='Xóa ảnh và kết quả')
        summary = gr.Markdown('## Sẵn sàng\nTải ảnh và chọn câu trả lời, sau đó bấm Chạy kiểm tra.')
        with gr.Tabs():
            with gr.Tab('Thông tin OCR'):
                ocr_status = gr.Markdown('Chưa chạy OCR.')
                preview = gr.Image(label='Ảnh sau cắt/xoay — kiểm tra còn đủ chữ không', interactive=False, height=260)
                fields = gr.Dataframe(headers=['Trường', 'Kết quả OCR — cần đối chiếu'], datatype=['str','str'], interactive=False)
                raw = gr.Dataframe(headers=['Dòng chữ sau lọc nhiễu', 'Điểm OCR trung bình (không phải xác suất đúng)'], datatype=['str','number'], interactive=False)
            with gr.Tab('So khớp khuôn mặt'):
                face_status = gr.Markdown('Chưa so khớp.')
            with gr.Tab('Cảnh báo ChủVí'):
                risk_text = gr.Markdown('Chưa đánh giá.')
            with gr.Tab('Báo cáo nhân viên — minh họa'):
                gr.Markdown('Báo cáo không chứa tên, số định danh hoặc ảnh. Không phải hồ sơ của ngân hàng.')
                report = gr.Code(language='json', label='Có thể sao chép để minh họa báo cáo')
        outputs = [summary, fields, raw, ocr_status, face_status, risk_text, preview, report]
        inputs = [document, selfie, reference, consent, reward, handover, stranger, unsure, rotation, autocrop, thorough, only_ocr]
        sample_button.click(lambda: (str(ROOT / 'samples' / 'phieu_du_lieu_mau.png'),
                                     str(ROOT / 'samples' / 'selfie_mau.png'),
                                     str(ROOT / 'samples' / 'chan_dung_mau.png')),
                            outputs=[document, selfie, reference])
        def lock_inputs():
            return [gr.update(interactive=False) for _ in inputs + [run, reset, sample_button, normal_case, handover_case, unsure_case]]
        def unlock_inputs():
            return [gr.update(interactive=True) for _ in inputs + [run, reset, sample_button, normal_case, handover_case, unsure_case]]
        submission = run.click(lock_inputs, outputs=inputs + [run, reset, sample_button, normal_case, handover_case, unsure_case], queue=False)
        computation = submission.then(analyze_steps, inputs=inputs, outputs=outputs, concurrency_limit=1)
        computation.then(unlock_inputs, outputs=inputs + [run, reset, sample_button, normal_case, handover_case, unsure_case], queue=False)
        # Never display stale results after changing any input.
        def invalidate():
            return ('## Đầu vào đã thay đổi\nBấm Chạy kiểm tra để tạo kết quả mới.', [], [], 'Chưa chạy lại.', 'Chưa chạy lại.', 'Chưa đánh giá lại.', None, '')
        for component in inputs:
            component.change(invalidate, outputs=outputs, queue=False)
        reset.add(inputs + outputs)
        with gr.Accordion('Phạm vi và lưu trữ', open=False):
            gr.Markdown('Không có API trả phí, không gửi ảnh tới dịch vụ OCR bên ngoài. Gradio tạo tệp tạm cho ảnh; ứng dụng cấu hình dọn tệp tạm định kỳ khi đang chạy. Dùng nút Xóa để xóa giao diện; dừng ứng dụng và xóa thư mục tạm nếu cần xóa ngay trên đĩa. Báo cáo không được tự lưu. Các quy tắc chưa được hiệu chuẩn trên dữ liệu gian lận thực tế. Không dùng biểu cảm khuôn mặt để suy đoán nói dối hoặc ép buộc.')
    return demo

if __name__ == '__main__':
    build_app().queue().launch(server_name='127.0.0.1', server_port=int(os.environ.get('CHUVI_PORT', '7860')),
                               inbrowser=True, share=False, css=CSS)
