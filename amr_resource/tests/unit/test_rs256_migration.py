import importlib.util
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import Mock


class Rs256MigrationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).parents[2] / 'migrations' / '13.0.1.0.1' / 'post-migration.py'
        spec = importlib.util.spec_from_file_location('rs256_migration', str(path))
        cls.migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.migration)

    def test_no_installed_version_performs_no_work(self):
        cursor = Mock()
        self.migration.migrate(cursor, None)
        cursor.execute.assert_not_called()

    def test_missing_seed_aborts_before_writing_policy(self):
        cursor = Mock()
        cursor.savepoint.return_value = nullcontext()
        cursor.fetchone.return_value = None
        with self.assertRaises(ValueError):
            self.migration.migrate(cursor, '13.0.1.0.0')
        self.assertEqual(cursor.execute.call_count, 1)

    def test_existing_rs256_seed_is_used_for_jwt_policy(self):
        cursor = Mock()
        cursor.savepoint.return_value = nullcontext()
        cursor.fetchone.return_value = (37,)
        self.migration.migrate(cursor, '13.0.1.0.0')
        self.assertEqual(cursor.execute.call_count, 3)
        self.assertEqual(cursor.execute.call_args[0][1], (37, 1, 1, 'jwt'))
