"""Authenticated local portal, reusing the existing six-step workflow engines."""
import argparse
import getpass
import json
import os
import secrets
import threading
import time
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field
from case_store import CaseStore, CaseError, STATUSES
import workflow as flow
import vnpay

ROOT=Path(__file__).resolve().parent
DATA=Path(os.environ.get('CHUVI_DATA_DIR',str(ROOT/'private_data'))).resolve()


def load_env_file():
    path=ROOT/'.env'
    if not path.exists():
        return
    for raw in path.read_text(encoding='utf-8').splitlines():
        line=raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key,value=line.split('=',1)
        key=key.strip()
        value=value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key]=value

class Credentials(BaseModel):
    model_config=ConfigDict(extra='forbid')
    username: str=Field(min_length=3,max_length=80)
    password: str=Field(min_length=1,max_length=128)
    name: str=Field(default='',max_length=80)

class Command(BaseModel):
    model_config=ConfigDict(extra='forbid')
    action: str
    revision: int=Field(ge=0)
    agreed: bool=False
    note: str=Field(default='',max_length=2000)
    answers: list[str]=Field(default_factory=list,max_length=5)
    step: int=Field(default=0,ge=0,le=5)

def create_app(data_dir=None):
    load_env_file()
    payment_config=vnpay.load_config()
    folder=Path(data_dir or DATA).resolve()
    store=CaseStore(folder/'chuvi.sqlite3')
    uploads=folder/'uploads'
    uploads.mkdir(exist_ok=True)
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    app.state.store=store
    engine_lock=threading.RLock()
    login_lock=threading.Lock()
    failures={}

    @app.exception_handler(CaseError)
    async def failure(request,exc):
        return JSONResponse({'error':str(exc)},status_code=exc.status)

    @app.exception_handler(flow.FlowError)
    async def flow_failure(request,exc):
        return JSONResponse({'error':str(exc)},status_code=400)

    @app.middleware('http')
    async def security(request,call_next):
        # Browser writes must originate from this page; no wildcard CORS.
        if request.method not in ('GET','HEAD','OPTIONS'):
            origin=request.headers.get('origin')
            expected=str(request.base_url).rstrip('/')
            if (origin and origin!=expected) or request.headers.get('sec-fetch-site')=='cross-site':
                return JSONResponse({'error':'Yêu cầu không cùng nguồn.'},status_code=403)
        response=await call_next(request)
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['Referrer-Policy']='no-referrer'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; form-action 'self'"
        return response

    def user(request):
        actor=store.authenticate(request.cookies.get('chuvi_session'))
        if request.method!='GET' and not secrets.compare_digest(request.headers.get('x-csrf-token',''),actor['csrf']):
            raise CaseError('Phiên xác nhận không hợp lệ. Hãy tải lại trang.',403)
        return actor

    @app.get('/')
    def index():
        return FileResponse(ROOT/'portal_web'/'index.html')

    @app.get('/static/{filename}')
    def static(filename:str):
        if filename not in ('portal.js','portal.css'):
            raise CaseError('Không tìm thấy.',404)
        return FileResponse(ROOT/'portal_web'/filename)

    @app.post('/api/register')
    def register(body:Credentials):
        store.create_user(body.username,body.password,body.name,'customer')
        return {'ok':True}

    @app.post('/api/login')
    def login(body:Credentials,request:Request):
        key=request.client.host if request.client else 'local'
        with login_lock:
            now=time.time()
            failures[key]=[t for t in failures.get(key,[]) if now-t<300]
            if len(failures[key])>=10:
                raise CaseError('Đã thử đăng nhập nhiều lần. Vui lòng chờ 5 phút.',429)
            failures[key].append(now)
        token=store.login(body.username,body.password)
        with login_lock:
            failures.pop(key,None)
        response=JSONResponse({'ok':True})
        response.set_cookie('chuvi_session',token,httponly=True,samesite='strict',
                            secure=request.url.scheme=='https',max_age=8*3600,path='/')
        return response

    @app.get('/api/me')
    def me(request:Request):
        return user(request)

    @app.post('/api/logout')
    def logout(request:Request):
        user(request)
        store.logout(request.cookies['chuvi_session'])
        response=JSONResponse({'ok':True});response.delete_cookie('chuvi_session',path='/')
        return response

    @app.get('/api/profiles')
    def profiles(request:Request):
        return {'profiles':store.list_profiles(user(request)),'statuses':STATUSES}

    @app.post('/api/profiles')
    def new_profile(request:Request):
        return {'id':store.create_profile(user(request))}

    @app.get('/api/profiles/{pid}')
    def detail(pid:str,request:Request):
        return store.detail(pid,user(request))

    @app.post('/api/profiles/{pid}/payment/vnpay')
    def create_vnpay_payment(pid:str,request:Request):
        actor=user(request)
        if not payment_config['enabled']:
            raise CaseError('Thanh toán sandbox chưa được cấu hình.',503)
        payment=store.create_payment(pid,actor)
        public_base=payment_config['public_base_url'] or str(request.base_url).rstrip('/')
        redirect_url=vnpay.build_payment_url(
            payment['txn_ref'],10000,request.client.host if request.client else '127.0.0.1',
            public_base,payment_config,
        )
        return {'redirect_url':redirect_url,'payment':{'txn_ref':payment['txn_ref'],'amount':payment['amount'],'status':payment['status']}}

    @app.get('/api/payments/vnpay/return')
    def vnpay_return(request:Request):
        params=dict(request.query_params)
        if not vnpay.verify_callback(params,payment_config['hash_secret']):
            raise CaseError('Chữ ký VNPay sandbox không hợp lệ.',400)
        txn_ref=params.get('vnp_TxnRef','')
        payment=store.payment_by_txn_ref(txn_ref)
        if not payment:
            raise CaseError('Không tìm thấy giao dịch sandbox.',404)
        success=(params.get('vnp_ResponseCode')=='00' and
                 params.get('vnp_TransactionStatus','')=='00' and
                 params.get('vnp_Amount')==str(payment['amount']*100))
        store.update_payment(payment['profile_id'],txn_ref,'success' if success else 'failed',
                             params.get('vnp_TransactionNo',''),params.get('vnp_BankCode',''),
                             params.get('vnp_ResponseCode',''),params.get('vnp_PayDate',''))
        return RedirectResponse(url=f'/#/ho-so/{payment["profile_id"]}')

    @app.get('/api/payments/vnpay/ipn')
    def vnpay_ipn(request:Request):
        params=dict(request.query_params)
        txn_ref=params.get('vnp_TxnRef','')
        payment=store.payment_by_txn_ref(txn_ref)
        if not payment:
            return JSONResponse({'RspCode':'01','Message':'Order not found'})
        if not vnpay.verify_callback(params,payment_config['hash_secret']):
            return JSONResponse({'RspCode':'97','Message':'Invalid signature'})
        if params.get('vnp_Amount')!=str(payment['amount']*100):
            return JSONResponse({'RspCode':'04','Message':'Invalid amount'})
        success=(params.get('vnp_ResponseCode')=='00' and
                 params.get('vnp_TransactionStatus','')=='00')
        store.update_payment(payment['profile_id'],txn_ref,'success' if success else 'failed',
                             params.get('vnp_TransactionNo',''),params.get('vnp_BankCode',''),
                             params.get('vnp_ResponseCode',''),params.get('vnp_PayDate',''))
        return JSONResponse({'RspCode':'00','Message':'Confirm Success'})

    @app.post('/api/profiles/{pid}/action')
    def command(pid:str,body:Command,request:Request):
        actor=user(request)
        if body.action=='submit':
            if payment_config['enabled']:
                payment=store.payment_for_profile(pid,actor)
                if not payment or payment['status']!='success':
                    raise CaseError('Hoàn thành thanh toán sandbox 10.000 VNĐ trước khi gửi hồ sơ.',400)
            store.submit(pid,actor,body.revision,body.agreed)
        elif body.action in ('receive','request_info','close','withdraw'):
            store.transition(pid,actor,body.revision,body.action,body.note)
        else:
            row=store.get(pid,actor,True)
            if row['revision']!=body.revision:
                raise CaseError('Hồ sơ đã thay đổi. Hãy tải lại.',409)
            state=json.loads(row['state_json'])
            if body.action=='consent':
                state=flow.accept_consent(state,body.agreed)
            elif body.action=='review':
                state=flow.confirm_review(state,body.agreed)
            elif body.action=='risk':
                if len(body.answers)!=5:
                    raise CaseError('Cần trả lời đủ năm câu hỏi.')
                state=flow.finish_risk(flow.open_risk(state),*body.answers)
                state['ui_answers']=body.answers
            elif body.action=='back':
                state=flow.back_to(state,body.step)
            else:
                raise CaseError('Thao tác không hợp lệ.')
            store.save_state(pid,actor,body.revision,state)
        return store.detail(pid,actor)

    async def save_upload(upload,pid,actor):
        from PIL import Image, ImageOps, UnidentifiedImageError
        import io
        if not upload or not hasattr(upload,'read'):
            raise CaseError('Vui lòng chọn ảnh.')
        payload=await upload.read(8*1024*1024+1)
        if len(payload)>8*1024*1024:
            raise CaseError('Mỗi ảnh tối đa 8 MB.')
        try:
            with Image.open(io.BytesIO(payload)) as img:
                if img.width*img.height>20_000_000:
                    raise CaseError('Ảnh quá lớn, hãy dùng ảnh dưới 20 megapixel.')
                img.load()
                # Re-encode to strip filename, metadata and non-image payloads.
                key=secrets.token_hex(24)+'.jpg'
                ImageOps.exif_transpose(img).convert('RGB').save(uploads/key,quality=92)
        except (UnidentifiedImageError,OSError,Image.DecompressionBombError):
            raise CaseError('Tệp không phải ảnh hợp lệ.') from None
        with store.connection() as c:
            store._get(c,pid,actor,True)
            c.execute('INSERT INTO assets VALUES(?,?,?,?)',(key,pid,key,time.time()))
        return str(uploads/key)

    @app.post('/api/profiles/{pid}/images/{kind}')
    async def image_step(pid:str,kind:str,request:Request):
        actor=user(request)
        row=store.get(pid,actor,True)
        # Bound the whole request before multipart parsing (upload endpoints only).
        total=0
        chunks=[]
        async for chunk in request.stream():
            total+=len(chunk)
            if total>17*1024*1024:
                raise CaseError('Tổng dung lượng ảnh tối đa 16 MB.',413)
            # Request.form needs the same body; collect only this bounded request.
            chunks.append(chunk)
        request._body=b''.join(chunks)
        async with request.form() as form:
            return await finish_image_step(pid,kind,actor,row,form)

    async def finish_image_step(pid,kind,actor,row,form):
        from starlette.concurrency import run_in_threadpool
        try:
            revision=int(form.get('revision','-1'))
        except ValueError:
            raise CaseError('Phiên bản hồ sơ không hợp lệ.') from None
        if revision!=row['revision']:
            raise CaseError('Hồ sơ đã thay đổi. Hãy tải lại.',409)
        state=json.loads(row['state_json'])
        if kind=='documents':
            flow.require(state,True,'Cần đồng ý trước khi tải ảnh.')
            front=await save_upload(form.get('front'),pid,actor)
            back=await save_upload(form.get('back'),pid,actor)
            def process():
                with engine_lock:
                    result,_=flow.process_documents(state,front,back)
                    if result['document']['status']=='complete':
                        result=flow.open_review(result)
                    return result
        elif kind=='portrait':
            flow.require(state,state.get('reviewed'),'Cần đối chiếu thông tin trước.')
            selfie=await save_upload(form.get('selfie'),pid,actor)
            def process():
                with engine_lock:
                    result=flow.process_identity(state,selfie)
                    if flow.matching_passes(result.get('matching')):
                        result=flow.open_risk(result)
                    return result
        else:
            raise CaseError('Bước xử lý không hợp lệ.')
        result=await run_in_threadpool(process)
        store.save_state(pid,actor,revision,result)
        return store.detail(pid,actor)

    @app.get('/api/notifications')
    def notifications(request:Request):
        return store.notifications(user(request))

    @app.post('/api/notifications/{nid}/read')
    def read_notification(nid:str,request:Request):
        store.read_notification(nid,user(request));return {'ok':True}

    return app

def existing_server(port):
    """Recognize this local portal without stopping another app on the port."""
    import socket
    import urllib.request
    try:
        with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as candidate:
            if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
                candidate.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
            candidate.bind(('127.0.0.1',port))
            return None
    except OSError:
        pass
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f'http://127.0.0.1:{port}/',timeout=2) as response:
            page=response.read(65536).decode('utf-8',errors='replace')
            if response.status==200 and '<title>ChủVí · Hồ sơ của bạn</title>' in page:
                return 'chuvi'
    except OSError:
        pass
    return 'other'


def main():
    parser=argparse.ArgumentParser(description='ChủVí — hai phân hệ có đăng nhập')
    parser.add_argument('--create-staff',metavar='USERNAME')
    parser.add_argument('--open-browser',action='store_true')
    parser.add_argument('--port',type=int,default=int(os.environ.get('CHUVI_PORT','7861')))
    args=parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('Cổng cần nằm trong khoảng 1–65535.')
    if args.create_staff:
        password=getpass.getpass('Mật khẩu nhân viên (ít nhất 10 ký tự): ')
        if password!=getpass.getpass('Nhập lại mật khẩu: '):
            raise SystemExit('Mật khẩu không khớp.')
        try:
            CaseStore(DATA/'chuvi.sqlite3').create_user(args.create_staff,password,'Nhân viên ngân hàng','staff')
        except CaseError as exc:
            raise SystemExit(str(exc)) from None
        print('Đã tạo tài khoản nhân viên:',args.create_staff)
        return
    address=f'http://127.0.0.1:{args.port}'
    running=existing_server(args.port)
    if running=='chuvi':
        print(f'ChủVí đang chạy tại {address}. Dùng lại trang đang mở.',flush=True)
        if args.open_browser:
            import webbrowser
            webbrowser.open(address)
        return
    if running=='other':
        raise SystemExit(f'Cổng {args.port} đang được ứng dụng khác sử dụng. '
                         'Hãy chọn cổng khác bằng --port hoặc biến CHUVI_PORT.')
    import uvicorn
    if args.open_browser:
        def open_when_ready():
            import urllib.request
            import webbrowser
            address=f'http://127.0.0.1:{args.port}'
            for _ in range(40):
                try:
                    with urllib.request.urlopen(address,timeout=1) as response:
                        if response.status==200:
                            webbrowser.open(address)
                            return
                except OSError:
                    time.sleep(.5)
        threading.Thread(target=open_when_ready,daemon=True).start()
    print(f'Mở ChủVí tại http://127.0.0.1:{args.port}',flush=True)
    uvicorn.run(create_app(),host='127.0.0.1',port=args.port)

if __name__=='__main__':
    main()
