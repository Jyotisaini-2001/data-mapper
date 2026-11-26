import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

from security import safe_synthesized, validate_rows
from synthesizer import synthesize

ROOT = Path(__file__).resolve().parents[1]


class SecurityTests(unittest.TestCase):
    def test_rejects_unapproved_fields_without_logging_values(self):
        rows, events = validate_rows([{'student_id': 1, 'password': 'SECRET'}])
        self.assertEqual(rows, [])
        self.assertEqual(events[0]['status'], 'rejected')
        self.assertNotIn('SECRET', json.dumps(events))
        self.assertNotIn('password', json.dumps(events))

    def test_types_lengths_controls_and_invalid_shapes(self):
        bad_rows = [None, [], {'phone': 123}, {'student_id': True},
                    {'email': 'a' * 255}, {'first_name': 'abc\nxyz'}]
        rows, events = validate_rows(bad_rows)
        self.assertEqual(rows, [])
        self.assertTrue(all(event['status'] == 'rejected' for event in events))
        with self.assertRaises(ValueError):
            validate_rows({'student_id': 1})

    def test_missing_and_bad_formats_remain_for_quality_scoring(self):
        source = [{'student_id': 1, 'email': 'bad-email', 'phone': None}]
        rows, events = validate_rows(source)
        self.assertEqual(rows, source)
        self.assertEqual(events[0]['status'], 'accepted')

    def test_no_raw_rows_in_saved_synthesis(self):
        records = synthesize([{'student_id': 1, 'first_name': 'PrivateName', 'phone': '123'}])
        masked = safe_synthesized(records)
        self.assertNotIn('raw', masked[0])
        self.assertNotIn('PrivateName', json.dumps(masked))
        self.assertEqual(masked[0]['fields']['phone']['value'], '****')
        self.assertEqual(records[0]['raw']['first_name'], 'PrivateName')

    def test_pipeline_rejects_then_masks_all_saved_outputs(self):
        with tempfile.TemporaryDirectory() as folder:
            source, output = Path(folder) / 'rows.json', Path(folder) / 'output'
            source.write_text(json.dumps([
                {'student_id': 1, 'first_name': 'PrivateName', 'last_name': 'PrivateSurname',
                 'email': 'private@example.com', 'phone': '9876543210'},
                {'student_id': 2, 'password': 'SECRET'}]))
            result = subprocess.run([sys.executable, str(ROOT / 'pipeline.py'), '--input', str(source),
                                     '--output', str(output)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            report = json.loads((output / 'report.json').read_text())
            self.assertEqual(report['summary']['records'], 1)
            self.assertEqual(report['security']['rejected_rows'], 1)
            for path in output.iterdir():
                content = path.read_text()
                for secret in ('PrivateName', 'PrivateSurname', 'private@example.com', '9876543210', 'SECRET'):
                    self.assertNotIn(secret, content)
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)


if __name__ == '__main__':
    unittest.main()
