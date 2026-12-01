"""Drop, remove and replace document images with real browser/HTTP, mocked OCR only."""
import base64,json,socket,sys,threading,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import uvicorn
from playwright.sync_api import sync_playwright,expect
from test_portal import TestPortal,PASSWORD,OCR,BACK


def main():
    f=TestPortal();f.setUp();server=worker=None
    out=Path('output/kiem_thu_chon_anh');out.mkdir(exist_ok=True,parents=True)
    try:
        pid=f.new();f.cmd(f.a,pid,'consent',agreed=True);f.cmd(f.a,pid,'save_draft')
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(f.app,host='127.0.0.1',port=port,log_level='error'))
        worker=threading.Thread(target=server.run,daemon=True);worker.start()
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        paths={side:Path('samples')/f'cccd_kiem_thu_{name}_v1.png' for side,name in [('front','mat_truoc'),('back','mat_sau')]}
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page(viewport={'width':1280,'height':1000});errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)));page.set_default_timeout(15000)
            page.goto(f'http://127.0.0.1:{port}')
            page.locator('#login input[name=username]').fill('customer_a');page.locator('#login input[name=password]').fill(PASSWORD)
            page.locator('#login button').click();page.locator(f'[data-open="{pid}"]').click()

            def drop(side,content=None,mime='image/png',name=None,count=1):
                transfer=page.evaluate_handle('''args=>{const t=new DataTransfer();const bytes=Uint8Array.from(atob(args.data),c=>c.charCodeAt(0));for(let i=0;i<args.count;i++)t.items.add(new File([bytes],args.name,{type:args.mime}));return t;}''',
                    {'data':base64.b64encode(content if content is not None else paths[side].read_bytes()).decode(),'name':name or side+'.png','mime':mime,'count':count})
                page.locator('#drop-'+side).dispatch_event('dragenter',{'dataTransfer':transfer})
                page.locator('#drop-'+side).dispatch_event('drop',{'dataTransfer':transfer});transfer.dispose()

            drop('front');drop('back')
            for side in paths:
                expect(page.locator('#preview-'+side)).not_to_have_js_property('naturalWidth',0)
                expect(page.locator('#remove-'+side)).to_be_visible()
            page.locator('#detail').screenshot(path=str(out/'01_keo_tha_va_bo_anh.png'))
            page.locator('#remove-front').click()
            expect(page.locator('#preview-front')).to_be_hidden();expect(page.locator('#preview-back')).to_be_visible()
            assert page.locator('#file-front').evaluate('el=>el.files.length')==0
            page.locator('#read-documents').click();expect(page.locator('#file-front')).to_be_focused()
            drop('front',b'wrong','text/plain','note.txt')
            expect(page.locator('#file-front')).to_have_attribute('aria-invalid','true')
            drop('front',b'x'*(8*1024*1024+1))
            expect(page.locator('.field-error')).to_contain_text('8 MB')
            drop('front',b'not a real image')
            expect(page.locator('#empty-front')).to_have_text('Không xem được ảnh')
            page.locator('#remove-front').click()
            with page.expect_file_chooser() as chooser:page.locator('#drop-front').press('Enter')
            chooser.value.set_files(str(paths['front']))
            drop('back',count=2)
            expect(page.locator('#message')).to_contain_text('Mỗi khung chỉ nhận một ảnh')
            assert page.locator('#file-back').evaluate('el=>el.files.length')==1

            held=[];page.route('**/images/documents',lambda route:held.append(route))
            page.locator('#read-documents').click();expect(page.locator('#remove-front')).to_be_disabled()
            old=page.locator('#file-front').evaluate('el=>el.files[0].name')
            drop('front',name='ignored.png')
            assert page.locator('#file-front').evaluate('el=>el.files[0].name')==old
            with patch('workflow.inspect_document',side_effect=[OCR,BACK]):
                for route in held:route.continue_()
                page.unroute('**/images/documents')
                expect(page.locator('#ocr-review')).to_be_visible()

            # Remove a saved side while retaining an unprocessed selection on the other.
            drop('front',name='replacement.png')
            expect(page.locator('#review')).to_be_hidden()
            page.locator('#remove-back').click()
            expect(page.locator('#preview-back')).to_be_hidden();expect(page.locator('#ocr-review')).to_have_count(0)
            assert page.locator('#file-front').evaluate('el=>el.files[0].name')=='replacement.png'
            drop('back')
            with patch('workflow.inspect_document',side_effect=[OCR,BACK]):
                page.locator('#read-documents').click();expect(page.locator('#ocr-review')).to_be_visible()
            page.locator('#remove-front').click();expect(page.locator('#preview-front')).to_be_hidden()
            page.once('dialog',lambda dialog:dialog.accept());page.reload()
            expect(page.locator('#preview-front')).to_be_hidden();expect(page.locator('#preview-back')).to_be_visible()
            drop('front')
            with patch('workflow.inspect_document',side_effect=[OCR,BACK]):
                page.locator('#read-documents').click();expect(page.locator('#ocr-review')).to_be_visible()
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.locator('#detail').screenshot(path=str(out/'02_chon_anh_dien_thoai.png'))
            assert not errors,errors;browser.close()
        report={'result':'PASS','checks':['drag/drop both sides and immediate preview','remove selected file','required field focus','invalid format, oversize and corrupt image','keyboard file selection','reject multiple files','block drop and remove during OCR','remove saved image invalidates OCR','preserve other pending file','removed image stays removed after reload','replace one side with other saved image','mobile layout'],'javascript_errors':errors,'ocr':'mocked; browser, HTTP and storage real'}
        (out/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False))
    finally:
        if server:server.should_exit=True
        if worker:worker.join(timeout=10)
        f.doCleanups()


if __name__=='__main__':main()
