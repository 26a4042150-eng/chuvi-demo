@echo off
setlocal
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"
if exist .venv\runtime\python.exe (
  set "DEMO_PYTHON=.venv\runtime\python.exe"
  goto start_demo
)
if exist "%~dp0..\..\work\chuvi-venv\Scripts\python.exe" (
  set "CHUVI_MODEL_DIR=%~dp0..\..\work\chuvi-models"
  set "DEMO_PYTHON=%~dp0..\..\work\chuvi-venv\Scripts\python.exe"
  goto start_demo
)
if not exist .venv\Scripts\python.exe (
  py -3.12 -m venv .venv
  if errorlevel 1 (
    echo Can cai Python 3.12 va Python Launcher. Xem HUONG_DAN.md.
    pause
    exit /b 1
  )
)
if not exist .venv\installed.ok (
  .venv\Scripts\python.exe -m pip install -r requirements.txt -c requirements-lock.txt
  if errorlevel 1 (
    echo Cai thu vien that bai. Kiem tra mang va dung luong. Xem HUONG_DAN.md.
    pause
    exit /b 1
  )
  echo installed>.venv\installed.ok
)
set "DEMO_PYTHON=.venv\Scripts\python.exe"

:start_demo
"%DEMO_PYTHON%" portal.py --create-demo-accounts
if errorlevel 1 (
  echo Khong the khoi tao tai khoan demo.
  pause
  exit /b 1
)
"%DEMO_PYTHON%" portal.py --open-browser
pause
