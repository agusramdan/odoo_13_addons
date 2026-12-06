import copy
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock


SPEC = importlib.util.spec_from_file_location('lifecycle', Path(__file__).resolve().parents[1] / 'src' / 'lifecycle.py')
lifecycle = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lifecycle)
EVIDENCE_SPEC = importlib.util.spec_from_file_location('service_evidence',
    Path(__file__).resolve().parents[1] / 'src' / 'service_evidence.py')
service_evidence = importlib.util.module_from_spec(EVIDENCE_SPEC)
EVIDENCE_SPEC.loader.exec_module(service_evidence)


class WorkspaceLifecycleTest(unittest.TestCase):
    def setUp(self):
        self.db = 'a' * 64
        self.odoo = 'b' * 64
        self.target = {'path': '/srv/alpha', 'database': 'alpha_db'}
        self.registration = {'status': 'IDENTIFIED', 'endpoint': 'unix:///run/docker.sock',
                             'daemon_id': 'daemon-1', 'container_ids': [self.odoo, self.db]}
        self.expected = {'endpoint': 'unix:///run/docker.sock', 'daemon_id': 'daemon-1',
            'project': 'devps-alpha', 'database': 'alpha_db', 'services': [
                {'name': 'odoo', 'container_id': self.odoo, 'mounts': [
                    {'purpose': 'code', 'type': 'bind', 'source': '/srv/alpha', 'target': '/mnt/extra-addons', 'read_only': False},
                    {'purpose': 'filestore', 'type': 'volume', 'source': 'devps-alpha_filestore', 'target': '/var/lib/odoo', 'read_only': False}]},
                {'name': 'db', 'container_id': self.db, 'mounts': [
                    {'purpose': 'database', 'type': 'volume', 'source': 'devps-alpha_pgdata', 'target': '/var/lib/postgresql/data', 'read_only': False}]},
            ]}
        self.adapter = Mock(endpoint='unix:///run/docker.sock')
        self.adapter.daemon_id.return_value = 'daemon-1'
        self.adapter.container_id.side_effect = lambda item: item
        self.adapter.change_state.return_value = True
        self.adapter.database_ready.return_value = True
        self.inspector = Mock(return_value={'status': 'BLOCKED', 'expected_metadata_matches': True})

    def run_operation(self, operation='start', authorized=True):
        return lifecycle.run_lifecycle(operation, 'alpha', self.target, self.registration,
            self.expected, self.adapter, self.inspector, authorized=authorized)

    def test_start_checks_targets_then_starts_database_before_odoo(self):
        result = self.run_operation()
        self.assertEqual(result['status'], 'OK')
        self.assertEqual([c.args for c in self.adapter.change_state.call_args_list],
                         [('start', self.db), ('start', self.odoo)])
        self.adapter.database_ready.assert_called_once_with(self.db)
        self.assertFalse(result['readiness_verified'])

    def test_stop_reverses_service_order(self):
        result = self.run_operation('stop')
        self.assertEqual(result['status'], 'OK')
        self.assertEqual([c.args for c in self.adapter.change_state.call_args_list],
                         [('stop', self.odoo), ('stop', self.db)])
        self.adapter.database_ready.assert_not_called()

    def test_two_workspace_operations_use_only_the_selected_container_ids(self):
        alpha = self.run_operation()
        self.assertEqual(alpha['status'], 'OK')
        alpha_calls = [call.args[1] for call in self.adapter.change_state.call_args_list]
        self.adapter.reset_mock()
        bravo_db, bravo_odoo = 'c' * 64, 'd' * 64
        bravo_target = {'path': '/srv/bravo', 'database': 'bravo_db'}
        bravo_registration = dict(self.registration, container_ids=[bravo_odoo, bravo_db])
        bravo_expected = copy.deepcopy(self.expected)
        bravo_expected.update(project='devps-bravo', database='bravo_db')
        for service in bravo_expected['services']:
            service['container_id'] = bravo_db if service['name'] == 'db' else bravo_odoo
            for mount in service['mounts']:
                mount['source'] = mount['source'].replace('alpha', 'bravo')
        bravo = lifecycle.run_lifecycle('start', 'bravo', bravo_target, bravo_registration,
            bravo_expected, self.adapter, self.inspector, authorized=True)
        self.assertEqual(bravo['status'], 'OK')
        bravo_calls = [call.args[1] for call in self.adapter.change_state.call_args_list]
        self.assertEqual(alpha_calls, [self.db, self.odoo])
        self.assertEqual(bravo_calls, [bravo_db, bravo_odoo])
        self.assertTrue(set(alpha_calls).isdisjoint(bravo_calls))

    def test_odoo_only_start_checks_database_without_starting_it(self):
        result = lifecycle.run_lifecycle('start', 'alpha', self.target, self.registration,
            self.expected, self.adapter, self.inspector, authorized=True, service='odoo')
        self.assertEqual(result['status'], 'OK')
        self.adapter.database_ready.assert_called_once_with(self.db)
        self.adapter.change_state.assert_called_once_with('start', self.odoo)

    def test_odoo_only_start_blocks_when_database_unavailable(self):
        self.adapter.database_ready.return_value = False
        result = lifecycle.run_lifecycle('start', 'alpha', self.target, self.registration,
            self.expected, self.adapter, self.inspector, authorized=True, service='odoo')
        self.assertEqual(result['status'], 'BLOCKED')
        self.adapter.change_state.assert_not_called()

    def test_odoo_only_stop_leaves_database_untouched(self):
        result = lifecycle.run_lifecycle('stop', 'alpha', self.target, self.registration,
            self.expected, self.adapter, self.inspector, authorized=True, service='odoo')
        self.assertEqual(result['status'], 'OK')
        self.adapter.change_state.assert_called_once_with('stop', self.odoo)

    def test_missing_confirmation_or_service_mismatch_never_mutates(self):
        self.assertEqual(self.run_operation(authorized=False)['status'], 'BLOCKED')
        self.inspector.return_value = {'status': 'BLOCKED', 'expected_metadata_matches': False}
        self.assertEqual(self.run_operation()['status'], 'BLOCKED')
        self.adapter.change_state.assert_not_called()

    def test_mismatched_mount_role_or_database_blocks(self):
        for variant in ('role', 'database', 'container', 'filestore', 'postgres_volume'):
            with self.subTest(variant=variant):
                saved = copy.deepcopy(self.expected)
                if variant == 'role':
                    self.expected['services'][0]['mounts'][0]['source'] = '/srv/other'
                elif variant == 'database':
                    self.expected['database'] = 'different_db'
                elif variant == 'container':
                    self.expected['services'][1]['container_id'] = 'c' * 64
                elif variant == 'filestore':
                    self.expected['services'][0]['mounts'][1]['source'] = 'other_filestore'
                else:
                    self.expected['services'][1]['mounts'][0]['source'] = 'other_pgdata'
                self.assertEqual(self.run_operation()['status'], 'BLOCKED')
                self.expected = saved
        self.adapter.change_state.assert_not_called()

    def test_failed_database_readiness_is_partial_and_does_not_start_odoo(self):
        self.adapter.database_ready.return_value = False
        result = self.run_operation()
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual([c.args for c in self.adapter.change_state.call_args_list], [('start', self.db)])

    def test_failed_first_operation_is_uncertain_and_partial(self):
        self.adapter.change_state.return_value = False
        result = self.run_operation('stop')
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(result['uncertain'], self.odoo)
        self.assertEqual(self.adapter.change_state.call_count, 1)

    def test_daemon_change_blocks_before_any_mutation(self):
        self.adapter.daemon_id.return_value = 'other-daemon'
        self.assertEqual(self.run_operation()['status'], 'BLOCKED')
        self.adapter.change_state.assert_not_called()

    def test_exception_during_mutation_reports_uncertain_target(self):
        self.adapter.change_state.side_effect = OSError('sensitive details')
        result = self.run_operation()
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(result['uncertain'], self.db)
        self.assertNotIn('sensitive details', str(result))

    def test_readiness_exception_retains_successful_start(self):
        self.adapter.database_ready.side_effect = OSError('failure')
        result = self.run_operation()
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertEqual(result['changed'], [self.db])

    def test_actual_metadata_comparator_rejects_changed_network_before_start(self):
        expected = copy.deepcopy(self.expected)
        snapshots = {}
        for service in expected['services']:
            service['image_id'] = 'sha256:' + 'c' * 64
            service['networks'] = ['devps-alpha_default']
            snapshots[service['container_id']] = {
                'id': service['container_id'], 'image_id': service['image_id'],
                'project': 'devps-alpha', 'service': service['name'],
                'networks': list(service['networks']),
                'mounts': [{key: mount[key] for key in ('type', 'source', 'target', 'read_only')}
                           for mount in service['mounts']],
            }
        snapshots[self.odoo]['networks'] = ['unexpected_network']
        observer = Mock(endpoint='unix:///run/docker.sock')
        observer.daemon_id.return_value = 'daemon-1'
        observer.inspect_container.side_effect = snapshots.get
        result = lifecycle.run_lifecycle('start', 'alpha', self.target, self.registration,
            expected, self.adapter, lambda item: service_evidence.inspect_services(item, observer), authorized=True)
        self.assertEqual(result['status'], 'BLOCKED')
        self.adapter.change_state.assert_not_called()
        snapshots[self.odoo]['networks'] = ['devps-alpha_default']
        result = lifecycle.run_lifecycle('start', 'alpha', self.target, self.registration,
            expected, self.adapter, lambda item: service_evidence.inspect_services(item, observer), authorized=True)
        self.assertEqual(result['status'], 'OK')


if __name__ == '__main__':
    unittest.main()
