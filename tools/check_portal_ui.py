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
        fixture.cmd(fixture.a,pid,'back',step=4)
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
            expect(page.locator('#risk select')).to_have_count(7)
            for select in page.locator('#risk select').all():select.select_option('Không')
            expect(page.locator('#essay-T1')).to_be_visible()
            page.locator('[name=T1]').fill('Chi tiêu cá nhân')
            page.locator('select[name="H1.1"]').select_option('Có')
            expect(page.locator('#essay-T1')).to_be_hidden()
            expect(page.locator('[name=T1]')).to_have_value('')
            expect(page.locator('#essay-T2')).to_be_visible()
            page.locator('[name=T2]').fill('<script>window.essayXss=true</script>')
            page.locator('#risk button').click()
            expect(page.locator('#detail')).to_contain_text('Cảnh báo Trung bình · 2/17')
            expect(page.locator('#submit')).to_be_disabled()
            page.reload()
            expect(page.locator('#detail')).to_contain_text('<script>window.essayXss=true</script>')
            assert page.evaluate('window.essayXss') is None
            page.locator('#back').click()
            expect(page.locator('[name=T2]')).to_have_value('<script>window.essayXss=true</script>')
            page.locator('select[name="H1.1"]').select_option('Không')
            page.locator('select[name="H3.2"]').select_option('Có')
            expect(page.locator('#essay-T2')).to_be_hidden()
            expect(page.locator('#essay-T4')).to_be_visible()
            page.locator('[name=T4]').fill('Người lạ đề nghị giao SIM')
            page.locator('#risk button').click()
            expect(page.locator('#detail')).to_contain_text('Cảnh báo Cao · 3/17')
            expect(page.locator('#withdraw')).to_be_disabled()
            page.locator('#ack').check()
            expect(page.locator('#submit')).to_be_enabled()
            expect(page.locator('#withdraw')).to_be_enabled()
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            out=Path('.venv/ui-check');out.mkdir(exist_ok=True)
            page.screenshot(path=str(out/'customer-high-mobile.png'),full_page=True)
            page.locator('#submit').click()
            expect(page.locator('#detail')).to_contain_text('Đã gửi')
            expect(page.locator('#detail')).to_contain_text('Đã xác nhận đã đọc')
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
