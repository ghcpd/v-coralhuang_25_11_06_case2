import subprocess, json, sys

def run_tests():
    cmd = [sys.executable, '-m', 'pytest', '-q', 'tests/test_concurrency.py']
    proc = subprocess.run(cmd, capture_output=True, text=True)
    stdout = proc.stdout
    stderr = proc.stderr
    rc = proc.returncode

    # Try to parse summary lines like '2 passed' or '1 failed, 1 passed'
    summary = {'passed': 0, 'failed': 0, 'skipped': 0}
    summary_lines = [l.strip() for l in stdout.splitlines() if l.strip() and ('passed' in l or 'failed' in l or 'skipped' in l)]
    if summary_lines:
        # Last such line likely the summary
        last = summary_lines[-1]
        parts = [p.strip() for p in last.split(',')]
        for p in parts:
            if 'passed' in p:
                try:
                    summary['passed'] = int(p.split()[0])
                except:
                    pass
            if 'failed' in p:
                try:
                    summary['failed'] = int(p.split()[0])
                except:
                    pass
            if 'skipped' in p:
                try:
                    summary['skipped'] = int(p.split()[0])
                except:
                    pass

    raw = {
        'returncode': rc,
        'stdout': stdout,
        'stderr': stderr,
        'summary': summary
    }

    with open('raw_results.json', 'w', encoding='utf-8') as f:
        json.dump(raw, f, indent=2)

    # produce audit output: success/failed
    audit = {
        'tests_run': summary['passed'] + summary['failed'] + summary['skipped'],
        'passed': summary['passed'],
        'failed': summary['failed'],
        'skipped': summary['skipped'],
        'exit_code': rc
    }
    with open('output.json', 'w', encoding='utf-8') as f:
        json.dump(audit, f, indent=2)

    return rc

if __name__ == '__main__':
    rc = run_tests()
    if rc != 0:
        print('Tests failed')
    else:
        print('Tests passed')
    sys.exit(rc)
