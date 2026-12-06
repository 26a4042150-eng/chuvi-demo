"""Two-browser staff integration over HTTP/SQLite; only identity engines mocked."""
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
    f=TestPortal();f.setUp();server=worker=None
    out=Path('output/kiem_thu_merge_vanh');out.mkdir(parents=True,exist_ok=True)
    checks=[];errors=[]
    try:
        pid=f.complete();f.cmd(f.a,pid,'save_draft')
        reject_id=f.submitted()
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(f.app,host='127.0.0.1',port=port,log_level='error'))
        worker=threading.Thread(target=server.run,daemon=True);worker.start()
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        assert server.started
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            contexts=[browser.new_context(viewport={'width':1440,'height':1000}) for _ in range(2)]
            customer,staff=[context.new_page() for context in contexts]
            for page,username in [(customer,'customer_a'),(staff,'staff_a')]:
                page.on('pageerror',lambda e:errors.append(str(e)));page.set_default_timeout(15000)
                page.goto(f'http://127.0.0.1:{port}/')
                page.locator('#login input[name=username]').fill(username)
                page.locator('#login input[name=password]').fill(PASSWORD)
                page.locator('#login button.primary').click();expect(page.locator('#workspace')).to_be_visible()
            expect(customer.locator('#staff-overview')).to_be_hidden()
            expect(staff.locator('#staff-statistics')).to_contain_text('Chờ tiếp nhận')
            customer.locator(f'[data-open="{pid}"]').click()
            customer.locator('#ack').check();customer.locator('#submit').click()
            expect(staff.locator(f'[data-open="{pid}"]')).to_be_visible()
            checks.append('Khách gửi hồ sơ; nhân viên nhận được trên cùng dữ liệu')
            staff.locator('#staff-search').fill(pid[:8])
            expect(staff.locator('#profiles [data-open]')).to_have_count(1)
            staff.locator(f'[data-open="{pid}"]').click()
            expect(staff.locator('#staff-note')).to_be_visible()
            staff.locator('#approve-case').click()
            expect(staff.locator('#staff-note')).to_be_focused()
            expect(staff.locator('#staff-note')).to_have_attribute('aria-invalid','true')
            staff.locator('#staff-note').fill('Vui lòng làm rõ mục đích mở tài khoản.')
            staff.locator('#request-info').click()
            expect(staff.locator('#detail')).to_contain_text('Cần bổ sung')
            expect(customer.locator('#profile-title')).to_have_text('Bổ sung hồ sơ')
            customer.locator('#ack').check();customer.locator('#submit').click()
            expect(customer.locator('#detail .badge').first).to_have_text('Đã gửi')
            staff.locator('#back-to-list').click()
            staff.locator(f'[data-open="{pid}"]').click()
            staff.locator('#receive').click();expect(staff.locator('#staff-note')).to_be_visible()
            checks.append('Nhận xử lý, yêu cầu bổ sung và nhận lại phiên bản mới')
            customer.locator('#contact-staff').click()
            try:expect(customer.locator('#chat-panel')).to_be_visible()
            except AssertionError:
                print('Chat message:',customer.locator('#message').inner_text(), 'JS errors:',errors)
                raise
            staff.locator('#contact-staff').click()
            staff.locator('#chat-input').fill('Đang kiểm tra hồ sơ, bạn chờ nhé.')
            staff.locator('#chat-send').click()
            expect(customer.locator('#chat-messages')).to_contain_text('Đang kiểm tra hồ sơ, bạn chờ nhé.')
            expect(staff.locator('#call-audio')).to_be_visible();expect(staff.locator('#call-video')).to_be_visible()
            customer.locator('#chat-close').click();staff.locator('#chat-close').click()
            checks.append('Chat thật giữa hai phiên đăng nhập; giữ nút gọi thoại/video')
            staff.locator('#staff-note').fill('Hồ sơ đã được đối chiếu và duyệt trong bản thực hành.')
            staff.locator('#approve-case').click()
            staff.locator('#confirm-ok').click()
            expect(staff.locator('#detail')).to_contain_text('Chờ thanh toán')
            expect(customer.locator('#detail')).to_contain_text('Chờ thanh toán')
            customer.locator('#pay-approved').click()
            customer.locator('#demo-failed').click()
            expect(customer.locator('#detail')).to_contain_text('Chờ thanh toán')
            customer.locator('#pay-approved').click()
            with customer.expect_popup() as checkout:
                customer.locator('#open-payment-form').click()
            checkout.value.get_by_role('button',name='Xác nhận thanh toán').click()
            expect(customer.locator('#detail')).to_contain_text('Hoàn tất hồ sơ')
            staff.locator('#refresh-profile').click()
            expect(staff.locator('#detail')).to_contain_text('Hoàn tất hồ sơ')
            expect(customer.locator('#withdraw')).to_have_count(0)
            staff.screenshot(path=str(out/'02_ket_qua_duyet.png'),full_page=True)
            checks.append('Duyệt có lý do, khách nhận yêu cầu thanh toán, mô phỏng thất bại rồi thành công và hoàn tất hồ sơ')
            staff.locator('#back-to-list').click();staff.locator('#staff-clear-filters').click()
            staff.locator(f'[data-open="{reject_id}"]').click()
            staff.locator('#staff-note').fill('Thông tin cần đối chiếu chưa đáp ứng yêu cầu.')
            staff.locator('#reject-case').click()
            staff.locator('#confirm-ok').click()
            expect(staff.locator('#detail')).to_contain_text('Đã từ chối')
            staff.locator('#back-to-list').click()
            staff.locator('#staff-search').fill('nguoi mau')
            staff.locator('#staff-status').select_option('completed')
            staff.locator('#staff-risk').select_option('Thấp')
            expect(staff.locator('#profiles [data-open]')).to_have_count(1)
            with staff.expect_download() as download_event:staff.locator('#staff-export').click()
            download=download_event.value;path=out/'ho_so_da_duyet.csv';download.save_as(path)
            text=path.read_text(encoding='utf-8-sig');assert pid.upper() in text and reject_id.upper() not in text
            checks.append('Từ chối có lý do; tìm tên không dấu, lọc kết hợp, xuất đúng CSV tiếng Việt')
            staff.locator('#staff-search').fill('khong-co-ho-so')
            expect(staff.locator('#profiles')).to_contain_text('Không có hồ sơ phù hợp')
            staff.locator('#staff-clear-filters').click()
            staff.locator('#staff-overview summary').click()
            expect(staff.locator('#staff-breakdown')).to_contain_text('Hoàn tất hồ sơ')
            staff.locator('#staff-overview summary').click()
            staff.screenshot(path=str(out/'01_dashboard_nhan_vien.png'),full_page=True)
            staff.set_viewport_size({'width':390,'height':844})
            assert staff.evaluate('document.documentElement.scrollWidth<=innerWidth')
            staff.screenshot(path=str(out/'03_dien_thoai.png'),full_page=True)
            checks.append('Dashboard tự cập nhật, trạng thái rỗng và giao diện điện thoại không tràn ngang')
            staff.locator('#logout').click()
            staff.locator('#login input[name=username]').fill('customer_a')
            staff.locator('#login input[name=password]').fill(PASSWORD)
            staff.locator('#login button.primary').click()
            expect(staff.locator('#workspace')).to_be_visible()
            expect(staff.locator('#staff-overview')).to_be_hidden()
            expect(staff.locator('#staff-statistics')).to_be_empty()
            checks.append('Đổi tài khoản xóa thống kê nhân viên, không lộ sang khách hàng')
            assert not errors,errors
            browser.close()
        report={'passed':len(checks),'checks':checks,'javascript_errors':errors,'identity_engines':'mocked; HTTP, SQLite and chat are real'}
        (out/'ket_qua.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False,indent=2))
    finally:
        if server:server.should_exit=True
        if worker:worker.join(timeout=5)
        f.doCleanups()


if __name__=='__main__':main()
