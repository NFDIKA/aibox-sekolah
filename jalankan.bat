@echo off
rem Menjalankan AI Box lalu membuka browser. Contoh untuk HP di WiFi yang sama: jalankan.bat --lan
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo AI Box belum dipasang. Jalankan pasang.bat dulu.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" run.py --buka %*
pause
