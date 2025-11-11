#!/bin/bash
# One-click test runner for concurrency audit
# Sets up isolated environment and runs tests

set -e  # Exit on error

echo "=========================================="
echo "Flask SearchableMixin Concurrency Audit"
echo "=========================================="
echo ""

# Check Python version
echo "Checking Python installation..."
python3 --version || python --version || { echo "ERROR: Python not found"; exit 1; }

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv || python -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate || source venv/Scripts/activate

# Install dependencies
echo "Installing dependencies..."
pip install --quiet --upgrade pip
pip install --quiet flask flask-sqlalchemy

# Run tests
echo ""
echo "Running concurrency tests..."
echo ""

python run_tests.py

echo ""
echo "=========================================="
echo "Test execution complete!"
echo "=========================================="
echo ""
echo "Results:"
echo "  - Raw results: raw_results.json"
echo "  - Audit report: output.json"
echo ""

