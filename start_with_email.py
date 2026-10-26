import os,sys,ssl,smtplib,threading,json
from pathlib import Path
import tkinter as tk
from tkinter import messagebox
ROOT=Path(__file__).resolve().parent
(ROOT/'work').mkdir(exist_ok=True)
sys.stdout=open(ROOT/'work'/'mail-app-runtime.log','a',encoding='utf-8',buffering=1)
sys.stderr=sys.stdout
sys.path.insert(0,str(ROOT))
os.environ['CHUVI_MODEL_DIR']=str(ROOT/'.models')
from profile_mail import save_settings
status_path=ROOT/'work'/'mail-setup-status.json'
def status(value): status_path.write_text(json.dumps({'status':value}),encoding='utf-8')
status('awaiting_user')
root=tk.Tk();root.title('ChủVí — Cấp quyền gửi email');root.geometry('580x290')
tk.Label(root,text='Gmail gửi: 26a4042150@hvnh.edu.vn',font=('Arial',12)).pack(pady=15)
tk.Label(root,text='Nhập Mật khẩu ứng dụng Gmail (16 ký tự).\nKhông nhập mật khẩu đăng nhập. Chỉ giữ trong phiên chạy này.').pack()
entry=tk.Entry(root,show='*',width=35,font=('Arial',14));entry.pack(pady=15)
label=tk.Label(root,text='Email nhận: 26a4042150@hvnh.edu.vn');label.pack()
def finish(ok,error):
 if ok:
  entry.delete(0,'end');status('authenticated');root.destroy()
 else:
  status('authentication_failed');label.config(text=error);button.config(state='normal')
def connect():
 password=''.join(entry.get().split())
 if len(password)!=16 or not password.isascii() or not password.isalpha():
  label.config(text='Mật khẩu ứng dụng cần đủ 16 chữ cái.');return
 button.config(state='disabled');label.config(text='Đang kiểm tra kết nối Gmail…')
 def worker():
  try:
   with smtplib.SMTP_SSL('smtp.gmail.com',465,timeout=20,context=ssl.create_default_context()) as smtp:
    smtp.login('26a4042150@hvnh.edu.vn',password)
   save_settings('26a4042150@hvnh.edu.vn',password)
   root.after(0,lambda:finish(True,''))
  except smtplib.SMTPAuthenticationError:
   root.after(0,lambda:finish(False,'Gmail từ chối. Kiểm tra tài khoản và Mật khẩu ứng dụng.'))
  except Exception:
   root.after(0,lambda:finish(False,'Không kết nối được Gmail. Kiểm tra mạng rồi thử lại.'))
 threading.Thread(target=worker,daemon=True).start()
button=tk.Button(root,text='Kết nối và mở ChủVí',command=connect);button.pack(pady=15)
root.mainloop()
from profile_mail import read_settings
if read_settings():
 from app import build_app,CSS
 status('starting_app')
 try:
  app=build_app().queue()
  app.launch(server_name='127.0.0.1',server_port=7860,inbrowser=True,share=False,css=CSS,prevent_thread_lock=True)
  status('ready')
  import time
  while True: time.sleep(1)
 except Exception:
  import traceback
  traceback.print_exc()
  status('startup_failed')
