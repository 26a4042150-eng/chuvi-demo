"""Two authenticated browsers exchange real WebRTC media using synthetic devices."""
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
    out=Path('output/kiem_thu_cuoc_goi');out.mkdir(parents=True,exist_ok=True)
    results=[];errors=[]
    try:
        pid=f.new();f.cmd(f.a,pid,'save_draft')
        f.a.post(f'/api/profiles/{pid}/chat/open');f.staff.post(f'/api/profiles/{pid}/chat/claim')
        f.app.state.ice_servers=[]  # Local real peer connection, no external STUN dependency.
        with socket.socket() as sock:sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        server=uvicorn.Server(uvicorn.Config(f.app,host='127.0.0.1',port=port,log_level='error'))
        worker=threading.Thread(target=server.run,daemon=True);worker.start()
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True,args=['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream'])
            customer_context=browser.new_context(viewport={'width':1280,'height':900})
            staff_context=browser.new_context(viewport={'width':1280,'height':900})
            customer=customer_context.new_page();staff=staff_context.new_page()
            for page,name in [(customer,'customer_a'),(staff,'staff_a')]:
                page.on('pageerror',lambda e:errors.append(str(e)))
                page.set_default_timeout(12000)
                page.goto(f'http://127.0.0.1:{port}')
                page.locator('#login input[name=username]').fill(name)
                page.locator('#login input[name=password]').fill(PASSWORD)
                page.locator('#login button').click();expect(page.locator('#workspace')).to_be_visible()
                page.locator(f'[data-chat="{pid}"]').click()
                expect(page.locator('#chat-panel')).to_be_visible()
            customer.locator('#chat-panel').screenshot(path=str(out/'01_nut_goi.png'))

            def connected(mode,caller,callee):
                caller.locator('#call-'+mode).click()
                expect(callee.locator('#call-accept')).to_be_visible()
                assert callee.evaluate('callSession.local===undefined')
                callee.locator('#call-accept').click()
                for page in (caller,callee):
                    expect(page.locator('#call-status')).to_have_text('Đang trao đổi',timeout=20000)
                    page.wait_for_function("async () => { const stats=await callSession.pc.getStats();return [...stats.values()].some(s=>s.type==='inbound-rtp'&&s.kind==='audio'&&s.bytesReceived>0); }")
                    if mode=='video':
                        page.wait_for_function("async () => { const stats=await callSession.pc.getStats();return [...stats.values()].some(s=>s.type==='inbound-rtp'&&s.kind==='video'&&s.framesDecoded>0); }")
                    else:assert page.evaluate('callSession.local.getVideoTracks().length')==0
                    page.evaluate('window.testCallTracks=callSession.local.getTracks()')

            def ended(caller,callee):
                caller.locator('#call-end').click()
                for page in (caller,callee):
                    expect(page.locator('#call-status')).to_have_text('Cuộc gọi đã kết thúc.')
                    assert page.evaluate('window.testCallTracks.every(t=>t.readyState==="ended")')
                    assert page.evaluate('document.getElementById("call-remote").srcObject===null')
                    page.locator('#call-close').click()

            staff.locator('#chat-close').click()
            connected('audio',customer,staff)
            customer.locator('#call-mute').click()
            assert customer.evaluate('callSession.local.getAudioTracks().every(t=>!t.enabled)')
            customer.locator('#call-mute').click()
            customer.locator('#call-panel').screenshot(path=str(out/'02_goi_thoai.png'))
            ended(customer,staff);results.append('Voice: incoming outside chat, two-way real audio RTP, microphone toggle and cleanup PASS')
            staff.locator(f'[data-chat="{pid}"]').click()

            connected('video',staff,customer)
            staff.locator('#call-camera-toggle').click()
            assert staff.evaluate('callSession.local.getVideoTracks().every(t=>!t.enabled)')
            staff.locator('#call-camera-toggle').click()
            customer.locator('#chat-close').click()
            expect(customer.locator('#call-status')).to_have_text('Đang trao đổi')
            customer.locator('#call-panel').screenshot(path=str(out/'03_goi_video.png'))
            customer.set_viewport_size({'width':390,'height':844})
            assert customer.evaluate('document.documentElement.scrollWidth<=innerWidth')
            customer.locator('#call-panel').screenshot(path=str(out/'04_goi_video_dien_thoai.png'))
            customer.set_viewport_size({'width':1280,'height':900})
            ended(staff,customer);results.append('Video: reverse direction, decoded video/audio both sides, camera toggle, chat closure, mobile PASS')
            customer.locator('#chat-launcher').click()
            customer.locator(f'[data-chat-choice="{pid}"]').click()

            customer.locator('#call-video').click()
            expect(staff.locator('#call-accept')).to_be_visible()
            staff.locator('#call-panel').screenshot(path=str(out/'05_cuoc_goi_den.png'))
            staff.locator('#call-decline').click()
            expect(customer.locator('#call-status')).to_have_text('Cuộc gọi đã bị từ chối.')
            results.append('Decline before requesting recipient camera/microphone PASS')
            for page in (customer,staff):page.locator('#call-close').click()

            customer.locator('#call-audio').click();expect(staff.locator('#call-accept')).to_be_visible()
            customer.locator('#call-end').click();expect(staff.locator('#call-status')).to_have_text('Cuộc gọi đã được hủy.')
            for page in (customer,staff):page.locator('#call-close').click()
            results.append('Cancel ringing call PASS')

            customer.evaluate("() => {window.originalGetUserMedia=navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('Denied','NotAllowedError');};}")
            customer.locator('#call-video').click()
            expect(customer.locator('#call-status')).to_contain_text('Chưa được cấp quyền')
            assert f.a.get('/api/calls').json()['calls']==[]
            customer.evaluate('() => {navigator.mediaDevices.getUserMedia=window.originalGetUserMedia;}')
            customer.locator('#call-close').click();results.append('Permission denied: clear error and no dangling call PASS')

            customer.evaluate("() => {navigator.mediaDevices.getUserMedia=async()=>{throw new DOMException('No device','NotFoundError');};}")
            customer.locator('#call-video').click()
            expect(customer.locator('#call-status')).to_contain_text('Không tìm thấy micrô hoặc camera')
            customer.locator('#call-close').click()
            customer.evaluate('() => {navigator.mediaDevices.getUserMedia=window.originalGetUserMedia;}')
            results.append('Missing camera or microphone: actionable error PASS')

            customer.evaluate('() => {navigator.mediaDevices.getUserMedia=()=>new Promise(resolve=>{window.resolvePendingMedia=resolve;});}')
            customer.locator('#call-audio').click()
            expect(customer.locator('#call-status')).to_contain_text('Đang xin quyền')
            customer.locator('#call-end').click()
            customer.evaluate('async () => {window.lateMedia=await window.originalGetUserMedia({audio:true});window.resolvePendingMedia(window.lateMedia);navigator.mediaDevices.getUserMedia=window.originalGetUserMedia;}')
            customer.wait_for_function('window.lateMedia.getTracks().every(t=>t.readyState==="ended")')
            assert f.a.get('/api/calls').json()['calls']==[]
            customer.locator('#call-close').click()
            results.append('Cancel during permission prompt stops late media and never dials PASS')

            customer.locator('#call-audio').click();expect(staff.locator('#call-accept')).to_be_visible()
            cid=f.a.get('/api/calls').json()['calls'][0]['id']
            with f.store.connection() as c:c.execute('UPDATE calls SET created=created-46 WHERE id=?',(cid,))
            for page in (customer,staff):
                expect(page.locator('#call-status')).to_have_text('Không có người trả lời.')
                page.locator('#call-close').click()
            results.append('Unanswered timeout releases devices on both clients PASS')

            connected('audio',customer,staff)
            cid=f.a.get('/api/calls').json()['calls'][0]['id']
            with f.store.connection() as c:c.execute('UPDATE calls SET caller_seen=caller_seen-36,callee_seen=callee_seen-36 WHERE id=?',(cid,))
            for page in (customer,staff):
                expect(page.locator('#call-status')).to_have_text('Cuộc gọi kết thúc do mất kết nối.')
                assert page.evaluate('window.testCallTracks.every(t=>t.readyState==="ended")')
                page.locator('#call-close').click()
            results.append('Heartbeat loss terminates both peers and stops media PASS')

            connected('audio',customer,staff)
            staff.reload()
            expect(customer.locator('#call-status')).to_have_text('Cuộc gọi đã kết thúc.')
            assert customer.evaluate('window.testCallTracks.every(t=>t.readyState==="ended")')
            results.append('Reload ends peer call and releases microphone PASS')
            assert not errors,errors
            browser.close()
        report={'result':'PASS','mode':'Real HTTP/SQLite signaling and real WebRTC RTP; synthetic camera and microphone; local network only','checks':results,'javascript_errors':errors}
        (out/'results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False),flush=True)
    finally:
        if server:server.should_exit=True
        if worker:worker.join(timeout=10)
        f.doCleanups()


if __name__=='__main__':main()
