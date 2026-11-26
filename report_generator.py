"""Component 3: produce mapping, confidence, and exception reports."""
import csv
import io
import json
from pathlib import Path
from security import mask_report, write_private_text


def generate_report(mapped_records, threshold=0.8):
    if not 0 <= threshold <= 1:
        raise ValueError('Confidence threshold must be between 0 and 1.')
    records = [{**record, 'needs_review': any(
        evidence['confidence'] < threshold or evidence['status'] != 'accepted'
        for evidence in record['field_mappings'].values())} for record in mapped_records]
    issues = []
    for record in records:
        for target, evidence in record['field_mappings'].items():
            if evidence['confidence'] < threshold or evidence['status'] != 'accepted':
                issues.append({'source_id': record['business_object']['source_id'], 'target': target, **evidence})
    return {
        'summary': {'records': len(records),
                    'accepted': sum(not record['needs_review'] for record in records),
                    'needs_review': sum(record['needs_review'] for record in records),
                    'average_confidence': round(sum(record['confidence'] for record in records) / len(records), 4) if records else None,
                    'field_issues': len(issues)},
        'scoring': {'method': 'Deterministic evidence rules; not calibrated probabilities.',
                    'valid_explicit_mapping': 0.95, 'partial_name': 0.6,
                    'missing_or_invalid': 0.0, 'review_threshold': threshold,
                    'object_confidence': 'Mean of all six field scores. Any field below threshold or not accepted requires review.'},
        'records': records, 'issues': issues,
    }


def write_report(report, output_dir):
    report = mask_report(report)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    write_private_text(output / 'report.json', json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    buffer = io.StringIO(newline='')
    writer = csv.writer(buffer)
    writer.writerow(['source_id', 'name', 'phone', 'email', 'education', 'duration', 'department', 'confidence', 'needs_review'])
    for record in report['records']:
        person = record['business_object']
        values = [person['source_id'], person['name'], person['phone'], person['email'],
                  person['education']['name'], person['education']['duration'], person['department']['name'],
                  record['confidence'], record['needs_review']]
        writer.writerow(["'" + value if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@'))
                         else value for value in values])
    write_private_text(output / 'business_objects.csv', buffer.getvalue())
    lines = ['Data Mapper report', '==================',
             *['{}: {}'.format(key.replace('_', ' ').title(), value) for key, value in report['summary'].items()],
             '', report['scoring']['method'], '', 'Fields requiring review:']
    lines.extend('Source {} | {} | confidence {} | {}'.format(
        issue['source_id'], issue['target'], issue['confidence'], issue['reason']) for issue in report['issues'])
    if not report['issues']:
        lines.append('None.')
    write_private_text(output / 'report.txt', '\n'.join(lines) + '\n')
