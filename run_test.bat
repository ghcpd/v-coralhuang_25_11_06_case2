@echo off
REM Test runner script for Windows
REM Sets up isolated environment, runs tests, and generates audit report

setlocal enabledelayedexpansion

echo ========================================
echo Flask SearchableMixin Concurrency Audit
echo ========================================
echo.

REM Clean up previous test artifacts
if exist test.db del test.db
if exist raw_results.json del raw_results.json
if exist output.json del output.json

echo [1/4] Setting up Python environment...
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    exit /b 1
)

echo [2/4] Installing dependencies...
pip install flask flask-sqlalchemy >nul 2>&1
if errorlevel 1 (
    echo ERROR: Failed to install dependencies
    exit /b 1
)

echo [3/4] Running concurrency tests...
python run_tests.py > raw_results.json 2>&1
set TEST_EXIT_CODE=%ERRORLEVEL%

echo [4/4] Generating audit report...
python generate_report.py
if errorlevel 1 (
    echo ERROR: Failed to generate audit report
    exit /b 1
)

echo.
echo ========================================
echo Test execution complete!
echo ========================================
echo Raw results saved to: raw_results.json
echo Audit report saved to: output.json
echo.

if %TEST_EXIT_CODE% equ 0 (
    echo All tests passed!
    exit /b 0
) else (
    echo Some tests failed. Check raw_results.json for details.
    exit /b %TEST_EXIT_CODE%
)

