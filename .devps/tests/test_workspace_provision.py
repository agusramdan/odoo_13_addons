import importlib.util
import importlib
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

SPEC = importlib.util.spec_from_file_location('workspace_provision',
    Path(__file__).resolve().parents[1] / 'src' / 'workspace_provision.py')
provision = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(provision)


class ProvisionTest(unittest.TestCase):
    def setUp(self):
        self.adapter = Mock()
        self.adapter.daemon_id.return_value = 'daemon-id'
        self.adapter.image_id.side_effect = ['sha256:' + 'a' * 64, 'sha256:' + 'b' * 64]
        self.adapter.create_network.return_value = '1' * 64
        self.adapter.create_volume.side_effect = ['2' * 64, '3' * 64]
        self.adapter.create_database_container.return_value = '4' * 64
        self.adapter.create_odoo_container.return_value = '5' * 64
        self.journal = Mock()
        self.register = Mock()
        self.revalidate = Mock(return_value=True)
        self.verify_created = Mock(return_value=True)
        self.target = {'path': '/srv/alpha', 'database': 'alpha_db'}
        self.template = {'name': 'devps-alpha', 'services': {
            'db': {'image': 'postgres:10@sha256:' + 'b' * 64},
            'odoo': {'image': 'odoo:13.0@sha256:' + 'a' * 64}}}

    def run_provision(self, **kw):
        return provision.provision_workspace('alpha', self.target, self.template, 'synthetic_password_123',
            'daemon-id', self.adapter, self.journal, self.register, self.revalidate, self.verify_created, **kw)

    def test_creates_fresh_resources_and_registers_them_without_start_or_cleanup(self):
        result = self.run_provision(authorized=True, trusted_code=True, trusted_daemon=True)
        self.assertEqual(result['status'], 'CREATED')
        self.assertEqual(self.adapter.create_volume.call_count, 2)
        self.register.assert_called_once()
        self.assertEqual(self.register.call_args.args[0], ['4' * 64, '5' * 64])
        self.assertEqual(self.register.call_args.args[1]['db_volume'], '2' * 64)
        self.adapter.change_state.assert_not_called()
        self.adapter.remove.assert_not_called()
        self.assertEqual(self.journal.call_args_list[0].args[0]['phase'], 'preparing')

    def test_no_trust_or_target_change_prevents_mutation(self):
        self.assertEqual(self.run_provision(authorized=False, trusted_code=True, trusted_daemon=True)['status'], 'BLOCKED')
        self.adapter.create_network.assert_not_called()
        self.revalidate.return_value = False
        self.assertEqual(self.run_provision(authorized=True, trusted_code=True, trusted_daemon=True)['status'], 'BLOCKED')
        self.adapter.create_network.assert_not_called()

    def test_uncertain_creation_is_partial_and_retains_recorded_resources(self):
        self.adapter.create_volume.side_effect = ['2' * 64, None]
        result = self.run_provision(authorized=True, trusted_code=True, trusted_daemon=True)
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(result['resources']['db_volume'], '2' * 64)
        self.assertEqual(result['uncertain'], 'filestore_volume')
        self.register.assert_not_called()
        self.adapter.remove.assert_not_called()

    def test_journal_failure_prevents_mutation(self):
        self.journal.side_effect = OSError('disk')
        self.assertEqual(self.run_provision(authorized=True, trusted_code=True, trusted_daemon=True)['status'], 'BLOCKED')
        self.adapter.create_network.assert_not_called()

    def test_mismatched_created_resource_is_never_registered(self):
        self.verify_created.return_value = False
        result = self.run_provision(authorized=True, trusted_code=True, trusted_daemon=True)
        self.assertEqual(result['status'], 'PARTIAL')
        self.register.assert_not_called()

    def test_optional_start_is_journaled_and_reports_partial_on_failure(self):
        start = Mock(return_value={'status': 'PARTIAL'})
        result = self.run_provision(authorized=True, trusted_code=True, trusted_daemon=True, start_services=start)
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(result['uncertain'], 'service_start')
        self.register.assert_called_once()
        start.assert_called_once()
        self.adapter.remove.assert_not_called()

    def test_missing_trust_or_image_prevents_resource_creation(self):
        for options in (dict(authorized=True, trusted_code=False, trusted_daemon=True),
                        dict(authorized=True, trusted_code=True, trusted_daemon=False)):
            with self.subTest(options=options):
                self.assertEqual(self.run_provision(**options)['status'], 'BLOCKED')
        self.adapter.image_id.side_effect = [None, 'sha256:' + 'b' * 64]
        self.assertEqual(self.run_provision(authorized=True, trusted_code=True, trusted_daemon=True)['status'], 'BLOCKED')
        self.adapter.create_network.assert_not_called()
        self.journal.assert_not_called()

    def test_each_uncertain_creation_stops_following_steps_without_cleanup(self):
        cases = [('create_network', 'network_id'), ('create_database_container', 'db_container'),
                 ('create_odoo_container', 'odoo_container')]
        for operation, uncertain in cases:
            with self.subTest(operation=operation):
                self.setUp()
                getattr(self.adapter, operation).return_value = None
                result = self.run_provision(authorized=True, trusted_code=True, trusted_daemon=True)
                self.assertEqual(result['status'], 'PARTIAL')
                self.assertEqual(result['uncertain'], uncertain)
                self.register.assert_not_called()
                self.adapter.remove.assert_not_called()

    def test_daemon_change_during_creation_stops_before_next_mutation(self):
        self.adapter.daemon_id.side_effect = ['daemon-id', 'daemon-id', 'changed-daemon']
        result = self.run_provision(authorized=True, trusted_code=True, trusted_daemon=True)
        self.assertEqual(result['status'], 'PARTIAL')
        self.adapter.create_network.assert_called_once()
        self.adapter.create_volume.assert_not_called()
        self.register.assert_not_called()
        self.adapter.remove.assert_not_called()

    def test_registration_failure_is_uncertain_and_never_starts_services(self):
        self.register.side_effect = OSError('test-only-sensitive-detail')
        start = Mock()
        result = self.run_provision(authorized=True, trusted_code=True, trusted_daemon=True, start_services=start)
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(result['uncertain'], 'registration')
        self.assertNotIn('test-only-sensitive-detail', str(result))
        start.assert_not_called()
        self.adapter.remove.assert_not_called()

    def test_created_workspace_registers_and_starts_with_bound_resources(self):
        root = str(Path(__file__).resolve().parents[1])
        sys.path.insert(0, root)
        self.addCleanup(sys.path.remove, root)
        workspace = importlib.import_module('src.workspace')
        evidence = importlib.import_module('src.template_evidence')
        service = importlib.import_module('src.service_evidence')
        lifecycle = importlib.import_module('src.lifecycle')
        setup = importlib.import_module('src.setup')
        with tempfile.TemporaryDirectory() as tmp:
            state, code = Path(tmp) / 'state', Path(tmp) / 'code'
            state.mkdir(mode=0o700)
            code.mkdir()
            target = {'path': str(code), 'database': 'alpha_db'}
            adapter = self.adapter
            adapter.endpoint = 'unix:///run/docker.sock'
            adapter.image_id.side_effect = lambda ref: 'sha256:' + ('a' if ref.startswith('odoo:') else 'b') * 64
            adapter.container_id.side_effect = lambda value: value
            adapter.change_state.return_value = True
            adapter.database_ready.return_value = True
            observer = Mock(endpoint=adapter.endpoint)
            observer.daemon_id.return_value = 'daemon-id'
            expected_holder = {}
            def verify_created(ids, resources):
                db, odoo = ids
                project = 'devps-alpha'
                network = resources['network']
                def snapshot(cid):
                    role = 'db' if cid == db else 'odoo'
                    mounts = ([{'type': 'volume', 'source': resources['db_volume'],
                                'target': '/var/lib/postgresql/data', 'read_only': False}] if role == 'db' else [
                        {'type': 'volume', 'source': resources['filestore_volume'], 'target': '/var/lib/odoo', 'read_only': False},
                        {'type': 'bind', 'source': str(code), 'target': '/mnt/extra-addons', 'read_only': False}])
                    return {'id': cid, 'project': project, 'service': role, 'state': 'created',
                            'image_id': 'sha256:' + ('b' if role == 'db' else 'a') * 64,
                            'mounts': mounts, 'networks': [network], 'network_ids': {network: resources['network_id']}}
                observer.inspect_container.side_effect = snapshot
                registration = {'status': 'IDENTIFIED', 'endpoint': adapter.endpoint, 'daemon_id': 'daemon-id',
                                'container_ids': ids, 'resources': resources}
                expected = evidence.build_expectations('alpha', target, registration, self.template, adapter, observer)
                expected_holder['value'] = expected
                return service.inspect_services(expected, observer)['expected_metadata_matches']
            def register(ids, resources):
                workspace.register_workspace(str(state), 'alpha', target, 'daemon-id', ids, adapter,
                                             confirmed=True, resources=resources)
            def start():
                registration = workspace.inspect_registered(str(state), 'alpha', target, adapter)
                return lifecycle.run_lifecycle('start', 'alpha', target, registration, expected_holder['value'],
                    adapter, lambda item: service.inspect_services(item, observer), authorized=True)
            fd = os.open(state, os.O_RDONLY | os.O_DIRECTORY)
            try:
                journal = lambda record, replace: setup._journal_write(fd, 'provision-alpha.json', record, replace)
                result = provision.provision_workspace('alpha', target, self.template, 'synthetic_password_123',
                    'daemon-id', adapter, journal, register, lambda: True, verify_created, authorized=True,
                    trusted_code=True, trusted_daemon=True, start_services=start)
                self.assertEqual(result['status'], 'CREATED')
                self.assertEqual([call.args for call in adapter.change_state.call_args_list],
                                 [('start', '4' * 64), ('start', '5' * 64)])
                self.assertEqual(workspace.inspect_registered(str(state), 'alpha', target, adapter)['resources']['db_volume'],
                                 '2' * 64)
                self.assertNotIn('synthetic_password_123', (state / 'provision-alpha.json').read_text())
            finally:
                os.close(fd)


if __name__ == '__main__':
    unittest.main()
