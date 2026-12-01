"""Real OCR browser check for previews, normalized cards, review and required fields."""
import json,socket,sys,threading,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageOps
import uvicorn
from playwright.sync_api import sync_playwright,expect
from test_portal import TestPortal,PASSWORD,PORTRAIT
from unittest.mock import patch
from core import face_similarity


def main():
    f=TestPortal();f.setUp();server=worker=None
    out=Path('output/kiem_thu_giay_to');out.mkdir(parents=True,exist_ok=True)
    try:
        inputs={}
        for side,name,angle in [('front','mat_truoc',180),('back','mat_sau',270)]:
            img=Image.open(f'samples/cccd_kiem_thu_{name}_v1.png').convert('RGB');img.thumbnail((1200,800))
            path=Path(f.tmp.name)/f'{side}.png'
            ImageOps.expand(img,border=150,fill=(42,47,50)).rotate(angle,expand=True).save(path)
            inputs[side]=path
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(f.app,host='127.0.0.1',port=port,log_level='error'))
        worker=threading.Thread(target=server.run,daemon=True);worker.start()
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True,args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
            page=browser.new_page(viewport={'width':1440,'height':1050},permissions=['camera'])
            page.set_default_timeout(30000)
            errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(f'http://127.0.0.1:{port}/')
            page.locator('#login button').click()
            expect(page.locator('#login input[name=username]')).to_be_focused()
            expect(page.locator('#login input[name=username]')).to_have_attribute('aria-invalid','true')
            page.locator('#login input[name=username]').fill('customer_a')
            page.locator('#login input[name=password]').fill(PASSWORD)
            page.locator('#login button').click();page.locator('#new-profile').click()
            page.locator('#consent').click()
            expect(page.locator('#agree')).to_be_focused()
            expect(page.locator('#agree')).to_have_attribute('aria-invalid','true')
            page.locator('#agree').check();page.locator('#consent').click()
            expect(page.locator('#detail > .badge')).to_have_count(0)
            expect(page.locator('.timeline')).to_have_count(0)
            expect(page.locator('#back')).to_have_text('Quay lại')
            page.locator('#read-documents').click()
            expect(page.locator('#file-front')).to_be_focused()
            expect(page.locator('#file-front')).to_have_attribute('aria-invalid','true')
            expect(page.locator('#file-back')).to_have_attribute('aria-invalid','true')
            page.locator('#file-front').set_input_files(str(inputs['front']))
            expect(page.locator('#preview-front')).to_be_visible()
            expect(page.locator('#preview-front')).not_to_have_js_property('naturalWidth',0)
            page.locator('#read-documents').click()
            expect(page.locator('#file-back')).to_be_focused()
            page.locator('#file-back').set_input_files(str(inputs['back']))
            expect(page.locator('#preview-back')).not_to_have_js_property('naturalWidth',0)
            def shot(name):
                page.wait_for_timeout(400)
                page.evaluate("window.scrollTo({top:0,behavior:'instant'})")
                page.screenshot(path=str(out/name),full_page=True,animations='disabled')
            shot('01_anh_da_chon.png')
            page.locator('#read-documents').click()
            expect(page.locator('#ocr-review')).to_be_visible(timeout=90000)
            expect(page.locator('#ocr-review')).to_contain_text('999123456789')
            expect(page.locator('#ocr-review')).to_contain_text('Không có')
            for side in ('front','back'):
                img=page.locator('#preview-'+side)
                expect(img).not_to_have_js_property('naturalWidth',0)
                assert img.evaluate('(el)=>el.naturalWidth>el.naturalHeight')
                assert img.evaluate('(el)=>el.naturalWidth<1250')
            shot('02_thong_tin_can_cuoc.png')
            page.locator('#review').click()
            expect(page.locator('#agree')).to_be_focused()
            expect(page.locator('#agree')).to_have_attribute('aria-invalid','true')
            page.locator('#agree').check()
            page.locator('#file-front').set_input_files(str(inputs['front']))
            expect(page.locator('#review')).to_be_hidden()
            # Replacing one side may reuse the other saved image.
            expect(page.locator('#file-back')).to_have_js_property('required',False)
            # Cancelling the native file picker selection restores the saved normalized preview.
            page.locator('#file-front').set_input_files([])
            expect(page.locator('#review')).to_be_visible()
            page.once('dialog',lambda d:d.accept());page.reload()
            expect(page.locator('#ocr-review')).to_contain_text('999123456789')
            expect(page.locator('#preview-back')).not_to_have_js_property('naturalWidth',0)
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            shot('03_giay_to_dien_thoai.png')
            page.locator('#agree').check();page.locator('#review').click()
            page.locator('#camera-start').click();expect(page.locator('#camera')).not_to_have_js_property('videoWidth',0)
            with patch('workflow.inspect_portrait',return_value=PORTRAIT),patch('workflow.compare_faces',return_value=face_similarity(.1)):
                page.locator('#camera-capture').click()
                expect(page.locator('#continue-risk')).to_be_enabled()
            page.locator('#continue-risk').click()
            page.locator('#safety-agree').check()
            page.locator('#read-safety-notice').click()
            page.locator('#risk-next').click()
            expect(page.locator('#risk input[type=radio]').first).to_be_focused()
            expect(page.locator('#risk .risk-question.field-invalid')).to_have_count(7)
            shot('04_thieu_thong_tin.png')
            for choice in page.locator('#risk input[value=Không]').all():choice.check()
            expect(page.locator('#risk .risk-question.field-invalid')).to_have_count(0)
            page.locator('#risk-next').click()
            page.locator('#submit').click()
            expect(page.locator('#ack')).to_be_focused()
            expect(page.locator('#ack')).to_have_attribute('aria-invalid','true')
            page.locator('#ack').check();page.locator('#submit').click()
            expect(page.locator('#detail > .badge')).to_have_text('Đã gửi')
            assert not errors,errors
            browser.close()
            result={'result':'PASS','ocr':'real models on padded/rotated marked samples','biometrics':'mocked only to reach questionnaire',
                    'checks':['empty login/consent/files/risk/ack focus and red feedback','selected previews','normalized previews and reload','full ID','marks default','new files invalidate review','mobile layout','submit'],'javascript_errors':errors}
            (out/'ket_qua.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
            print(json.dumps(result,ensure_ascii=False),flush=True)
    finally:
        if server:server.should_exit=True
        if worker:worker.join(timeout=10)
        f.doCleanups()


if __name__=='__main__':main()
