"""Optional browser integration check: real portal + SQLite, synthetic model outputs.

Run with: python tools/check_portal_ui.py
Requires Playwright and installed Chrome. Does not use real profiles or send mail.
"""
import json
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uvicorn
from playwright.sync_api import sync_playwright, expect
from test_portal import TestPortal, PASSWORD


def main():
    fixture=TestPortal()
    fixture.setUp()
    server=None
    worker=None
    try:
        pid=fixture.complete()
        fixture.cmd(fixture.a,pid,'save_draft')
        fixture.cmd(fixture.a,pid,'back',step=4)
        assert fixture.cmd(fixture.a,pid,'save_draft',answers=['']*7,essays={}).status_code==200
        row=fixture.store.get(pid,fixture.actor(fixture.a));state=json.loads(row['state_json'])
        state.pop('safety_notice_ack')
        fixture.store.save_state(pid,fixture.actor(fixture.a),row['revision'],state)
        with socket.socket() as s:
            s.bind(('127.0.0.1',0)); port=s.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(fixture.app,host='127.0.0.1',port=port,log_level='error'))
        worker=threading.Thread(target=server.run,daemon=True);worker.start()
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page(viewport={'width':1280,'height':900})
            errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(f'http://127.0.0.1:{port}/')
            page.locator('#login input[name=username]').fill('customer_a')
            page.locator('#login input[name=password]').fill(PASSWORD)
            page.locator('#login button').click()
            expect(page.locator('#workspace')).to_be_visible()
            page.get_by_role('button',name='Tiếp tục hồ sơ').click()
            expect(page.locator('#risk')).to_have_count(0)
            expect(page.locator('#read-safety-notice')).to_have_css('opacity','0.5')
            page.locator('#read-safety-notice').click()
            expect(page.locator('#safety-agree')).to_be_focused()
            expect(page.locator('#safety-agree')).to_have_attribute('aria-invalid','true')
            expect(page.locator('#risk')).to_have_count(0)
            page.reload()
            expect(page.locator('#safety-agree')).not_to_be_checked()
            shots=Path('output/kiem_thu_canh_bao');shots.mkdir(parents=True,exist_ok=True)
            page.locator('#detail').screenshot(path=str(shots/'00_luu_y_an_toan.png'))
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('#detail').screenshot(path=str(shots/'00_luu_y_dien_thoai.png'))
            page.locator('#safety-agree').check()
            expect(page.locator('#read-safety-notice')).to_have_css('opacity','1')
            page.locator('#read-safety-notice').click()
            expect(page.locator('#risk')).to_be_visible()
            page.reload()
            expect(page.locator('#risk')).to_be_visible()
            expect(page.locator('#safety-agree')).to_have_count(0)
            page.set_viewport_size({'width':1280,'height':900})
            expect(page.locator('#risk .risk-question')).to_have_count(7)
            shots=Path('output/kiem_thu_canh_bao');shots.mkdir(parents=True,exist_ok=True)
            expect(page.locator('#risk-progress')).to_have_text('Đã trả lời 0/7')
            expect(page.locator('#risk input:checked')).to_have_count(0)
            page.locator('#detail').screenshot(path=str(shots/'01_cau_hoi.png'))
            page.locator('#risk-next').click()
            expect(page.locator('#risk .risk-question.field-invalid')).to_have_count(7)
            expect(page.locator('#risk .field-error')).to_have_count(7)
            expect(page.locator('#risk input[type=radio]').first).to_be_focused()
            page.keyboard.press('Space')
            expect(page.locator('#risk-progress')).to_have_text('Đã trả lời 1/7')
            expect(page.locator('#risk .risk-question.field-invalid')).to_have_count(6)
            for choice in page.locator('#risk input[value=Không]').all():choice.check()
            expect(page.locator('#risk .field-error')).to_have_count(0)
            expect(page.locator('#risk-progress')).to_have_text('Đã trả lời 7/7')
            page.locator('#risk-next').click()
            expect(page.locator('.risk-score')).to_have_text('0/17 điểm')
            page.locator('.risk-result').screenshot(path=str(shots/'02_canh_bao_thap.png'))
            page.locator('#back').click()
            expect(page.locator('#risk-progress')).to_have_text('Đã trả lời 7/7')
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('#detail').screenshot(path=str(shots/'03_cau_hoi_dien_thoai.png'))
            page.set_viewport_size({'width':1280,'height':900})
            expect(page.locator('#essay-T1')).to_be_visible()
            page.locator('[name=T1]').fill('Chi tiêu cá nhân')
            page.locator('input[name=\"H1.1\"][value=\"Có\"]').check()
            expect(page.locator('#essay-T1')).to_be_hidden()
            expect(page.locator('[name=T1]')).to_have_value('')
            expect(page.locator('#essay-T2')).to_be_visible()
            page.locator('[name=T2]').fill('<script>window.essayXss=true</script>')
            page.locator('#risk-next').click()
            expect(page.locator('#detail')).to_contain_text('Mức cảnh báo: Trung bình')
            expect(page.locator('.risk-score')).to_have_text('2/17 điểm')
            page.locator('.risk-result').screenshot(path=str(shots/'04_canh_bao_trung_binh.png'))
            expect(page.locator('#submit')).to_have_css('opacity','0.5')
            page.reload()
            expect(page.locator('#detail')).not_to_contain_text('Thông tin hoàn cảnh đã khai báo')
            expect(page.locator('#download-report')).to_have_count(0)
            assert page.evaluate('window.essayXss') is None
            page.locator('#back').click()
            expect(page.locator('[name=T2]')).to_have_value('<script>window.essayXss=true</script>')
            page.locator('input[name=\"H1.1\"][value=\"Không\"]').check()
            page.locator('input[name=\"H3.2\"][value=\"Có\"]').check()
            expect(page.locator('#essay-T2')).to_be_hidden()
            expect(page.locator('#essay-T4')).to_be_visible()
            page.locator('[name=T4]').fill('Người lạ đề nghị giao SIM')
            page.locator('#risk-next').click()
            expect(page.locator('#detail')).to_contain_text('Mức cảnh báo: Cao')
            expect(page.locator('.risk-score')).to_have_text('3/17 điểm')
            page.locator('.risk-result').screenshot(path=str(shots/'05_canh_bao_cao.png'))
            expect(page.locator('#withdraw')).to_have_count(0)
            expect(page.locator('#leave-draft-button')).to_be_enabled()
            page.locator('#ack').check()
            expect(page.locator('#submit')).to_be_enabled()
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('.risk-result').screenshot(path=str(shots/'06_canh_bao_dien_thoai.png'))
            out=Path('.venv/ui-check');out.mkdir(exist_ok=True)
            page.screenshot(path=str(out/'customer-high-mobile.png'),full_page=True)
            page.locator('#submit').click()
            expect(page.locator('#detail')).to_contain_text('Đã gửi')
            expect(page.locator('#detail')).to_contain_text('Đã xác nhận đã đọc')
            expect(page.locator('#withdraw')).to_be_disabled()
            page.locator('#withdraw-ack').check()
            expect(page.locator('#withdraw')).to_be_enabled()
            page.locator('#logout').click()
            page.locator('#login input[name=username]').fill('staff_a')
            page.locator('#login input[name=password]').fill(PASSWORD)
            page.locator('#login button').click()
            page.get_by_role('button',name='Nhận xử lý',exact=True).click()
            expect(page.locator('#detail')).to_contain_text('Người lạ đề nghị giao SIM')
            expect(page.locator('#detail')).to_contain_text('Đã xác nhận đã đọc')
            page.locator('#staff-note').fill('Vui lòng làm rõ mục đích mở tài khoản.')
            page.locator('#request-info').click()
            expect(page.locator('#detail')).to_contain_text('Cần bổ sung')
            page.set_viewport_size({'width':1280,'height':900})
            page.screenshot(path=str(out/'staff-review.png'),full_page=True)
            assert not errors,errors
            browser.close()
            print(json.dumps({'result':'PASS','checks':['conditional T1-T4','medium/high scores','reload','HTML escape','ack gating','mobile overflow','submit','staff access','request info'],'javascript_errors':errors},ensure_ascii=False))
    finally:
        if server:server.should_exit=True
        if worker:worker.join(timeout=10)
        fixture.doCleanups()


if __name__=='__main__':main()
