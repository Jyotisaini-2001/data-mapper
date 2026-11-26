"""Import the selected student sample into SQLite. Uses only Python's standard library."""
import re
import sqlite3
from contextlib import closing
from pathlib import Path

DATA = Path(__file__).resolve().parent / 'data'
DUMP = DATA / 'student_management_project.sql'
DATABASE = DATA / 'students.sqlite'
TABLES = ('department', 'course', 'teacher', 'student', 'subject',
          'enrollment', 'attendance', 'marks', 'fees', 'users')


def create_database():
    if DATABASE.exists():
        print('Database already exists; keeping existing data.')
    else:
        # This reviewed MySQL tutorial includes later UPDATE/DELETE exercises.
        # Import only the initial CREATE TABLE and seed INSERT for each table.
        text = DUMP.read_text(encoding='utf-8')
        text = re.sub(r'/\*.*?\*/', '', text, flags=re.S)
        text = re.sub(r'--[^\n]*', '', text)
        temporary = DATA / 'students-import.sqlite'
        try:
            with closing(sqlite3.connect(temporary)) as db, db:
                db.execute('PRAGMA foreign_keys = ON')
                for table in TABLES:
                    schema = re.search(r'CREATE TABLE\s+' + table + r'\s*\(.*?;', text, re.I | re.S)
                    seed = re.search(r'INSERT INTO\s+' + table + r'\s*\(.*?;', text, re.I | re.S)
                    if not schema or not seed:
                        raise ValueError('Missing schema or seed records for ' + table)
                    # Minimal MySQL → SQLite conversion for this specific sample.
                    sql = re.sub(r'ENUM\([^)]*\)', 'TEXT', schema.group(), flags=re.I)
                    sql = re.sub(r'INT PRIMARY KEY AUTO_INCREMENT',
                                 'INTEGER PRIMARY KEY AUTOINCREMENT', sql, flags=re.I)
                    db.execute(sql)
                    db.execute(seed.group())
                if db.execute('PRAGMA foreign_key_check').fetchall():
                    raise ValueError('Invalid relationships in sample data.')
            temporary.replace(DATABASE)
            print('Created:', DATABASE)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise

    with closing(sqlite3.connect(DATABASE.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        print('\nImported sample records:')
        for table in TABLES:
            count = db.execute('SELECT COUNT(*) FROM ' + table).fetchone()[0]
            print('  {}: {}'.format(table, count))
        print('\nExample student with education:')
        row = db.execute('''
            SELECT s.first_name || ' ' || s.last_name, s.phone, s.email,
                   c.course_name, d.dept_name
            FROM student s
            JOIN course c ON c.course_id = s.course_id
            JOIN department d ON d.dept_id = s.dept_id
            ORDER BY s.student_id LIMIT 1
        ''').fetchone()
        for label, value in zip(('Name', 'Phone', 'Email', 'Education', 'Department'), row):
            print('  {}: {}'.format(label, value))


if __name__ == '__main__':
    create_database()
