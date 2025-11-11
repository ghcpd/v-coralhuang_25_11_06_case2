#!/usr/bin/env python
"""
Test runner that executes all concurrency tests and captures results.
"""
import sys
import json
import traceback
from flask import Flask
from models import db, Post, INDEX, INDEX_DELETES
import test_concurrency

def setup_app():
    """Create Flask app with SQLite database."""
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///test.db'
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    
    db.init_app(app)
    return app

def run_tests():
    """Run all tests and return detailed results."""
    app = setup_app()
    
    results = {
        'tests': {},
        'summary': {
            'total': 0,
            'passed': 0,
            'failed': 0
        },
        'errors': []
    }
    
    with app.app_context():
        # Create database tables
        db.drop_all()
        db.create_all()
        
        # Run each test individually
        test_functions = [
            ('test_concurrent_updates_same_record', test_concurrency.test_concurrent_updates_same_record),
            ('test_concurrent_updates_different_records', test_concurrency.test_concurrent_updates_different_records),
            ('test_concurrent_creates', test_concurrency.test_concurrent_creates),
            ('test_concurrent_mixed_operations', test_concurrency.test_concurrent_mixed_operations),
            ('test_rapid_sequential_commits', test_concurrency.test_rapid_sequential_commits),
        ]
        
        # Set app for test_concurrency module
        test_concurrency.set_app(app)
        
        for test_name, test_func in test_functions:
            results['summary']['total'] += 1
            
            # Reset state
            INDEX.clear()
            INDEX_DELETES.clear()
            db.session.rollback()
            
            # Recreate tables if needed
            try:
                db.create_all()
            except:
                pass
            
            try:
                print(f"\nRunning {test_name}...")
                result = test_func()
                
                if result:
                    results['tests'][test_name] = {
                        'status': 'passed',
                        'message': 'Test passed successfully'
                    }
                    results['summary']['passed'] += 1
                    print(f"[PASS] {test_name}")
                else:
                    results['tests'][test_name] = {
                        'status': 'failed',
                        'message': 'Test returned False'
                    }
                    results['summary']['failed'] += 1
                    print(f"[FAIL] {test_name}")
                    
            except AssertionError as e:
                results['tests'][test_name] = {
                    'status': 'failed',
                    'message': str(e),
                    'error_type': 'AssertionError'
                }
                results['summary']['failed'] += 1
                results['errors'].append({
                    'test': test_name,
                    'type': 'AssertionError',
                    'message': str(e),
                    'traceback': traceback.format_exc()
                })
                print(f"[FAIL] {test_name}: {e}")
                
            except Exception as e:
                results['tests'][test_name] = {
                    'status': 'failed',
                    'message': str(e),
                    'error_type': type(e).__name__
                }
                results['summary']['failed'] += 1
                results['errors'].append({
                    'test': test_name,
                    'type': type(e).__name__,
                    'message': str(e),
                    'traceback': traceback.format_exc()
                })
                print(f"[FAIL] {test_name} with exception: {e}")
    
    return results

if __name__ == '__main__':
    print("=" * 60)
    print("Flask SearchableMixin Concurrency Test Suite")
    print("=" * 60)
    
    results = run_tests()
    
    # Print summary
    print("\n" + "=" * 60)
    print("Test Summary")
    print("=" * 60)
    print(f"Total tests: {results['summary']['total']}")
    print(f"Passed: {results['summary']['passed']}")
    print(f"Failed: {results['summary']['failed']}")
    print("=" * 60)
    
    # Write results to JSON
    with open('raw_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    
    # Exit with appropriate code
    sys.exit(0 if results['summary']['failed'] == 0 else 1)

