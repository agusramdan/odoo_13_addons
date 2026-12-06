import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock

SPEC = importlib.util.spec_from_file_location('workspace_readiness',
    Path(__file__).resolve().parents[1] / 'src' / 'workspace_readiness.py')
readiness = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(readiness)


class WorkspaceReadinessTest(unittest.TestCase):
    def setUp(self):
        self.ids = ['a' * 64, 'b' * 64]
        self.adapter = Mock()
        self.adapter.database_ready.return_value = True
        self.adapter.database_link_matches.return_value = True
        self.adapter.database_exists.return_value = {'available': True, 'exists': True}
        self.adapter.module_state.return_value = {'available': True, 'state': 'installed'}
        self.adapter.odoo_port_open.return_value = True
        self.verifier = Mock(return_value=self.ids)

    def test_reports_observations_without_claiming_application_readiness(self):
        result = readiness.inspect_readiness({'database': 'alpha_db'}, self.adapter, self.verifier)
        self.assertEqual(result['status'], 'OBSERVED')
        self.assertTrue(all(result['checks'].values()))
        self.assertFalse(result['readiness_verified'])
        self.adapter.odoo_port_open.assert_called_once_with(self.ids[1])

    def test_missing_database_or_changed_target_stays_blocked(self):
        self.adapter.database_exists.return_value = {'available': True, 'exists': False}
        self.assertEqual(readiness.inspect_readiness({'database': 'alpha_db'}, self.adapter, self.verifier)['status'], 'BLOCKED')
        self.adapter.module_state.assert_not_called()
        self.adapter.odoo_port_open.assert_not_called()
        self.adapter.database_exists.return_value = {'available': True, 'exists': True}
        self.verifier.side_effect = [self.ids, [self.ids[0], 'c' * 64]]
        self.assertEqual(readiness.inspect_readiness({'database': 'alpha_db'}, self.adapter, self.verifier)['status'], 'BLOCKED')

    def test_each_failed_observation_stops_before_later_checks(self):
        cases = [
            ('database_ready', False, 'database_link_matches'),
            ('database_link_matches', False, 'database_exists'),
            ('database_exists', {'available': False, 'exists': True}, 'module_state'),
            ('module_state', {'available': True, 'state': 'uninstalled'}, 'odoo_port_open'),
        ]
        for failing, value, later in cases:
            with self.subTest(failing=failing):
                self.setUp()
                getattr(self.adapter, failing).return_value = value
                result = readiness.inspect_readiness({'database': 'alpha_db'}, self.adapter, self.verifier)
                self.assertEqual(result['status'], 'BLOCKED')
                self.assertFalse(result['readiness_verified'])
                getattr(self.adapter, later).assert_not_called()

    def test_invalid_service_identities_never_query_services(self):
        for identities in (None, [], [self.ids[0]], [self.ids[0], self.ids[0]]):
            with self.subTest(identities=identities):
                adapter = Mock()
                result = readiness.inspect_readiness({'database': 'alpha_db'}, adapter, Mock(return_value=identities))
                self.assertEqual(result['status'], 'BLOCKED')
                adapter.database_ready.assert_not_called()

    def test_observer_error_is_blocked_without_disclosing_error(self):
        self.adapter.database_ready.side_effect = OSError('test-only-sensitive-detail')
        result = readiness.inspect_readiness({'database': 'alpha_db'}, self.adapter, self.verifier)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertNotIn('test-only-sensitive-detail', str(result))
        self.adapter.database_exists.assert_not_called()


if __name__ == '__main__':
    unittest.main()
