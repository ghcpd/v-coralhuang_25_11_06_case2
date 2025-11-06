import argparse, json, sys

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--raw')
    p.add_argument('--out')
    args = p.parse_args()
    with open(args.raw, 'r', encoding='utf-8') as f:
        raw = f.read()
    # Basic pass/fail detection
    status = 'passed' if 'failed' not in raw.lower() else 'failed'
    # Build a minimal report
    report = {
        'status': status,
        'raw_output': raw
    }
    with open(args.out, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2)
    print(f'Wrote {args.out}')

if __name__ == '__main__':
    main()
