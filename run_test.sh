#!/bin/bash
# Test runner script for Unix/Linux/Mac
# Sets up isolated environment, runs tests, and generates audit report

set -e

echo "========================================"
echo "Flask SearchableMixin Concurrency Audit"
echo "========================================"
echo ""

# Clean up previous test artifacts
rm -f test.db raw_results.json output.json

echo "[1/4] Setting up Python environment..."
if ! command -v python3 &> /dev/null; then
    if ! command -v python &> /dev/null; then
        echo "ERROR: Python is not installed or not in PATH"
        exit 1
    else
        PYTHON_CMD=python
    fi
else
    PYTHON_CMD=python3
fi

$PYTHON_CMD --version

echo "[2/4] Installing dependencies..."
$PYTHON_CMD -m pip install flask flask-sqlalchemy > /dev/null 2>&1 || {
    echo "ERROR: Failed to install dependencies"
    exit 1
}

echo "[3/4] Running concurrency tests..."
$PYTHON_CMD run_tests.py > raw_results.json 2>&1 || TEST_EXIT_CODE=$?

echo "[4/4] Generating audit report..."
$PYTHON_CMD generate_report.py || {
    echo "ERROR: Failed to generate audit report"
    exit 1
}

echo ""
echo "========================================"
echo "Test execution complete!"
echo "========================================"
echo "Raw results saved to: raw_results.json"
echo "Audit report saved to: output.json"
echo ""

if [ ${TEST_EXIT_CODE:-0} -eq 0 ]; then
    echo "All tests passed!"
    exit 0
else
    echo "Some tests failed. Check raw_results.json for details."
    exit ${TEST_EXIT_CODE:-1}
fi

