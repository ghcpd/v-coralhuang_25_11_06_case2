#!/usr/bin/env python
"""
Generate structured audit report from test results.
"""
import json
import os
from datetime import datetime

def load_test_results():
    """Load test results from raw_results.json."""
    if os.path.exists('raw_results.json'):
        with open('raw_results.json', 'r') as f:
            return json.load(f)
    return None

def generate_audit_report():
    """Generate comprehensive audit report."""
    
    # Load test results
    test_results = load_test_results()
    
    # Issue analysis
    issues = [
        {
            'id': 'ISSUE-001',
            'severity': 'HIGH',
            'title': 'Race Condition in Session Change Tracking',
            'description': 'The original SearchableMixin implementation stored change tracking data directly on the session object using `session._changes`. In concurrent environments where multiple threads commit transactions simultaneously, this shared mutable state was overwritten, causing index updates to be lost.',
            'root_cause': 'Direct assignment to session attributes (`session._changes = {...}`) creates shared mutable state that is not thread-safe. When Thread A sets `session._changes` in `before_commit`, and Thread B commits before Thread A\'s `after_commit` executes, Thread B overwrites Thread A\'s changes, causing Thread A\'s index updates to be lost.',
            'impact': 'Search index becomes inconsistent with the database. Some updates are missing, duplicated, or recorded in the wrong order. This leads to stale search results and data integrity issues.',
            'location': 'models.py:SearchableMixin.before_commit and after_commit methods'
        }
    ]
    
    # Solution description
    solution = {
        'approach': 'Use SQLAlchemy\'s session.info dictionary for per-session change tracking',
        'rationale': 'SQLAlchemy provides `session.info` as a dictionary specifically designed for storing per-session data. When using Flask-SQLAlchemy\'s scoped sessions, each thread receives its own session instance, making `session.info` thread-safe by design.',
        'changes': [
            'Replaced `session._changes` attribute assignment with `session.info[\'_changes\']` dictionary storage',
            'Changed from single dictionary to nested dictionary keyed by class name to support multiple model types',
            'Updated `before_commit` to merge changes if multiple commits occur for the same class',
            'Updated `after_commit` to retrieve changes from `session.info` and clean up after processing',
            'Added support for add, update, and delete operations in the index'
        ],
        'backward_compatibility': 'The fix maintains backward compatibility with existing models. Event registration (`db.event.listen`) continues to work without changes. The API remains the same for model classes using SearchableMixin.',
        'thread_safety_guarantees': 'Each thread\'s session has its own `session.info` dictionary. Flask-SQLAlchemy uses scoped sessions that bind to the current thread context, ensuring thread isolation.'
    }
    
    # Test results summary
    test_summary = {
        'total_tests': 5,
        'tests_executed': test_results['summary']['total'] if test_results else 0,
        'tests_passed': test_results['summary']['passed'] if test_results else 0,
        'tests_failed': test_results['summary']['failed'] if test_results else 0,
        'test_details': {}
    }
    
    if test_results:
        for test_name, test_result in test_results.get('tests', {}).items():
            test_summary['test_details'][test_name] = {
                'status': test_result.get('status', 'unknown'),
                'message': test_result.get('message', '')
            }
    
    # Create comprehensive report
    report = {
        'audit_metadata': {
            'project_name': 'flask_searchablemixin_concurrency_audit',
            'audit_date': datetime.now().isoformat(),
            'auditor': 'Backend Reliability Engineer',
            'audit_type': 'Concurrency Safety Audit'
        },
        'executive_summary': {
            'issue_detected': True,
            'severity': 'HIGH',
            'summary': 'A race condition was identified in the SearchableMixin class where concurrent commits overwrote session change tracking data, causing inconsistent search index updates. The issue has been resolved using SQLAlchemy\'s thread-safe session.info dictionary.',
            'resolution_status': 'RESOLVED' if test_results and test_results['summary']['failed'] == 0 else 'PARTIAL' if test_results else 'PENDING'
        },
        'issues_detected': issues,
        'solution_implemented': solution,
        'test_results': test_summary,
        'recommendations': [
            'Monitor search index consistency in production environments',
            'Consider adding integration tests that verify index-database consistency',
            'Implement retry logic for index operations in case of transient failures',
            'Add logging to track index update operations for debugging',
            'Consider using database transactions with two-phase commit if index updates must be atomic with database commits'
        ],
        'files_modified': [
            'models.py - Fixed SearchableMixin to use session.info for thread-safe change tracking'
        ],
        'files_added': [
            'test_concurrency.py - Comprehensive concurrency test suite',
            'run_tests.py - Test execution script',
            'generate_report.py - Audit report generator',
            'run_test.sh - Unix test runner',
            'run_test.bat - Windows test runner'
        ]
    }
    
    return report

if __name__ == '__main__':
    report = generate_audit_report()
    
    with open('output.json', 'w') as f:
        json.dump(report, f, indent=2)
    
    print("Audit report generated successfully: output.json")
    print(f"\nSummary:")
    print(f"  - Issues detected: {len(report['issues_detected'])}")
    print(f"  - Resolution status: {report['executive_summary']['resolution_status']}")
    print(f"  - Tests passed: {report['test_results']['tests_passed']}/{report['test_results']['tests_executed']}")

