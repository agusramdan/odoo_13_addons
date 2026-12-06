import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock

SPEC = importlib.util.spec_from_file_location('database_init',
    Path(__file__).resolve().parents[1] / 'src' / 'database_init.py')
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class DatabaseInitTest(unittest.TestCase):
    def setUp(self):
        self.ids = ['a' * 64, 'b' * 64]
        self.target = {'database': 'alpha_db'}
        self.adapter = Mock()
        self.adapter.database_ready.return_value = True
        self.adapter.database_link_matches.return_value = True
        self.adapter.database_exists.return_value = {'available': True, 'exists': False}
        self.adapter.reserve_filestore.return_value = True
        self.adapter.create_database.return_value = True
        self.adapter.initialize_base.return_value = True
        self.adapter.module_state.return_value = {'available': True, 'state': 'installed'}
        self.verifier = Mock(return_value=self.ids)
        self.secret = Mock(return_value='synthetic_password_123')

    def run_init(self, **kwargs):
        return module.initialize_database(self.target, self.adapter, self.verifier, self.secret, **kwargs)

    def test_new_database_reserves_filestore_then_initializes_base(self):
        result = self.run_init(authorized=True, trusted_code=True)
        self.assertEqual(result['status'], 'PROVISIONAL')
        self.adapter.reserve_filestore.assert_called_once_with(self.ids[1], 'alpha_db')
        self.adapter.create_database.assert_called_once_with(self.ids[0], 'alpha_db')
        self.adapter.initialize_base.assert_called_once_with(self.ids[1], 'alpha_db', 'synthetic_password_123')
        self.assertNotIn('synthetic_password_123', str(result))
        mutations = [call[0] for call in self.adapter.method_calls
                     if call[0] in ('reserve_filestore', 'create_database', 'initialize_base')]
        self.assertEqual(mutations, ['reserve_filestore', 'create_database', 'initialize_base'])

    def test_existing_database_or_missing_trust_blocks_before_mutation(self):
        self.assertEqual(self.run_init(authorized=False, trusted_code=True)['status'], 'BLOCKED')
        self.adapter.database_exists.return_value = {'available': True, 'exists': True}
        self.assertEqual(self.run_init(authorized=True, trusted_code=True)['status'], 'BLOCKED')
        self.adapter.reserve_filestore.assert_not_called()
        self.adapter.create_database.assert_not_called()

    def test_filestore_conflict_or_failure_is_partial_without_creating_database(self):
        self.adapter.reserve_filestore.return_value = False
        result = self.run_init(authorized=True, trusted_code=True)
        self.assertEqual(result['status'], 'PARTIAL')
        self.adapter.create_database.assert_not_called()

    def test_create_failure_reports_reserved_filestore_and_no_cleanup(self):
        self.adapter.create_database.return_value = False
        result = self.run_init(authorized=True, trusted_code=True)
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertIn('filestore', result['reason'].lower())
        self.adapter.initialize_base.assert_not_called()

    def test_changed_target_after_reservation_stops_creation(self):
        self.verifier.side_effect = [self.ids, self.ids, ['a' * 64, 'c' * 64]]
        result = self.run_init(authorized=True, trusted_code=True)
        self.assertEqual(result['status'], 'PARTIAL')
        self.adapter.create_database.assert_not_called()

    def test_system_databases_and_unknown_absence_are_never_mutated(self):
        for database in ('postgres', 'template0', 'template1'):
            with self.subTest(database=database):
                self.target['database'] = database
                self.assertEqual(self.run_init(authorized=True, trusted_code=True)['status'], 'BLOCKED')
        self.target['database'] = 'alpha_db'
        for status in (None, {}, {'available': False, 'exists': False}, {'available': True, 'exists': None}):
            with self.subTest(status=status):
                self.adapter.database_exists.return_value = status
                self.assertEqual(self.run_init(authorized=True, trusted_code=True)['status'], 'BLOCKED')
        self.secret.assert_not_called()
        self.adapter.reserve_filestore.assert_not_called()

    def test_target_change_after_database_creation_prevents_base_installation(self):
        self.verifier.side_effect = [self.ids, self.ids, self.ids, [self.ids[0], 'c' * 64]]
        result = self.run_init(authorized=True, trusted_code=True)
        self.assertEqual(result['status'], 'PARTIAL')
        self.adapter.create_database.assert_called_once()
        self.adapter.initialize_base.assert_not_called()

    def test_unverified_base_and_failure_after_mutation_remain_partial(self):
        self.adapter.module_state.return_value = {'available': False, 'state': 'installed'}
        self.assertEqual(self.run_init(authorized=True, trusted_code=True)['status'], 'PARTIAL')
        self.setUp()
        self.adapter.initialize_base.side_effect = OSError('test-only-sensitive-detail')
        result = self.run_init(authorized=True, trusted_code=True)
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertTrue(result['filestore_reserved'])
        self.assertTrue(result['database_created'])
        self.assertNotIn('test-only-sensitive-detail', str(result))

    def test_missing_secret_blocks_before_any_mutation(self):
        for secret in (None, ''):
            with self.subTest(secret=secret):
                self.secret.return_value = secret
                self.assertEqual(self.run_init(authorized=True, trusted_code=True)['status'], 'BLOCKED')
        self.adapter.reserve_filestore.assert_not_called()


if __name__ == '__main__':
    unittest.main()
