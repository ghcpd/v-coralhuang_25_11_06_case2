#!/usr/bin/env bash
set -e
# Run pytest and capture raw output
pytest -q || pytest_exit=$?
# Ensure raw output captured
pytest -q > raw_results.txt || true
python summarize_results.py --raw raw_results.txt --out output.json || true
