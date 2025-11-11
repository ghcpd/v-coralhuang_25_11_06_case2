# Flask SearchableMixin Concurrency Audit

## Overview

This project contains a fix for a critical concurrency bug in a Flask-SQLAlchemy `SearchableMixin` class that was causing race conditions and data loss in search index updates.

## Problem

The original implementation used `session._changes` as shared mutable state, which caused concurrent commits to overwrite each other's tracking data, leading to:
- Lost index updates
- Duplicated entries
- Inconsistent search index state

## Solution

The fix uses SQLAlchemy's `session.info` dictionary, which is thread-safe and isolated per session when used with Flask-SQLAlchemy's scoped sessions. Each model class gets its own key in `session.info` to prevent conflicts.

## Running Tests

### Windows
```bash
run_test.bat
```

### Linux/Mac
```bash
chmod +x run_test.sh
./run_test.sh
```

### Manual Setup
```bash
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install flask flask-sqlalchemy
python run_tests.py
```

## Output Files

- `raw_results.json` - Raw test execution results
- `output.json` - Structured audit report with issue analysis and fixes

## Key Changes

1. **SearchableMixin.before_commit**: Uses `session.info[changes_key]` instead of `session._changes`
2. **SearchableMixin.after_commit**: Uses `session.info.pop()` for atomic retrieval and removal
3. **Index operations**: Added thread-safe locking for shared INDEX list

## Backward Compatibility

✅ Fully maintained - existing model classes using `SearchableMixin` require no changes.

