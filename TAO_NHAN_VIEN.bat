@echo off
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"
if exist .venv\runtime\python.exe (
  .venv\runtime\python.exe portal.py --create-staff nhanvien
  pause
  exit /b
)
echo Tao tai khoan nhan vien co ten dang nhap: nhanvien
echo Tu nhap mat khau rieng. Khong can gui mat khau qua chat.
if exist "%~dp0..\..\work\chuvi-venv\Scripts\python.exe" (
  "%~dp0..\..\work\chuvi-venv\Scripts\python.exe" portal.py --create-staff nhanvien
  pause
  exit /b
)
if not exist .venv\Scripts\python.exe (
  echo Hay chay CHAY_DEMO.bat de cai thu vien truoc.
  pause
  exit /b 1
)
.venv\Scripts\python.exe portal.py --create-staff nhanvien
pause
