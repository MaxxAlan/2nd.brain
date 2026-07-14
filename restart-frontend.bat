@echo off
setlocal

echo [..] Stopping frontend...
taskkill /fi "WINDOWTITLE eq 2nd.brain Frontend*" /f >nul 2>&1
for /f "tokens=5" %%P in ('netstat -ano ^| findstr :2406') do taskkill /F /PID %%P >nul 2>&1
powershell -Command "Get-CimInstance Win32_Process -Filter \"Name = 'node.exe'\" | Where-Object CommandLine -match 'frontend' | Invoke-CimMethod -MethodName Terminate" >nul 2>&1
ping -n 3 127.0.0.1 >nul

echo [..] Starting frontend...
cd /d "%~dp0frontend"
echo [..] Checking node dependencies...
powershell -Command "if (!(Test-Path '%~dp0data\service\package_json.md5') -or (Get-FileHash '%~dp0frontend\package.json' -Algorithm MD5).Hash -ne (Get-Content '%~dp0data\service\package_json.md5')) { exit 1 } else { exit 0 }" >nul 2>&1
if errorlevel 1 (
    echo [..] Installing new node dependencies...
    call npm install > "%~dp0data\service\frontend_install.log" 2>&1
    powershell -Command "(Get-FileHash '%~dp0frontend\package.json' -Algorithm MD5).Hash | Out-File -FilePath '%~dp0data\service\package_json.md5' -NoNewline -Force" >nul 2>&1
)
start /B "2nd.brain Frontend" cmd /c "npm run dev > ""%~dp0data\service\frontend.log"" 2>&1"

echo [..] Waiting for Frontend...
:wait
ping -n 3 127.0.0.1 >nul
powershell -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:2406/' -TimeoutSec 3 -UseBasicParsing; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 goto wait

echo [OK] Frontend restarted at http://127.0.0.1:2406
echo DISPLAYS WILL BE DOWN AFTER 30sec.
ping -n 31 127.0.0.1 >nul
