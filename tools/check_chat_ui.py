"""Two independent signed-in browsers exchange real HTTP/SQLite chat messages.

Only the pre-existing identity fixture uses synthetic model outputs.
"""
import json
import socket
import sys
import threading
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import uvicorn
from playwright.sync_api import sync_playwright,expect
from test_portal import TestPortal,PASSWORD


def main():
    fixture=TestPortal();fixture.setUp();server=worker=None
    out=Path('output/kiem_thu_chat');out.mkdir(parents=True,exist_ok=True)
    try:
        pid=fixture.complete();fixture.cmd(fixture.a,pid,'save_draft')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(fixture.app,host='127.0.0.1',port=port,log_level='error'))
        worker=threading.Thread(target=server.run,daemon=True);worker.start()
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            customer_context=browser.new_context(viewport={'width':1280,'height':900})
            staff_context=browser.new_context(viewport={'width':1280,'height':900})
            customer=customer_context.new_page();staff=staff_context.new_page();errors=[]
            for page,username in [(customer,'customer_a'),(staff,'staff_a')]:
                page.on('pageerror',lambda e:errors.append(str(e)));page.set_default_timeout(10000)
                page.goto(f'http://127.0.0.1:{port}/')
                expect(page.locator('#chat-launcher')).to_be_hidden()
                page.locator('#login input[name=username]').fill(username)
                page.locator('#login input[name=password]').fill(PASSWORD)
                page.locator('#login button').click();expect(page.locator('#workspace')).to_be_visible()
            customer.locator(f'[data-open="{pid}"]').click()
            expect(customer.locator('#chat-launcher')).to_be_visible()
            expect(customer.locator('#download-report')).to_have_count(0)
            expect(customer.locator('#detail')).not_to_contain_text('Thông tin hoàn cảnh đã khai báo')
            customer.locator('#chat-launcher').click()
            expect(customer.locator('#chat-panel')).to_be_visible()
            expect(customer.locator('#chat-launcher')).to_be_hidden()
            customer.locator('#chat-input').fill('Nội dung đang nhập khi chuyển bước')
            customer.locator('#back').click()
            expect(customer.locator('#risk')).to_be_visible()
            expect(customer.locator('#chat-help-title')).to_contain_text('Cảnh báo an toàn')
            expect(customer.locator('#chat-panel')).to_be_visible()
            expect(customer.locator('#chat-input')).to_have_value('Nội dung đang nhập khi chuyển bước')
            customer.locator('#back').click()
            expect(customer.locator('#camera-start')).to_be_visible()
            expect(customer.locator('#chat-help-title')).to_contain_text('Ảnh chân dung')
            expect(customer.locator('#chat-input')).to_have_value('Nội dung đang nhập khi chuyển bước')
            customer.locator('#chat-close').click()
            expect(customer.locator('#chat-launcher')).to_be_focused()
            customer.evaluate('window.scrollTo(0,document.body.scrollHeight)')
            box=customer.locator('#chat-launcher').bounding_box()
            assert box and 0<=box['y'] and box['y']+box['height']<=900
            customer.screenshot(path=str(out/'05_icon_lien_he.png'),full_page=False)
            customer.locator('#chat-launcher').click()
            expect(customer.locator('#chat-input')).to_have_value('Nội dung đang nhập khi chuyển bước')
            for step,title in [(0,'Xác nhận thông tin'),(1,'Giấy tờ và đọc thông tin'),(2,'Giấy tờ và đọc thông tin'),(3,'Ảnh chân dung'),(4,'Cảnh báo an toàn'),(5,'Kiểm tra và gửi hồ sơ')]:
                assert fixture.cmd(fixture.a,pid,'back',step=step).status_code==200
                customer.reload();customer.locator('#chat-launcher').click()
                expect(customer.locator('#chat-help-title')).to_contain_text(title)
                expect(customer.locator('#chat-help-questions button')).to_have_count(4)
                customer.locator('#chat-help-questions button').first.click()
                expect(customer.locator('.chat-auto-label')).to_have_text('Hướng dẫn tự động')
                expect(customer.locator('#chat-help-answer')).to_be_visible()
                assert fixture.a.get(f'/api/profiles/{pid}/chat').json()['messages']==[]
                if step==2:
                    expect(customer.locator('#chat-help-answer')).to_contain_text('8 MB')
                    customer.locator('#chat-panel').screenshot(path=str(out/'06_goi_y_ocr.png'))
                    customer.set_viewport_size({'width':390,'height':844})
                    assert customer.evaluate('document.documentElement.scrollWidth<=innerWidth')
                    customer.locator('#chat-panel').screenshot(path=str(out/'07_goi_y_ocr_dien_thoai.png'))
                    customer.locator('#chat-input').fill('Tôi đang dùng ảnh rõ nét.')
                    customer.locator('#chat-help-forward').click()
                    expect(customer.locator('#chat-input')).to_have_value('Tôi đang dùng ảnh rõ nét.\n[Giấy tờ và đọc thông tin] Không đọc được thông tin giấy tờ')
                    assert fixture.a.get(f'/api/profiles/{pid}/chat').json()['messages']==[]
                    customer.set_viewport_size({'width':1280,'height':900})
            # Restore the already completed fixture after verifying UI navigation.
            assert fixture.cmd(fixture.a,pid,'back',step=5).status_code==200
            customer.reload();customer.locator('#chat-launcher').click()
            customer.locator('#chat-input').fill('Tôi cần hỗ trợ kiểm tra hồ sơ.')
            customer.locator('#chat-input').press('Enter')
            expect(customer.locator('#chat-messages')).to_contain_text('Tôi cần hỗ trợ kiểm tra hồ sơ.')
            expect(staff.locator(f'[data-chat="{pid}"]')).to_be_visible()
            expect(staff.locator(f'[data-open="{pid}"]')).to_have_count(0)
            staff.locator(f'[data-chat="{pid}"]').click()
            expect(staff.locator('#chat-help')).to_be_hidden()
            expect(staff.locator('#chat-messages')).to_contain_text('Tôi cần hỗ trợ kiểm tra hồ sơ.')
            customer.locator('#chat-input').fill('Tin đang nhập chưa gửi')
            started=time.perf_counter()
            staff.locator('#chat-input').fill('Chào bạn, tôi đã nhận yêu cầu hỗ trợ.')
            staff.locator('#chat-send').click()
            expect(customer.locator('#chat-messages')).to_contain_text('Chào bạn, tôi đã nhận yêu cầu hỗ trợ.')
            delivery=round(time.perf_counter()-started,3)
            expect(customer.locator('#chat-input')).to_have_value('Tin đang nhập chưa gửi')
            # Failed HTTP send must retain input for retry.
            customer.route('**/chat/messages',lambda route:route.fulfill(status=503,content_type='application/json',body='{"error":"TEST offline"}'))
            customer.locator('#chat-send').click()
            expect(customer.locator('#chat-error')).to_contain_text('Chưa gửi được')
            expect(customer.locator('#chat-input')).to_have_value('Tin đang nhập chưa gửi')
            customer.unroute('**/chat/messages');customer.locator('#chat-send').click()
            expect(staff.locator('#chat-messages')).to_contain_text('Tin đang nhập chưa gửi')
            # Message content must remain text, never execute markup.
            customer.locator('#chat-input').fill('<img src=x onerror="window.chatXss=true">')
            customer.locator('#chat-send').click()
            expect(staff.locator('#chat-messages')).to_contain_text('<img src=x onerror="window.chatXss=true">')
            assert staff.evaluate('window.chatXss') is None
            expect(staff.locator('#chat-messages img')).to_have_count(0)
            customer.screenshot(path=str(out/'01_khach_hang_chat.png'),full_page=True)
            staff.screenshot(path=str(out/'02_nhan_vien_chat.png'),full_page=True)
            customer.reload();customer.locator('#contact-staff').click()
            expect(customer.locator('#chat-messages')).to_contain_text('Chào bạn, tôi đã nhận yêu cầu hỗ trợ.')
            customer.set_viewport_size({'width':390,'height':844})
            assert customer.evaluate('document.documentElement.scrollWidth<=innerWidth')
            customer.locator('#chat-panel').screenshot(path=str(out/'03_chat_dien_thoai.png'))
            customer.locator('#chat-close').click();staff.locator('#chat-close').click()
            expect(customer.locator('#chat-launcher')).to_be_visible()
            customer.locator('#ack').check();customer.locator('#submit').click()
            expect(customer.locator('#detail > .badge')).to_have_text('Đã gửi')
            # No refresh click: staff's queue must discover the submitted profile itself.
            expect(staff.locator(f'[data-open="{pid}"]')).to_be_visible()
            staff.locator(f'[data-open="{pid}"]').click()
            expect(staff.locator('#detail > .badge')).to_have_text('Đang xem xét')
            expect(staff.locator('#detail')).to_contain_text('NGƯỜI MẪU')
            staff.locator('#contact-staff').click()
            staff.locator('#chat-input').fill('Tôi đã nhận hồ sơ để xem xét.')
            staff.locator('#chat-send').click();customer.locator('#contact-staff').click()
            expect(customer.locator('#chat-help-title')).to_contain_text('Theo dõi hồ sơ')
            expect(customer.locator('#chat-messages')).to_contain_text('Tôi đã nhận hồ sơ để xem xét.')
            staff.screenshot(path=str(out/'04_nhan_vien_nhan_ho_so.png'),full_page=True)
            customer.locator('#chat-close').click()
            customer.locator('#back-to-list').click()
            customer.locator('#chat-launcher').click()
            expect(customer.locator('#chat-menu')).to_be_visible()
            customer.locator(f'[data-chat-choice="{pid}"]').click()
            expect(customer.locator('#chat-messages')).to_contain_text('Tôi đã nhận hồ sơ để xem xét.')
            customer.locator('#chat-close').click()
            # An unread reply must be visible on the floating icon while minimized.
            staff.locator('#chat-input').fill('Bạn có thể liên hệ trong suốt quá trình.')
            staff.locator('#chat-send').click()
            expect(customer.locator('#chat-launcher-unread')).to_be_visible()
            customer.locator('#logout').click()
            expect(customer.locator('#chat-launcher')).to_be_hidden()
            expect(customer.locator('#chat-menu')).to_be_hidden()
            assert not errors,errors
            browser.close()
            result={'result':'PASS','mode':'Two independent sessions; real chat API and SQLite; synthetic identity setup only',
                'checks':['contact before submission','staff support queue','two-way messages','draft input preserved','failed send retry',
                          'HTML escape','reload history','mobile layout','submitted profile appears without refresh','staff receives profile and continues chat',
                          'floating icon and unread badge','chat and input retained across steps','conversation picker','logout hides contact',
                          'contextual FAQ for every workflow step','automatic answer clearly labelled','FAQ does not send staff messages','question handoff preserves input'],
                'observed_reply_seconds':delivery,'javascript_errors':errors}
            (out/'ket_qua.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps(result,ensure_ascii=False))
    finally:
        if server:server.should_exit=True
        if worker:worker.join(timeout=10)
        fixture.doCleanups()


if __name__=='__main__':main()
