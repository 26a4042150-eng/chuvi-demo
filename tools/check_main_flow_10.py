"""Ten browser flows, isolated SQLite; only OCR/face engines are test doubles.

Run: .venv/runtime/python.exe -X utf8 tools/check_main_flow_10.py
Chrome fake camera tests capture/upload plumbing, not a physical camera or identity.
"""
import json
import socket
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uvicorn
from playwright.sync_api import sync_playwright, expect
from test_portal import TestPortal, PASSWORD, OCR, BACK, PORTRAIT
from core import face_similarity

OUT = Path('.venv/ui-check/main-flow-10')
CASES = [
    ('Thấp, kết thúc trực tiếp', [], 'Thấp', 0),
    ('H1.1, bổ sung và nộp lại', [0], 'Trung bình', 2),
    ('H1.2, kết thúc trực tiếp', [1], 'Trung bình', 2),
    ('H2.1, bổ sung và nộp lại', [2], 'Trung bình', 2),
    ('H2.2, kết thúc trực tiếp', [3], 'Cao', 3),
    ('H3.1, bổ sung và nộp lại', [4], 'Cao', 3),
    ('H3.2, kết thúc trực tiếp', [5], 'Cao', 3),
    ('H3.3, bổ sung và nộp lại', [6], 'Trung bình', 2),
    ('H1.1 + H1.2, kết thúc trực tiếp', [0, 1], 'Cao', 4),
    ('Tất cả Có, bổ sung và nộp lại', list(range(7)), 'Cao', 17),
]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    fixture = TestPortal()
    fixture.setUp()
    server = worker = None
    results = []
    try:
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(fixture.app, host='127.0.0.1', port=port, log_level='error'))
        worker = threading.Thread(target=server.run, daemon=True)
        worker.start()
        for _ in range(200):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        def fake_ocr(path, *args, **kwargs):
            return BACK if kwargs.get('side') == 'back' else OCR
        with patch('workflow.inspect_document', side_effect=fake_ocr), patch('workflow.inspect_portrait', return_value=PORTRAIT), patch('workflow.compare_faces', return_value={**face_similarity(.1), 'seconds': .1}), sync_playwright() as pw:
            browser = pw.chromium.launch(channel='chrome', headless=True, args=['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'])
            for number, (name, yes, level, score) in enumerate(CASES, 1):
                start = time.perf_counter()
                result = {'run': number, 'scenario': name, 'steps': [], 'javascript_errors': [], 'server_errors': []}
                results.append(result)
                context = browser.new_context(viewport={'width': 390 if number % 2 == 0 else 1280, 'height': 900}, permissions=['camera'])
                page = context.new_page()
                page.set_default_timeout(12000)
                page.on('pageerror', lambda e: result['javascript_errors'].append(str(e)))
                page.on('response', lambda r: result['server_errors'].append({'status': r.status, 'url': r.url}) if r.status >= 500 else None)
                stage = ''
                def check(label):
                    nonlocal stage
                    stage = label
                def done():
                    result['steps'].append({'step': stage, 'result': 'PASS', 'elapsed_s': round(time.perf_counter()-start, 2)})
                def login(username):
                    page.locator('#login input[name=username]').fill(username)
                    page.locator('#login input[name=password]').fill(PASSWORD)
                    page.locator('#login button').click()
                    expect(page.locator('#list-view')).to_be_visible()
                def open_case(pid):
                    page.locator(f'[data-open="{pid}"]').click()
                    expect(page.locator('#detail')).to_be_visible()
                try:
                    check('Đăng ký / đăng nhập / tên vai trò')
                    page.goto(f'http://127.0.0.1:{port}/')
                    page.locator('#auth details summary').click()
                    username = f'qa_flow_{number:02d}'
                    page.locator('#register input[name=name]').fill('Khách hàng')
                    page.locator('#register input[name=username]').fill(username)
                    page.locator('#register input[name=password]').fill(PASSWORD)
                    page.locator('#register button').click()
                    expect(page.locator('#message')).to_contain_text('Đã tạo tài khoản')
                    login(username)
                    expect(page.locator('#identity')).to_have_text(username+' · Khách hàng')
                    done()

                    check('Tạo / Back / hủy nháp không thêm vào danh sách')
                    page.locator('#new-profile').click()
                    expect(page.locator('#consent')).to_be_visible()
                    page.go_back()
                    expect(page.locator('#leave-draft')).to_be_visible()
                    page.locator('#leave-discard').click()
                    expect(page.locator('#list-view')).to_be_visible()
                    expect(page.locator('#profiles [data-open]')).to_have_count(0)
                    done()

                    check('Đồng ý / lưu nháp / mở lại')
                    page.locator('#new-profile').click()
                    expect(page.locator('#consent')).to_be_visible()
                    pid = page.url.split('/')[-1]
                    page.locator('#agree').check()
                    page.locator('#consent').click()
                    expect(page.locator('#documents')).to_be_visible()
                    page.locator('#back-to-list').click()
                    page.locator('#leave-save').click()
                    expect(page.locator('#profiles [data-open]')).to_have_count(1)
                    open_case(pid)
                    expect(page.locator('#documents')).to_be_visible()
                    done()

                    check('Tải hai ảnh / OCR giả lập / xác nhận')
                    page.locator('#documents input[name=front]').set_input_files('samples/front_ekyc_demo.png')
                    page.locator('#documents input[name=back]').set_input_files('samples/back_ekyc_demo.png')
                    page.locator('#documents button').click()
                    expect(page.locator('#ocr-review')).to_be_visible()
                    expect(page.locator('#review')).to_have_css('opacity','0.5')
                    page.locator('#agree').check()
                    page.locator('#review').click()
                    expect(page.locator('#camera-start')).to_be_visible()
                    done()

                    check('Camera giả / chụp / tải ảnh / so khớp giả lập')
                    page.locator('#camera-start').click()
                    expect(page.locator('#camera')).not_to_have_js_property('videoWidth', 0)
                    page.locator('#camera-capture').click()
                    expect(page.locator('#identity-result')).to_contain_text('So khớp đạt điều kiện')
                    expect(page.locator('#risk')).to_have_count(0)
                    page.locator('#continue-risk').click()
                    expect(page.locator('#risk')).to_have_count(0)
                    page.locator('#safety-agree').check()
                    page.locator('#read-safety-notice').click()
                    expect(page.locator('#risk .risk-question')).to_have_count(7)
                    done()

                    check('7 câu hỏi / tự luận / điểm và mức cảnh báo')
                    for i, question in enumerate(page.locator('#risk .risk-question').all()):
                        question.locator('input[value=Có]' if i in yes else 'input[value=Không]').check()
                    for field in page.locator('#risk textarea:enabled').all():
                        field.fill(f'Dữ liệu kiểm thử lượt {number}; không phải hồ sơ thật.')
                    page.locator('#risk button').click()
                    expect(page.locator('.risk-level').last).to_have_text(f'Mức cảnh báo: {level}')
                    expect(page.locator('.risk-score').last).to_have_text(f'{score}/17 điểm')
                    done()

                    check('Xác nhận cảnh báo / nộp / bản nộp lưu lại')
                    expect(page.locator('#submit')).to_have_css('opacity','0.5')
                    page.locator('#ack').check()
                    page.locator('#submit').click()
                    expect(page.locator('#detail > .badge')).to_have_text('Đã gửi')
                    page.reload()
                    expect(page.locator('#detail')).to_contain_text('Bản đã nộp · phiên bản 1')
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'Tràn ngang'
                    page.screenshot(path=str(OUT/f'run-{number:02d}-submitted.png'), full_page=True)
                    done()

                    check('Nhân viên đăng nhập / nhận xử lý')
                    page.locator('#logout').click()
                    login('staff_a')
                    open_case(pid)
                    expect(page.locator('#staff-note')).to_be_visible()
                    done()

                    if number % 2 == 0:
                        check('Yêu cầu bổ sung / khách cập nhật / nộp phiên bản 2')
                        page.locator('#staff-note').fill(f'Yêu cầu bổ sung kiểm thử {number}')
                        page.locator('#request-info').click()
                        expect(page.locator('#detail > .badge')).to_have_text('Cần bổ sung')
                        page.locator('#logout').click()
                        login(username)
                        open_case(pid)
                        expect(page.locator('#detail')).to_contain_text(f'Yêu cầu bổ sung kiểm thử {number}')
                        page.locator('#back').click()
                        expect(page.locator('#risk')).to_be_visible()
                        for choice in page.locator('#risk input[value=Không]').all():
                            choice.check()
                        page.locator('#risk textarea[name=T1]').fill('Đã bổ sung mục đích cá nhân.')
                        page.locator('#risk button').click()
                        page.locator('#ack').check()
                        page.locator('#submit').click()
                        expect(page.locator('#detail')).to_contain_text('Bản đã nộp · phiên bản 2')
                        page.locator('#logout').click()
                        login('staff_a')
                        open_case(pid)
                        page.locator('#receive').click()
                        expect(page.locator('#staff-note')).to_be_visible()
                        done()

                    check('Nhân viên kết thúc / khách nhận kết quả / thông báo')
                    final_note = f'Đã hoàn thành kiểm thử lượt {number}.'
                    page.locator('#staff-note').fill(final_note)
                    page.locator('#close-case').click()
                    expect(page.locator('#detail')).to_contain_text(final_note)
                    page.locator('#logout').click()
                    login(username)
                    expect(page.locator('#notifications')).to_contain_text(final_note)
                    assert page.locator('#notifications time').count() >= 1
                    expect(page.locator('#notifications button')).to_have_count(0)
                    open_case(pid)
                    expect(page.locator('#detail')).to_contain_text(final_note)
                    page.screenshot(path=str(OUT/f'run-{number:02d}-closed.png'), full_page=True)
                    done()

                    check('Chọn hồ sơ / xác nhận xóa / danh sách rỗng')
                    page.locator('#back-to-list').click()
                    page.locator('#select-profiles').click()
                    page.locator(f'[data-select="{pid}"]').check()
                    page.locator('#delete-selected').click()
                    page.locator('#delete-profiles-confirm').click()
                    expect(page.locator('#profiles [data-open]')).to_have_count(0)
                    expect(page.locator('#notifications')).to_contain_text('Chưa có thông báo')
                    assert not result['javascript_errors'], result['javascript_errors']
                    assert not result['server_errors'], result['server_errors']
                    done()
                    result['result'] = 'PASS'
                except Exception as exc:
                    result.update(result='FAIL', failed_step=stage, error=str(exc))
                    page.screenshot(path=str(OUT/f'run-{number:02d}-failure.png'), full_page=True)
                finally:
                    result['duration_s'] = round(time.perf_counter()-start, 2)
                    context.close()
                    (OUT/'results.json').write_text(json.dumps({'date': datetime.now().isoformat(), 'mode': 'Real browser/HTTP/SQLite; fake camera and OCR/biometric test doubles', 'runs': results}, ensure_ascii=False, indent=2), encoding='utf-8')
                    print(json.dumps(result, ensure_ascii=False), flush=True)
            browser.close()
    finally:
        if server:
            server.should_exit = True
        if worker:
            worker.join(timeout=10)
        fixture.doCleanups()
    return 0 if len(results) == 10 and all(r['result'] == 'PASS' for r in results) else 1


if __name__ == '__main__':
    raise SystemExit(main())
