@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo Starting OxNetLab (backend + frontend) in separate windows...
start "OxNetLab Backend" cmd /k run_backend.bat
timeout /t 2 >nul
start "OxNetLab Frontend" cmd /k run_frontend.bat
echo.
echo Backend:  http://127.0.0.1 (porta conforme backend\.env, padrao 8000)
echo Frontend: http://127.0.0.1:5173
echo Close each window to stop the services.
endlocal
