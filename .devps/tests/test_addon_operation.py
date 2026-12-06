import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock

SPEC = importlib.util.spec_from_file_location('addon_operation',
    Path(__file__).resolve().parents[1] / 'src' / 'addon_operation.py')
operation = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(operation)


class AddonOperationTest(unittest.TestCase):
    def setUp(self):
        self.ids = ['a' * 64, 'b' * 64]
        self.target = {'path': '/workspace', 'database': 'alpha_db'}
        self.verifier = Mock(return_value=self.ids)
        self.addon = Mock(return_value={'status': 'found', 'name': 'sample'})
        self.secret = Mock(return_value='synthetic_secret_123')
        self.adapter = Mock()
        self.adapter.database_ready.return_value = True
        self.adapter.database_link_matches.return_value = True
        self.adapter.module_state.side_effect = [{'available': True, 'state': 'uninstalled'},
                                                 {'available': True, 'state': 'installed'}]
        self.adapter.invoke_odoo.return_value = True

    def run_install(self, **kwargs):
        return operation.run_addon_operation('install', self.target, 'sample', self.adapter,
            self.verifier, self.addon, self.secret, **kwargs)

    def test_install_uses_bound_containers_and_reports_provisional_evidence(self):
        result = self.run_install(authorized=True, trusted_code=True)
        self.assertEqual(result['status'], 'PROVISIONAL')
        self.assertEqual(result['observed_module_state'], 'installed')
        self.assertNotIn('synthetic_secret_123', str(result))
        self.assertEqual(self.verifier.call_count, 3)
        self.adapter.invoke_odoo.assert_called_once_with(self.ids[1], 'alpha_db', 'sample',
                                                        'install', 'synthetic_secret_123')

    def test_untrusted_or_wrong_target_prevents_mutation(self):
        self.assertEqual(self.run_install(authorized=False, trusted_code=True)['status'], 'BLOCKED')
        self.assertEqual(self.run_install(authorized=True, trusted_code=False)['status'], 'BLOCKED')
        self.adapter.invoke_odoo.assert_not_called()
        self.secret.assert_not_called()

    def test_target_change_blocks_before_execution(self):
        self.verifier.side_effect = [self.ids, [self.ids[0], 'c' * 64]]
        result = self.run_install(authorized=True, trusted_code=True)
        self.assertEqual(result['status'], 'BLOCKED')
        self.adapter.invoke_odoo.assert_not_called()

    def test_wrong_database_link_blocks_before_credentials_and_execution(self):
        self.adapter.database_link_matches.return_value = False
        result = self.run_install(authorized=True, trusted_code=True)
        self.assertEqual(result['status'], 'BLOCKED')
        self.secret.assert_not_called()
        self.adapter.invoke_odoo.assert_not_called()

    def test_failed_execution_is_partial_and_does_not_claim_state(self):
        self.adapter.invoke_odoo.return_value = False
        result = self.run_install(authorized=True, trusted_code=True)
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertNotIn('observed_module_state', result)

    def test_unknown_post_state_is_partial(self):
        self.adapter.module_state.side_effect = [{'available': True, 'state': 'uninstalled'},
                                                 {'available': False, 'state': None}]
        result = self.run_install(authorized=True, trusted_code=True)
        self.assertEqual(result['status'], 'PARTIAL')

    def test_update_requires_preexisting_installed_module(self):
        self.adapter.module_state.side_effect = None
        self.adapter.module_state.return_value = {'available': True, 'state': 'uninstalled'}
        result = operation.run_addon_operation('update', self.target, 'sample', self.adapter,
            self.verifier, self.addon, self.secret, authorized=True, trusted_code=True)
        self.assertEqual(result['status'], 'BLOCKED')
        self.adapter.invoke_odoo.assert_not_called()


if __name__ == '__main__':
    unittest.main()
