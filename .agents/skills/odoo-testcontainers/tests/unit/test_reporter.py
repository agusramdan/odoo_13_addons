import json
import pathlib
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from lib.reporter import write_reports


class ReporterTests(unittest.TestCase):
    def test_unverified_is_reported_as_nonpassing(self):
        with tempfile.TemporaryDirectory() as temp:
            path = write_reports(temp, {'run_id': 'uv', 'result': 'UNVERIFIED', 'cleanup': 'PASS'})
            self.assertEqual(json.loads((path / 'summary.json').read_text())['result'], 'UNVERIFIED')
            suite = ET.parse(path / 'junit.xml').getroot()
            self.assertEqual(suite.get('errors'), '1')

    def test_reports_withhold_untrusted_values_and_identify_synthetic_junit(self):
        result = {'run_id': 'abc', 'result': 'UNKNOWN_ERROR', 'cleanup': 'PASS',
                  'native_test_count': None, 'phase': 'target',
                  'provisional_evidence': 'OBSERVED_SUCCESS_NOT_VERIFIED', 'diagnostic': 'IMAGE_BUILD_FAILED',
                  'raw_log': 'test-only-password', 'token': 'test-only-token'}
        with tempfile.TemporaryDirectory() as temp:
            path = write_reports(temp, result)
            artifacts = ''.join(p.read_text() for p in path.iterdir())
            self.assertNotIn('test-only-password', artifacts)
            self.assertNotIn('test-only-token', artifacts)
            summary = json.loads((path / 'summary.json').read_text())
            self.assertIsNone(summary['native_test_count'])
            self.assertEqual(summary['provisional_evidence'], 'OBSERVED_SUCCESS_NOT_VERIFIED')
            env = json.loads((path / 'environment.json').read_text())
            self.assertIsNone(env['git_commit'])
            diagnosis = json.loads((path / 'diagnostics.json').read_text())
            self.assertEqual(diagnosis['phase'], 'target')
            self.assertEqual(diagnosis['diagnostic'], 'IMAGE_BUILD_FAILED')
            self.assertIsNone(diagnosis['fingerprint'])
            suite = ET.parse(path / 'junit.xml').getroot()
            self.assertIn('synthetic', suite.attrib['name'])
            self.assertEqual(suite.attrib['tests'], '1')

    def test_valid_provenance_is_preserved_invalid_values_withheld(self):
        commit = 'a' * 40
        image = 'sha256:' + 'b' * 64
        result = {'run_id': 'provenance', 'result': 'UNKNOWN_ERROR',
                  'git_commit': commit, 'odoo_image_id': image,
                  'postgres_image_id': 'test-only-secret'}
        with tempfile.TemporaryDirectory() as temp:
            path = write_reports(temp, result)
            env = json.loads((path / 'environment.json').read_text())
            self.assertEqual(env['git_commit'], commit)
            self.assertEqual(env['odoo_image_id'], image)
            self.assertIsNone(env['postgres_image_id'])
            self.assertNotIn('test-only-secret', ''.join(p.read_text() for p in path.iterdir()))

    def test_sensitive_values_in_known_fields_are_never_written(self):
        fields = ('database', 'result', 'cleanup', 'phase', 'diagnostic', 'provisional_evidence',
                  'native_test_count', 'trusted_addons', 'duration_seconds', 'module',
                  'mode', 'odoo_version', 'postgres_version', 'origin_conflicts')
        for field in fields:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as temp:
                data = {'run_id': 'abc', 'result': 'UNKNOWN_ERROR', field: 'test-only-secret'}
                try:
                    path = write_reports(temp, data)
                except ValueError:
                    continue
                self.assertNotIn('test-only-secret', ''.join(p.read_text() for p in path.iterdir()))

    def test_rejects_run_id_path_traversal(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                write_reports(temp, {'run_id': '../escape', 'result': 'PASS'})
