@echo off
chcp 65001 >nul
echo =======================================================
echo         2nd.brain - Stopping Services
echo =======================================================
echo.
echo [..] Stopping backend services...
taskkill /fi "WINDOWTITLE eq 2nd.brain Backend*" /t /f >nul 2>&1

echo [..] Stopping frontend services...
taskkill /fi "WINDOWTITLE eq 2nd.brain Frontend*" /t /f >nul 2>&1

echo [..] Stopping Ollama AI engine...
taskkill /im ollama.exe /f >nul 2>&1

echo [..] Cleaning up remaining python processes...
powershell -Command "Get-Process python -ErrorAction SilentlyContinue | Where-Object Path -like '*backend\venv*' | Stop-Process -Force"

echo [OK] All services stopped.
timeout /t 3 /nobreak >nul
