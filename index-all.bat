@echo off
setlocal

echo =======================================================
echo         2nd.brain - Index All Files
echo =======================================================
echo.

cd /d "%~dp0backend"

if not exist "venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found. Run run.bat first.
    pause
    exit /b 1
)

echo [..] Starting indexing...
echo.

.\venv\Scripts\python.exe run_index_all.py

echo.
echo =======================================================
echo         INDEXING COMPLETE
echo =======================================================
pause
