import importlib.util
from pathlib import Path
import unittest


SPEC = importlib.util.spec_from_file_location('devps_odoo', Path(__file__).resolve().parents[1] / 'src' / 'odoo.py')
odoo = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(odoo)


class OdooCommandsTest(unittest.TestCase):
    def test_init_install_update_and_shell_use_distinct_commands(self):
        container = 'a' * 64
        expected = {
            'init': ['-i', 'base', '--without-demo=all', '--stop-after-init'],
            'install': ['-i', 'amr_resource', '--stop-after-init'],
            'update': ['-u', 'amr_resource', '--stop-after-init'],
        }
        for operation, suffix in expected.items():
            with self.subTest(operation=operation):
                module = 'amr_resource' if operation != 'init' else None
                command = odoo.odoo_exec_command(container, 'work_db', operation, module)
                self.assertEqual(command[:6], ['docker', 'exec', container, 'odoo', '-c', '/etc/odoo/odoo.conf'])
                self.assertEqual(command[-len(suffix):], suffix)
                self.assertIn('work_db', command)
        self.assertEqual(odoo.odoo_exec_command(container, 'work_db', 'shell')[3:5], ['odoo', 'shell'])

    def test_rejects_unverified_container_or_invalid_inputs(self):
        for container, database, operation, module in (
            ('workspace-odoo-1', 'work_db', 'init', None),
            ('a' * 64, '--bad', 'init', None),
            ('a' * 64, 'work_db', 'install', 'x;echo'),
            ('a' * 64, 'work_db', 'install', None),
            ('a' * 64, 'work_db', 'test', 'x'),
        ):
            with self.subTest(operation=operation, module=module):
                with self.assertRaises(ValueError):
                    odoo.odoo_exec_command(container, database, operation, module)

    def test_debug_binds_loopback_and_does_not_mix_database_with_flags(self):
        command = odoo.odoo_exec_command('a' * 64, 'work_db', 'debug')
        self.assertIn('127.0.0.1:5678', command)
        self.assertEqual(command[command.index('-d') + 1], 'work_db')
        self.assertIn('--dev=xml', command)

    def test_addon_check_uses_psql_variables_and_explicit_target(self):
        command, query = odoo.module_state_command('b' * 64, 'work_db', 'amr_resource')
        self.assertEqual(command[:4], ['docker', 'exec', '-i', 'b' * 64])
        self.assertIn('module=amr_resource', command)
        self.assertIn("name = :'module'", query)
        self.assertNotIn('amr_resource', query)
        with self.assertRaises(ValueError):
            odoo.module_state_command('b' * 64, 'work_db', "a';drop")


if __name__ == '__main__':
    unittest.main()
