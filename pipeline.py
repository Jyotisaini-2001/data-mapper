"""Run the three-component data mapping pipeline."""
import argparse
import json
from pathlib import Path
import sqlite3

from mapper import map_records
from report_generator import generate_report, write_report
from synthesizer import DATABASE, read_rows, synthesize
from security import safe_synthesized, validate_rows, write_private_text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', type=Path, default=DATABASE)
    parser.add_argument('--input', type=Path, help='JSON array of raw student rows instead of SQLite')
    parser.add_argument('--output', type=Path, default=Path('output'))
    parser.add_argument('--threshold', type=float, default=0.8)
    args = parser.parse_args()
    if not 0 <= args.threshold <= 1:
        parser.error('--threshold must be between 0 and 1')
    try:
        rows = json.loads(args.input.read_text(encoding='utf-8')) if args.input else read_rows(args.database)
        rows, events = validate_rows(rows)
        synthesized = synthesize(rows)
        mapped = map_records(synthesized, args.threshold)
        report = generate_report(mapped, args.threshold)
        report['security'] = {'accepted_rows': len(rows), 'rejected_rows': len(events) - len(rows),
                              'exports_masked': True}
        write_report(report, args.output)
        write_private_text(args.output / 'synthesized.json', json.dumps(safe_synthesized(synthesized), indent=2, ensure_ascii=False) + '\n')
        write_private_text(args.output / 'security_log.json', json.dumps(events, indent=2) + '\n')
    except (OSError, ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))
    print(json.dumps(report['summary'], indent=2))
    print('Security: {} accepted, {} rejected. Contact details masked in saved files.'.format(len(rows), len(events) - len(rows)))
    print('Reports written to ' + str(args.output.resolve()))


if __name__ == '__main__':
    main()
