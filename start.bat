@echo off
setlocal
title JobPilot AI - One-Click Launcher
cd /d "%~dp0"

echo ======================================================
echo   JobPilot AI - Starting Backend and Frontend Servers
echo ======================================================

set "PYTHON_CMD=python"
if exist "%~dp0venv\Scripts\python.exe" (
    echo [INFO] Found local virtual environment: venv\
    set "PYTHON_CMD=%~dp0venv\Scripts\python.exe"
) else if exist "%~dp0.venv\Scripts\python.exe" (
    echo [INFO] Found local virtual environment: .venv\
    set "PYTHON_CMD=%~dp0.venv\Scripts\python.exe"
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
start "JobPilot Backend (FastAPI :8000)" /D "%~dp0" cmd /k ""%PYTHON_CMD%" -m uvicorn backend.main:app --reload --port 8000"

echo [2/3] Launching React Frontend on http://localhost:5173 ...
start "JobPilot Frontend (React :5173)" /D "%~dp0frontend" cmd /k "npm run dev"

echo [3/3] Waiting for Backend (:8000) and Frontend (:5173) to become ready...
powershell -NoProfile -Command "$end=(Get-Date).AddSeconds(45); while((Get-Date) -lt $end){ try { $a=(Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/api/health' -TimeoutSec 2).StatusCode; $b=(Invoke-WebRequest -UseBasicParsing -Uri 'http://localhost:5173' -TimeoutSec 2).StatusCode; if($a -eq 200 -and $b -eq 200){ Write-Host '[READY] Both servers are online!'; exit 0 } } catch {}; Start-Sleep -Seconds 1 }; Write-Host '[WARN] Timed out waiting for servers; opening browser anyway.'"

start "" "http://localhost:5173"

echo.
echo Both servers are running in separate windows:
echo   - Frontend UI  : http://localhost:5173
echo   - FastAPI Docs : http://127.0.0.1:8000/docs
echo.
echo You can close this launcher window anytime (keep the Backend and Frontend windows open).
pause
