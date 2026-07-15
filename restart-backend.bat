@echo off
setlocal

echo [..] Stopping backend...
taskkill /fi "WINDOWTITLE eq 2nd.brain Backend*" /f >nul 2>&1
for /f "tokens=5" %%P in ('netstat -ano ^| findstr :8000') do taskkill /F /PID %%P >nul 2>&1
powershell -Command "Get-CimInstance Win32_Process -Filter \"Name = 'python.exe'\" | Where-Object CommandLine -match 'backend' | Invoke-CimMethod -MethodName Terminate" >nul 2>&1
ping -n 3 127.0.0.1 >nul

echo [..] Starting backend...
cd /d "%~dp0backend"
echo [..] Checking python dependencies...
powershell -Command "if (!(Test-Path '%~dp0data\service\requirements.md5') -or (Get-FileHash '%~dp0backend\requirements.txt' -Algorithm MD5).Hash -ne (Get-Content '%~dp0data\service\requirements.md5')) { exit 1 } else { exit 0 }" >nul 2>&1
if errorlevel 1 (
    echo [..] Installing new python dependencies...
    .\venv\Scripts\pip install -r requirements.txt > "%~dp0data\service\backend_install.log" 2>&1
    powershell -Command "(Get-FileHash '%~dp0backend\requirements.txt' -Algorithm MD5).Hash | Out-File -FilePath '%~dp0data\service\requirements.md5' -NoNewline -Force" >nul 2>&1
)
start /B "2nd.brain Backend" cmd /c ".\venv\Scripts\python.exe run.py > ""%~dp0data\service\backend.log"" 2>&1"

echo [..] Waiting for API...
:wait
ping -n 3 127.0.0.1 >nul
powershell -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/' -TimeoutSec 15 -UseBasicParsing; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 goto wait

echo [OK] Backend restarted at http://127.0.0.1:8000
ping -n 4 127.0.0.1 >nul
