"""Exercise approval and simulated payment through two independent browser sessions."""
import socket
import os
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uvicorn
from playwright.sync_api import sync_playwright, expect
from test_portal import TestPortal, PASSWORD


def main():
    fixture = TestPortal()
    fixture.setUp()
    server = worker = None
    try:
        pid = fixture.submitted()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(fixture.app, host='127.0.0.1', port=port, log_level='error'))
        worker = threading.Thread(target=server.run, daemon=True)
        worker.start()
        for _ in range(100):
            if server.started:
                break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel='chrome', headless=True)
            customer, staff = [browser.new_context(viewport={'width': 1200, 'height': 900}).new_page() for _ in range(2)]
            errors = []
            for page, username in [(customer, 'customer_a'), (staff, 'staff_a')]:
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(f'http://127.0.0.1:{port}/')
                page.locator('#login input[name=username]').fill(username)
                page.locator('#login input[name=password]').fill(PASSWORD)
                page.locator('#login button.primary').click()
                expect(page.locator('#workspace')).to_be_visible()
                page.locator(f'[data-open="{pid}"]').click()
            expect(customer.locator('#pay-approved')).to_have_count(0)
            expect(staff.locator('#staff-note')).to_be_visible()
            for page in (customer,staff):
                history=page.locator('#processing-history')
                expect(history.locator('summary')).to_have_text('Lịch sử xử lý')
                expect(history.locator('.timeline')).to_be_hidden()
                history.locator('summary').click()
                expect(history.locator('.timeline')).to_be_visible()
                history.locator('summary').click()
                expect(history.locator('.timeline')).to_be_hidden()
            staff.locator('#staff-note').fill('Hồ sơ đã được xem xét.')
            staff.locator('#approve-case').click()
            staff.locator('#confirm-ok').click()
            expect(staff.locator('#detail')).to_contain_text('Chờ thanh toán')
            expect(customer.locator('#pay-approved')).to_be_visible(timeout=10000)
            expect(customer.locator('.payment-bank-brand')).to_contain_text('ChủVí Bank')
            expect(customer.locator('#payment-qr-image')).to_have_count(0)
            expect(staff.locator('#pay-approved')).to_have_count(0)
            customer.locator('#pay-approved').click()
            expect(customer.locator('#demo-failed')).to_be_visible()
            expect(customer.locator('#payment-qr-image')).to_be_visible()
            customer.wait_for_function("document.querySelector('#payment-qr-image')?.naturalWidth>0")
            screenshot=os.environ.get('CHUVI_PAYMENT_SCREENSHOT')
            if screenshot:customer.locator('.payment-panel').screenshot(path=screenshot)
            customer.locator('#back-to-list').click()
            customer.locator(f'[data-open="{pid}"]').click()
            expect(customer.locator('#demo-failed')).to_be_visible()
            expect(customer.locator('#processing-history .timeline')).to_be_hidden()
            customer.locator('#demo-failed').click()
            expect(customer.locator('#pay-approved')).to_be_visible()
            expect(customer.locator('#payment-qr-image')).to_have_count(0)
            customer.locator('#pay-approved').click()
            expect(customer.locator('#payment-qr-image')).to_be_visible()
            import cv2
            import numpy as np
            image=customer.request.get(customer.locator('#payment-qr-image').evaluate('(img)=>img.src'))
            assert image.ok,image.status
            url,_,_=cv2.QRCodeDetector().detectAndDecode(cv2.imdecode(np.frombuffer(image.body(),dtype=np.uint8),cv2.IMREAD_GRAYSCALE))
            assert url
            mobile=browser.new_context(viewport={'width':390,'height':844}).new_page()
            mobile.goto(url)
            expect(mobile.locator('body')).to_contain_text('CHỦ VÍ BANK SANDBOX')
            expect(customer.locator('#detail .badge').first).to_have_text('Chờ thanh toán')
            mobile.get_by_role('button',name='Xác nhận thanh toán').click()
            expect(mobile.locator('h1')).to_have_text('Thanh toán thành công')
            expect(customer.locator('#detail')).to_contain_text('Hoàn tất hồ sơ')
            expect(customer.locator('#pay-approved')).to_have_count(0)
            customer.set_viewport_size({'width':390,'height':844})
            assert customer.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert fixture.store.get(pid, fixture.actor(fixture.staff))['status'] == 'completed'
            assert not errors, errors
            print('PASS: approval, automatic customer update, failure/retry/success, completion and mobile layout.')
            browser.close()
    finally:
        if server:
            server.should_exit = True
        if worker:
            worker.join(timeout=5)
        fixture.doCleanups()


if __name__ == '__main__':
    main()
