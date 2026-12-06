import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
import sys
from unittest import mock


SPEC = importlib.util.spec_from_file_location(
    'devps_workspace', Path(__file__).resolve().parents[1] / 'src' / 'workspace.py')
workspace = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(workspace)


class WorkspaceTargetTests(unittest.TestCase):
    def adapter(self):
        adapter = mock.Mock()
        adapter.endpoint = 'unix:///run/docker.sock'
        return adapter

    def test_database_readiness_uses_selected_container_and_no_password_argument(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        container = 'a' * 64
        with mock.patch.object(adapter, 'container_id', return_value=container), \
             mock.patch.object(adapter, '_docker', return_value=(0, 'accepting connections')) as run:
            self.assertTrue(adapter.database_ready(container))
        run.assert_called_once_with('exec', container, 'pg_isready', '-U', 'odoo', '-d', 'postgres')

    def test_database_readiness_rejects_changed_container(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        with mock.patch.object(adapter, 'container_id', return_value='b' * 64), \
             mock.patch.object(adapter, '_docker') as run:
            self.assertFalse(adapter.database_ready('a' * 64))
        run.assert_not_called()

    def test_image_resolution_requires_a_pinned_supported_reference(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        reference = 'odoo:13.0@sha256:' + 'b' * 64
        with mock.patch.object(adapter, '_docker', return_value=(0, 'sha256:' + 'c' * 64)) as run:
            self.assertEqual(adapter.image_id(reference), 'sha256:' + 'c' * 64)
        run.assert_called_once_with('image', 'inspect', '--format', '{{.Id}}', reference)
        with self.assertRaises(ValueError):
            adapter.image_id('odoo:latest')

    def test_module_state_uses_parameterized_psql_input(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        container = 'a' * 64
        with mock.patch.object(adapter, '_run', return_value=(0, 'installed\n')) as run:
            self.assertEqual(adapter.module_state(container, 'alpha_db', 'sample'),
                             {'available': True, 'state': 'installed'})
        args, kwargs = run.call_args
        self.assertIn('module=sample', args[0])
        self.assertIn(b":'module'", kwargs['input_data'])
        self.assertNotIn('sample', kwargs['input_data'].decode())

    def test_addon_execution_keeps_password_out_of_process_arguments(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        with mock.patch.object(workspace.subprocess, 'run', return_value=mock.Mock(returncode=0)) as run:
            self.assertTrue(adapter.invoke_odoo('b' * 64, 'alpha_db', 'sample', 'install', 'synthetic_password_123'))
        args, kwargs = run.call_args
        self.assertNotIn('synthetic_password_123', str(args))
        self.assertEqual(kwargs['env']['PGPASSWORD'], 'synthetic_password_123')
        self.assertEqual(kwargs['env']['ODOO_RC'], '/dev/null')
        self.assertEqual(args[0][args[0].index('-c') + 1], '/dev/null')
        self.assertEqual(kwargs['stdout'], workspace.subprocess.DEVNULL)
        self.assertEqual(kwargs['stderr'], workspace.subprocess.DEVNULL)
        self.assertIn('--data-dir=/var/lib/odoo', args[0])
        self.assertIn('--addons-path=/mnt/extra-addons,/usr/lib/python3/dist-packages/odoo/addons', args[0])

    def test_interactive_shell_keeps_password_out_of_arguments(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        with mock.patch.object(workspace.subprocess, 'run', return_value=mock.Mock(returncode=0)) as run:
            self.assertTrue(adapter.interactive_shell('b' * 64, 'alpha_db', 'synthetic_password_123'))
        args, kwargs = run.call_args
        self.assertNotIn('synthetic_password_123', str(args))
        self.assertIn('--tty', args[0])
        self.assertIn('shell', args[0])
        self.assertEqual(kwargs['env']['PGPASSWORD'], 'synthetic_password_123')
        self.assertEqual(kwargs['env']['ODOO_RC'], '/dev/null')
        self.assertEqual(args[0][args[0].index('-c') + 1], '/dev/null')
        self.assertIn('--data-dir=/var/lib/odoo', args[0])

    def test_debugger_binds_loopback_and_keeps_password_out_of_arguments(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        with mock.patch.object(workspace.subprocess, 'run', return_value=mock.Mock(returncode=0)) as run:
            self.assertTrue(adapter.interactive_debug('b' * 64, 'alpha_db', 'synthetic_password_123'))
        args, kwargs = run.call_args
        self.assertNotIn('synthetic_password_123', str(args))
        self.assertEqual(kwargs['env']['PGPASSWORD'], 'synthetic_password_123')
        self.assertIn('127.0.0.1:5678', args[0])
        self.assertIn('--http-interface=127.0.0.1', args[0])
        self.assertIn('--max-cron-threads=0', args[0])
        self.assertEqual(args[0][args[0].index('-d') + 1], 'alpha_db')

    def test_database_link_requires_odoo_dns_to_match_selected_postgres(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        networks = '{"devps-alpha_default":{"IPAddress":"172.30.0.2","GlobalIPv6Address":""}}'
        with mock.patch.object(adapter, '_docker', side_effect=[(0, networks), (0, networks),
                                                                (0, '["172.30.0.2"]')]):
            self.assertTrue(adapter.database_link_matches('b' * 64, 'a' * 64))
        with mock.patch.object(adapter, '_docker', side_effect=[(0, networks), (0, networks),
                                                                (0, '["172.30.0.3"]')]):
            self.assertFalse(adapter.database_link_matches('b' * 64, 'a' * 64))

    def test_database_link_blocks_shared_or_malformed_networks(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        with mock.patch.object(adapter, '_docker', side_effect=[(0, '{}'), (0, '{}')]):
            self.assertFalse(adapter.database_link_matches('b' * 64, 'a' * 64))

    def test_database_creation_uses_psql_identifier_quoting_and_never_drops(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        with mock.patch.object(adapter, '_run', return_value=(0, '')) as run:
            self.assertTrue(adapter.create_database('a' * 64, 'alpha_db'))
        args, kwargs = run.call_args
        self.assertIn('database=alpha_db', args[0])
        self.assertIn(b'CREATE DATABASE %I', kwargs['input_data'])
        self.assertNotIn(b'DROP', kwargs['input_data'])

    def test_provision_container_uses_unnamed_volume_and_keeps_secret_out_of_arguments(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        original_env = dict(adapter._env)
        observed = []
        def docker(*args):
            observed.append((args, dict(adapter._env)))
            return 0, 'c' * 64
        with mock.patch.object(adapter, '_docker', side_effect=docker):
            self.assertEqual(adapter.create_volume(), 'c' * 64)
            self.assertEqual(adapter.create_database_container('alpha', 'a' * 64, 'b' * 64,
                'sha256:' + 'd' * 64, 'synthetic_password_123'), 'c' * 64)
        self.assertEqual(observed[0][0], ('volume', 'create'))
        self.assertNotIn('synthetic_password_123', str(observed[1][0]))
        self.assertEqual(observed[1][1]['POSTGRES_PASSWORD'], 'synthetic_password_123')
        self.assertEqual(adapter._env, original_env)
        self.assertIn('--pull', observed[1][0])
        self.assertIn('never', observed[1][0])

    def test_filestore_reservation_is_exclusive_and_uses_no_shell(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        with mock.patch.object(adapter, '_docker', return_value=(0, '')) as run:
            self.assertTrue(adapter.reserve_filestore('b' * 64, 'alpha_db'))
        args = run.call_args.args
        self.assertEqual(args[:3], ('exec', 'b' * 64, 'python3'))
        self.assertIn('os.mkdir', args[4])
        self.assertEqual(args[5], 'alpha_db')
        self.assertNotIn('rm ', args[4])

    def test_initialize_base_uses_password_environment_without_argument(self):
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
        with mock.patch.object(workspace.subprocess, 'run', return_value=mock.Mock(returncode=0)) as run:
            self.assertTrue(adapter.initialize_base('b' * 64, 'alpha_db', 'synthetic_password_123'))
        args, kwargs = run.call_args
        self.assertNotIn('synthetic_password_123', str(args))
        self.assertIn('--without-demo=all', args[0])
        self.assertEqual(kwargs['env']['PGPASSWORD'], 'synthetic_password_123')
        self.assertEqual(kwargs['env']['ODOO_RC'], '/dev/null')
        self.assertEqual(args[0][args[0].index('-c') + 1], '/dev/null')
    def test_target_from_config_reports_unverified_dependencies(self):
        with tempfile.TemporaryDirectory() as root:
            target = workspace.target_from_config('first', {'path': root, 'database': 'first_db'})
            self.assertEqual(target['name'], 'first')
            self.assertEqual(target['database'], 'first_db')
            self.assertEqual(target['path'], root)
            self.assertIsNone(target['daemon_id'])
            self.assertIsNone(target['compose_file'])
            self.assertIsNone(target['filestore'])

    def test_config_target_rejects_invalid_or_ambiguous_values(self):
        for name, data in [('../evil', {'path': '/tmp/w', 'database': 'db'}),
                           ('first', {'path': '/tmp/../tmp/w', 'database': 'db'}),
                           ('first', {'path': '/tmp/w', 'database': '-d db'}),
                           ('first', {'path': '/tmp/w', 'database': 'db', 'extra': 1})]:
            with self.subTest(name=name, data=data), self.assertRaises(ValueError):
                workspace.target_from_config(name, data)

    def test_check_conflicts_reports_overlap_and_database_collision(self):
        data = {'first': {'path': '/work/a', 'database': 'one'},
                'nested': {'path': '/work/a/nested', 'database': 'two'},
                'other': {'path': '/work/b', 'database': 'one'}}
        conflicts = workspace.find_conflicts(data)
        self.assertTrue(any('path' in item and 'nested' in item for item in conflicts))
        self.assertTrue(any('database' in item and 'other' in item for item in conflicts))

    def test_similar_prefix_does_not_count_as_nested_path(self):
        data = {'a': {'path': '/work/a', 'database': 'one'},
                'ab': {'path': '/work/ab', 'database': 'two'}}
        self.assertEqual(workspace.find_conflicts(data), [])

    def test_mutating_operations_do_not_use_unverified_target(self):
        target = workspace.target_from_config('first', {'path': '/tmp/a', 'database': 'db'})
        for operation in ('init', 'start', 'stop', 'remove'):
            with self.subTest(operation=operation):
                result = workspace.lifecycle(operation, target)
                self.assertEqual(result['status'], 'BLOCKED')
                self.assertIn('not verified', result['reason'])

    def test_invalid_operation_rejected(self):
        with self.assertRaises(ValueError):
            workspace.lifecycle('delete-everything', {})

    def test_explicit_selection_never_falls_back_to_another_workspace(self):
        data = {'first': {'path': '/work/a', 'database': 'first_db'},
                'second': {'path': '/work/b', 'database': 'second_db'}}
        self.assertEqual(workspace.select_target(data, 'second')['database'], 'second_db')
        for name in (None, 'missing'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                workspace.select_target(data, name)

    def test_probe_is_read_only_and_does_not_claim_ownership_or_readiness(self):
        target = workspace.target_from_config('first', {'path': '/work/a', 'database': 'db'})
        probe = mock.Mock()
        probe.daemon_id.return_value = 'daemon-1'
        result = workspace.inspect_target(target, probe)
        self.assertEqual(result['observed_daemon_id'], 'daemon-1')
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertIn('compose_file', result['missing_identities'])
        probe.assert_has_calls([mock.call.daemon_id()])

    def test_inspect_reports_directory_and_symlink_as_distinct_facts(self):
        with tempfile.TemporaryDirectory() as root:
            directory = Path(root) / 'code'
            directory.mkdir()
            alias = Path(root) / 'alias'
            alias.symlink_to(directory)
            probe = mock.Mock()
            probe.daemon_id.return_value = None
            target = workspace.target_from_config('first', {'path': str(alias), 'database': 'db'})
            result = workspace.inspect_target(target, probe)
            self.assertEqual(result['path_status'], 'symlink')
            self.assertEqual(result['status'], 'BLOCKED')
            self.assertIsNone(result['observed_daemon_id'])

    def test_inspect_reports_existing_regular_directory(self):
        with tempfile.TemporaryDirectory() as root:
            target = workspace.target_from_config('first', {'path': root, 'database': 'db'})
            probe = mock.Mock()
            probe.daemon_id.return_value = None
            self.assertEqual(workspace.inspect_target(target, probe)['path_status'], 'directory')

    def test_docker_probe_sanitizes_failure_and_checks_result(self):
        with mock.patch.object(workspace.subprocess, 'run') as run:
            run.return_value = mock.Mock(returncode=0, stdout='docker-id\n')
            self.assertEqual(workspace.DockerProbe().daemon_id(), 'docker-id')
            self.assertEqual(run.call_args.args[0], ['docker', 'info', '--format', '{{.ID}}'])
            run.return_value = mock.Mock(returncode=1, stdout='untrusted data')
            self.assertIsNone(workspace.DockerProbe().daemon_id())
            run.side_effect = OSError('secret daemon error')
            self.assertIsNone(workspace.DockerProbe().daemon_id())

    def test_explicit_container_operation_verifies_all_targets_before_start(self):
        ids = ['a' * 64, 'b' * 64]
        adapter = mock.Mock()
        adapter.daemon_id.return_value = 'daemon-one'
        adapter.container_id.side_effect = lambda container: container
        adapter.change_state.return_value = True
        result = workspace.operate_containers('start', 'daemon-one', ids, adapter)
        self.assertEqual(result['status'], 'OK')
        self.assertEqual(result['changed'], ids)
        self.assertEqual(adapter.change_state.call_args_list,
                         [mock.call('start', ids[0]), mock.call('start', ids[1])])

    def test_mismatch_blocks_all_containers_before_mutation(self):
        ids = ['a' * 64, 'b' * 64]
        adapter = mock.Mock()
        adapter.daemon_id.return_value = 'daemon-one'
        adapter.container_id.side_effect = [ids[0], 'c' * 64]
        result = workspace.operate_containers('stop', 'daemon-one', ids, adapter)
        self.assertEqual(result['status'], 'BLOCKED')
        adapter.change_state.assert_not_called()

    def test_partial_failure_is_reported_without_touching_other_containers(self):
        ids = ['a' * 64, 'b' * 64, 'c' * 64]
        adapter = mock.Mock()
        adapter.daemon_id.return_value = 'daemon-one'
        adapter.container_id.side_effect = lambda container: container
        adapter.change_state.side_effect = [True, False]
        result = workspace.operate_containers('start', 'daemon-one', ids, adapter)
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(result['changed'], [ids[0]])
        self.assertEqual(result['uncertain'], ids[1])
        self.assertEqual(result['not_attempted'], [ids[2]])
        self.assertEqual(adapter.change_state.call_count, 2)

    def test_first_mutation_failure_is_always_uncertain(self):
        adapter = self.adapter()
        adapter.daemon_id.return_value = 'daemon-one'
        adapter.container_id.side_effect = lambda item: item
        adapter.change_state.return_value = False
        result = workspace.operate_containers('start', 'daemon-one', ['a' * 64], adapter)
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(result['uncertain'], 'a' * 64)

    def test_adapter_requires_explicit_socket_and_bounds_output_and_time(self):
        for endpoint in ('tcp://host:2375', 'unix://relative', 'unix:///tmp/../socket', ''):
            with self.subTest(endpoint=endpoint), self.assertRaises(ValueError):
                workspace.DockerContainerAdapter(endpoint)
        adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock', timeout=0.2, max_output=64)
        self.assertIsNone(adapter._run([sys.executable, '-c', 'print("x" * 1000)']))
        self.assertIsNone(adapter._run([sys.executable, '-c', 'import time; time.sleep(1)']))

    def test_adapter_pins_socket_and_sanitizes_docker_environment(self):
        with mock.patch.dict(os.environ, {'DOCKER_HOST': 'tcp://elsewhere', 'DOCKER_CONTEXT': 'elsewhere',
                                          'DOCKER_TLS_VERIFY': '1', 'DOCKER_CERT_PATH': '/secrets'}):
            adapter = workspace.DockerContainerAdapter('unix:///run/docker.sock')
            with mock.patch.object(adapter, '_run', return_value=(0, 'daemon-id')) as run:
                self.assertEqual(adapter.daemon_id(), 'daemon-id')
                self.assertEqual(run.call_args.args[0][:3], ['docker', '--host', 'unix:///run/docker.sock'])
            for key in ('DOCKER_HOST', 'DOCKER_CONTEXT', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH'):
                self.assertNotIn(key, adapter._env)

    def test_daemon_mismatch_and_invalid_ids_block_without_inspection(self):
        adapter = mock.Mock()
        adapter.daemon_id.return_value = 'different'
        result = workspace.operate_containers('stop', 'expected', ['a' * 64], adapter)
        self.assertEqual(result['status'], 'BLOCKED')
        adapter.container_id.assert_not_called()
        with self.assertRaises(ValueError):
            workspace.operate_containers('stop', 'expected', ['short-id'], adapter)
        adapter.change_state.assert_not_called()

    def test_daemon_change_between_containers_stops_with_partial_result(self):
        ids = ['a' * 64, 'b' * 64]
        adapter = mock.Mock()
        adapter.daemon_id.side_effect = ['expected', 'expected', 'other']
        adapter.container_id.side_effect = lambda item: item
        adapter.change_state.return_value = True
        result = workspace.operate_containers('stop', 'expected', ids, adapter)
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(result['changed'], [ids[0]])
        adapter.change_state.assert_called_once_with('stop', ids[0])

    def test_duplicate_ids_and_unsupported_operations_are_rejected(self):
        adapter = mock.Mock()
        with self.assertRaises(ValueError):
            workspace.operate_containers('stop', 'expected', ['a' * 64] * 2, adapter)
        with self.assertRaises(ValueError):
            workspace.operate_containers('remove', 'expected', ['a' * 64], adapter)
        adapter.assert_not_called()

    def test_register_and_operate_explicit_existing_workspace(self):
        with tempfile.TemporaryDirectory() as root:
            state = Path(root) / 'state'
            code = Path(root) / 'code'
            state.mkdir(mode=0o700)
            code.mkdir()
            settings = {'path': str(code), 'database': 'db'}
            ids = ['a' * 64, 'b' * 64]
            adapter = self.adapter()
            adapter.daemon_id.return_value = 'daemon-one'
            adapter.container_id.side_effect = lambda value: value
            adapter.change_state.return_value = True
            registration = workspace.register_workspace(str(state), 'first', settings,
                                                        'daemon-one', ids, adapter, confirmed=True)
            self.assertEqual(registration['container_ids'], ids)
            path = state / 'workspace-first.json'
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            status = workspace.inspect_registered(str(state), 'first', settings, adapter)
            self.assertEqual(status['container_ids'], ids)
            self.assertEqual(status['status'], 'IDENTIFIED')
            self.assertFalse(status['ready_verified'])
            result = workspace.operate_registered('start', str(state), 'first', settings, adapter)
            self.assertEqual(result['status'], 'OK')
            self.assertEqual(result['changed'], ids)

    def test_registration_requires_confirmation_and_preserves_existing_record(self):
        with tempfile.TemporaryDirectory() as root:
            state, code = Path(root) / 'state', Path(root) / 'code'
            state.mkdir(mode=0o700)
            code.mkdir()
            settings = {'path': str(code), 'database': 'db'}
            adapter = self.adapter()
            adapter.daemon_id.return_value = 'daemon-one'
            adapter.container_id.side_effect = lambda value: value
            with self.assertRaises(ValueError):
                workspace.register_workspace(str(state), 'first', settings,
                                             'daemon-one', ['a' * 64], adapter)
            adapter.daemon_id.assert_not_called()
            workspace.register_workspace(str(state), 'first', settings,
                                         'daemon-one', ['a' * 64], adapter, confirmed=True)
            saved = (state / 'workspace-first.json').read_bytes()
            with self.assertRaises(ValueError):
                workspace.register_workspace(str(state), 'first', settings,
                                             'daemon-one', ['b' * 64], adapter, confirmed=True)
            self.assertEqual((state / 'workspace-first.json').read_bytes(), saved)

    def test_preflight_and_registration_allow_template_and_preserve_created_resource_ids(self):
        with tempfile.TemporaryDirectory() as root:
            state, code = Path(root) / 'state', Path(root) / 'code'
            state.mkdir(mode=0o700)
            code.mkdir()
            (state / 'workspace-first.compose.json').write_text('{}')
            settings = {'path': str(code), 'database': 'db'}
            adapter = self.adapter()
            adapter.daemon_id.return_value = 'daemon-one'
            adapter.container_id.side_effect = lambda value: value
            resources = {'network': 'devps-first-012345abcdef_default', 'network_id': 'c' * 64,
                         'db_volume': 'd' * 64, 'filestore_volume': 'e' * 64}
            self.assertEqual(workspace.preflight_registration(str(state), 'first', settings, 'daemon-one'),
                             workspace._directory_identity(str(code)))
            workspace.register_workspace(str(state), 'first', settings, 'daemon-one', ['a' * 64, 'b' * 64],
                                         adapter, confirmed=True, resources=resources)
            status = workspace.inspect_registered(str(state), 'first', settings, adapter)
            self.assertEqual(status['resources'], resources)
            with self.assertRaises(ValueError):
                workspace.preflight_registration(str(state), 'first', settings, 'daemon-one')

    def test_changed_config_or_workspace_directory_blocks_operation(self):
        with tempfile.TemporaryDirectory() as root:
            state, code = Path(root) / 'state', Path(root) / 'code'
            state.mkdir(mode=0o700)
            code.mkdir()
            settings = {'path': str(code), 'database': 'db'}
            adapter = self.adapter()
            adapter.daemon_id.return_value = 'daemon-one'
            adapter.container_id.side_effect = lambda value: value
            workspace.register_workspace(str(state), 'first', settings,
                                         'daemon-one', ['a' * 64], adapter, confirmed=True)
            with self.assertRaises(ValueError):
                workspace.operate_registered('start', str(state), 'first',
                                             {'path': str(code), 'database': 'other'}, adapter)
            code.rename(Path(root) / 'original')
            code.mkdir()
            with self.assertRaises(ValueError):
                workspace.operate_registered('stop', str(state), 'first', settings, adapter)
            adapter.change_state.assert_not_called()

    def test_registered_status_daemon_mismatch_is_blocked(self):
        with tempfile.TemporaryDirectory() as root:
            state, code = Path(root) / 'state', Path(root) / 'code'
            state.mkdir(mode=0o700)
            code.mkdir()
            adapter = self.adapter()
            adapter.daemon_id.return_value = 'daemon-one'
            adapter.container_id.side_effect = lambda value: value
            settings = {'path': str(code), 'database': 'db'}
            workspace.register_workspace(str(state), 'first', settings, 'daemon-one',
                                         ['a' * 64], adapter, confirmed=True)
            adapter.daemon_id.return_value = 'different'
            result = workspace.inspect_registered(str(state), 'first', settings, adapter)
            self.assertEqual(result['status'], 'BLOCKED')
            self.assertFalse(result['ready_verified'])
            adapter.change_state.assert_not_called()

    def test_registration_rejects_untrusted_record_and_symlinked_code(self):
        with tempfile.TemporaryDirectory() as root:
            state, code = Path(root) / 'state', Path(root) / 'code'
            state.mkdir(mode=0o700)
            code.mkdir()
            alias = Path(root) / 'alias'
            alias.symlink_to(code)
            adapter = self.adapter()
            with self.assertRaises(ValueError):
                workspace.register_workspace(str(state), 'first', {'path': str(alias), 'database': 'db'},
                                             'daemon-one', ['a' * 64], adapter, confirmed=True)
            record = state / 'workspace-first.json'
            record.write_text(json.dumps({}), encoding='utf-8')
            os.chmod(record, 0o644)
            with self.assertRaises(ValueError):
                workspace.operate_registered('start', str(state), 'first',
                                             {'path': str(code), 'database': 'db'}, adapter)
            adapter.change_state.assert_not_called()

    def test_registration_blocks_cross_workspace_container_or_path_collisions(self):
        with tempfile.TemporaryDirectory() as root:
            state, code_a, code_b = Path(root) / 'state', Path(root) / 'a', Path(root) / 'b'
            state.mkdir(mode=0o700)
            code_a.mkdir()
            code_b.mkdir()
            adapter = self.adapter()
            adapter.daemon_id.return_value = 'daemon-one'
            adapter.container_id.side_effect = lambda value: value
            workspace.register_workspace(str(state), 'first', {'path': str(code_a), 'database': 'a'},
                                         'daemon-one', ['a' * 64], adapter, confirmed=True)
            with self.assertRaises(ValueError):
                workspace.register_workspace(str(state), 'second', {'path': str(code_b), 'database': 'b'},
                                             'daemon-one', ['a' * 64], adapter, confirmed=True)
            with self.assertRaises(ValueError):
                workspace.register_workspace(str(state), 'third', {'path': str(code_a), 'database': 'c'},
                                             'daemon-one', ['c' * 64], adapter, confirmed=True)
            workspace.register_workspace(str(state), 'second', {'path': str(code_b), 'database': 'b'},
                                         'daemon-one', ['b' * 64], adapter, confirmed=True)

    def test_registration_rejects_same_directory_identity_at_different_paths(self):
        with tempfile.TemporaryDirectory() as root:
            state, code_a, code_b = Path(root) / 'state', Path(root) / 'a', Path(root) / 'b'
            state.mkdir(mode=0o700)
            code_a.mkdir()
            code_b.mkdir()
            adapter = self.adapter()
            adapter.daemon_id.return_value = 'daemon-one'
            adapter.container_id.side_effect = lambda value: value
            with mock.patch.object(workspace, '_directory_identity', return_value=[123, 456]):
                workspace.register_workspace(str(state), 'first', {'path': str(code_a), 'database': 'a'},
                                             'daemon-one', ['a' * 64], adapter, confirmed=True)
                with self.assertRaisesRegex(ValueError, 'directory identity'):
                    workspace.register_workspace(str(state), 'second', {'path': str(code_b), 'database': 'b'},
                                                 'daemon-one', ['b' * 64], adapter, confirmed=True)

    def test_registered_socket_change_blocks_without_contacting_daemon(self):
        with tempfile.TemporaryDirectory() as root:
            state, code = Path(root) / 'state', Path(root) / 'code'
            state.mkdir(mode=0o700)
            code.mkdir()
            adapter = self.adapter()
            adapter.daemon_id.return_value = 'daemon-one'
            adapter.container_id.side_effect = lambda value: value
            settings = {'path': str(code), 'database': 'db'}
            record = workspace.register_workspace(str(state), 'first', settings, 'daemon-one',
                                                  ['a' * 64], adapter, confirmed=True)
            self.assertEqual(record['endpoint'], 'unix:///run/docker.sock')
            adapter.reset_mock()
            adapter.endpoint = 'unix:///tmp/other.sock'
            result = workspace.operate_registered('start', str(state), 'first', settings, adapter)
            self.assertEqual(result['status'], 'BLOCKED')
            adapter.daemon_id.assert_not_called()


if __name__ == '__main__':
    unittest.main()
