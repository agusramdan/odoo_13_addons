import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'preflight.py'


class PreflightTest(unittest.TestCase):
    def test_rejects_symlinked_ancestors_and_crlf_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / 'target'
            target.mkdir()
            (root / 'link').symlink_to(target, target_is_directory=True)
            candidate = target / 'candidate'
            candidate.write_bytes(b'candidate')
            ledger = target / 'ledger'
            ledger.write_bytes(b'1\r\n')
            artifact = {'path': str(candidate), 'sha256': hashlib.sha256(b'candidate').hexdigest()}
            evidence = {'task': 'T', 'candidate': artifact, 'max_attempts': 3,
                        'historical_attempts': 1, 'ledger': str(ledger),
                        'dependencies': [artifact], 'cases': {'C': [artifact]}}
            config = root / 'evidence.json'
            def run():
                config.write_text(json.dumps(evidence))
                return subprocess.run([sys.executable, str(SCRIPT), str(config)],
                                      capture_output=True, text=True, timeout=3)
            self.assertIn('ledger invalid', run().stdout)
            self.assertEqual(ledger.read_bytes(), b'1\r\n')
            ledger.write_bytes(b'1\n')
            artifact['path'] = str(root / 'link' / 'candidate')
            self.assertIn('candidate invalid', run().stdout)
            artifact['path'] = str(candidate)
            evidence['ledger'] = str(root / 'link' / 'ledger')
            self.assertIn('ledger invalid', run().stdout)
            self.assertEqual(ledger.read_bytes(), b'1\n')
            self.assertIn('invalid input', subprocess.run(
                [sys.executable, str(SCRIPT), str(root / 'link' / 'candidate')],
                capture_output=True, text=True, timeout=3).stdout)

    def test_fifo_input_does_not_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            fifo = Path(tmp) / 'fifo'
            os.mkfifo(fifo)
            result = subprocess.run([sys.executable, str(SCRIPT), str(fifo)],
                                    capture_output=True, text=True, timeout=3)
            self.assertEqual(result.returncode, 1)
            self.assertIn('invalid input', result.stdout)

    def test_bounded_files_and_special_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate = root / 'candidate'
            candidate.write_bytes(b'x')
            ledger = root / 'ledger'
            ledger.write_bytes(b'0\n')
            artifact = {'path': str(candidate), 'sha256': hashlib.sha256(b'x').hexdigest()}
            evidence = {'task': 'T', 'candidate': artifact, 'max_attempts': 2,
                        'historical_attempts': 0, 'ledger': str(ledger),
                        'dependencies': [artifact], 'cases': {'C': [artifact]}}
            config = root / 'config'
            def run():
                config.write_text(json.dumps(evidence))
                result = subprocess.run([sys.executable, str(SCRIPT), str(config)],
                                        capture_output=True, text=True, timeout=3)
                self.assertEqual(result.returncode, 1)
                self.assertIn('BLOCKED', result.stdout)
                return result.stdout
            fifo = root / 'fifo'
            os.mkfifo(fifo)
            artifact['path'] = str(fifo)
            self.assertIn('candidate invalid', run())
            artifact['path'] = str(candidate)
            evidence['ledger'] = str(fifo)
            self.assertIn('ledger invalid', run())
            evidence['ledger'] = str(ledger)
            ledger.write_bytes(b'1' * 1024 + b'\n')
            self.assertIn('ledger invalid', run())
            ledger.write_bytes(b'0\n')
            with candidate.open('wb') as stream:
                stream.truncate(32 * 1024 * 1024 + 1)
            self.assertIn('candidate invalid', run())
            self.assertEqual(ledger.read_bytes(), b'0\n')
            with config.open('wb') as stream:
                stream.truncate(1024 * 1024 + 1)
            result = subprocess.run([sys.executable, str(SCRIPT), str(config)],
                                    capture_output=True, text=True, timeout=3)
            self.assertEqual(result.returncode, 1)
            self.assertIn('invalid input', result.stdout)

    def test_missing_input_fails_closed(self):
        result = subprocess.run([sys.executable, str(SCRIPT), '/nonexistent'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn('BLOCKED', result.stdout)

    def test_consistency_checks_and_no_ledger_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def artifact(name, content):
                path = root / name
                path.write_text(content)
                return {'path': str(path), 'sha256': hashlib.sha256(content.encode()).hexdigest()}
            candidate = artifact('candidate', 'synthetic candidate')
            dependency = artifact('dependency', 'synthetic dependency')
            test = artifact('test', 'synthetic test')
            ledger = root / 'ledger'
            ledger.write_text('1\n')
            evidence = {'task': 'TASK-1', 'candidate': candidate, 'max_attempts': 3,
                        'historical_attempts': 1, 'ledger': str(ledger),
                        'dependencies': [dependency], 'cases': {'CASE-1': [test]}}
            config = root / 'evidence.json'
            def check(reason):
                config.write_text(json.dumps(evidence))
                result = subprocess.run([sys.executable, str(SCRIPT), str(config)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 1)
                self.assertIn(reason, result.stdout)
                self.assertEqual(ledger.read_text(), '1\n')
            check('checks consistent')
            evidence['historical_attempts'] = 2
            check('ledger')
            evidence['historical_attempts'] = 1
            evidence['max_attempts'] = 1
            check('budget')
            evidence['max_attempts'] = 3
            evidence['candidate']['sha256'] = '0' * 64
            check('candidate')
            evidence['candidate'] = candidate = artifact('candidate', 'synthetic candidate')
            evidence['dependencies'] = []
            check('dependencies')
            evidence['dependencies'] = [dependency]
            evidence['cases'] = {'CASE-1': []}
            check('cases')
            evidence['cases'] = {'CASE-1': [test]}
            evidence['task'] = ''
            check('task')


if __name__ == '__main__':
    unittest.main()
