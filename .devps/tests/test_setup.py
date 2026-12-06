import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock


MODULE = Path(__file__).resolve().parents[1] / 'src' / 'setup.py'
spec = importlib.util.spec_from_file_location('devps_setup', MODULE)
setup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup)


class FakeProbe:
    def __init__(self):
        self.os = ('ubuntu', '24.04')
        self.executables = {'docker', 'ssh', 'ufw'}
        self.commands = {
            ('docker', '--version'): (0, 'Docker version test'),
            ('docker', 'compose', 'version'): (0, 'Docker Compose test'),
            ('docker', 'info', '--format', '{{.ID}}'): (0, 'test-daemon-id'),
            ('docker', 'network', 'ls', '--format', '{{.Name}}'): (0, 'bridge\nhost\n'),
        }
        self.calls = []
        self.free = 10 * 1024**3

    def os_release(self):
        return self.os

    def exists(self, binary):
        return binary in self.executables

    def run(self, args, env=None):
        self.calls.append(tuple(args))
        self.last_env = env
        return self.commands.get(tuple(args), (1, 'untrusted diagnostic'))

    def disk_free(self, path):
        return self.free


class SetupChecks(unittest.TestCase):
    def test_probe_bounds_command_output(self):
        probe = setup.HostProbe()
        code, output = probe.run(['python3', '-c', 'print("x" * 70000)'])
        self.assertIsNone(code)
        self.assertEqual(output, '')

    def test_inspects_supported_host_and_keeps_existing_network_unmodified(self):
        probe = FakeProbe()
        report = setup.inspect_host(probe, network='bridge')
        self.assertEqual(report['checks']['os']['status'], 'ok')
        self.assertIn('24.04', report['checks']['os']['detail'])
        self.assertEqual(report['checks']['daemon']['status'], 'ok')
        self.assertIn('test-daemon-id', report['checks']['daemon']['detail'])
        self.assertEqual(report['checks']['network']['status'], 'blocked')
        self.assertTrue(all('create' not in c and 'rm' not in c for c in probe.calls))

    def test_daemon_failure_is_not_mistaken_for_docker_readiness(self):
        probe = FakeProbe()
        probe.commands[('docker', 'info', '--format', '{{.ID}}')] = (1, 'permission denied secret')
        report = setup.inspect_host(probe, network='devps-example')
        self.assertEqual(report['checks']['docker']['status'], 'ok')
        self.assertEqual(report['checks']['daemon']['status'], 'blocked')
        self.assertNotIn('permission denied secret', str(report))
        self.assertNotIn(('docker', 'network', 'ls', '--format', '{{.Name}}'), probe.calls)

    def test_untrusted_daemon_identifier_is_never_printed(self):
        probe = FakeProbe()
        probe.commands[('docker', 'info', '--format', '{{.ID}}')] = (0, 'fake-id\npassword=secret')
        report = setup.inspect_host(probe)
        self.assertEqual(report['checks']['daemon']['status'], 'blocked')
        self.assertNotIn('password', str(report))

    def test_missing_docker_and_unsupported_os_are_actionable(self):
        probe = FakeProbe()
        probe.os = ('debian', '12')
        probe.executables.remove('docker')
        report = setup.inspect_host(probe)
        self.assertEqual(report['checks']['os']['status'], 'blocked')
        self.assertEqual(report['checks']['docker']['status'], 'blocked')
        self.assertIn('install', report['checks']['docker']['detail'].lower())
        self.assertFalse(probe.calls)

    def test_new_network_and_optional_components_remain_blocked_or_skipped(self):
        report = setup.inspect_host(FakeProbe(), network='devps-example')
        self.assertEqual(report['checks']['network']['status'], 'info')
        plan = setup.plan_setup(report)
        self.assertEqual(plan['status'], 'blocked')
        self.assertEqual(plan['components']['proxy'], 'not selected')
        self.assertEqual(plan['components']['ai'], 'not selected')
        self.assertIn('not created', plan['components']['network'])

    def test_unselected_optional_services_and_host_settings_are_not_changed(self):
        probe = FakeProbe()
        report = setup.inspect_host(probe, network='devps-example')
        plan = setup.plan_setup(report, proxy=False, ai=False)
        self.assertEqual(plan['components']['proxy'], 'not selected')
        self.assertEqual(plan['components']['ai'], 'not selected')
        self.assertIn('ssh_firewall', plan['components'])
        self.assertEqual(plan['status'], 'blocked')
        self.assertTrue(all(call in {
            ('docker', '--version'), ('docker', 'compose', 'version'),
            ('docker', 'info', '--format', '{{.ID}}'),
            ('docker', 'network', 'ls', '--format', '{{.Name}}')
        } for call in probe.calls))

    def test_selected_optional_components_and_bad_network_are_explicit(self):
        with self.assertRaises(ValueError):
            setup.inspect_host(FakeProbe(), network='bad name')
        plan = setup.plan_setup(setup.inspect_host(FakeProbe()), proxy=True, ai=True)
        self.assertEqual(plan['components']['proxy'], 'blocked: configuration and conflict checks required')
        self.assertEqual(plan['components']['ai'], 'blocked: configuration and conflict checks required')

    def test_capacity_failure_and_unavailable_ssh_are_not_hidden(self):
        probe = FakeProbe()
        probe.free = None
        probe.executables.remove('ssh')
        report = setup.inspect_host(probe)
        self.assertEqual(report['checks']['capacity']['status'], 'blocked')
        self.assertEqual(report['checks']['ssh']['status'], 'blocked')
        self.assertEqual(report['checks']['firewall']['status'], 'info')


class NetworkAdapter:
    def __init__(self):
        self.ids = ['daemon-1'] * 4
        self.names = []
        self.created = []
        self.network_id = 'a' * 64
        self.verified = True

    def daemon_id(self):
        return self.ids.pop(0)

    def network_names(self):
        return self.names + self.created

    def create_network(self, name):
        self.created.append(name)
        return self.network_id

    def verify_network(self, network_id, name):
        return self.verified


class NetworkSetup(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.dir_fd = os.open(self.temporary.name, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(self.temporary.cleanup)
        self.addCleanup(os.close, self.dir_fd)

    def create(self, adapter, name='devps-test', expected='daemon-1', authorized=True, trusted=True):
        return setup.create_workspace_network(adapter, name, expected, authorized, trusted, self.dir_fd)

    def journals(self):
        return [json.loads(path.read_text()) for path in Path(self.temporary.name).glob('network-*.json')]

    def test_adapter_requires_local_normalized_socket(self):
        for endpoint in ['tcp://example.test:2375', 'unix:///tmp/../socket', 'unix:///tmp/socket\nsecret']:
            with self.assertRaises(ValueError):
                setup.PinnedDocker(endpoint)
        docker = setup.PinnedDocker('unix:///run/docker.sock')
        fake = FakeProbe()
        docker.probe = fake
        with mock.patch.dict(os.environ, {'DOCKER_TLS_VERIFY': '1', 'DOCKER_CERT_PATH': '/tmp/unused'}):
            docker.daemon_id()
        self.assertEqual(fake.calls[0], ('docker', '--host', 'unix:///run/docker.sock',
                                          'info', '--format', '{{.ID}}'))
        self.assertNotIn('DOCKER_CONTEXT', fake.last_env)
        self.assertNotIn('DOCKER_HOST', fake.last_env)
        self.assertNotIn('DOCKER_TLS_VERIFY', fake.last_env)
        self.assertNotIn('DOCKER_CERT_PATH', fake.last_env)

    def test_requires_authorization_and_trusted_explicit_daemon(self):
        adapter = NetworkAdapter()
        for authorized, trusted in [(False, True), (True, False)]:
            result = self.create(adapter, authorized=authorized, trusted=trusted)
            self.assertEqual(result['status'], 'blocked')
        self.assertEqual(adapter.created, [])
        self.assertEqual(len(adapter.ids), 4)

    def test_network_creation_uses_prechecked_daemon_and_returns_id(self):
        adapter = NetworkAdapter()
        result = self.create(adapter)
        self.assertEqual(result['status'], 'created')
        self.assertEqual(result['resource_id'], 'a' * 64)
        self.assertEqual(adapter.created, ['devps-test'])
        self.assertIn('not proof of ownership', result['detail'])
        self.assertEqual(self.journals()[0]['status'], 'created')

    def test_existing_network_and_changed_daemon_never_create(self):
        adapter = NetworkAdapter()
        adapter.names = ['devps-test']
        self.assertEqual(self.create(adapter)['status'], 'blocked')
        self.assertFalse(adapter.created)
        adapter = NetworkAdapter()
        adapter.ids[1] = 'another-daemon'
        self.assertEqual(self.create(adapter)['status'], 'blocked')
        self.assertFalse(adapter.created)
        self.assertFalse(self.journals())

    def test_failed_verification_reports_partial_without_cleanup(self):
        adapter = NetworkAdapter()
        adapter.verified = False
        result = self.create(adapter)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['resource_id'], 'a' * 64)
        self.assertEqual(adapter.created, ['devps-test'])
        self.assertEqual(self.journals()[0]['status'], 'partial')

    def test_daemon_change_after_journaling_prevents_creation(self):
        adapter = NetworkAdapter()
        adapter.ids[2] = 'different-daemon'
        result = self.create(adapter)
        self.assertEqual(result['status'], 'blocked')
        self.assertFalse(adapter.created)
        self.assertEqual(self.journals()[0]['status'], 'blocked')

    def test_name_collision_after_creation_reports_partial(self):
        adapter = NetworkAdapter()
        adapter.verify_network = lambda *_: (adapter.names.append('devps-test') or True)
        result = self.create(adapter)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['resource_id'], 'a' * 64)

    def test_failed_create_is_reported_uncertain_without_cleanup(self):
        adapter = NetworkAdapter()
        adapter.network_id = None
        result = self.create(adapter)
        self.assertEqual(result['status'], 'partial')
        self.assertIsNone(result['resource_id'])
        self.assertEqual(adapter.created, ['devps-test'])
        self.assertEqual(self.journals()[0]['status'], 'partial')

    def test_insecure_or_unavailable_journal_prevents_mutation(self):
        adapter = NetworkAdapter()
        os.chmod(self.temporary.name, 0o755)
        self.assertEqual(self.create(adapter)['status'], 'blocked')
        self.assertEqual(adapter.created, [])
        os.chmod(self.temporary.name, 0o700)
        adapter = NetworkAdapter()
        self.assertEqual(setup.create_workspace_network(adapter, 'devps-test', 'daemon-1', True, True, -1)['status'], 'blocked')
        self.assertEqual(adapter.created, [])

    def test_journal_exists_before_creation(self):
        adapter = NetworkAdapter()
        create = adapter.create_network
        def inspected(name):
            self.assertEqual(self.journals()[0]['status'], 'attempting')
            return create(name)
        adapter.create_network = inspected
        self.assertEqual(self.create(adapter)['status'], 'created')

    def test_failed_journal_update_keeps_attempt_and_reports_partial(self):
        original = setup._journal_write
        def fail_update(dir_fd, filename, record, replace=False):
            if replace:
                raise OSError('test-only failure')
            return original(dir_fd, filename, record, replace)
        adapter = NetworkAdapter()
        with mock.patch.object(setup, '_journal_write', side_effect=fail_update):
            result = self.create(adapter)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['resource_id'], 'a' * 64)
        self.assertEqual(self.journals()[0]['status'], 'attempting')


if __name__ == '__main__':
    unittest.main()
