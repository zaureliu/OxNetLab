@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================
echo  OxNetLab setup (Windows)
echo ============================================

set "PY=python"

echo [1/6] Checking Python...
%PY% --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python was not found in PATH. Install Python 3.10+ from python.org.
    goto fail
)
for /f "tokens=*" %%v in ('%PY% --version') do echo   OK: %%v

echo [2/6] Creating virtual environment (.venv)...
if not exist ".venv\Scripts\python.exe" (
    %PY% -m venv .venv
    if errorlevel 1 (
        echo ERROR: failed to create .venv
        goto fail
    )
)
echo   OK: .venv ready

echo [3/6] Installing backend dependencies...
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet -r backend\requirements-dev.txt
if errorlevel 1 (
    echo ERROR: pip install failed. Check your internet connection and try again.
    goto fail
)
echo   OK: backend dependencies installed

echo [4/6] Checking Node.js / npm...
node --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js was not found in PATH. Install Node LTS from nodejs.org.
    goto fail
)
npm --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: npm is not available even though node is installed.
    goto fail
)
for /f "tokens=*" %%v in ('node --version') do echo   OK: node %%v

echo [5/6] Installing frontend dependencies...
if not exist "frontend\node_modules" (
    pushd frontend
    call npm install --no-fund --no-audit
    popd
    if errorlevel 1 (
        echo ERROR: npm install failed.
        goto fail
    )
)
echo   OK: frontend dependencies installed

echo [6/6] Preparing environment file...
if not exist "backend\.env" (
    copy ".env.example" "backend\.env" >nul
    echo   OK: backend\.env created from .env.example
) else (
    echo   OK: backend\.env already exists
)

echo.
echo Setup finished successfully.
echo Next steps:
echo   run_dev.bat        - start backend + frontend together
echo   run_tests.bat      - run the full test suite
pause
exit /b 0

:fail
echo.
echo SETUP FAILED - fix the problem above and run setup_windows.bat again.
pause
exit /b 1
