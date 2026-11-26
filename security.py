"""Small local input boundary and private, masked output helpers."""
from copy import deepcopy
import os
from pathlib import Path

TEXT_LIMITS = {'first_name': 100, 'last_name': 100, 'phone': 50, 'email': 254,
               'course_name': 200, 'duration': 100, 'dept_name': 200}
ID_FIELDS = {'student_id', 'course_id', 'dept_id'}
ALLOWED_FIELDS = set(TEXT_LIMITS) | ID_FIELDS


def validate_rows(rows):
    """Reject malformed rows, retaining missing values for mapper quality checks."""
    if not isinstance(rows, list):
        raise ValueError('Input must be a JSON array of row objects.')
    accepted, events = [], []
    for index, row in enumerate(rows, start=1):
        reason = None
        if not isinstance(row, dict):
            reason = 'Row must be an object.'
        elif set(row) - ALLOWED_FIELDS:
            reason = 'Row contains unapproved fields.'
        else:
            for field, value in row.items():
                if value is None:
                    continue
                if field in ID_FIELDS:
                    if type(value) is not int or value <= 0:
                        reason = 'Identifiers must be positive integers or null.'
                        break
                elif not isinstance(value, str):
                    reason = 'Text fields must be strings or null.'
                    break
                elif len(value) > TEXT_LIMITS[field]:
                    reason = 'Text field exceeds its length limit.'
                    break
                elif any(ord(char) < 32 or ord(char) == 127 for char in value):
                    reason = 'Text field contains control characters.'
                    break
        events.append({'row_number': index, 'status': 'rejected' if reason else 'accepted',
                       'reason': reason or 'Approved fields, types, and lengths.'})
        if reason is None:
            accepted.append(dict(row))
    return accepted, events


def mask_value(field, value):
    if value is None:
        return None
    if field == 'phone':
        # Never expose a whole short/invalid number.
        return '*' * max(len(value) - 4, 4) + value[-4:] if len(value) > 4 else '****'
    if field == 'email':
        return '[masked email]'
    return '[masked name]'


def mask_report(report):
    masked = deepcopy(report)
    for record in masked['records']:
        person = record['business_object']
        for field in ('name', 'phone', 'email'):
            person[field] = mask_value(field, person[field])
    return masked


def safe_synthesized(records):
    """Do not persist raw rows; mask sensitive synthesized values too."""
    masked = deepcopy(records)
    for record in masked:
        record.pop('raw', None)
        for field in ('name', 'phone', 'email'):
            fact = record['fields'][field]
            fact['value'] = mask_value(field, fact['value'])
    return masked


def write_private_text(path, content):
    """Owner-only files on local POSIX systems; refuse symlink destinations."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, 'O_NOFOLLOW', 0)
    descriptor = os.open(path, flags, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8', newline='') as stream:
        os.fchmod(stream.fileno(), 0o600)
        stream.write(content)
