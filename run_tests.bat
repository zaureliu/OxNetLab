@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo ============================================
echo  OxNetLab test suite
echo ============================================

echo [1/3] Backend pytest...
pushd backend
"..\.venv\Scripts\python.exe" -m pytest tests -v
set "PY_RESULT=%errorlevel%"
popd

echo.
echo [2/3] Frontend vitest...
pushd frontend
call npm run test
set "FE_TESTS=%errorlevel%"
popd

echo.
echo [3/3] Frontend production build check...
pushd frontend
call npm run build
set "FE_BUILD=%errorlevel%"
popd

echo.
echo Summary:
echo   backend pytest : %PY_RESULT%
echo   frontend tests : %FE_TESTS%
echo   frontend build : %FE_BUILD%

if "%PY_RESULT%"=="0" if "%FE_TESTS%"=="0" if "%FE_BUILD%"=="0" (
    echo ALL GREEN
    pause
    exit /b 0
)
echo SOME CHECKS FAILED - see output above.
pause
exit /b 1
