"""Test runner that initializes Flask app and executes concurrency tests."""

import sys
import json
from datetime import datetime
from app_factory import create_app, db
from models import Post, INDEX, INDEX_LOCK
import test_concurrency

# Initialize Flask app context
app = create_app()

with app.app_context():
    # Run tests
    results = test_concurrency.run_all_tests()
    
    # Save results
    with open('raw_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    
    print(f"\n[+] Raw results saved to raw_results.json")
    
    sys.exit(0 if results['failed'] == 0 else 1)
