"""Bulk profile deletion UI checks using an isolated database and synthetic images."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import socket
import threading
import time
import json
import uvicorn
from playwright.sync_api import sync_playwright, expect
from test_portal import TestPortal, PASSWORD


def main():
    f=TestPortal();f.setUp();server=None;worker=None
    try:
        draft=f.new();f.cmd(f.a,draft,'save_draft')
        review=f.submitted();f.cmd(f.staff,review,'receive')
        withdrawn=f.submitted();f.cmd(f.a,withdrawn,'withdraw',agreed=True)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(f.app,host='127.0.0.1',port=port,log_level='error'))
        worker=threading.Thread(target=server.run,daemon=True);worker.start()
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page(viewport={'width':1280,'height':900})
            errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(f'http://127.0.0.1:{port}/')
            def login(name):
                page.locator('#login input[name=username]').fill(name)
                page.locator('#login input[name=password]').fill(PASSWORD)
                page.locator('#login button').click()
                expect(page.locator('#workspace')).to_be_visible()
            login('customer_a')
            expect(page.locator('#profiles .row')).to_have_count(3)
            expect(page.locator('[data-select]')).to_have_count(0)
            expect(page.locator('#delete-selected')).to_be_hidden()
            page.locator('#select-profiles').click()
            expect(page.locator('[data-select]')).to_have_count(3)
            page.locator(f'[data-select="{draft}"]').check()
            page.locator(f'[data-select="{review}"]').check()
            expect(page.locator('#delete-selected')).to_have_text('Xóa (2)')
            # Exercise the same refresh called by the automatic polling timer.
            page.evaluate('refresh()')
            expect(page.locator('[data-select]:checked')).to_have_count(2)
            assert page.locator('[data-select]').first.evaluate('(el)=>getComputedStyle(el).borderRadius')=='50%'
            page.locator('#delete-selected').click()
            expect(page.locator('#delete-profiles-list li')).to_have_count(2)
            page.locator('#delete-profiles-cancel').click()
            expect(page.locator('#profiles .row')).to_have_count(3)
            expect(page.locator('[data-select]:checked')).to_have_count(2)
            page.locator('#delete-selected').click()
            page.route('**/api/profiles/delete',lambda route:route.fulfill(status=503,content_type='application/json',body='{"error":"TEST offline"}'))
            page.locator('#delete-profiles-confirm').click()
            expect(page.locator('#delete-profiles-error')).to_have_text('TEST offline')
            expect(page.locator('#delete-profiles-dialog')).to_be_visible()
            page.unroute('**/api/profiles/delete')
            f.cmd(f.staff,review,'request_info',note='Bổ sung thông tin.')
            page.locator('#delete-profiles-confirm').click()
            expect(page.locator('#delete-profiles-error')).to_contain_text('đã thay đổi')
            assert f.a.get('/api/profiles/'+draft).status_code==200
            page.locator('#delete-profiles-cancel').click()
            expect(page.locator('[data-select]:checked')).to_have_count(1)
            page.locator(f'[data-select="{review}"]').check()
            out=Path(__file__).resolve().parents[1]/'.venv/ui-check';out.mkdir(parents=True,exist_ok=True)
            page.screenshot(path=str(out/'profile-selection-desktop.png'),full_page=True)
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            page.screenshot(path=str(out/'profile-selection-mobile.png'),full_page=True)
            page.locator('#delete-selected').click()
            page.locator('#delete-profiles-confirm').click()
            expect(page.locator('#profiles .row')).to_have_count(1)
            expect(page.locator('#message')).to_have_text('Đã xóa 2 hồ sơ.')
            expect(page.locator('[data-select]')).to_have_count(0)
            expect(page.locator('#delete-selected')).to_be_hidden()
            assert f.staff.get('/api/profiles/'+review).status_code==404
            # Bỏ chọn clears the selection; final delete restores the empty state.
            page.locator('#select-profiles').click()
            page.locator(f'[data-select="{withdrawn}"]').check()
            page.locator('#select-profiles').click()
            expect(page.locator('#delete-selected')).to_be_hidden()
            page.locator('#select-profiles').click()
            expect(page.locator('[data-select]:checked')).to_have_count(0)
            page.locator(f'[data-select="{withdrawn}"]').check()
            page.locator('#delete-selected').click();page.locator('#delete-profiles-confirm').click()
            expect(page.locator('#profiles .row')).to_have_count(0)
            expect(page.locator('#select-profiles')).to_be_hidden()
            expect(page.locator('#empty-create')).to_be_visible()
            page.reload();expect(page.locator('#empty-create')).to_be_visible()
            page.locator('#logout').click();login('staff_a')
            expect(page.locator('#select-profiles')).to_be_hidden()
            assert not errors,errors
            browser.close()
            print(json.dumps({'result':'PASS','checks':['select multiple','round controls','refresh preserves selection','cancel','network error','stale revision','all-status deletion','mobile','clear selection','empty state','staff restriction'],'javascript_errors':errors}))
    finally:
        if server:server.should_exit=True
        if worker:worker.join(10)
        f.doCleanups()


if __name__=='__main__':main()
