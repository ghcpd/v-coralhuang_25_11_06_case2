@echo off
REM One-click test runner for SearchableMixin concurrency audit
REM Windows batch script version

setlocal enabledelayedexpansion

echo.
echo ================================================================================
echo SEARCHABLEMIXIN CONCURRENCY AUDIT - TEST RUNNER
echo ================================================================================

REM Setup environment
echo.
echo [*] Setting up test environment...

pip install -q flask flask-sqlalchemy sqlalchemy
if %ERRORLEVEL% neq 0 (
    echo [!] Package installation failed
    exit /b 1
)

echo [+] Environment setup OK

REM Run Python test orchestrator
echo.
echo [*] Running tests...
python run_test.py

if %ERRORLEVEL% neq 0 (
    echo [!] Tests failed
    exit /b 1
)

echo.
echo ================================================================================
echo AUDIT COMPLETE
echo ================================================================================
echo.
echo Generated files:
echo   - raw_results.json (test execution details)
echo   - output.json (structured audit report)
echo.

exit /b 0
