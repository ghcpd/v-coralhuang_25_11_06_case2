@echo off
REM One-click test runner for concurrency audit (Windows)
REM Sets up isolated environment and runs tests

echo ==========================================
echo Flask SearchableMixin Concurrency Audit
echo ==========================================
echo.

REM Check Python version
echo Checking Python installation...
python --version || (echo ERROR: Python not found && exit /b 1)

REM Create virtual environment if it doesn't exist
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Install dependencies
echo Installing dependencies...
pip install --quiet --upgrade pip
pip install --quiet flask flask-sqlalchemy

REM Run tests
echo.
echo Running concurrency tests...
echo.

python run_tests.py

echo.
echo ==========================================
echo Test execution complete!
echo ==========================================
echo.
echo Results:
echo   - Raw results: raw_results.json
echo   - Audit report: output.json
echo.

pause

