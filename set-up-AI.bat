@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

echo =======================================================
echo         2nd.brain v2.0
echo =======================================================
echo.

:: ===== CHECK DEPENDENCIES =====
echo [1/7] Checking dependencies...

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Please install Python 3.10+.
    pause
    exit /b 1
) else (
    echo [OK] Python found
)

where node >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js not found. Please install Node.js 18+.
    pause
    exit /b 1
) else (
    echo [OK] Node.js found
)

:: ===== OLLAMA SETUP =====
echo.
echo [2/7] Setting up Ollama AI engine...

where ollama >nul 2>&1
if errorlevel 1 (
    echo [WARN] Ollama not found. Install from https://ollama.com
    echo        AI search will use Cloud Gemini fallback instead.
    set OLLAMA_AVAILABLE=0
) else (
    echo [OK] Ollama: found
    set OLLAMA_AVAILABLE=1
    
    :: Check if Ollama server is running
    powershell -Command "try { $r = Invoke-WebRequest -Uri 'http://localhost:11434/api/tags' -TimeoutSec 10 -UseBasicParsing; exit 0 } catch { exit 1 }" >nul 2>&1
    if errorlevel 1 (
        echo [..] Ollama server not running. Starting now...
        start "" /min ollama serve
        echo [..] Waiting for Ollama to start...
    )

    :wait_ollama
    powershell -Command "try { $r = Invoke-WebRequest -Uri 'http://localhost:11434/api/tags' -TimeoutSec 10 -UseBasicParsing; exit 0 } catch { exit 1 }" >nul 2>&1
    if errorlevel 1 (
        timeout /t 3 /nobreak >nul
        goto wait_ollama
    )
    echo [OK] Ollama server is running.
    
    :: Pull required models
    echo [..] Checking AI models...
    call :check_model "llama3.2:3b" "llama3.2_3b"
    call :check_model "nomic-embed-text" "nomic-embed-text"
    call :check_model "qwen2.5:1.5b" "qwen2.5_1.5b"
    call :check_model "moondream" "moondream"
)

:: ===== PYTHON VENV =====
echo.
echo [3/7] Setting up Python virtual environment...

cd /d "%~dp0"

if not exist "backend\venv" (
    echo [..] Creating virtual environment...
    python -m venv backend\venv
    echo [OK] Virtual environment created.
) else (
    echo [OK] Virtual environment exists.
)

echo [..] Installing Python packages...
cd backend
.\venv\Scripts\python -m pip install -q -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install Python packages.
    pause
    exit /b 1
)
echo [OK] Python packages installed.
cd ..

:: ===== FRONTEND SETUP =====
echo.
echo [4/7] Setting up frontend...

if not exist "frontend\node_modules" (
    echo [..] Installing Node.js dependencies...
    cd frontend
    call npm install --silent
    if errorlevel 1 (
        echo [ERROR] Failed to install frontend dependencies.
        pause
        exit /b 1
    )
    cd ..
    echo [OK] Frontend dependencies installed.
) else (
    echo [OK] Frontend dependencies exist.
)

:: ===== DATA DIRECTORIES =====
echo.
echo [5/7] Ensuring data directories...

if not exist "data" mkdir data
if not exist "data\logs" mkdir data\logs
if not exist "data\service" mkdir data\service
echo [OK] Data directory ready.

:: ===== STOP OLD INSTANCES =====
echo.
echo [6/7] Stopping old instances...

taskkill /fi "WINDOWTITLE eq 2nd.brain Backend*" /f >nul 2>&1
taskkill /fi "WINDOWTITLE eq 2nd.brain Frontend*" /f >nul 2>&1
for /f "tokens=2" %%a in ('tasklist /fi "IMAGENAME eq python.exe" 2^>nul ^| findstr /i "python"') do (
    wmic process where "ProcessId=%%a" get CommandLine 2>nul | findstr /i "run.py" >nul 2>&1
    if not errorlevel 1 (
        taskkill /pid %%a /f >nul 2>&1
    )
)
timeout /t 2 /nobreak >nul
echo [OK] Old instances stopped.

:: ===== START BACKEND =====
echo.
echo [7/7] Starting services...

cd /d "%~dp0backend"
start "2nd.brain Backend" cmd /c ".\venv\Scripts\python.exe run.py > ""%~dp0data\service\backend.log"" 2>&1"
cd /d "%~dp0"

echo [..] Waiting for Backend API...
set /a backend_retries=0

:wait_backend
timeout /t 2 /nobreak >nul
powershell -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/' -TimeoutSec 15 -UseBasicParsing; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    set /a backend_retries+=1
    if !backend_retries! geq 20 (
        echo [ERROR] Backend crashed or failed to respond! Last 20 lines of log:
        echo -------------------------------------------------------
        if exist "%~dp0data\service\backend.log" (
            powershell -Command "Get-Content '%~dp0data\service\backend.log' -Tail 20"
        ) else (
            echo     No log file found.
        )
        echo -------------------------------------------------------
        pause
        exit /b 1
    )
    goto wait_backend
)
echo [OK] Backend API is running at http://127.0.0.1:8000

:: ===== START FRONTEND =====
cd /d "%~dp0frontend"
start "2nd.brain Frontend" cmd /c "npm run dev > ""%~dp0data\service\frontend.log"" 2>&1"
cd /d "%~dp0"

echo [..] Waiting for Frontend...
set /a frontend_retries=0

:wait_frontend
timeout /t 2 /nobreak >nul
powershell -Command "try { $r = Invoke-WebRequest -Uri 'http://localhost:2406/' -TimeoutSec 15 -UseBasicParsing; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    set /a frontend_retries+=1
    if !frontend_retries! geq 15 (
        echo [ERROR] Frontend crashed or failed to respond! Last 20 lines of log:
        echo -------------------------------------------------------
        if exist "%~dp0data\service\frontend.log" (
            powershell -Command "Get-Content '%~dp0data\service\frontend.log' -Tail 20"
        ) else (
            echo     No log file found.
        )
        echo -------------------------------------------------------
        pause
        exit /b 1
    )
    goto wait_frontend
)
echo [OK] Frontend is running at http://localhost:2406

:: ===== DONE =====
echo.
echo =======================================================
echo         ALL SERVICES STARTED SUCCESSFULLY
echo =======================================================
echo.
echo  Frontend UI:    http://localhost:2406
echo  Backend API:    http://127.0.0.1:8000
echo  API Docs:       http://127.0.0.1:8000/docs
echo  Logs:           data\service\backend.log
echo                  data\service\frontend.log
echo.
echo =======================================================

:: ===== MONITOR LOOP =====
echo.
echo Monitoring services... Press Ctrl+C to stop.
echo.

:monitor
timeout /t 10 /nobreak >nul

:: Check backend
powershell -Command "try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/' -TimeoutSec 30 -UseBasicParsing; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    echo [%date% %time%] [ERROR] Backend died or unresponsive! Showing last 20 lines:
    echo -------------------------------------------------------
    if exist "%~dp0data\service\backend.log" (
        powershell -Command "Get-Content '%~dp0data\service\backend.log' -Tail 20"
    )
    echo -------------------------------------------------------
    echo Restarting backend in 5 seconds...
    timeout /t 5 /nobreak >nul
    cd /d "%~dp0backend"
    start "2nd.brain Backend" cmd /c ".\venv\Scripts\python.exe run.py > ""%~dp0data\service\backend.log"" 2>&1"
    cd /d "%~dp0"
    timeout /t 5 /nobreak >nul
    echo [%date% %time%] Backend restarted.
)

:: Check frontend
powershell -Command "try { $r = Invoke-WebRequest -Uri 'http://localhost:2406/' -TimeoutSec 15 -UseBasicParsing; exit 0 } catch { exit 1 }" >nul 2>&1
if errorlevel 1 (
    echo [%date% %time%] [ERROR] Frontend died or unresponsive! Showing last 20 lines:
    echo -------------------------------------------------------
    if exist "%~dp0data\service\frontend.log" (
        powershell -Command "Get-Content '%~dp0data\service\frontend.log' -Tail 20"
    )
    echo -------------------------------------------------------
    echo Restarting frontend in 5 seconds...
    timeout /t 5 /nobreak >nul
    cd /d "%~dp0frontend"
    start "2nd.brain Frontend" cmd /c "npm run dev > ""%~dp0data\service\frontend.log"" 2>&1"
    cd /d "%~dp0"
    timeout /t 5 /nobreak >nul
    echo [%date% %time%] Frontend restarted.
)

goto monitor

:: ===== FUNCTIONS =====
:check_model
echo [..] Checking model %~2...
ollama list 2>nul | findstr /c:"%~1" >nul 2>&1
if errorlevel 1 (
    echo [..] Downloading %~2...
    ollama pull "%~1"
    if errorlevel 1 (
        echo [WARN] Failed to download %~1. You may need to download it manually.
    ) else (
        echo [OK] %~1 downloaded.
    )
) else (
    echo [OK] %~1 found.
)
goto :eof
