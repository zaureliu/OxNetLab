@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0backend"

set "HOST=127.0.0.1"
set "PORT=8000"
if exist ".env" (
    for /f "usebackq tokens=1,* delims==" %%a in (`findstr /b "OXNET_HOST=" .env 2^>nul`) do set "HOST=%%b"
    for /f "usebackq tokens=1,* delims==" %%a in (`findstr /b "OXNET_PORT=" .env 2^>nul`) do set "PORT=%%b"
)

echo Starting OxNetLab backend on http://%HOST%:%PORT% ...
echo (edit backend\.env to change host/port; if the port is busy you will see a bind error below)
"..\.venv\Scripts\python.exe" -m uvicorn app.main:app --host %HOST% --port %PORT%
if errorlevel 1 (
    echo.
    echo Backend exited with an error. Common cause: port %PORT% already in use by another app.
    echo Change OXNET_PORT in backend\.env and run again.
    pause
)
endlocal
