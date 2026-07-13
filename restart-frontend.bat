@echo off
setlocal

echo [..] Stopping frontend...
taskkill /fi "WINDOWTITLE eq 2nd.brain Frontend*" /f >nul 2>&1
timeout /t 2 /nobreak >nul

echo [..] Starting frontend...
cd /d "%~dp0frontend"
start "2nd.brain Frontend" cmd /c "npm run dev > ""%~dp0data\service\frontend.log"" 2>&1"

echo [..] Waiting for Frontend...
:wait
timeout /t 2 /nobreak >nul
powershell -Command "try { $r = Invoke-WebRequest -Uri 'http://localhost:2406/' -TimeoutSec 3 -UseBasicParsing; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 goto wait

echo [OK] Frontend restarted at http://localhost:2406
echo DISPLAYS WILL BE DOWN AFTER 30sec.
timeout /t 30 /nobreak >nul
