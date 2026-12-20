import contextlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from odoo_testcontainers.lib.unit import run_unit


class UnitModeTests(unittest.TestCase):
    def test_unit_runs_isolated_runner_with_built_image(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            module = root / 'demo'
            (module / 'tests' / 'unit').mkdir(parents=True)
            scripts = root / '.agents' / 'skills' / 'odoo-unit-test' / 'scripts'
            scripts.mkdir(parents=True)
            (scripts / 'run_tests.py').write_text('pass\n')
            dockerfile = root / 'Dockerfile'
            dockerfile.write_text('FROM example\n')
            image = 'sha256:' + 'a' * 64
            wrapped = Mock()
            wrapped.attrs = {'Image': image}
            wrapped.put_archive.return_value = True
            wrapped.wait.return_value = {'StatusCode': 0}
            client = Mock()
            client.images.build.return_value = (SimpleNamespace(id=image), [])
            client.images.get.return_value.id = image
            client.containers.create.return_value = wrapped
            container = Mock()
            container.get_docker_client.return_value.client = client
            container.get_wrapped_container.return_value = wrapped
            args = SimpleNamespace(repo=directory, dry_run=False, timeout=30,
                                   trust_addons=True, report_dir=None, odoo_version='13', postgres_version='10')
            with patch('testcontainers.core.container.DockerContainer', return_value=container), \
                 patch('testcontainers.core.container.Reaper.get_instance'), \
                 patch('odoo_testcontainers.lib.unit.bounded_log', return_value='1 passed'), \
                 patch('odoo_testcontainers.lib.unit.cleanup_resources', return_value='PASS'), \
                 contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(run_unit(args, module, b'archive', dockerfile), 1)
            self.assertEqual(json.loads(output.getvalue())['result'], 'UNVERIFIED')
            self.assertEqual(json.loads(output.getvalue())['provisional_evidence'], 'OBSERVED_SUCCESS_NOT_VERIFIED')
            self.assertEqual(client.containers.create.call_args.kwargs['network_mode'], 'none')
            self.assertEqual(wrapped.put_archive.call_count, 2)
            self.assertEqual(client.images.build.call_args.kwargs['path'], directory)
            with patch('testcontainers.core.container.DockerContainer', return_value=container), \
                 patch('testcontainers.core.container.Reaper.get_instance'), \
                 patch('odoo_testcontainers.lib.unit.bounded_log', return_value='1 passed'), \
                 patch('odoo_testcontainers.lib.unit.cleanup_resources', return_value='PASS'), \
                 contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(run_unit(args, module, b'archive', None), 1)
            self.assertEqual(client.images.build.call_args.kwargs['path'], directory)
            self.assertEqual(client.images.build.call_args.kwargs['dockerfile'],
                             '.agents/skills/odoo-testcontainers/Dockerfile.unittest')

            cases = [
                (86, 'wrong runtime', 'UNKNOWN_ERROR', 'INVALID_RUNTIME'),
                (87, 'pytest missing', 'UNKNOWN_ERROR', 'DEPENDENCY_MISSING'),
                (1, 'runner raised before pytest', 'UNKNOWN_ERROR', None),
                (1, '========== 2 failed, 1 passed in 0.10s ==========',
                 'TEST_ASSERTION_FAILED', None),
                (1, '4 failed, 202 passed, 1 warning in 0.60s',
                 'TEST_ASSERTION_FAILED', None),
                (2, '________ ERROR collecting test_example.py ________',
                 'UNKNOWN_ERROR', 'TEST_COLLECTION_FAILED'),
                (5, 'no tests ran', 'NO_TESTS_EXECUTED', None),
            ]
            for code, log, result, diagnostic in cases:
                with self.subTest(exit_code=code, log=log):
                    wrapped.wait.return_value = {'StatusCode': code}
                    with patch('testcontainers.core.container.DockerContainer', return_value=container), \
                         patch('testcontainers.core.container.Reaper.get_instance'), \
                         patch('odoo_testcontainers.lib.unit.bounded_log', return_value=log), \
                         patch('odoo_testcontainers.lib.unit.cleanup_resources', return_value='PASS'), \
                         contextlib.redirect_stdout(io.StringIO()) as output:
                        self.assertEqual(run_unit(args, module, b'archive', dockerfile), 1)
                    summary = json.loads(output.getvalue())
                    self.assertEqual(summary['result'], result)
                    self.assertEqual(summary.get('diagnostic'), diagnostic)
                    if diagnostic in ('INVALID_RUNTIME', 'DEPENDENCY_MISSING'):
                        self.assertEqual(summary['phase'], 'target')

            wrapped.wait.return_value = {'StatusCode': 86}
            args.trust_addons = False
            with patch('testcontainers.core.container.DockerContainer', return_value=container), \
                 patch('testcontainers.core.container.Reaper.get_instance'), \
                 patch('odoo_testcontainers.lib.unit.bounded_log', return_value=''), \
                 patch('odoo_testcontainers.lib.unit.cleanup_resources', return_value='PASS'), \
                 contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(run_unit(args, module, b'archive', dockerfile), 1)
            self.assertNotIn('diagnostic', json.loads(output.getvalue()))

            client.images.build.side_effect = RuntimeError('test-only-secret')
            with patch('testcontainers.core.container.DockerContainer', return_value=container), \
                 patch('odoo_testcontainers.lib.unit.cleanup_resources', return_value='PASS'), \
                 contextlib.redirect_stdout(io.StringIO()) as output:
                self.assertEqual(run_unit(args, module, b'archive', dockerfile), 1)
            self.assertEqual(json.loads(output.getvalue())['diagnostic'], 'IMAGE_BUILD_FAILED')
            self.assertNotIn('test-only-secret', output.getvalue())

    def test_missing_unit_directory_is_blocked(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(run_unit(SimpleNamespace(), Path(directory), b'', None), 2)
            self.assertEqual(json.loads(output.getvalue())['reason'], 'UNIT_TESTS_MISSING')
