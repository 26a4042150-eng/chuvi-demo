"""Check staff date filters and newest-first ordering on isolated HTTP/SQLite fixtures."""
import socket
import sys
import threading
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import uvicorn
from playwright.sync_api import sync_playwright, expect
from test_portal import TestPortal, PASSWORD


def main():
    f=TestPortal();f.setUp()
    server=worker=None
    try:
        old,first,last=[f.submitted() for _ in range(3)]
        midnight=datetime(2026,12,6,tzinfo=timezone(timedelta(hours=7))).timestamp()
        with f.store.connection() as c:
            for pid,stamp in [(old,midnight-1),(first,midnight),(last,midnight+86399)]:
                c.execute('UPDATE profiles SET updated=? WHERE id=?',(stamp,pid))
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(f.app,host='127.0.0.1',port=port,log_level='error'))
        worker=threading.Thread(target=server.run,daemon=True);worker.start()
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page(viewport={'width':1440,'height':1000})
            errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(f'http://127.0.0.1:{port}/')
            page.locator('#login input[name=username]').fill('staff_a')
            page.locator('#login input[name=password]').fill(PASSWORD)
            page.locator('#login button.primary').click()
            buttons=page.locator('#profiles [data-open]')
            expect(buttons).to_have_count(3)
            assert buttons.evaluate_all('(els)=>els.map(e=>e.dataset.open)')==[last,first,old]
            page.locator('#staff-date-from').fill('2026-12-06')
            page.locator('#staff-date-to').fill('2026-12-06')
            expect(buttons).to_have_count(2)
            assert buttons.evaluate_all('(els)=>els.map(e=>e.dataset.open)')==[last,first]
            with page.expect_response(lambda r:'/api/staff/report.csv?' in r.url) as exported:
                page.locator('#staff-export').click()
            response=exported.value
            assert response.ok and 'date_from=2026-12-06' in response.url and 'date_to=2026-12-06' in response.url
            assert old.upper() not in response.text() and last.upper() in response.text()
            page.locator('#staff-date-from').fill('2026-12-07')
            expect(page.locator('#staff-date-error')).to_be_visible()
            expect(page.locator('#staff-export')).to_be_disabled()
            page.locator('#staff-clear-filters').click()
            expect(buttons).to_have_count(3)
            expect(page.locator('#staff-date-from')).to_have_value('')
            expect(page.locator('#staff-date-to')).to_have_value('')
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
            assert not errors,errors
            print('PASS: newest first, date range, CSV, invalid dates, reset and mobile layout.')
            browser.close()
    finally:
        if server:server.should_exit=True
        if worker:worker.join(timeout=5)
        f.doCleanups()


if __name__=='__main__':main()
