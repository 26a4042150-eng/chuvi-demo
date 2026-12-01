"""Draft navigation browser checks on temporary profiles, no real customer data."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import json
import socket
import threading
import time
import uvicorn
from playwright.sync_api import sync_playwright, expect
from test_portal import TestPortal, PASSWORD


def main():
    fixture=TestPortal();fixture.setUp()
    server=None;worker=None
    try:
        with fixture.store.connection() as c:
            c.execute("UPDATE users SET display_name=? WHERE username='customer_a'",('Khách hàng',))
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(fixture.app,host='127.0.0.1',port=port,log_level='error'))
        worker=threading.Thread(target=server.run,daemon=True);worker.start()
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page(viewport={'width':1280,'height':900})
            errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(f'http://127.0.0.1:{port}/')
            page.locator('#login input[name=username]').fill('customer_a')
            page.locator('#login input[name=password]').fill(PASSWORD)
            page.locator('#login button').click()
            expect(page.locator('#identity')).to_have_text('customer_a · Khách hàng')
            expect(page.locator('#refresh')).to_have_count(0)
            for _ in range(2):
                page.locator('#new-profile').click()
                expect(page.locator('#detail')).to_be_visible()
                assert fixture.a.get('/api/profiles').json()['profiles']==[]
                page.go_back()
                expect(page.locator('#leave-draft')).to_be_visible()
                page.locator('#leave-stay').click()
                expect(page.locator('#detail')).to_be_visible()
                page.locator('#agree').check()
                page.locator('#back-to-list').click()
                expect(page.locator('#leave-draft')).to_be_visible()
                page.locator('#leave-stay').click()
                expect(page.locator('#agree')).to_be_checked()
                page.locator('#back-to-list').click()
                page.locator('#leave-discard').click()
                expect(page.locator('#list-view')).to_be_visible()
                expect(page.locator('#profiles .row')).to_have_count(0)
            # Save and resume, including a same-document browser Back.
            page.locator('#new-profile').click()
            expect(page.locator('#agree')).to_be_visible()
            held=[]
            page.route('**/api/profiles',lambda route:held.append(route) if route.request.method=='GET' else route.continue_())
            page.locator('#agree').check();page.locator('#consent').click()
            expect(page.locator('#documents')).to_be_visible()
            page.go_back();expect(page.locator('#leave-draft')).to_be_visible()
            for route in held:route.continue_()
            page.unroute('**/api/profiles')
            page.locator('#leave-save').click()
            expect(page.locator('#profiles .row')).to_have_count(1)
            page.reload()
            page.get_by_role('button',name='Tiếp tục hồ sơ').click()
            expect(page.locator('#documents')).to_be_visible()
            # Network failure must keep the dialog and entered data.
            page.locator('#back-to-list').click()
            page.route('**/action',lambda route:route.fulfill(status=503,content_type='application/json',body='{"error":"TEST offline"}'))
            page.locator('#leave-save').click()
            expect(page.locator('#leave-error')).to_have_text('TEST offline')
            expect(page.locator('#leave-draft')).to_be_visible()
            page.unroute('**/action')
            page.locator('#leave-stay').click()
            # Logout must ask, discard must actually remove saved draft.
            page.locator('#logout').click();expect(page.locator('#leave-draft')).to_be_visible()
            page.locator('#leave-discard').click();expect(page.locator('#auth')).to_be_visible()
            assert fixture.a.get('/api/profiles').json()['profiles']==[]
            # Keep partially answered questions when explicitly saving.
            pid=fixture.complete();fixture.cmd(fixture.a,pid,'back',step=4);assert fixture.cmd(fixture.a,pid,'save_draft',answers=['']*7,essays={}).status_code==200
            page.locator('#login input[name=username]').fill('customer_a')
            page.locator('#login input[name=password]').fill(PASSWORD)
            page.locator('#login button').click()
            page.get_by_role('button',name='Tiếp tục hồ sơ').click()
            page.locator('input[name=\"H1.1\"][value=\"Có\"]').check()
            page.locator('textarea[name=T2]').fill('Bản nháp tìm việc')
            page.locator('#back-to-list').click();page.locator('#leave-save').click()
            page.get_by_role('button',name='Tiếp tục hồ sơ').click()
            expect(page.locator('input[name="H1.1"][value=Có]')).to_be_checked()
            expect(page.locator('input[name="H1.2"]:checked')).to_have_count(0)
            expect(page.locator('textarea[name=T2]')).to_have_value('Bản nháp tìm việc')
            page.set_viewport_size({'width':390,'height':844})
            page.locator('#back-to-list').click()
            expect(page.locator('#leave-draft')).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            out=Path(__file__).resolve().parents[1]/'.venv/ui-check';out.mkdir(parents=True,exist_ok=True)
            page.screenshot(path=str(out/'draft-dialog-mobile.png'),full_page=True)
            page.locator('#leave-discard').click()
            expect(page.locator('#profiles .row')).to_have_count(0)
            assert not errors,errors
            browser.close()
            print(json.dumps({'result':'PASS','checks':['identity','refresh','browser Back','cancel retains form','discard','save/reload/resume','save failure','logout','partial questionnaire','mobile dialog'],'javascript_errors':errors}))
    finally:
        if server:server.should_exit=True
        if worker:worker.join(10)
        fixture.doCleanups()


if __name__=='__main__':main()
