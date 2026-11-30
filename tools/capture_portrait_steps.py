"""Capture three actual UI states using a public sample as Chrome's camera input.

OCR is seeded for the demo document; portrait PAD and face matching run real models.
All accounts/profiles live in an isolated temporary database.
"""
import json
import socket
import sys
import threading
import time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2
import uvicorn
from playwright.sync_api import sync_playwright,expect
from test_portal import TestPortal,PASSWORD,OCR,BACK


def main():
    out=Path('output/kiem_thu_buoc_3_4');out.mkdir(parents=True,exist_ok=True)
    fixture=TestPortal();fixture.setUp()
    server=worker=None
    try:
        # Public NASA fixture supplies frames to a virtual camera, never the user's camera.
        camera=Path(fixture.tmp.name)/'public_sample.y4m'
        frame=cv2.resize(cv2.imread('samples/selfie_mau.png'),(512,512))
        yuv=cv2.cvtColor(frame,cv2.COLOR_BGR2YUV_I420).tobytes()
        with camera.open('wb') as file:
            file.write(b'YUV4MPEG2 W512 H512 F10:1 Ip A1:1 C420jpeg\n')
            for _ in range(20):file.write(b'FRAME\n'+yuv)
        pid=fixture.new()
        fixture.cmd(fixture.a,pid,'consent',agreed=True)
        with patch('workflow.inspect_document',side_effect=[OCR,BACK]):
            response=fixture.a.post(f'/api/profiles/{pid}/images/documents',data={'revision':1},files={
                'front':('front.png',Path('samples/front_ekyc_demo.png').read_bytes(),'image/png'),
                'back':('back.png',Path('samples/back_ekyc_demo.png').read_bytes(),'image/png')})
        assert response.status_code==200,response.text
        assert fixture.cmd(fixture.a,pid,'review',agreed=True).status_code==200
        fixture.cmd(fixture.a,pid,'save_draft')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(fixture.app,host='127.0.0.1',port=port,log_level='error'))
        worker=threading.Thread(target=server.run,daemon=True);worker.start()
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True,args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream',f'--use-file-for-fake-video-capture={camera}'])
            page=browser.new_page(permissions=['camera'],viewport={'width':1440,'height':1100})
            page.set_default_timeout(30000)
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{port}/')
            page.locator('#login input[name=username]').fill('customer_a')
            page.locator('#login input[name=password]').fill(PASSWORD)
            page.locator('#login button').click()
            page.locator(f'[data-open="{pid}"]').click()
            page.locator('#camera-start').click()
            expect(page.locator('#camera')).not_to_have_js_property('videoWidth',0)
            expect(page.locator('#identity-result')).to_have_count(0)
            expect(page.locator('#continue-risk')).to_be_disabled()
            def shot(name):
                page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
                page.screenshot(path=str(out/name),full_page=True,animations='disabled')
            shot('01_buoc_3.png')
            started=time.perf_counter()
            with page.expect_response(lambda r:'/images/portrait' in r.url,timeout=90000) as received:
                page.locator('#camera-capture').click()
            response=received.value
            assert response.status==200
            payload=response.json()
            assert payload['draft']['step']==3,payload['draft']
            assert payload['draft']['identity_result']['status']=='passed',payload['draft']
            elapsed=round(time.perf_counter()-started,3)
            expect(page.locator('#identity-result')).to_contain_text('So khớp đạt điều kiện')
            expect(page.locator('#risk')).to_have_count(0)
            expect(page.locator('#continue-risk')).to_be_enabled()
            # Wait for automatic focus/scroll and the subsequent list refresh to finish.
            expect(page.locator('#message')).to_contain_text('Đã có kết quả đối chiếu')
            page.wait_for_timeout(500)
            shot('02_buoc_3_co_ket_qua.png')
            page.locator('#continue-risk').click()
            page.locator('#safety-agree').check()
            page.locator('#read-safety-notice').click()
            expect(page.locator('#risk .risk-question')).to_have_count(7)
            page.wait_for_timeout(500)
            shot('03_buoc_4.png')
            assert not errors,errors
            result={'result':'PASS','ocr':'seeded test output for demo document','camera':'public NASA sample via virtual camera; no physical camera',
                    'face_models':'real MiniFASNet and Facenet512','seconds_including_model_load_and_request':elapsed,
                    'matching':payload['draft']['matching'],'step_after_matching':3,'step_after_user_click':4,
                    'screenshots':['01_buoc_3.png','02_buoc_3_co_ket_qua.png','03_buoc_4.png'],'javascript_errors':errors}
            (out/'ket_qua.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
            print(json.dumps(result,ensure_ascii=False),flush=True)
            browser.close()
    finally:
        if server:server.should_exit=True
        if worker:worker.join(timeout=10)
        fixture.doCleanups()


if __name__=='__main__':main()
