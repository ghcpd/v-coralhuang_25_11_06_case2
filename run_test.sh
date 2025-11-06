#!/usr/bin/env bash
set -e

# Install dependencies (no-network friendly if packages already installed)
python -m pip install -r requirements.txt || true

# Run the tests and collect results
python test_runner.py

echo "Raw results:"
cat raw_results.json

echo "Audit summary:"
cat output.json
