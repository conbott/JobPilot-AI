@echo off
title JobPilot AI - One-Click Launcher
cd /d "%~dp0"

echo ======================================================
echo   JobPilot AI - Starting Backend & Frontend Servers
echo ======================================================

set "PYTHON_CMD=python"
set "UVICORN_CMD=python -m uvicorn"

if exist "%~dp0venv\Scripts\python.exe" (
    echo [INFO] Found local virtual environment: venv\
    set "PYTHON_CMD=%~dp0venv\Scripts\python.exe"
    set "UVICORN_CMD=%~dp0venv\Scripts\python.exe -m uvicorn"
) else if exist "%~dp0.venv\Scripts\python.exe" (
    echo [INFO] Found local virtual environment: .venv\
    set "PYTHON_CMD=%~dp0.venv\Scripts\python.exe"
    set "UVICORN_CMD=%~dp0.venv\Scripts\python.exe -m uvicorn"
) else (
    echo [INFO] No venv folder detected; using system Python.
)

if not exist "%~dp0frontend\node_modules" (
    echo [INFO] Installing frontend npm dependencies for first-time run...
    pushd "%~dp0frontend"
    call npm install
    popd
)

echo [1/3] Launching FastAPI Backend on http://127.0.0.1:8000 ...
start "JobPilot Backend (FastAPI :8000)" cmd /k "cd /d "%~dp0" && %UVICORN_CMD% backend.main:app --reload --port 8000"

echo [2/3] Launching React Frontend on http://localhost:5173 ...
start "JobPilot Frontend (React :5173)" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo [3/3] Waiting for servers to initialize...
timeout /t 4 /nobreak >nul
start "" "http://localhost:5173"

echo.
echo Both servers are starting in separate windows!
echo  - Frontend UI : http://localhost:5173
echo  - FastAPI Docs: http://127.0.0.1:8000/docs
echo.
pause
