@echo off
setlocal

echo [..] Stopping backend...
taskkill /fi "WINDOWTITLE eq 2nd.brain Backend*" /f >nul 2>&1
timeout /t 2 /nobreak >nul

echo [..] Starting backend...
cd /d "%~dp0backend"
start "2nd.brain Backend" cmd /c ".\venv\Scripts\python.exe run.py"

echo [..] Waiting for API...
:wait
timeout /t 2 /nobreak >nul
powershell -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/' -TimeoutSec 3 -UseBasicParsing; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 goto wait

echo [OK] Backend restarted at http://127.0.0.1:8000
timeout /t 3 /nobreak >nul
