import importlib.util
import json
from pathlib import Path
import tempfile
import unittest


SPEC = importlib.util.spec_from_file_location('test_runner', Path(__file__).resolve().parents[1] / 'src' / 'test_runner.py')
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class TestRunner(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        script = self.repo / '.agents/skills/odoo-testcontainers/scripts/run_test.py'
        script.parent.mkdir(parents=True)
        script.write_text('# fixture\n')

    def plan(self, **kwargs):
        return runner.plan_test(str(self.repo), 'sample_addon', **kwargs)

    def test_native_method_selector_is_passed_as_one_argument(self):
        plan = self.plan(selector='/sample_addon:TestFoo.test_bar')
        self.assertEqual(plan['status'], 'ready')
        self.assertEqual(plan['command'][-2:], ['--test-tags', '/sample_addon:TestFoo.test_bar'])
        self.assertIn('--trust-addons', plan['command'])
        self.assertEqual(plan['environment'], 'isolated Testcontainers database')

    def test_file_selection_and_invalid_or_wrong_addon_are_blocked(self):
        self.assertEqual(self.plan(test_file='tests/test_foo.py')['status'], 'blocked')
        for selector in ['/other:TestFoo.test_a', '/sample_addon:TestFoo;rm', '-standard']:
            self.assertEqual(self.plan(selector=selector)['status'], 'blocked')
        self.assertEqual(self.plan(mode='unit', selector='/sample_addon:TestFoo')['status'], 'blocked')

    def test_default_mode_omits_selector(self):
        plan = self.plan()
        self.assertNotIn('--test-tags', plan['command'])
        self.assertEqual(plan['selector'], 'default addon scope')

    def test_runner_requires_explicit_trust_and_matching_daemon(self):
        calls = []
        def command(args, env, timeout):
            calls.append(args)
            return 0, b'other-daemon\n'
        plan = self.plan()
        result = runner.execute_test(plan, 'unix:///run/docker.sock', 'daemon-1', False, True, command)
        self.assertEqual(result['verdict'], 'BLOCKED')
        self.assertFalse(calls)
        result = runner.execute_test(plan, 'unix:///run/docker.sock', 'daemon-1', True, True, command)
        self.assertEqual(result['verdict'], 'BLOCKED')
        self.assertEqual(len(calls), 1)

    def test_unknown_result_and_cleanup_are_preserved_without_raw_output(self):
        calls = []
        def command(args, env, timeout):
            calls.append((args, env))
            if len(calls) == 1:
                return 0, b'daemon-1\n'
            return 1, json.dumps({'result': 'UNKNOWN_ERROR', 'phase': 'target_evaluated',
                                  'cleanup': 'PASS', 'native_test_count': 1, 'secret': 'do-not-print',
                                  'module': 'sample_addon', 'mode': 'integration', 'odoo_version': '13'}).encode()
        result = runner.execute_test(self.plan(selector='/sample_addon:TestFoo.test_bar'),
                                     'unix:///run/docker.sock', 'daemon-1', True, True, command)
        self.assertEqual(result['actual_result'], 'UNKNOWN_ERROR')
        self.assertEqual(result['verdict'], 'PROVISIONAL')
        self.assertEqual(result['runner_reported_cleanup'], 'PASS')
        self.assertIn('not independently verified', result['reason'])
        self.assertNotIn('do-not-print', str(result))
        self.assertEqual(calls[1][1]['DOCKER_HOST'], 'unix:///run/docker.sock')
        self.assertNotIn('DOCKER_CONTEXT', calls[1][1])

    def test_missing_test_evidence_and_unknown_cleanup_are_not_pass(self):
        def command(args, env, timeout):
            return (0, b'daemon-1') if args[0] == 'docker' else (1, b'{"result":"NO_TESTS_EXECUTED","cleanup":"NOT_VERIFIED","module":"sample_addon","mode":"integration","odoo_version":"13"}')
        result = runner.execute_test(self.plan(), 'unix:///run/docker.sock', 'daemon-1', True, True, command)
        self.assertEqual(result['verdict'], 'BLOCKED')
        self.assertEqual(result['runner_reported_cleanup'], 'NOT_VERIFIED')

    def test_malformed_or_too_large_output_never_leaks(self):
        def command(args, env, timeout):
            return (0, b'daemon-1') if args[0] == 'docker' else (1, b'secret' * 20000)
        result = runner.execute_test(self.plan(), 'unix:///run/docker.sock', 'daemon-1', True, True, command)
        self.assertEqual(result['verdict'], 'BLOCKED')
        self.assertNotIn('secret', str(result))

    def test_runner_blocked_and_test_failure_remain_distinct(self):
        def invoke(payload):
            def command(args, env, timeout):
                return (0, b'daemon-1') if args[0] == 'docker' else (1, json.dumps(payload).encode())
            return runner.execute_test(self.plan(), 'unix:///run/docker.sock', 'daemon-1', True, True, command)
        blocked = invoke({'status': 'BLOCKED', 'reason': 'DOCTOR_FAILED', 'module': 'sample_addon',
                          'mode': 'integration', 'odoo_version': '13'})
        self.assertEqual((blocked['verdict'], blocked['actual_result'], blocked['runner_reported_cleanup']),
                         ('BLOCKED', 'BLOCKED', 'NOT_VERIFIED'))
        failed = invoke({'result': 'TEST_ASSERTION_FAILED', 'cleanup': 'PASS', 'module': 'sample_addon',
                         'mode': 'integration', 'odoo_version': '13'})
        self.assertEqual((failed['verdict'], failed['actual_result']), ('FAILED', 'TEST_ASSERTION_FAILED'))

    def test_plan_rejects_control_characters_and_warns_about_daemon_identity(self):
        self.assertEqual(runner.plan_test(str(self.repo) + '\nsecret', 'sample_addon')['status'], 'blocked')
        self.assertIn('not authenticated', self.plan()['limitations'])

    def test_missing_or_wrong_result_target_is_not_attributed_to_request(self):
        for module in (None, 'other_addon'):
            def command(args, env, timeout):
                if args[0] == 'docker':
                    return 0, b'daemon-1'
                return 1, json.dumps({'result': 'UNKNOWN_ERROR', 'cleanup': 'PASS', 'module': module,
                                      'mode': 'integration', 'odoo_version': '13'}).encode()
            result = runner.execute_test(self.plan(), 'unix:///run/docker.sock', 'daemon-1', True, True, command)
            self.assertEqual(result['verdict'], 'BLOCKED')
            self.assertEqual(result['actual_result'], 'NOT_VERIFIED')
            self.assertEqual(result['unbound_runner_result'], 'UNKNOWN_ERROR')

    def test_report_failure_cannot_be_provisional(self):
        def command(args, env, timeout):
            if args[0] == 'docker':
                return 0, b'daemon-1'
            payload = {'result': 'UNKNOWN_ERROR', 'cleanup': 'PASS', 'module': 'sample_addon',
                       'mode': 'integration', 'odoo_version': '13', 'report_error': True,
                       'native_test_count': 1, 'phase': 'target_evaluated'}
            return 1, json.dumps(payload).encode()
        result = runner.execute_test(self.plan(), 'unix:///run/docker.sock', 'daemon-1', True, True, command)
        self.assertEqual(result['verdict'], 'BLOCKED')

    def test_known_diagnostic_is_reported_without_leaking_arbitrary_text(self):
        for diagnostic, expected in [('DATABASE_READINESS_FAILED', 'DATABASE_READINESS_FAILED'),
                                     ('secret-value', None)]:
            def command(args, env, timeout):
                if args[0] == 'docker':
                    return 0, b'daemon-1'
                return 1, json.dumps({'result': 'UNKNOWN_ERROR', 'cleanup': 'NOT_VERIFIED',
                                      'module': 'sample_addon', 'mode': 'integration', 'odoo_version': '13',
                                      'diagnostic': diagnostic}).encode()
            result = runner.execute_test(self.plan(), 'unix:///run/docker.sock', 'daemon-1', True, True, command)
            self.assertEqual(result.get('diagnostic'), expected)
            self.assertNotIn('secret-value', str(result))


if __name__ == '__main__':
    unittest.main()
