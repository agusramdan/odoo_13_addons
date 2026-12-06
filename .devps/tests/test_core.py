import json
import io
import os
import pty
from pathlib import Path
import select
import subprocess
import tempfile
import types
import unittest
import zipfile
from unittest.mock import patch
import importlib.machinery
import importlib.util


CLI = Path(__file__).resolve().parents[1] / 'devps-cli'
loader = importlib.machinery.SourceFileLoader('devps_cli', str(CLI))
module_spec = importlib.util.spec_from_loader(loader.name, loader)
devps = importlib.util.module_from_spec(module_spec)
loader.exec_module(devps)


class CLITest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.config = self.root / 'config.json'
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {}}))

    def run_cli(self, *args):
        return subprocess.run([str(CLI), '--config', str(self.config), '--state-dir', str(self.root), *args],
                              capture_output=True, text=True, timeout=10)

    def test_config_validation_and_help(self):
        result = self.run_cli('config', 'check')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('valid', result.stdout.lower())
        self.assertEqual(self.run_cli('--help').returncode, 0)

    def test_invalid_config_and_ambiguous_workspace_fail_closed(self):
        self.config.write_text('{"version":1,"workspaces":{"a":{},"b":{}}}')
        result = self.run_cli('workspace', 'status')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('ready', result.stdout.lower())
        self.config.write_text('{"version":1,"workspaces":{},"password":"secret-value"}')
        result = self.run_cli('config', 'check')
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('secret-value', result.stdout + result.stderr)

    def test_secret_permissions_and_symlinks_rejected(self):
        secret = self.root / 'secret.env'
        secret.write_text('KEY=example-secret\n')
        secret.chmod(0o644)
        result = self.run_cli('secret', 'check', str(secret))
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn('example-secret', result.stdout + result.stderr)
        secret.chmod(0o600)
        self.assertEqual(self.run_cli('secret', 'check', str(secret)).returncode, 0)
        link = self.root / 'link'
        link.symlink_to(secret)
        self.assertNotEqual(self.run_cli('secret', 'check', str(link)).returncode, 0)

    def test_operations_not_implemented_are_blocked(self):
        for args in [('init',), ('odoo', 'restore'), ('workspace', 'remove')]:
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn('blocked', result.stderr.lower())

    def test_doctor_distinguishes_binary_from_daemon_access(self):
        with patch.object(devps, 'read_os_release', return_value=('ubuntu', '22.04')):
            with patch.object(devps, 'run_check', side_effect=[True, True, False]):
                checks = devps.doctor()
        self.assertTrue(checks['docker'])
        self.assertTrue(checks['compose'])
        self.assertFalse(checks['daemon'])

    def test_doctor_blocks_unsupported_os(self):
        with patch.object(devps, 'read_os_release', return_value=('debian', '12')):
            with patch.object(devps, 'run_check', return_value=True):
                self.assertFalse(devps.doctor()['supported_os'])

    def test_workspace_list_reports_each_configured_workspace(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
            'beta': {'path': '/srv/beta', 'database': 'beta_db'},
        }}))
        result = self.run_cli('workspace', 'list')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('alpha', result.stdout)
        self.assertIn('beta', result.stdout)

    def test_workspace_readiness_requires_target_evidence_and_status_action(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('workspace', 'status', '--workspace', 'alpha', '--check-readiness')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('service evidence', result.stderr.lower())
        result = self.run_cli('workspace', 'start', '--workspace', 'alpha', '--check-readiness')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('only to workspace status', result.stderr.lower())

    def test_workspace_remove_reports_target_and_never_deletes_unowned_resources(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('workspace', 'remove', '--workspace', 'alpha')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('alpha_db', result.stdout)
        self.assertIn('ownership', result.stderr.lower())
        self.assertIn('manual', result.stderr.lower())
        self.assertTrue(self.config.exists())

    def test_workspace_status_routes_readiness_to_bound_services(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'workspace', 'status', '--workspace', 'alpha', '--daemon-socket', 'unix:///run/docker.sock',
                '--use-template', '--secret-key', 'db_env', '--check-readiness']
        ws = types.ModuleType('src.workspace')
        ws.DockerContainerAdapter = unittest.mock.Mock()
        ids = ['a' * 64, 'b' * 64]
        ws.inspect_registered = unittest.mock.Mock(return_value={'status': 'IDENTIFIED', 'daemon_id': 'daemon-id',
                                                                  'container_ids': ids})
        service = types.ModuleType('src.service_evidence')
        service.DockerServiceAdapter = unittest.mock.Mock()
        service.inspect_services = unittest.mock.Mock(return_value={'expected_metadata_matches': True})
        lifecycle = types.ModuleType('src.lifecycle')
        lifecycle.verify_binding = unittest.mock.Mock(return_value=ids)
        ready = types.ModuleType('src.workspace_readiness')
        ready.inspect_readiness = unittest.mock.Mock(return_value={'status': 'OBSERVED', 'readiness_verified': False})
        expected = {'database': 'alpha_db', 'project': 'devps-alpha', 'endpoint': 'unix:///run/docker.sock',
                    'daemon_id': 'daemon-id', 'services': [
                        {'container_id': ids[0], 'mounts': []},
                        {'container_id': ids[1], 'mounts': [{'purpose': 'code', 'source': str(self.root)}]}]}
        modules = {'src.workspace': ws, 'src.service_evidence': service, 'src.lifecycle': lifecycle,
                   'src.workspace_readiness': ready}
        with patch.dict('sys.modules', modules), patch.object(devps.sys, 'argv', args), \
             patch.object(devps, 'load_expected_target', return_value=expected):
            self.assertEqual(devps.main(), devps.BLOCKED)
        self.assertEqual(ready.inspect_readiness.call_args.args[0]['database'], 'alpha_db')

    def test_duplicate_or_invalid_workspace_targets_are_rejected(self):
        for entries in (
            {'../bad': {'path': '/srv/a', 'database': 'db'}},
            {'a': {'path': '/srv/a', 'database': 'db'},
             'b': {'path': '/srv/b', 'database': 'db'}},
            {'a': {'path': 'relative', 'database': 'db'}},
            {'a': {'path': '/srv/a\nready: YES', 'database': 'db'}},
            {'a': {'path': '/srv/a', 'database': 'a_db'},
             'b': {'path': '/srv/a/nested', 'database': 'b_db'}},
        ):
            self.config.write_text(json.dumps({'version': 1, 'workspaces': entries}))
            self.assertNotEqual(self.run_cli('config', 'check').returncode, 0)

    def test_duplicate_json_keys_are_rejected(self):
        self.config.write_text('{"version":1,"workspaces":{},"workspaces":{}}')
        result = self.run_cli('config', 'check')
        self.assertNotEqual(result.returncode, 0)

    def test_boolean_version_is_not_a_supported_version(self):
        self.config.write_text('{"version":true,"workspaces":{}}')
        self.assertNotEqual(self.run_cli('config', 'check').returncode, 0)

    def test_unsafe_parent_and_symlinked_parent_rejected(self):
        secret_dir = self.root / 'private'
        secret_dir.mkdir(mode=0o700)
        secret = secret_dir / 'secret.env'
        secret.write_text('KEY=example-secret\n')
        secret.chmod(0o600)
        link_dir = self.root / 'link-dir'
        link_dir.symlink_to(secret_dir, target_is_directory=True)
        self.assertNotEqual(self.run_cli('secret', 'check', str(link_dir / 'secret.env')).returncode, 0)
        secret_dir.chmod(0o777)
        self.assertNotEqual(self.run_cli('secret', 'check', str(secret)).returncode, 0)

    def test_doctor_never_reports_readiness_from_partial_checks(self):
        with patch.object(devps, 'doctor', return_value={
            'supported_os': True, 'docker': True, 'compose': True, 'daemon': True
        }), patch.object(devps.sys, 'argv', ['devps-cli', 'doctor']):
            self.assertEqual(devps.main(), devps.BLOCKED)

    def test_workspace_status_identifies_requested_configured_target(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
            'beta': {'path': '/srv/beta', 'database': 'beta_db'},
        }}))
        result = self.run_cli('workspace', 'status', '--workspace', 'alpha')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('alpha_db', result.stdout)
        self.assertIn(str(self.root), result.stdout)
        self.assertNotIn('beta_db', result.stdout)
        self.assertIn('BLOCKED', result.stdout)

    def test_workspace_status_requires_unambiguous_target(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
            'beta': {'path': '/srv/beta', 'database': 'beta_db'},
        }}))
        result = self.run_cli('workspace', 'status')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertNotIn('alpha_db', result.stdout)
        result = self.run_cli('workspace', 'status', '--workspace', 'missing')
        self.assertEqual(result.returncode, devps.BLOCKED)

    def test_service_expectations_are_bounded_and_reject_symlinks_and_duplicates(self):
        path = self.root / 'expected.json'
        path.write_text('{"project":"a","project":"b"}')
        with self.assertRaises(ValueError):
            devps.load_service_expectations(str(path))
        path.write_text('{}')
        alias = self.root / 'alias.json'
        alias.symlink_to(path)
        with self.assertRaises(ValueError):
            devps.load_service_expectations(str(alias))
        path.write_bytes(b' ' * 65537)
        with self.assertRaises(ValueError):
            devps.load_service_expectations(str(path))

    def test_service_evidence_must_match_registered_workspace_before_inspection(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        expected = {'database': 'alpha_db', 'project': 'devps-alpha',
            'endpoint': 'unix:///run/docker.sock', 'daemon_id': 'daemon-id',
            'services': [{'container_id': 'a' * 64, 'mounts': [{'purpose': 'code', 'source': str(self.root)}]}]}
        evidence_file = self.root / 'expected.json'
        evidence_file.write_text(json.dumps(expected))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'workspace', 'status', '--workspace', 'alpha', '--daemon-socket', 'unix:///run/docker.sock',
                '--evidence-file', str(evidence_file)]
        fake_workspace = types.ModuleType('src.workspace')
        fake_workspace.DockerContainerAdapter = unittest.mock.Mock()
        fake_workspace.inspect_registered = unittest.mock.Mock(return_value={
            'status': 'IDENTIFIED', 'daemon_id': 'daemon-id', 'container_ids': ['a' * 64]})
        fake_evidence = types.ModuleType('src.service_evidence')
        fake_evidence.DockerServiceAdapter = unittest.mock.Mock()
        fake_evidence.inspect_services = unittest.mock.Mock(return_value={'status': 'BLOCKED'})
        modules = {'src': types.ModuleType('src'), 'src.workspace': fake_workspace, 'src.service_evidence': fake_evidence}
        with patch.dict('sys.modules', modules), patch.object(devps.sys, 'argv', args):
            self.assertEqual(devps.main(), devps.BLOCKED)
        fake_evidence.inspect_services.assert_called_once()
        fake_evidence.inspect_services.reset_mock()
        expected['database'] = 'other_db'
        evidence_file.write_text(json.dumps(expected))
        with patch.dict('sys.modules', modules), patch.object(devps.sys, 'argv', args):
            self.assertEqual(devps.main(), devps.BLOCKED)
        fake_evidence.inspect_services.assert_not_called()

    def test_saved_template_derives_expected_target_without_an_evidence_file(self):
        template_module = types.ModuleType('src.workspace_template')
        template_module.read_template = unittest.mock.Mock(return_value={'template': True})
        evidence_module = types.ModuleType('src.service_evidence')
        evidence_module.DockerServiceAdapter = unittest.mock.Mock()
        derive_module = types.ModuleType('src.template_evidence')
        derive_module.build_expectations = unittest.mock.Mock(return_value={'expected': True})
        adapter, registration = unittest.mock.Mock(), {'status': 'IDENTIFIED'}
        target = {'path': str(self.root), 'database': 'alpha_db'}
        modules = {'src': types.ModuleType('src'), 'src.workspace_template': template_module,
                   'src.service_evidence': evidence_module, 'src.template_evidence': derive_module}
        with patch.dict('sys.modules', modules):
            result = devps.load_expected_target('alpha', target, registration, adapter,
                                                str(self.root), None, True, 'db_env')
        self.assertEqual(result, {'expected': True})
        self.assertEqual(template_module.read_template.call_args.args[1:],
            ('workspace-alpha.compose.json', 'alpha', str(self.root), 'alpha_db',
             str(self.root / 'secrets/alpha/db_env')))
        derive_module.build_expectations.assert_called_once()

    def test_saved_template_and_evidence_file_cannot_be_combined(self):
        with self.assertRaises(ValueError):
            devps.load_expected_target('alpha', {}, {}, unittest.mock.Mock(), str(self.root), '/evidence', True, 'db_env')

    def test_workspace_lifecycle_requires_explicit_confirmation(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('workspace', 'start', '--workspace', 'alpha',
                              '--daemon-socket', 'unix:///run/docker.sock', '--evidence-file', '/not-read')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('confirmation', result.stderr.lower())

    def test_workspace_lifecycle_forwards_bound_target_and_reports_partial(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        evidence_file = self.root / 'expected.json'
        evidence_file.write_text('{}')
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'workspace', 'start', '--workspace', 'alpha', '--daemon-socket', 'unix:///run/docker.sock',
                '--evidence-file', str(evidence_file), '--trust-daemon', '--confirm-workspace', 'alpha']
        fake_workspace = types.ModuleType('src.workspace')
        fake_workspace.DockerContainerAdapter = unittest.mock.Mock()
        fake_workspace.inspect_registered = unittest.mock.Mock(return_value={'status': 'IDENTIFIED',
            'daemon_id': 'daemon-id', 'endpoint': 'unix:///run/docker.sock', 'container_ids': ['a' * 64, 'b' * 64]})
        fake_evidence = types.ModuleType('src.service_evidence')
        fake_evidence.DockerServiceAdapter = unittest.mock.Mock()
        fake_evidence.inspect_services = unittest.mock.Mock()
        fake_lifecycle = types.ModuleType('src.lifecycle')
        fake_lifecycle.run_lifecycle = unittest.mock.Mock(return_value={'status': 'PARTIAL', 'changed': ['a' * 64]})
        modules = {'src': types.ModuleType('src'), 'src.workspace': fake_workspace,
                   'src.service_evidence': fake_evidence, 'src.lifecycle': fake_lifecycle}
        with patch.dict('sys.modules', modules), patch.object(devps.sys, 'argv', args):
            self.assertEqual(devps.main(), devps.BLOCKED)
        fake_lifecycle.run_lifecycle.assert_called_once()
        self.assertTrue(fake_lifecycle.run_lifecycle.call_args.kwargs['authorized'])
        self.assertEqual(fake_lifecycle.run_lifecycle.call_args.kwargs['service'], 'workspace')
        fake_lifecycle.run_lifecycle.reset_mock()
        args[5] = 'odoo'
        with patch.dict('sys.modules', modules), patch.object(devps.sys, 'argv', args):
            self.assertEqual(devps.main(), devps.BLOCKED)
        self.assertEqual(fake_lifecycle.run_lifecycle.call_args.kwargs['service'], 'odoo')

    def test_setup_preview_does_not_run_host_mutation(self):
        with patch.object(devps, 'doctor', return_value={
            'supported_os': True, 'docker': True, 'compose': True, 'daemon': True
        }), patch.object(devps.sys, 'argv', ['devps-cli', 'setup', '--preview']), \
             patch.object(devps.subprocess, 'run') as run, \
             patch.object(devps.setup_support, 'inspect_host', return_value={'checks': {}}):
            self.assertEqual(devps.main(), devps.BLOCKED)
            run.assert_not_called()

    def test_setup_without_options_defaults_to_read_only_preview(self):
        with patch.object(devps, 'doctor', return_value={}), \
             patch.object(devps.sys, 'argv', ['devps-cli', 'setup']), \
             patch.object(devps.setup_support, 'inspect_host', return_value={'checks': {}}) as inspect, \
             patch.object(devps, 'prepare_state_dir') as prepare:
            self.assertEqual(devps.main(), devps.BLOCKED)
            inspect.assert_called_once_with(network=None)
            prepare.assert_not_called()

    def test_setup_preview_passes_selected_components_and_network(self):
        args = ['devps-cli', 'setup', '--preview', '--network', 'devps-example', '--proxy', '--ai']
        with patch.object(devps, 'doctor', return_value={}), \
             patch.object(devps.sys, 'argv', args), \
             patch.object(devps.setup_support, 'inspect_host', return_value={'checks': {}}) as inspect, \
             patch.object(devps.setup_support, 'plan_setup', return_value={'checks': {}, 'components': {}}) as plan:
            self.assertEqual(devps.main(), devps.BLOCKED)
            inspect.assert_called_once_with(network='devps-example')
            plan.assert_called_once_with({'checks': {}}, proxy=True, ai=True)

    def test_setup_preview_options_do_not_modify_host(self):
        with patch.object(devps.sys, 'argv', ['devps-cli', 'setup', '--init-state', '--proxy']), \
             patch.object(devps, 'prepare_state_dir') as prepare:
            self.assertEqual(devps.main(), devps.BLOCKED)
            prepare.assert_not_called()

    def test_setup_preview_does_not_ignore_explicit_daemon(self):
        with patch.object(devps.sys, 'argv', ['devps-cli', 'setup', '--preview',
                                               '--daemon-socket', 'unix:///run/docker.sock']), \
             patch.object(devps, 'doctor') as checks:
            self.assertEqual(devps.main(), devps.BLOCKED)
            checks.assert_not_called()

    def test_workspace_selection_persists_and_detects_changed_target(self):
        config = {'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
            'beta': {'path': '/srv/beta', 'database': 'beta_db'},
        }}
        self.config.write_text(json.dumps(config))
        result = self.run_cli('workspace', 'select', '--workspace', 'beta')
        self.assertEqual(result.returncode, 0, result.stderr)
        result = self.run_cli('workspace', 'status')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('beta_db', result.stdout)
        config['workspaces']['beta']['database'] = 'changed_db'
        self.config.write_text(json.dumps(config))
        result = self.run_cli('workspace', 'status')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertNotIn('changed_db', result.stdout)
        self.assertIn('BLOCKED', result.stderr)

    def test_workspace_select_rejects_missing_name_and_unsafe_state_dir(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
        }}))
        self.assertEqual(self.run_cli('workspace', 'select', '--workspace', 'missing').returncode, devps.BLOCKED)
        self.root.chmod(0o777)
        self.addCleanup(self.root.chmod, 0o700)
        self.assertEqual(self.run_cli('workspace', 'select', '--workspace', 'alpha').returncode, devps.BLOCKED)

    def test_state_symlink_is_not_used_for_selection(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
        }}))
        state_file = self.root / devps.selection_filename(str(self.config))
        state_file.symlink_to(self.root / 'missing')
        result = self.run_cli('workspace', 'status')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertNotIn('alpha_db', result.stdout)
        self.assertIn('BLOCKED', result.stderr)

    def test_missing_symlink_state_directory_does_not_fall_back(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
        }}))
        link = self.root / 'state-link'
        link.symlink_to(self.root / 'missing', target_is_directory=True)
        result = subprocess.run([str(CLI), '--config', str(self.config), '--state-dir', str(link),
                                 'workspace', 'status'], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertNotIn('alpha_db', result.stdout)

    def test_workspace_secret_is_private_and_never_overwrites(self):
        devps.create_workspace_secret(str(self.root), 'alpha', 'database_password', 'test-value')
        path = self.root / 'secrets' / 'alpha' / 'database_password'
        self.assertEqual(path.read_text(), 'test-value')
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
        with self.assertRaises(ValueError):
            devps.create_workspace_secret(str(self.root), 'alpha', 'database_password', 'new-value')
        self.assertEqual(path.read_text(), 'test-value')

    def test_workspace_secret_rejects_unsafe_names_and_git_location(self):
        with self.assertRaises(ValueError):
            devps.create_workspace_secret(str(self.root), '../other', 'token', 'test-value')
        (self.root / '.git').mkdir()
        with self.assertRaises(ValueError):
            devps.create_workspace_secret(str(self.root), 'alpha', 'token', 'test-value')

    def test_secret_create_refuses_noninteractive_input_without_writing(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
        }}))
        result = self.run_cli('secret', 'create', '--workspace', 'alpha', '--key', 'token')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('interactive terminal', result.stderr)
        self.assertFalse((self.root / 'secrets').exists())

    def test_secret_create_reads_terminal_without_echo(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
        }}))
        master, slave = pty.openpty()
        process = subprocess.Popen([str(CLI), '--config', str(self.config), '--state-dir', str(self.root),
                                    'secret', 'create', '--workspace', 'alpha', '--key', 'token'],
                                   stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        os.close(slave)
        output = b''
        try:
            ready, _, _ = select.select([master], [], [], 5)
            self.assertTrue(ready, 'secret prompt was not displayed')
            output += os.read(master, 4096)
            self.assertIn(b'Secret value:', output)
            os.write(master, b'only-test-secret\n')
            self.assertEqual(process.wait(timeout=5), 0)
            while select.select([master], [], [], 0)[0]:
                try:
                    output += os.read(master, 4096)
                except OSError:
                    break
            self.assertNotIn(b'only-test-secret', output)
            self.assertEqual((self.root / 'secrets' / 'alpha' / 'token').read_text(), 'only-test-secret')
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            os.close(master)

    def test_workspace_secret_rejects_existing_symlink_directory(self):
        (self.root / 'secrets').symlink_to(self.root / 'elsewhere', target_is_directory=True)
        with self.assertRaises(ValueError):
            devps.create_workspace_secret(str(self.root), 'alpha', 'token', 'test-value')
        self.assertFalse((self.root / 'elsewhere').exists())

    def test_workspace_secret_rejects_git_directory_nested_under_state(self):
        secrets_dir = self.root / 'secrets'
        secrets_dir.mkdir(mode=0o700)
        (secrets_dir / '.git').mkdir()
        with self.assertRaises(ValueError):
            devps.create_workspace_secret(str(self.root), 'alpha', 'token', 'test-value')
        self.assertFalse((secrets_dir / 'alpha' / 'token').exists())

    def test_workspace_secret_status_rejects_nested_git_directory(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
        }}))
        devps.create_workspace_secret(str(self.root), 'alpha', 'token', 'test-value')
        (self.root / 'secrets' / 'alpha' / '.git').mkdir()
        result = self.run_cli('secret', 'status', '--workspace', 'alpha', '--key', 'token')
        self.assertEqual(result.returncode, devps.BLOCKED)

    def test_workspace_secret_status_reports_presence_without_content(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
            'beta': {'path': '/srv/beta', 'database': 'beta_db'},
        }}))
        devps.create_workspace_secret(str(self.root), 'alpha', 'token', 'private-test-value')
        result = self.run_cli('secret', 'status', '--workspace', 'alpha', '--key', 'token')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('private-test-value', result.stdout + result.stderr)
        self.assertEqual(self.run_cli('secret', 'status', '--workspace', 'beta', '--key', 'token').returncode,
                         devps.BLOCKED)

    def test_workspace_secret_status_blocks_unsafe_permissions(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
        }}))
        devps.create_workspace_secret(str(self.root), 'alpha', 'token', 'private-test-value')
        (self.root / 'secrets' / 'alpha' / 'token').chmod(0o644)
        result = self.run_cli('secret', 'status', '--workspace', 'alpha', '--key', 'token')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertNotIn('private-test-value', result.stdout + result.stderr)

    def test_workspace_secret_status_blocks_empty_file(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
        }}))
        devps.create_workspace_secret(str(self.root), 'alpha', 'token', 'test-value')
        (self.root / 'secrets' / 'alpha' / 'token').write_text('')
        result = self.run_cli('secret', 'status', '--workspace', 'alpha', '--key', 'token')
        self.assertEqual(result.returncode, devps.BLOCKED)

    def test_secret_input_fallback_cannot_echo_or_create_file(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'secret', 'create', '--workspace', 'alpha', '--key', 'token']
        with patch.object(devps.sys, 'argv', args), patch.object(devps.sys.stdin, 'isatty', return_value=True), \
             patch.object(devps.sys.stderr, 'isatty', return_value=True), \
             patch.object(devps.getpass, 'getpass', side_effect=devps.getpass.GetPassWarning()):
            self.assertEqual(devps.main(), devps.BLOCKED)
        self.assertFalse((self.root / 'secrets').exists())

    def test_secret_check_rejects_hardlinks(self):
        secret = self.root / 'secret.env'
        secret.write_text('KEY=test-secret\n')
        secret.chmod(0o600)
        os.link(secret, self.root / 'another-link')
        result = self.run_cli('secret', 'check', str(secret))
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertNotIn('test-secret', result.stdout + result.stderr)

    def test_invalid_utf8_configuration_reports_blocked(self):
        self.config.write_bytes(b'\xff')
        result = self.run_cli('config', 'check')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('BLOCKED', result.stderr)
        self.assertNotIn('Traceback', result.stderr)

    def test_prepare_state_directory_is_private_and_idempotent(self):
        state = self.root / 'devps-state'
        devps.prepare_state_dir(str(state))
        self.assertTrue(state.is_dir())
        self.assertEqual(state.stat().st_mode & 0o777, 0o700)
        marker = state / 'marker'
        marker.write_text('preserve')
        devps.prepare_state_dir(str(state))
        self.assertEqual(marker.read_text(), 'preserve')

    def test_prepare_state_directory_rejects_symlinks_and_unsafe_existing_dir(self):
        unsafe = self.root / 'unsafe'
        unsafe.mkdir(mode=0o700)
        unsafe.chmod(0o755)
        with self.assertRaises(ValueError):
            devps.prepare_state_dir(str(unsafe))
        link = self.root / 'link-state'
        link.symlink_to(unsafe, target_is_directory=True)
        with self.assertRaises(ValueError):
            devps.prepare_state_dir(str(link))

    def test_setup_can_prepare_state_without_claiming_complete(self):
        state = self.root / 'state'
        with patch.object(devps, 'doctor', return_value={
            'supported_os': True, 'docker': True, 'compose': True, 'daemon': True
        }), patch.object(devps.sys, 'argv', ['devps-cli', '--state-dir', str(state), 'setup', '--init-state']):
            self.assertEqual(devps.main(), devps.BLOCKED)
        self.assertTrue(state.is_dir())
        self.assertEqual(state.stat().st_mode & 0o777, 0o700)

    def test_state_directory_rejects_control_characters(self):
        state = self.root / 'unsafe\npath'
        with self.assertRaises(ValueError):
            devps.prepare_state_dir(str(state))
        self.assertFalse(state.exists())

    def test_setup_does_not_prepare_state_on_unsupported_os(self):
        state = self.root / 'state'
        with patch.object(devps, 'doctor', return_value={
            'supported_os': False, 'docker': True, 'compose': True, 'daemon': True
        }), patch.object(devps.sys, 'argv', ['devps-cli', '--state-dir', str(state), 'setup', '--init-state']):
            self.assertEqual(devps.main(), devps.BLOCKED)
        self.assertFalse(state.exists())

    def test_restore_preview_inspects_backup_without_restoring(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': '/srv/alpha', 'database': 'alpha_db'},
        }}))
        backup = self.root / 'backup.zip'
        with zipfile.ZipFile(backup, 'w') as archive:
            archive.writestr('manifest.json', json.dumps({'version': '13.0'}))
            archive.writestr('dump.sql', 'test-dump')
            archive.writestr('filestore/ab/test', 'test-attachment')
        before = backup.read_bytes()
        result = self.run_cli('odoo', 'restore', '--workspace', 'alpha', '--source-file', str(backup), '--preview')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('alpha_db', result.stdout)
        self.assertIn('BLOCKED', result.stdout)
        self.assertNotIn('test-dump', result.stdout + result.stderr)
        self.assertEqual(backup.read_bytes(), before)
        result = self.run_cli('odoo', 'restore', '--workspace', 'alpha', '--source-file', str(backup),
                              '--preview', '--sealed-snapshot')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('sealed in-memory snapshot', result.stdout)
        self.assertNotIn('test-dump', result.stdout + result.stderr)
        self.assertEqual(backup.read_bytes(), before)

    def test_restore_preview_rejects_missing_target_without_reading_source(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {}}))
        result = self.run_cli('odoo', 'restore', '--workspace', 'missing', '--source-file', '/no/file', '--preview')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('workspace', result.stderr)

    def test_restore_staging_requires_explicit_confirmation_before_reading_backup(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('odoo', 'restore', '--workspace', 'alpha', '--source-file', '/not-read', '--stage')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('authorization', result.stderr.lower())
        self.assertFalse(list(self.root.glob('restore-*')))

    def test_restore_staging_routes_sealed_snapshot_into_private_state(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'odoo', 'restore', '--workspace', 'alpha', '--source-file', '/backup.zip', '--stage', '--confirm-stage']
        snapshot = io.BytesIO(b'synthetic')
        fake_restore = types.ModuleType('src.restore')
        fake_restore.sealed_snapshot = unittest.mock.Mock(return_value=snapshot)
        fake_restore.inspect_snapshot = unittest.mock.Mock()
        fake_restore.inspect_backup = unittest.mock.Mock()
        fake_stage = types.ModuleType('src.restore_stage')
        fake_stage.stage_snapshot = unittest.mock.Mock(return_value={'status': 'STAGED', 'stage': 'restore-test'})
        modules = {'src': types.ModuleType('src'), 'src.restore': fake_restore, 'src.restore_stage': fake_stage}
        with patch.dict('sys.modules', modules), patch.object(devps.sys, 'argv', args), \
             patch.object(devps, 'ensure_sensitive_state_outside_git') as secure:
            self.assertEqual(devps.main(), devps.BLOCKED)
        secure.assert_called_once_with(str(self.root))
        fake_restore.sealed_snapshot.assert_called_once_with('/backup.zip')
        self.assertIs(fake_stage.stage_snapshot.call_args.args[0], snapshot)
        self.assertTrue(fake_stage.stage_snapshot.call_args.kwargs['authorized'])
        self.assertEqual(fake_stage.stage_snapshot.call_args.kwargs['workspace'], 'alpha')
        self.assertEqual(fake_stage.stage_snapshot.call_args.kwargs['database'], 'alpha_db')
        self.assertTrue(snapshot.closed)

    def test_restore_stage_verification_checks_explicit_workspace_without_restoring(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        stage_name = 'restore-' + 'a' * 32
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'odoo', 'restore', '--workspace', 'alpha', '--verify-stage', stage_name]
        fake = types.ModuleType('src.restore_stage')
        fake.verify_stage = unittest.mock.Mock(return_value={'status': 'VERIFIED'})
        with patch.dict('sys.modules', {'src.restore_stage': fake}), patch.object(devps.sys, 'argv', args):
            self.assertEqual(devps.main(), devps.BLOCKED)
        self.assertEqual(fake.verify_stage.call_args.args[1:], (stage_name, 'alpha', 'alpha_db'))

    def test_restore_stage_verification_rejects_unrelated_source_options(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('odoo', 'restore', '--workspace', 'alpha', '--verify-stage',
                              'restore-' + 'a' * 32, '--source-file', '/do-not-read')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('stage verification', result.stderr.lower())

    def test_restore_stage_and_verification_end_to_end_with_synthetic_backup(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        backup = self.root / 'backup.zip'
        with zipfile.ZipFile(backup, 'w') as archive:
            archive.writestr('manifest.json', json.dumps({'version': '13.0'}))
            archive.writestr('dump.sql', 'synthetic dump')
            archive.writestr('filestore/ab/file', 'synthetic file')
        result = self.run_cli('odoo', 'restore', '--workspace', 'alpha', '--source-file', str(backup),
                              '--stage', '--confirm-stage')
        self.assertEqual(result.returncode, devps.BLOCKED)
        stage_name = next(json.loads(line)['stage'] for line in result.stdout.splitlines()
                          if line.startswith('{') and json.loads(line).get('status') == 'STAGED')
        result = self.run_cli('odoo', 'restore', '--workspace', 'alpha', '--verify-stage', stage_name)
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('"status": "VERIFIED"', result.stdout)
        (self.root / stage_name / 'dump.sql').write_text('altered dump')
        result = self.run_cli('odoo', 'restore', '--workspace', 'alpha', '--verify-stage', stage_name)
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('"status": "BLOCKED"', result.stdout)

    def test_restore_rejects_unbounded_or_unrelated_snapshot_limits(self):
        for args in [('odoo', 'restore', '--preview', '--source-file', '/backup', '--max-backup-mib', '2049'),
                     ('odoo', 'restore', '--preview', '--source-file', '/backup', '--max-backup-mib', '0'),
                     ('odoo', 'test', '--preview', '--max-backup-mib', '256')]:
            result = self.run_cli(*args)
            self.assertEqual(result.returncode, devps.BLOCKED)
            self.assertIn('backup size limit', result.stderr)

    def test_restore_ssh_preview_requires_trust_and_inspects_snapshot(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), 'odoo', 'restore', '--preview',
                '--workspace', 'alpha', '--source-host', 'example.test', '--source-user', 'odoo',
                '--source-path', '/backups/db.zip', '--known-hosts', '/secure/known_hosts']
        fake_ssh = types.ModuleType('src.ssh_backup')
        snapshot = io.BytesIO(b'test-only-content')
        fake_ssh.fetch_backup = unittest.mock.Mock(return_value=(snapshot, {'status': 'BLOCKED'}))
        fake_ssh.validate_target = unittest.mock.Mock()
        fake_restore = types.ModuleType('src.restore')
        fake_restore.inspect_backup = unittest.mock.Mock()
        fake_restore.inspect_snapshot = unittest.mock.Mock(return_value={'status': 'BLOCKED'})
        fake_restore.sealed_snapshot = unittest.mock.Mock()
        modules = {'src': types.ModuleType('src'), 'src.ssh_backup': fake_ssh, 'src.restore': fake_restore}
        with patch.dict('sys.modules', modules), patch.object(devps.sys, 'argv', args):
            self.assertEqual(devps.main(), devps.BLOCKED)
        fake_ssh.fetch_backup.assert_not_called()
        with patch.dict('sys.modules', modules), patch.object(devps.sys, 'argv', args + ['--trust-source']):
            self.assertEqual(devps.main(), devps.BLOCKED)
        fake_ssh.fetch_backup.assert_called_once_with(host='example.test', user='odoo',
            remote_path='/backups/db.zip', known_hosts='/secure/known_hosts', trusted_source=True, port=22)
        fake_restore.inspect_snapshot.assert_called_once_with(snapshot)
        self.assertTrue(snapshot.closed)

    def test_restore_rejects_test_options_before_accessing_source(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('odoo', 'restore', '--workspace', 'alpha', '--source-file', '/no/file',
                              '--preview', '--test-tags', '/sample:Example.test_one')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('test options do not apply', result.stderr)

    def test_test_preview_rejects_backup_options(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('odoo', 'test', '--workspace', 'alpha', '--module', 'sample',
                              '--source-file', '/no/file', '--preview')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('backup source options do not apply', result.stderr)

    def test_restore_does_not_print_invalid_source_host(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        invalid = 'user:synthetic_secret@host'
        result = self.run_cli('odoo', 'restore', '--workspace', 'alpha', '--preview',
            '--source-host', invalid, '--source-user', 'odoo', '--source-path', '/backups/db.zip',
            '--known-hosts', '/secure/known_hosts', '--trust-source')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertNotIn(invalid, result.stdout + result.stderr)

    def test_test_preview_shows_scope_and_blocks_unverified_file_selector(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        script = self.root / '.agents/skills/odoo-testcontainers/scripts/run_test.py'
        script.parent.mkdir(parents=True)
        script.write_text('# fixture\n')
        addon = self.root / 'sample'
        addon.mkdir()
        (addon / '__manifest__.py').write_text("{'name': 'Sample', 'installable': True}")
        result = self.run_cli('odoo', 'test', '--workspace', 'alpha', '--module', 'sample',
                              '--test-tags', '/sample:Example.test_one', '--preview')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('/sample:Example.test_one', result.stdout)
        self.assertIn('isolated Testcontainers database', result.stdout)
        self.assertIn('preview only', result.stdout)
        result = self.run_cli('odoo', 'test', '--workspace', 'alpha', '--module', 'sample',
                              '--test-file', 'tests/test_sample.py', '--preview')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('File selection cannot be proven', result.stdout)

    def test_test_preview_rejects_a_missing_addon(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('odoo', 'test', '--workspace', 'alpha', '--module', 'missing', '--preview')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('addon', result.stderr.lower())

    def test_test_execution_requires_explicit_trust_and_daemon_identity(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('odoo', 'test', '--workspace', 'alpha', '--module', 'sample')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('trust', result.stderr.lower())

    def test_test_execution_routes_explicit_scope_and_keeps_result_provisional(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'odoo', 'test', '--workspace', 'alpha', '--module', 'sample',
                '--test-tags', '/sample:Case.test_one', '--daemon-socket', 'unix:///run/docker.sock',
                '--daemon-id', 'daemon-id', '--trust-daemon', '--trust-code', '--confirm-workspace', 'alpha']
        addon = types.ModuleType('src.addon')
        addon.inspect_addon = unittest.mock.Mock(return_value={'name': 'sample'})
        runner = types.ModuleType('src.test_runner')
        runner.plan_test = unittest.mock.Mock(return_value={'status': 'ready'})
        runner.execute_test = unittest.mock.Mock(return_value={'verdict': 'PROVISIONAL', 'actual_result': 'UNKNOWN_ERROR'})
        with patch.dict('sys.modules', {'src.addon': addon, 'src.test_runner': runner}), \
             patch.object(devps.sys, 'argv', args):
            self.assertEqual(devps.main(), devps.BLOCKED)
        runner.plan_test.assert_called_once_with(str(self.root), 'sample', 'integration', '/sample:Case.test_one', None)
        runner.execute_test.assert_called_once_with({'status': 'ready'}, 'unix:///run/docker.sock', 'daemon-id',
                                                    trusted_code=True, trusted_daemon=True)

    def test_test_execution_rejects_unverified_file_before_invoking_runner(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'odoo', 'test', '--workspace', 'alpha', '--module', 'sample', '--test-file', 'tests/test_x.py',
                '--daemon-socket', 'unix:///run/docker.sock', '--daemon-id', 'daemon-id',
                '--trust-daemon', '--trust-code', '--confirm-workspace', 'alpha']
        addon = types.ModuleType('src.addon')
        addon.inspect_addon = unittest.mock.Mock(return_value={'name': 'sample'})
        runner = types.ModuleType('src.test_runner')
        runner.plan_test = unittest.mock.Mock(return_value={'status': 'blocked', 'reason': 'file unverified'})
        runner.execute_test = unittest.mock.Mock()
        with patch.dict('sys.modules', {'src.addon': addon, 'src.test_runner': runner}), \
             patch.object(devps.sys, 'argv', args):
            self.assertEqual(devps.main(), devps.BLOCKED)
        runner.execute_test.assert_not_called()

    def test_addon_preview_inspects_selected_workspace_without_installing(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        addon = self.root / 'sample'
        addon.mkdir()
        (addon / '__manifest__.py').write_text("{'name': 'Sample', 'installable': True}")
        result = self.run_cli('odoo', 'install', '--workspace', 'alpha', '--module', 'sample', '--preview')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('sample', result.stdout)
        self.assertIn('alpha_db', result.stdout)
        self.assertIn('not performed', result.stdout)

    def test_addon_preview_rejects_missing_addon_and_unrelated_options(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('odoo', 'install', '--workspace', 'alpha', '--module', 'missing', '--preview')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('addon', result.stderr.lower())
        result = self.run_cli('odoo', 'update', '--workspace', 'alpha', '--module', 'missing',
                              '--preview', '--source-file', '/other')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('options do not apply', result.stderr)

    def test_addon_install_requires_explicit_trust_and_confirmation(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('odoo', 'install', '--workspace', 'alpha', '--module', 'sample',
                              '--daemon-socket', 'unix:///run/docker.sock', '--evidence-file', '/not-read')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('trust', result.stderr.lower())

    def test_debug_requires_explicit_trust_and_confirmation(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('odoo', 'debug', '--workspace', 'alpha', '--daemon-socket', 'unix:///run/docker.sock')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('trust', result.stderr.lower())

    def test_debug_routes_bound_target_and_provisional_status(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'odoo', 'debug', '--workspace', 'alpha', '--daemon-socket', 'unix:///run/docker.sock',
                '--use-template', '--trust-daemon', '--trust-code', '--confirm-workspace', 'alpha', '--secret-key', 'db_env']
        ws = types.ModuleType('src.workspace')
        ws.DockerContainerAdapter = unittest.mock.Mock()
        ws.DockerContainerAdapter.return_value.endpoint = 'unix:///run/docker.sock'
        ws.inspect_registered = unittest.mock.Mock(return_value={'status': 'IDENTIFIED', 'daemon_id': 'daemon-id',
                                                                  'container_ids': ['a' * 64, 'b' * 64]})
        evidence = types.ModuleType('src.service_evidence')
        evidence.DockerServiceAdapter = unittest.mock.Mock()
        evidence.inspect_services = unittest.mock.Mock()
        lifecycle = types.ModuleType('src.lifecycle')
        lifecycle.verify_binding = unittest.mock.Mock()
        debug = types.ModuleType('src.odoo_debug')
        debug.run_debug = unittest.mock.Mock(return_value={'status': 'PROVISIONAL'})
        template = types.ModuleType('src.workspace_template')
        template._check_secret_env = unittest.mock.Mock()
        modules = {'src.workspace': ws, 'src.service_evidence': evidence, 'src.lifecycle': lifecycle,
                   'src.odoo_debug': debug, 'src.workspace_template': template}
        with patch.dict('sys.modules', modules), patch.object(devps.sys, 'argv', args), \
             patch.object(devps, 'load_expected_target', return_value={}), \
             patch.object(devps.sys.stdin, 'isatty', return_value=True), \
             patch.object(devps.sys.stdout, 'isatty', return_value=True):
            self.assertEqual(devps.main(), devps.BLOCKED)
        self.assertTrue(debug.run_debug.call_args.kwargs['authorized'])
        self.assertTrue(debug.run_debug.call_args.kwargs['trusted_code'])

    def test_debug_tunnel_requires_trust_and_explicit_target(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('odoo', 'debug-forward', '--workspace', 'alpha')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('trust', result.stderr.lower())

    def test_debug_tunnel_passes_confirmed_target_to_loopback_bridge(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'odoo', 'debug-forward', '--workspace', 'alpha', '--daemon-socket', 'unix:///run/docker.sock',
                '--evidence-file', '/not-read', '--trust-daemon', '--trust-code', '--confirm-workspace', 'alpha',
                '--debug-port', '5678', '--local-port', '15678']
        ws = types.ModuleType('src.workspace')
        ws.DockerContainerAdapter = unittest.mock.Mock()
        ws.DockerContainerAdapter.return_value.endpoint = 'unix:///run/docker.sock'
        ws.inspect_registered = unittest.mock.Mock(return_value={'status': 'IDENTIFIED', 'daemon_id': 'daemon-id',
                                                                  'container_ids': ['a' * 64, 'b' * 64]})
        evidence = types.ModuleType('src.service_evidence')
        evidence.DockerServiceAdapter = unittest.mock.Mock()
        evidence.inspect_services = unittest.mock.Mock()
        lifecycle = types.ModuleType('src.lifecycle')
        lifecycle.verify_binding = unittest.mock.Mock()
        tunnel = types.ModuleType('src.debug_tunnel')
        tunnel.serve_tunnel = unittest.mock.Mock(return_value={'status': 'PARTIAL'})
        modules = {'src.workspace': ws, 'src.service_evidence': evidence, 'src.lifecycle': lifecycle,
                   'src.debug_tunnel': tunnel}
        with patch.dict('sys.modules', modules), patch.object(devps.sys, 'argv', args), \
             patch.object(devps, 'load_expected_target', return_value={}):
            self.assertEqual(devps.main(), devps.BLOCKED)
        self.assertEqual(tunnel.serve_tunnel.call_args.args[2:], (5678, 15678))
        self.assertTrue(tunnel.serve_tunnel.call_args.kwargs['authorized'])

    def test_addon_install_routes_to_bound_operation_and_preserves_provisional(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        evidence = self.root / 'expected.json'
        evidence.write_text('{}')
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'odoo', 'install', '--workspace', 'alpha', '--module', 'sample',
                '--daemon-socket', 'unix:///run/docker.sock', '--evidence-file', str(evidence),
                '--trust-daemon', '--trust-code', '--confirm-workspace', 'alpha', '--secret-key', 'db_env']
        ws = types.ModuleType('src.workspace')
        ws.DockerContainerAdapter = unittest.mock.Mock()
        ws.DockerContainerAdapter.return_value.endpoint = 'unix:///run/docker.sock'
        ws.inspect_registered = unittest.mock.Mock(return_value={'status': 'IDENTIFIED',
            'daemon_id': 'daemon-id', 'endpoint': 'unix:///run/docker.sock', 'container_ids': ['a' * 64, 'b' * 64]})
        evidence_module = types.ModuleType('src.service_evidence')
        evidence_module.DockerServiceAdapter = unittest.mock.Mock()
        evidence_module.inspect_services = unittest.mock.Mock()
        lifecycle_module = types.ModuleType('src.lifecycle')
        lifecycle_module.verify_binding = unittest.mock.Mock()
        addon_module = types.ModuleType('src.addon')
        addon_module.inspect_addon = unittest.mock.Mock()
        op_module = types.ModuleType('src.addon_operation')
        op_module.run_addon_operation = unittest.mock.Mock(return_value={'status': 'PROVISIONAL'})
        template_module = types.ModuleType('src.workspace_template')
        template_module._check_secret_env = unittest.mock.Mock()
        modules = {'src': types.ModuleType('src'), 'src.workspace': ws, 'src.service_evidence': evidence_module,
                   'src.lifecycle': lifecycle_module, 'src.addon': addon_module,
                   'src.addon_operation': op_module, 'src.workspace_template': template_module}
        with patch.dict('sys.modules', modules), patch.object(devps.sys, 'argv', args):
            self.assertEqual(devps.main(), devps.BLOCKED)
        op_module.run_addon_operation.assert_called_once()
        self.assertTrue(op_module.run_addon_operation.call_args.kwargs['trusted_code'])

    def test_shell_rejects_noninteractive_session_before_docker_access(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('odoo', 'shell', '--workspace', 'alpha', '--daemon-socket', 'unix:///run/docker.sock',
                              '--evidence-file', '/not-read', '--secret-key', 'db_env', '--trust-daemon', '--trust-code',
                              '--confirm-workspace', 'alpha')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('interactive terminal', result.stderr.lower())

    def test_database_init_requires_matching_database_confirmation(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('odoo', 'init', '--workspace', 'alpha', '--daemon-socket', 'unix:///run/docker.sock',
            '--evidence-file', '/not-read', '--secret-key', 'db_env', '--trust-daemon', '--trust-code',
            '--confirm-workspace', 'alpha', '--confirm-database', 'other_db')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('confirmation', result.stderr.lower())

    def test_init_requires_confirmation_before_any_registration(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'init', '--workspace', 'alpha', '--daemon-socket', 'unix:///run/docker.sock',
                '--daemon-id', 'daemon-id', '--container-id', 'a' * 64, '--trust-daemon']
        fake = types.ModuleType('src.workspace')
        fake.DockerContainerAdapter = unittest.mock.Mock()
        fake.register_workspace = unittest.mock.Mock()
        with patch.object(devps.sys, 'argv', args), patch.dict('sys.modules', {'src.workspace': fake}):
            self.assertEqual(devps.main(), devps.BLOCKED)
        fake.DockerContainerAdapter.assert_not_called()
        fake.register_workspace.assert_not_called()

    def test_workspace_creation_requires_explicit_trust_and_confirmation(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        result = self.run_cli('init', '--create', '--workspace', 'alpha', '--secret-key', 'db_env',
                              '--daemon-socket', 'unix:///run/docker.sock', '--daemon-id', 'daemon-id')
        self.assertEqual(result.returncode, devps.BLOCKED)
        self.assertIn('trusted code and daemon', result.stderr.lower())

    def test_workspace_creation_routes_saved_template_and_never_prints_secret(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'init', '--create', '--workspace', 'alpha', '--secret-key', 'db_env',
                '--daemon-socket', 'unix:///run/docker.sock', '--daemon-id', 'daemon-id',
                '--trust-daemon', '--trust-code', '--confirm-workspace', 'alpha']
        ws = types.ModuleType('src.workspace')
        ws.DockerContainerAdapter = unittest.mock.Mock()
        ws.DockerContainerAdapter.return_value.endpoint = 'unix:///run/docker.sock'
        ws.preflight_registration = unittest.mock.Mock(return_value=[1, 2])
        ws.register_workspace = unittest.mock.Mock()
        ws._directory_identity = unittest.mock.Mock(return_value=[1, 2])
        template = types.ModuleType('src.workspace_template')
        template.read_template = unittest.mock.Mock(return_value={'name': 'devps-alpha'})
        template._check_secret_env = unittest.mock.Mock(return_value='synthetic_password_123')
        provision = types.ModuleType('src.workspace_provision')
        provision.provision_workspace = unittest.mock.Mock(return_value={'status': 'CREATED'})
        evidence = types.ModuleType('src.template_evidence')
        evidence.build_expectations = unittest.mock.Mock()
        service = types.ModuleType('src.service_evidence')
        service.DockerServiceAdapter = unittest.mock.Mock()
        service.inspect_services = unittest.mock.Mock()
        modules = {'src.workspace': ws, 'src.workspace_template': template, 'src.workspace_provision': provision,
                   'src.template_evidence': evidence, 'src.service_evidence': service}
        output = io.StringIO()
        with patch.dict('sys.modules', modules), patch.object(devps.sys, 'argv', args), \
             patch.object(devps, 'read_os_release', return_value=('ubuntu', '22.04')), \
             patch.object(devps.sys, 'stdout', output):
            self.assertEqual(devps.main(), devps.BLOCKED)
        self.assertNotIn('synthetic_password_123', output.getvalue())
        self.assertTrue(provision.provision_workspace.call_args.kwargs['trusted_code'])

    def test_init_registers_explicit_target_without_claiming_readiness(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'init', '--workspace', 'alpha', '--daemon-socket', 'unix:///run/docker.sock',
                '--daemon-id', 'daemon-id', '--container-id', 'a' * 64, '--trust-daemon',
                '--confirm-workspace', 'alpha']
        fake = types.ModuleType('src.workspace')
        fake.DockerContainerAdapter = unittest.mock.Mock()
        fake.DockerContainerAdapter.return_value.endpoint = 'unix:///run/docker.sock'
        fake.register_workspace = unittest.mock.Mock()
        with patch.object(devps.sys, 'argv', args), patch.object(devps, 'read_os_release', return_value=('ubuntu', '24.04')), \
             patch.dict('sys.modules', {'src': types.ModuleType('src'), 'src.workspace': fake}):
            self.assertEqual(devps.main(), devps.BLOCKED)
        fake.register_workspace.assert_called_once_with(str(self.root), 'alpha',
            {'path': str(self.root), 'database': 'alpha_db'}, 'daemon-id', ['a' * 64],
            fake.DockerContainerAdapter.return_value, confirmed=True)

    def test_postgres_env_secret_is_created_without_exposing_password(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'secret', 'create', '--workspace', 'alpha', '--key', 'db_env', '--format', 'postgres-env']
        secret_value = 'synthetic_password_123'
        with patch.object(devps.sys, 'argv', args), patch.object(devps.sys.stdin, 'isatty', return_value=True), \
             patch.object(devps.sys.stderr, 'isatty', return_value=True), \
             patch.object(devps.getpass, 'getpass', return_value=secret_value), \
             patch.object(devps, 'create_workspace_secret') as create, \
             patch('sys.stdout', new_callable=io.StringIO) as output:
            self.assertEqual(devps.main(), 0)
        create.assert_called_once_with(str(self.root), 'alpha', 'db_env',
                                       'PASSWORD={0}\nPOSTGRES_PASSWORD={0}\n'.format(secret_value))
        self.assertNotIn(secret_value, output.getvalue())

    def test_init_template_writes_no_services_and_stays_blocked(self):
        self.config.write_text(json.dumps({'version': 1, 'workspaces': {
            'alpha': {'path': str(self.root), 'database': 'alpha_db'},
        }}))
        args = ['devps-cli', '--config', str(self.config), '--state-dir', str(self.root),
                'init', '--workspace', 'alpha', '--template', '--secret-key', 'db_env',
                '--odoo-image', 'odoo-image', '--postgres-image', 'postgres-image']
        fake = types.ModuleType('src.workspace_template')
        fake.build_template = unittest.mock.Mock(return_value={'fixture': True})
        fake.write_template = unittest.mock.Mock()
        with patch.object(devps.sys, 'argv', args), patch.object(devps, 'read_os_release', return_value=('ubuntu', '24.04')), \
             patch.dict('sys.modules', {'src': types.ModuleType('src'), 'src.workspace_template': fake}):
            self.assertEqual(devps.main(), devps.BLOCKED)
        fake.build_template.assert_called_once_with('alpha', str(self.root), 'alpha_db',
            str(self.root / 'secrets/alpha/db_env'), 'odoo-image', 'postgres-image')
        self.assertEqual(fake.write_template.call_args.args[1:], ('workspace-alpha.compose.json', {'fixture': True}))

    def test_setup_network_requires_explicit_trust_and_confirmation(self):
        args = ['devps-cli', '--state-dir', str(self.root), 'setup', '--apply-network', 'devps-test',
                '--daemon-socket', 'unix:///var/run/docker.sock', '--daemon-id', 'daemon-id']
        with patch.object(devps.sys, 'argv', args), patch.object(devps.setup_support, 'PinnedDocker') as adapter:
            self.assertEqual(devps.main(), devps.BLOCKED)
            adapter.assert_not_called()

    def test_setup_network_records_explicit_target_and_reports_partial_setup(self):
        args = ['devps-cli', '--state-dir', str(self.root), 'setup', '--apply-network', 'devps-test',
                '--daemon-socket', 'unix:///var/run/docker.sock', '--daemon-id', 'daemon-id',
                '--trust-daemon', '--confirm-network', 'devps-test']
        with patch.object(devps.sys, 'argv', args), patch.object(devps, 'read_os_release', return_value=('ubuntu', '24.04')), \
             patch.object(devps.setup_support, 'PinnedDocker') as adapter, \
             patch.object(devps.setup_support, 'create_workspace_network', return_value={
                 'status': 'created', 'resource_id': 'a' * 64, 'journal': 'network-test.json', 'detail': 'created'
             }) as create:
            self.assertEqual(devps.main(), devps.BLOCKED)
            self.assertTrue(create.call_args.kwargs['authorized'])
            self.assertTrue(create.call_args.kwargs['trusted_daemon'])
            adapter.assert_called_once_with('unix:///var/run/docker.sock')


if __name__ == '__main__':
    unittest.main()
