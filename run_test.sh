#!/usr/bin/env bash
# Run tests and produce raw_results.json and output.json
# Usage: ./run_test.sh
python -m pip install -q pytest sqlalchemy || true
python run_tests.py
