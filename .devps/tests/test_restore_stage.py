import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('restore_stage', ROOT / 'src' / 'restore_stage.py')
stage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stage)
RESTORE_SPEC = importlib.util.spec_from_file_location('restore_fixture', ROOT / 'src' / 'restore.py')
restore = importlib.util.module_from_spec(RESTORE_SPEC)
RESTORE_SPEC.loader.exec_module(restore)


class RestoreStagingTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.backup = self.root / 'synthetic.zip'
        with zipfile.ZipFile(self.backup, 'w') as archive:
            archive.writestr('manifest.json', json.dumps({'version': '13.0'}))
            archive.writestr('dump.sql', 'synthetic-dump-secret')
            archive.writestr('filestore/ab/file', 'synthetic-attachment')
        self.state_fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, self.state_fd)

    def test_stages_dump_and_filestore_privately_without_exposing_content(self):
        with restore.sealed_snapshot(str(self.backup)) as snapshot:
            result = stage.stage_snapshot(snapshot, self.state_fd, restore.inspect_snapshot,
                                          workspace='alpha', database='alpha_db', authorized=True)
        self.assertEqual(result['status'], 'STAGED')
        target = self.root / result['stage']
        self.assertEqual((target / 'dump.sql').read_text(), 'synthetic-dump-secret')
        self.assertEqual((target / 'filestore/ab/file').read_text(), 'synthetic-attachment')
        self.assertEqual(target.stat().st_mode & 0o777, 0o700)
        self.assertEqual((target / 'dump.sql').stat().st_mode & 0o777, 0o600)
        self.assertNotIn('synthetic-dump-secret', str(result))
        journal = json.loads((target / 'stage.json').read_text())
        self.assertEqual((journal['workspace'], journal['database']), ('alpha', 'alpha_db'))
        self.assertEqual(stage.verify_stage(self.state_fd, result['stage'], 'alpha', 'alpha_db')['status'], 'VERIFIED')
        self.assertEqual(stage.verify_stage(self.state_fd, result['stage'], 'other', 'alpha_db')['status'], 'BLOCKED')
        (target / 'dump.sql').write_text('changed')
        self.assertEqual(stage.verify_stage(self.state_fd, result['stage'], 'alpha', 'alpha_db')['status'], 'BLOCKED')

    def test_requires_authorization_and_sealed_valid_backup(self):
        with restore.sealed_snapshot(str(self.backup)) as snapshot:
            result = stage.stage_snapshot(snapshot, self.state_fd, restore.inspect_snapshot,
                                          workspace='alpha', database='alpha_db', authorized=False)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertFalse(list(self.root.glob('restore-*')))
        with open(self.backup, 'rb') as unsealed:
            result = stage.stage_snapshot(unsealed, self.state_fd, restore.inspect_snapshot,
                                          workspace='alpha', database='alpha_db', authorized=True)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertFalse(list(self.root.glob('restore-*')))

    def test_capacity_failure_prevents_creation(self):
        with restore.sealed_snapshot(str(self.backup)) as snapshot, \
             patch.object(stage, 'available_bytes', return_value=0):
            result = stage.stage_snapshot(snapshot, self.state_fd, restore.inspect_snapshot,
                                          workspace='alpha', database='alpha_db', authorized=True)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertFalse(list(self.root.glob('restore-*')))

    def test_write_failure_reports_partial_and_retains_stage(self):
        with restore.sealed_snapshot(str(self.backup)) as snapshot, \
             patch.object(stage, '_write_member', side_effect=OSError('sensitive-path')):
            result = stage.stage_snapshot(snapshot, self.state_fd, restore.inspect_snapshot,
                                          workspace='alpha', database='alpha_db', authorized=True)
        self.assertEqual(result['status'], 'PARTIAL')
        self.assertTrue((self.root / result['stage']).is_dir())
        self.assertNotIn('sensitive-path', str(result))

    def test_unsafe_member_is_blocked_even_if_inspector_misreports(self):
        with zipfile.ZipFile(self.backup, 'w') as archive:
            archive.writestr('dump.sql', 'dump')
            archive.writestr('filestore/../../escape', 'payload')
        with restore.sealed_snapshot(str(self.backup)) as snapshot:
            result = stage.stage_snapshot(snapshot, self.state_fd,
                lambda _: {'archive_checks_passed': True}, workspace='alpha', database='alpha_db', authorized=True)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertFalse(list(self.root.glob('restore-*')))

    def test_verification_rejects_symlinks_and_changed_journal(self):
        with restore.sealed_snapshot(str(self.backup)) as snapshot:
            result = stage.stage_snapshot(snapshot, self.state_fd, restore.inspect_snapshot,
                                          workspace='alpha', database='alpha_db', authorized=True)
        target = self.root / result['stage']
        (target / 'dump.sql').unlink()
        (target / 'dump.sql').symlink_to(self.backup)
        self.assertEqual(stage.verify_stage(self.state_fd, result['stage'], 'alpha', 'alpha_db')['status'], 'BLOCKED')
        self.assertEqual(stage.verify_stage(self.state_fd, '../other', 'alpha', 'alpha_db')['status'], 'BLOCKED')

    def test_verification_rejects_unrecorded_file(self):
        with restore.sealed_snapshot(str(self.backup)) as snapshot:
            result = stage.stage_snapshot(snapshot, self.state_fd, restore.inspect_snapshot,
                                          workspace='alpha', database='alpha_db', authorized=True)
        target = self.root / result['stage']
        (target / 'filestore/ab/unrecorded').write_text('unexpected')
        self.assertEqual(stage.verify_stage(self.state_fd, result['stage'], 'alpha', 'alpha_db')['status'], 'BLOCKED')


if __name__ == '__main__':
    unittest.main()
