import importlib.util
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location('restore_plan', Path(__file__).resolve().parents[1] / 'src' / 'restore_plan.py')
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class FakeProbe:
    def __init__(self, database=False, filestore=False, free=4096, isolation='verified'):
        self.database = database
        self.filestore = filestore
        self.free = free
        self.isolation = isolation

    def database_exists(self, target):
        return self.database

    def filestore_exists(self, target):
        return self.filestore

    def available_bytes(self, target):
        return self.free

    def outbound_isolation(self, target):
        return self.isolation


class RestorePlanTest(unittest.TestCase):
    def setUp(self):
        self.target = {'workspace': 'alpha', 'daemon_id': 'daemon-123', 'daemon_socket': 'unix:///run/docker.sock',
                       'database': 'dev_copy', 'filestore': '/srv/alpha/data/dev_copy'}
        self.source = {'archive_checks_passed': True, 'snapshot_sealed': True}

    def plan(self, probe, **kwargs):
        return module.plan_restore(self.source, self.target, probe, required_bytes=1000, **kwargs)

    def test_plan_has_explicit_target_actions_and_remains_blocked(self):
        plan = self.plan(FakeProbe())
        self.assertEqual(plan['status'], 'BLOCKED')
        self.assertFalse(plan['changes_made'])
        self.assertEqual(plan['target'], self.target)
        ids = [step['id'] for step in plan['steps']]
        self.assertLess(ids.index('verify_outbound_isolation'), ids.index('start_odoo'))
        self.assertLess(ids.index('disable_outbound_integrations'), ids.index('start_odoo'))
        self.assertNotEqual(plan['steps'][-1]['status'], 'READY')

    def test_existing_targets_or_insufficient_capacity_block_actions(self):
        for probe in (FakeProbe(database=True), FakeProbe(filestore=True), FakeProbe(free=999)):
            with self.subTest(probe=probe):
                plan = self.plan(probe)
                self.assertEqual(plan['status'], 'BLOCKED')
                self.assertFalse(plan['changes_made'])
                self.assertTrue(all(step['status'] != 'READY' for step in plan['steps']))
                self.assertTrue(plan['conflicts'])

    def test_isolation_claim_alone_never_authorizes_startup(self):
        for isolation in ('verified', 'unknown', 'not_isolated', None, True):
            with self.subTest(isolation=isolation):
                result = self.plan(FakeProbe(isolation=isolation))
                start = next(step for step in result['steps'] if step['id'] == 'start_odoo')
                self.assertEqual(start['status'], 'BLOCKED')
                if isolation == 'not_isolated':
                    self.assertIn('outbound isolation not established', result['conflicts'])

    def test_source_and_target_validation_blocks_before_probing(self):
        class NoProbe:
            def __getattr__(self, name):
                raise AssertionError('invalid input reached probe')
        for source, target in (({'archive_checks_passed': True}, self.target),
                               (self.source, dict(self.target, database='postgres')),
                               (self.source, dict(self.target, daemon_socket='tcp://server:2375')),
                               (self.source, dict(self.target, filestore='/srv/../etc')),
                               (self.source, dict(self.target, workspace='alpha\nforged'))):
            with self.subTest(source=source, target=target):
                with self.assertRaises(module.RestorePlanError):
                    module.plan_restore(source, target, NoProbe(), required_bytes=1000)

    def test_probe_failures_never_leak_message_or_allow_start(self):
        class FailingProbe(FakeProbe):
            def database_exists(self, target):
                raise RuntimeError('test-only-secret')
        result = self.plan(FailingProbe())
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertNotIn('test-only-secret', str(result))
        self.assertFalse(result['changes_made'])

    def test_all_restore_steps_remain_blocked_even_with_positive_probe_claims(self):
        result = self.plan(FakeProbe())
        self.assertFalse(result['conflicts'])
        self.assertTrue(all(step['status'] == 'BLOCKED' for step in result['steps']))
        self.assertFalse(result['changes_made'])
        ids = [step['id'] for step in result['steps']]
        for prerequisite in ('verify_outbound_isolation', 'disable_outbound_integrations',
                             'verify_integrations_disabled'):
            self.assertLess(ids.index(prerequisite), ids.index('start_odoo'))

    def test_unknown_targets_and_capacity_are_reported_as_conflicts(self):
        result = self.plan(FakeProbe(database=None, filestore=None, free=None, isolation='unknown'))
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertEqual(set(result['conflicts']), {
            'database target availability unknown', 'filestore target availability unknown',
            'available capacity unknown', 'outbound isolation not established'})
        self.assertFalse(result['changes_made'])


if __name__ == '__main__':
    unittest.main()
