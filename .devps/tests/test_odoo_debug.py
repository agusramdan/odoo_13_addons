import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock


SPEC = importlib.util.spec_from_file_location('odoo_debug', Path(__file__).resolve().parents[1] / 'src' / 'odoo_debug.py')
debug = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(debug)


class DebugTest(unittest.TestCase):
    def setUp(self):
        self.ids = ['a' * 64, 'b' * 64]
        self.adapter = Mock()
        self.adapter.database_ready.return_value = True
        self.adapter.database_link_matches.return_value = True
        self.adapter.database_exists.return_value = {'available': True, 'exists': True}
        self.adapter.module_state.return_value = {'available': True, 'state': 'installed'}
        self.adapter.debug_prerequisites.return_value = True
        self.adapter.interactive_debug.return_value = True
        self.verify = Mock(return_value=self.ids)
        self.secret = Mock(return_value='synthetic_password_123')

    def run_debug(self, **kwargs):
        return debug.run_debug({'database': 'alpha_db'}, self.adapter, self.verify, self.secret, **kwargs)

    def test_starts_only_after_checking_database_link_base_and_prerequisites(self):
        result = self.run_debug(authorized=True, trusted_code=True, terminal=True)
        self.assertEqual(result['status'], 'PROVISIONAL')
        self.adapter.interactive_debug.assert_called_once_with(self.ids[1], 'alpha_db', 'synthetic_password_123')
        self.assertNotIn('synthetic_password_123', str(result))

    def test_missing_prerequisites_or_trust_blocks_without_start(self):
        self.assertEqual(self.run_debug(authorized=True, trusted_code=False, terminal=True)['status'], 'BLOCKED')
        self.adapter.debug_prerequisites.return_value = False
        self.assertEqual(self.run_debug(authorized=True, trusted_code=True, terminal=True)['status'], 'BLOCKED')
        self.adapter.interactive_debug.assert_not_called()

    def test_wrong_target_or_uninitialized_database_blocks(self):
        self.adapter.module_state.return_value = {'available': True, 'state': 'uninstalled'}
        self.assertEqual(self.run_debug(authorized=True, trusted_code=True, terminal=True)['status'], 'BLOCKED')
        self.adapter.interactive_debug.assert_not_called()

    def test_changed_binding_before_start_blocks(self):
        self.verify.side_effect = [self.ids, [self.ids[0], 'c' * 64]]
        self.assertEqual(self.run_debug(authorized=True, trusted_code=True, terminal=True)['status'], 'BLOCKED')
        self.adapter.interactive_debug.assert_not_called()

    def test_debug_process_failure_reports_uncertain_mutation(self):
        self.adapter.interactive_debug.return_value = False
        self.assertEqual(self.run_debug(authorized=True, trusted_code=True, terminal=True)['status'], 'PARTIAL')


if __name__ == '__main__':
    unittest.main()
