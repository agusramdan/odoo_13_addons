import importlib.util
import pathlib
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('tc_doctor', ROOT / 'scripts/doctor.py')
doctor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(doctor)


class DoctorConfigTests(unittest.TestCase):
    def test_invalid_repository_configuration_fails_doctor(self):
        with tempfile.TemporaryDirectory() as repo:
            (pathlib.Path(repo) / '.odoo-testcontainers.yaml').write_text('testing:\n  timeout_seconds: true\n')
            result = doctor.doctor(repo, '13')
        self.assertFalse(result['checks']['configuration'])
        self.assertFalse(result['ok'])

    def test_runner_doctor_uses_effective_overrides_and_explicit_config(self):
        import json
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as repo:
            root = pathlib.Path(repo)
            addon = root / 'demo'
            addon.mkdir()
            (addon / '__manifest__.py').write_text("{'depends': []}")
            (root / '.odoo-testcontainers.yaml').write_text('testing:\n  timeout_seconds: true\n')
            config = root / 'custom.yaml'
            config.write_text('testing:\n  timeout_seconds: 20\n')
            for extra in (['--config', str(config)], ['--timeout', '20']):
                cmd = [sys.executable, str(ROOT / 'scripts/run_test.py'), '--repo', repo, '--module', 'demo', '--mode', 'install', '--dry-run'] + extra
                result = subprocess.run(cmd, capture_output=True, text=True)
                output = json.loads(result.stdout)
                self.assertNotEqual(output.get('doctor', {}).get('checks', {}).get('configuration'), False, output)
                self.assertNotEqual(output.get('reason'), 'INVALID_CONFIGURATION', output)

    def test_memory_failure_is_mandatory(self):
        with tempfile.TemporaryDirectory() as repo, patch.object(doctor, 'available_memory', return_value=0):
            result = doctor.doctor(repo, '13')
        self.assertFalse(result['checks']['memory'])
        self.assertFalse(result['ok'])
