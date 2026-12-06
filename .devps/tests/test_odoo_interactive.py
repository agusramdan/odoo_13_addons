import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock

SPEC = importlib.util.spec_from_file_location('odoo_interactive',
    Path(__file__).resolve().parents[1] / 'src' / 'odoo_interactive.py')
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class InteractiveShellTest(unittest.TestCase):
    def setUp(self):
        self.ids = ['a' * 64, 'b' * 64]
        self.adapter = Mock()
        self.adapter.database_ready.return_value = True
        self.adapter.database_link_matches.return_value = True
        self.adapter.interactive_shell.return_value = True
        self.verifier = Mock(return_value=self.ids)
        self.secret = Mock(return_value='synthetic_password_123')

    def run_shell(self, **kwargs):
        return module.run_shell({'database': 'alpha_db'}, self.adapter, self.verifier, self.secret, **kwargs)

    def test_shell_checks_target_and_passes_secret_without_returning_it(self):
        result = self.run_shell(authorized=True, terminal=True)
        self.assertEqual(result['status'], 'OK')
        self.assertNotIn('synthetic_password_123', str(result))
        self.adapter.interactive_shell.assert_called_once_with(self.ids[1], 'alpha_db', 'synthetic_password_123')

    def test_shell_requires_interactive_authorization_and_correct_database_link(self):
        self.assertEqual(self.run_shell(authorized=True, terminal=False)['status'], 'BLOCKED')
        self.assertEqual(self.run_shell(authorized=False, terminal=True)['status'], 'BLOCKED')
        self.adapter.database_link_matches.return_value = False
        self.assertEqual(self.run_shell(authorized=True, terminal=True)['status'], 'BLOCKED')
        self.secret.assert_not_called()
        self.adapter.interactive_shell.assert_not_called()

    def test_target_change_prevents_shell(self):
        self.verifier.side_effect = [self.ids, [self.ids[0], 'c' * 64]]
        self.assertEqual(self.run_shell(authorized=True, terminal=True)['status'], 'BLOCKED')
        self.adapter.interactive_shell.assert_not_called()

    def test_failure_after_launch_is_partial(self):
        self.adapter.interactive_shell.return_value = False
        self.assertEqual(self.run_shell(authorized=True, terminal=True)['status'], 'PARTIAL')


if __name__ == '__main__':
    unittest.main()
