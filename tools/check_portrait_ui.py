"""Exercise failed, rejected and successful face uploads on a temporary portal."""
import json
import socket
import sys
import threading
import time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import uvicorn
from playwright.sync_api import sync_playwright,expect
from test_portal import TestPortal,PASSWORD,PORTRAIT
from core import face_similarity


def main():
    fixture=TestPortal();fixture.setUp()
    server=worker=None
    try:
        pid=fixture.complete()
        fixture.cmd(fixture.a,pid,'save_draft')
        fixture.cmd(fixture.a,pid,'back',step=3)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(fixture.app,host='127.0.0.1',port=port,log_level='error'))
        worker=threading.Thread(target=server.run,daemon=True);worker.start()
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True,args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
            page=browser.new_page(permissions=['camera'],viewport={'width':390,'height':844})
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{port}/')
            page.locator('#login input[name=username]').fill('customer_a')
            page.locator('#login input[name=password]').fill(PASSWORD)
            page.locator('#login button').click()
            page.locator(f'[data-open="{pid}"]').click()
            outcomes=[]
            for name,error,matching,expected in [
                ('engine_error',RuntimeError('private/model/path'),None,'Công cụ kiểm tra chân dung'),
                ('no_face',ValueError('private/image/path'),None,'Không xác định được đúng một khuôn mặt'),
                ('mismatch',None,face_similarity(.4),'Điểm tương đồng hiển thị: 70.0%'),
                ('pass',None,face_similarity(.1),None),
            ]:
                page.locator('#camera-start').click()
                expect(page.locator('#camera')).not_to_have_js_property('videoWidth',0)
                with patch('workflow.inspect_portrait',return_value=PORTRAIT,side_effect=error),patch('workflow.compare_faces',return_value=matching):
                    page.locator('#camera-capture').click()
                    if expected:
                        expect(page.locator('#identity-result')).to_contain_text(expected)
                        expect(page.locator('#identity-result')).to_be_focused()
                        expect(page.locator('#message')).not_to_contain_text('Đã có kết quả đối chiếu')
                        expect(page.locator('#risk')).to_have_count(0)
                        expect(page.locator('#continue-risk')).to_be_disabled()
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                        Path('.venv/ui-check').mkdir(exist_ok=True)
                        page.screenshot(path=f'.venv/ui-check/portrait-{name}.png',full_page=True)
                        page.once('dialog',lambda d:d.accept())
                        page.reload()
                        expect(page.locator('#identity-result')).to_contain_text(expected)
                    else:
                        expect(page.locator('#identity-result')).to_contain_text('So khớp đạt điều kiện')
                        expect(page.locator('#identity-result')).to_be_focused()
                        expect(page.locator('#risk')).to_have_count(0)
                        expect(page.locator('#continue-risk')).to_be_enabled()
                        page.once('dialog',lambda d:d.accept())
                        page.reload()
                        expect(page.locator('#identity-result')).to_contain_text('So khớp đạt điều kiện')
                        expect(page.locator('#risk')).to_have_count(0)
                        page.locator('#continue-risk').click()
                        expect(page.locator('#risk .risk-question')).to_have_count(7)
                outcomes.append(name+': PASS')
            assert not errors,errors
            browser.close()
            print(json.dumps({'results':outcomes,'javascript_errors':errors},ensure_ascii=False))
    finally:
        if server:server.should_exit=True
        if worker:worker.join(timeout=10)
        fixture.doCleanups()


if __name__=='__main__':main()
