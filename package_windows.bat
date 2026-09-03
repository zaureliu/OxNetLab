@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Missing .venv. Run setup_windows.bat first to build the portable package.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" scripts\package_windows.py
if errorlevel 1 (
    echo Packaging failed.
    pause
    exit /b 1
)

echo.
echo Portable build: release\OxNetLab-Portable\OxNetLab.exe
pause
endlocal
