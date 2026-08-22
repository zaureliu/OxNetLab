@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0frontend"

rem Keep the dev proxy aligned with the backend port defined in backend\.env
if not defined OXNET_PORT (
    set "OXNET_PORT=8000"
    if exist "..\backend\.env" (
        for /f "usebackq tokens=1,* delims==" %%a in (`findstr /b "OXNET_PORT=" ..\backend\.env 2^>nul`) do set "OXNET_PORT=%%b"
    )
)
echo Frontend dev server; API proxy target: http://127.0.0.1:%OXNET_PORT%

call npm run dev
if errorlevel 1 (
    echo.
    echo Frontend exited with an error. Check the message above.
    pause
)
endlocal
