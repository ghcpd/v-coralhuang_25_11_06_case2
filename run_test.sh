#!/bin/bash

# One-click test runner for SearchableMixin concurrency audit
# Unix/Linux/macOS version

set -e

echo ""
echo "================================================================================"
echo "SEARCHABLEMIXIN CONCURRENCY AUDIT - TEST RUNNER"
echo "================================================================================"

# Setup environment
echo ""
echo "[*] Setting up test environment..."

pip install -q flask flask-sqlalchemy sqlalchemy
echo "[+] Environment setup OK"

# Run Python test orchestrator
echo ""
echo "[*] Running tests..."
python3 run_test.py

echo ""
echo "================================================================================"
echo "AUDIT COMPLETE"
echo "================================================================================"
echo ""
echo "Generated files:"
echo "  - raw_results.json (test execution details)"
echo "  - output.json (structured audit report)"
echo ""

exit 0
