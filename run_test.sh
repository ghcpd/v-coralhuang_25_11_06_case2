#!/usr/bin/env bash
# Run tests and produce raw_results.json and output.json
# This script is POSIX sh - Windows users can run it in Git Bash or WSL.

set -euo pipefail
python - <<'PY'
import subprocess, json, sys
from pathlib import Path

workspace = Path('.').resolve()
raw = {'tests': []}

# Run the concurrency test directly and capture output
try:
    res = subprocess.run([sys.executable, 'test_concurrency.py'], capture_output=True, text=True, check=True)
    raw['tests'].append({'name': 'test_concurrent_commits', 'result': 'passed', 'output': res.stdout})
    status = 0
except subprocess.CalledProcessError as e:
    raw['tests'].append({'name': 'test_concurrent_commits', 'result': 'failed', 'output': e.stdout + '\n' + e.stderr})
    status = 1

with open('raw_results.json', 'w') as f:
    json.dump(raw, f, indent=2)

# Create a simple audit summary
summary = {
  'project': 'flask_searchablemixin_concurrency_audit',
  'issue': 'Shared mutable state on Session caused race conditions; fixed using per-thread stacks in session.info',
  'tests_run': len(raw['tests']),
  'tests': raw['tests']
}
with open('output.json', 'w') as f:
    json.dump(summary, f, indent=2)

print('Wrote raw_results.json and output.json')
sys.exit(status)
PY
