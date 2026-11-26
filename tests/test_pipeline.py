import csv
import json
from pathlib import Path
import tempfile
import unittest

from mapper import map_records
from report_generator import generate_report, write_report
from synthesizer import read_rows, synthesize
from security import mask_report


def raw(**changes):
    return dict(student_id=1, first_name=' Mira ', last_name=' Shah ',
                phone='+91 (98765) 43210', email='Mira@EXAMPLE.COM',
                course_name='Computer Science', duration='4 years',
                dept_name='Engineering', **changes)


class PipelineTests(unittest.TestCase):
    def test_synthesis_normalizes_and_preserves_raw(self):
        row = raw()
        record = synthesize([row])[0]
        self.assertEqual(record['fields']['name']['value'], 'Mira Shah')
        self.assertEqual(record['fields']['phone']['value'], '+919876543210')
        self.assertEqual(record['fields']['email']['value'], 'Mira@example.com')
        self.assertEqual(record['raw'], row)
        self.assertEqual(row['first_name'], ' Mira ')

    def test_business_objects_and_evidence(self):
        result = map_records(synthesize([raw()]))[0]
        self.assertEqual(result['business_object']['education']['name'], 'Computer Science')
        self.assertEqual(result['business_object']['department']['name'], 'Engineering')
        self.assertEqual(result['confidence'], 0.95)
        self.assertFalse(result['needs_review'])
        self.assertIn('course.course_name', result['field_mappings']['Person.education.name']['source_columns'])

    def test_bad_field_requires_review_despite_high_average(self):
        row = raw(); row['email'] = 'invalid'
        result = map_records(synthesize([row]))[0]
        self.assertGreater(result['confidence'], 0.75)
        self.assertTrue(result['needs_review'])
        self.assertEqual(result['field_mappings']['Person.email']['confidence'], 0)

    def test_missing_values_not_invented(self):
        result = map_records(synthesize([{'student_id': 2}]))[0]
        self.assertIsNone(result['business_object']['name'])
        self.assertIsNone(result['business_object']['education']['name'])
        self.assertEqual(result['confidence'], 0)
        self.assertEqual(len(generate_report([result])['issues']), 6)

    def test_partial_name(self):
        row = raw(); row['last_name'] = None
        result = map_records(synthesize([row]))[0]
        self.assertEqual(result['field_mappings']['Person.name']['confidence'], 0.6)
        self.assertTrue(result['needs_review'])

    def test_threshold_and_empty_input(self):
        self.assertTrue(map_records(synthesize([raw()]), 0.99)[0]['needs_review'])
        strict_report = generate_report(map_records(synthesize([raw()])), 0.99)
        self.assertEqual(strict_report['summary']['needs_review'], 1)
        self.assertEqual(strict_report['summary']['field_issues'], 6)
        with self.assertRaises(ValueError):
            map_records([], 1.1)
        report = generate_report([])
        self.assertEqual(report['summary']['records'], 0)
        self.assertIsNone(report['summary']['average_confidence'])

    def test_report_round_trip_and_csv_safety(self):
        row = raw(); row['course_name'] = '=SUM(A1)'
        report = generate_report(map_records(synthesize([row])))
        with tempfile.TemporaryDirectory() as folder:
            write_report(report, folder)
            path = Path(folder)
            self.assertEqual(json.loads((path / 'report.json').read_text()), mask_report(report))
            with (path / 'business_objects.csv').open(newline='') as stream:
                rows = list(csv.DictReader(stream))
            self.assertTrue(rows[0]['education'].startswith("'="))
            self.assertEqual(rows[0]['phone'], '*********3210')
            self.assertEqual(rows[0]['name'], '[masked name]')
            self.assertIn('Records: 1', (path / 'report.txt').read_text())

    def test_sample_database_pipeline(self):
        rows = read_rows()
        report = generate_report(map_records(synthesize(rows)))
        self.assertEqual(len(rows), 10)
        self.assertEqual(report['summary']['records'], 10)
        self.assertTrue(all(record['business_object']['education']['name'] for record in report['records']))


if __name__ == '__main__':
    unittest.main()
