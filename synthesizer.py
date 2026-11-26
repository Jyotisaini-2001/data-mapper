"""Component 1: consolidate raw rows into normalized, traceable records."""
from contextlib import closing
from pathlib import Path
import sqlite3

DATABASE = Path(__file__).resolve().parent / 'data' / 'students.sqlite'


def read_rows(database=DATABASE):
    with closing(sqlite3.connect(Path(database).resolve().as_uri() + '?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute('''
            SELECT s.student_id, s.first_name, s.last_name, s.phone, s.email,
                   s.course_id, c.course_name, c.duration, s.dept_id, d.dept_name
            FROM student s
            LEFT JOIN course c ON s.course_id = c.course_id
            LEFT JOIN department d ON s.dept_id = d.dept_id
            ORDER BY s.student_id
        ''')]


def clean(value):
    return ' '.join(str(value).split()) if value is not None else None


def synthesize(rows):
    """Combine and normalize existing facts without inventing missing values."""
    records = []
    for row in rows:
        fields = {}

        def field(name, value, columns, notes=None):
            fields[name] = {'value': value or None, 'source_columns': columns, 'notes': notes or []}

        first, last = clean(row.get('first_name')), clean(row.get('last_name'))
        parts = [part for part in (first, last) if part]
        field('name', ' '.join(parts), ['student.first_name', 'student.last_name'],
              ['Only one name part is available.'] if len(parts) == 1 else [])
        phone = clean(row.get('phone'))
        if phone:
            phone = ''.join(ch for ch in phone if ch not in ' ()-.')
        field('phone', phone, ['student.phone'])
        email = clean(row.get('email'))
        if email and '@' in email:
            local, domain = email.rsplit('@', 1)
            email = local + '@' + domain.lower()
        field('email', email, ['student.email'])
        field('course_name', clean(row.get('course_name')),
              ['student.course_id', 'course.course_id', 'course.course_name'])
        field('duration', clean(row.get('duration')),
              ['student.course_id', 'course.course_id', 'course.duration'])
        field('department_name', clean(row.get('dept_name')),
              ['student.dept_id', 'department.dept_id', 'department.dept_name'])
        records.append({'source_id': row.get('student_id'), 'raw': dict(row), 'fields': fields})
    return records
