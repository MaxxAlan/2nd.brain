@echo off
chcp 65001 >nul
echo =======================================================
echo         2nd.brain - Stopping Services
echo =======================================================
echo.
echo [..] Stopping backend services (Window + Port 8000)...
taskkill /fi "WINDOWTITLE eq 2nd.brain Backend*" /t /f >nul 2>&1
FOR /F "tokens=5" %%P IN ('netstat -ano ^| findstr :8000') DO taskkill /F /PID %%P >nul 2>&1

echo [..] Stopping frontend services (Window + Port 2406)...
taskkill /fi "WINDOWTITLE eq 2nd.brain Frontend*" /t /f >nul 2>&1
FOR /F "tokens=5" %%P IN ('netstat -ano ^| findstr :2406') DO taskkill /F /PID %%P >nul 2>&1

echo [..] Stopping Ollama AI engine...
taskkill /im ollama.exe /f >nul 2>&1

echo [..] Cleaning up remaining processes (Python + Node + CMD)...
powershell -Command "Get-CimInstance Win32_Process -Filter \"Name = 'cmd.exe'\" | Where-Object CommandLine -match 'restart-' | Invoke-CimMethod -MethodName Terminate | Out-Null"
powershell -Command "Get-CimInstance Win32_Process -Filter \"Name = 'python.exe'\" | Where-Object CommandLine -match 'backend' | Invoke-CimMethod -MethodName Terminate | Out-Null"
powershell -Command "Get-CimInstance Win32_Process -Filter \"Name = 'node.exe'\" | Where-Object CommandLine -match 'frontend' | Invoke-CimMethod -MethodName Terminate | Out-Null"
powershell -Command "Get-Process python -ErrorAction SilentlyContinue | Where-Object Path -like '*backend\venv*' | Stop-Process -Force"

echo [OK] All services stopped.
timeout /t 3 /nobreak >nul
