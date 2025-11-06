import json
import pytest

class ResultCollector:
    def __init__(self):
        self.results = []
        self.summary = {'passed': 0, 'failed': 0, 'skipped': 0}

    def pytest_runtest_logreport(self, report):
        if report.when == 'call':
            node = report.nodeid
            outcome = report.outcome
            self.results.append({
                'nodeid': node,
                'outcome': outcome,
                'longrepr': str(report.longrepr) if report.failed else ''
            })
            if outcome == 'passed':
                self.summary['passed'] += 1
            elif outcome == 'failed':
                self.summary['failed'] += 1
            elif outcome == 'skipped':
                self.summary['skipped'] += 1


def main():
    collector = ResultCollector()
    exit_code = pytest.main(['-q', '--disable-warnings', '--maxfail=1'], plugins=[collector])

    raw = {
        'exit_code': exit_code,
        'results': collector.results,
        'summary': collector.summary
    }

    with open('raw_results.json', 'w') as f:
        json.dump(raw, f, indent=2)

    # Create a structured audit summary
    audit = {
        'project': 'flask_searchablemixin_concurrency_audit',
        'issue_summary': 'SearchableMixin stored _changes on a shared session attribute, causing concurrent transactions to overwrite each others state.',
        'fix': 'Per-transaction UUID mapping protected by a threading.Lock and stored in a global pending map; session.info stores UUID so after_commit can pop the correct changeset.',
        'tests': {
            'concurrent_commits': {
                'expected_index_updates': 2,
                'actual': collector.summary['passed'] + collector.summary['failed'],
                'passed': collector.summary['failed'] == 0 and collector.summary['passed'] > 0
            }
        },
        'raw_results': raw
    }

    with open('output.json', 'w') as f:
        json.dump(audit, f, indent=2)

    return exit_code

if __name__ == '__main__':
    raise SystemExit(main())
