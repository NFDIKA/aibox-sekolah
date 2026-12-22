@echo off
rem Memasang atau memperbarui AI Box. Aman dijalankan berulang kali.
setlocal
cd /d "%~dp0"

set "PY=py -3"
%PY% --version >nul 2>&1 || set "PY=python"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1
if errorlevel 1 goto no_python

if exist ".venv\Scripts\python.exe" goto install
echo Membuat lingkungan Python...
%PY% -m venv .venv
if errorlevel 1 goto failed

:install
echo Memasang komponen. Perlu internet, bisa beberapa menit...
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed

if not exist ".env" copy ".env.example" ".env" >nul
echo.
echo Selesai. Jalankan jalankan.bat untuk membuka AI Box.
pause
exit /b 0

:no_python
echo Python 3.11 atau lebih baru belum ditemukan.
echo Pasang dari https://www.python.org/downloads/ dan centang "Add python.exe to PATH".
pause
exit /b 1

:failed
echo.
echo Pemasangan gagal. Salin pesan di atas untuk diperiksa.
pause
exit /b 1
