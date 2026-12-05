import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from lib.runner import odoo_command


class SelectionTests(unittest.TestCase):
    def test_browser_evaluate_never_accepts_generic_native_count(self):
        from lib.runner import evaluate
        log = ('odoo.modules.loading: Modules loaded.\n'
               'odoo.modules.module: odoo.addons.demo.tests.test_x running tests.\n'
               'odoo.modules.module: Ran 1 test in 0.01s\n'
               'odoo.service.server: All post-tested in 0.01s')
        self.assertNotEqual(evaluate(0, log, 'browser', 'installed', 'demo', True, True), 'PASS')

    def test_browser_generic_test_count_is_not_browser_success(self):
        from lib.runner import target_evidence
        log = ('odoo.modules.loading: Modules loaded.\n'
               'odoo.modules.module: odoo.addons.demo.tests.test_x running tests.\n'
               'odoo.modules.module: Ran 1 test in 0.01s\n'
               'odoo.service.server: All post-tested in 0.01s')
        result, evidence, count = target_evidence(0, log, 'browser', 'installed', 'demo', True, log_complete=True)
        self.assertEqual(result, 'UNKNOWN_ERROR')
        self.assertEqual(evidence, 'UNKNOWN_ERROR')
        self.assertEqual(count, 1)  # Native count is not a browser count.

    def test_cli_exposes_test_tags(self):
        import subprocess
        result = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve().parents[2] / 'scripts/run_test.py'), '--help'], capture_output=True, text=True)
        self.assertIn('--test-tags', result.stdout)
        self.assertIn('--selenium-image', result.stdout)
        self.assertIn('--selenium-dockerfile', result.stdout)

    def test_selenium_options_require_browser_and_reject_native_tags(self):
        import subprocess
        script = str(pathlib.Path(__file__).resolve().parents[2] / 'scripts/run_test.py')
        base = [sys.executable, script, '--repo', '/tmp', '--module', 'demo']
        for extra in (['--mode', 'unit', '--selenium-image', 'test:local'],
                      ['--mode', 'browser', '--selenium-image', 'test:local', '--test-tags', '/demo'],
                      ['--mode', 'browser', '--selenium-image', 'test:local', '--selenium-dockerfile', '/tmp/Dockerfile']):
            with self.subTest(options=extra):
                result = subprocess.run(base + extra, capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
                self.assertIn('error:', result.stderr)

    def test_browser_requires_selector_and_enables_http(self):
        with self.assertRaises(ValueError):
            odoo_command('test_odoo13_demo_123', 'demo', 'browser')
        command = odoo_command('test_odoo13_demo_123', 'demo', 'browser', '/demo:TestUI')
        self.assertNotIn('--no-http', command)
        self.assertIn('--test-tags=/demo:TestUI', command)
        self.assertIn('--test-enable', command)

    def test_install_rejects_selector(self):
        with self.assertRaises(ValueError):
            odoo_command('test_odoo13_demo_123', 'demo', 'install', '/demo')

    def test_explicit_tags_passed_as_single_argument(self):
        command = odoo_command('test_odoo13_demo_123', 'demo', 'integration', '/demo:TestDemo.test_case')
        self.assertIn('--test-tags=/demo:TestDemo.test_case', command)
        self.assertNotIn('--test-tags=/demo', command)
