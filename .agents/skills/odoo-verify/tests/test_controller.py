import importlib.util
import pathlib
import unittest


path = pathlib.Path(__file__).resolve().parents[1] / 'scripts' / 'controller.py'
spec = importlib.util.spec_from_file_location('controller', path)
controller = importlib.util.module_from_spec(spec) if spec.loader else None
if path.exists():
    spec.loader.exec_module(controller)


class ControllerTests(unittest.TestCase):
    def test_matching_verified_decision_binds_candidate_and_shared_ledger(self):
        self.assertIsNotNone(controller.prepare({'task': 'T', 'candidate': 'a' * 64,
            'ledger': '/state/T/ledger', 'max_attempts': 3},
            lambda: {'task': 'T', 'candidate': 'a' * 64,
                     'ledger': '/state/T/ledger', 'max_attempts': 3},
            {'task_id': 'T', 'manifest_sha256': 'a' * 64,
             'ledger': '/state/T/ledger', 'max_attempts': 3}))

    def test_callback_cannot_change_binding(self):
        binding = {'task': 'T', 'candidate': 'a' * 64, 'ledger': '/state/T/ledger', 'max_attempts': 3}
        runner = {'task_id': 'T', 'manifest_sha256': 'a' * 64, 'ledger': '/state/T/ledger', 'max_attempts': 3}
        def decision():
            binding['candidate'] = 'b' * 64
            return dict(binding)
        with self.assertRaisesRegex(ValueError, 'owner decision'):
            controller.prepare(binding, decision, runner)

    def test_decision_requires_exact_schema_and_types(self):
        binding = {'task': 'T', 'candidate': 'a' * 64, 'ledger': '/state/T/ledger', 'max_attempts': 1}
        runner = {'task_id': 'T', 'manifest_sha256': 'a' * 64, 'ledger': '/state/T/ledger', 'max_attempts': 1}
        class StringSubclass(str):
            pass
        for decision in (dict(binding, max_attempts=True), dict(binding, max_attempts=1.0),
                         dict(binding, task=StringSubclass('T')), dict(binding, extra=1),
                         {k: v for k, v in binding.items() if k != 'task'}):
            with self.subTest(decision=decision), self.assertRaises(ValueError):
                controller.prepare(binding, lambda: decision, runner)
        with self.assertRaises(ValueError):
            controller.prepare(dict(binding, extra=1), lambda: dict(binding, extra=1), runner)

    def test_callback_cannot_change_runner(self):
        binding = {'task': 'T', 'candidate': 'a' * 64, 'ledger': '/state/T/ledger', 'max_attempts': 3}
        runner = {'task_id': 'wrong', 'manifest_sha256': 'a' * 64, 'ledger': '/state/T/ledger', 'max_attempts': 3}
        def decision():
            runner['task_id'] = 'T'
            return dict(binding)
        with self.assertRaisesRegex(ValueError, 'runner binding mismatch'):
            controller.prepare(binding, decision, runner)

    def test_runner_binding_requires_exact_types(self):
        binding = {'task': 'T', 'candidate': 'a' * 64, 'ledger': '/state/T/ledger', 'max_attempts': 1}
        runner = {'task_id': 'T', 'manifest_sha256': 'a' * 64, 'ledger': '/state/T/ledger', 'max_attempts': 1}
        class FakeString(str):
            pass
        for key in ('task_id', 'manifest_sha256', 'ledger'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'runner binding mismatch'):
                controller.prepare(binding, lambda: dict(binding), dict(runner, **{key: FakeString(runner[key])}))
        for value in (True, 1.0):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'runner binding mismatch'):
                controller.prepare(binding, lambda: dict(binding), dict(runner, max_attempts=value))

    def test_nul_ledger_is_rejected(self):
        binding = {'task': 'T', 'candidate': 'a' * 64, 'ledger': '/state/\x00ledger', 'max_attempts': 3}
        runner = {'task_id': 'T', 'manifest_sha256': 'a' * 64, 'ledger': binding['ledger'], 'max_attempts': 3}
        with self.assertRaisesRegex(ValueError, 'invalid binding'):
            controller.prepare(binding, lambda: dict(binding), runner)

    def test_config_is_not_owner_approval(self):
        binding = {'task': 'T', 'candidate': 'a' * 64, 'ledger': '/state/T/ledger', 'max_attempts': 3}
        runner = {'task_id': 'T', 'manifest_sha256': 'a' * 64, 'ledger': '/state/T/ledger', 'max_attempts': 3}
        with self.assertRaises(ValueError):
            controller.prepare(binding, lambda: None, runner)

    def test_runner_ledger_mismatch_is_rejected(self):
        binding = {'task': 'T', 'candidate': 'a' * 64, 'ledger': '/state/T/ledger', 'max_attempts': 3}
        runner = {'task_id': 'T', 'manifest_sha256': 'a' * 64, 'ledger': '/state/T/other', 'max_attempts': 3}
        with self.assertRaises(ValueError):
            controller.prepare(binding, lambda: dict(binding), runner)
