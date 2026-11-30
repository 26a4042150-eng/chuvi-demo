@echo off
chcp 65001 >nul
set "PYTHONUTF8=1"
cd /d "%~dp0"
if exist .venv\runtime\python.exe (
  .venv\runtime\python.exe portal.py --open-browser
  pause
  exit /b
)
if exist "%~dp0..\..\work\chuvi-venv\Scripts\python.exe" (
  set "CHUVI_MODEL_DIR=%~dp0..\..\work\chuvi-models"
  "%~dp0..\..\work\chuvi-venv\Scripts\python.exe" portal.py --open-browser
  pause
  exit /b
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
.venv\Scripts\python.exe portal.py --open-browser
pause
