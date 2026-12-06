import importlib.util
import json
import os
import stat
import struct
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch


SPEC = importlib.util.spec_from_file_location(
    'restore', Path(__file__).resolve().parents[1] / 'src' / 'restore.py')
restore = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(restore)


class RestoreArchiveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'backup.zip'

    def archive(self, changes=None, omit=()):
        files = {'manifest.json': json.dumps({'version': '13.0', 'version_info': [13, 0, 0, 'final', 0]}),
                 'dump.sql': 'synthetic sql', 'filestore/ab/example': 'synthetic attachment'}
        for name in omit:
            files.pop(name)
        files.update(changes or {})
        with zipfile.ZipFile(self.path, 'w', zipfile.ZIP_DEFLATED) as archive:
            for name, content in files.items():
                archive.writestr(name, content)

    def test_valid_backup_is_inspected_but_never_claims_restore_ready(self):
        self.archive()
        result = restore.inspect_backup(self.path)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertTrue(result['archive_checks_passed'])
        self.assertIn('not verified', result['reason'])
        self.assertIn('outbound isolation', result['unverified'])
        self.assertIn('disabled email, cron and webhook', result['unverified'])
        self.assertEqual(sorted(p.name for p in Path(self.tmp.name).iterdir()), ['backup.zip'])

    def test_missing_required_members_and_non_odoo_13_are_rejected(self):
        for omitted in ('dump.sql', 'manifest.json'):
            with self.subTest(omitted=omitted):
                self.archive(omit=(omitted,))
                with self.assertRaises(restore.InvalidBackup):
                    restore.inspect_backup(self.path)
        self.archive(omit=('filestore/ab/example',))
        result = restore.inspect_backup(self.path)
        self.assertFalse(result['archive_checks_passed'])
        self.assertIn('filestore completeness', result['unverified'])
        for version in ('14.0', '13.0evil', None):
            with self.subTest(version=version):
                self.archive({'manifest.json': json.dumps({'version': version})})
                with self.assertRaises(restore.InvalidBackup):
                    restore.inspect_backup(self.path)

    def test_unsafe_names_and_duplicates_are_rejected(self):
        for name in ('../outside', '/absolute', 'filestore/../dump', 'filestore\\evil', 'filestore/x\nforged'):
            with self.subTest(name=name):
                self.archive({name: 'synthetic'})
                with self.assertRaises(restore.InvalidBackup):
                    restore.inspect_backup(self.path)
        self.archive()
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            with zipfile.ZipFile(self.path, 'a') as archive:
                archive.writestr('dump.sql', 'duplicate')
        with self.assertRaises(restore.InvalidBackup):
            restore.inspect_backup(self.path)

    def test_symlink_and_resource_limits_rejected(self):
        self.archive()
        link = zipfile.ZipInfo('filestore/link')
        link.create_system = 3
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        with zipfile.ZipFile(self.path, 'a') as archive:
            archive.writestr(link, 'target')
        with self.assertRaises(restore.InvalidBackup):
            restore.inspect_backup(self.path)
        self.archive()
        with self.assertRaises(restore.InvalidBackup):
            restore.inspect_backup(self.path, max_uncompressed=10)

    def test_bad_archive_and_symlink_source_fail_without_echoing_path(self):
        self.path.write_bytes(b'not a zip')
        with self.assertRaises(restore.InvalidBackup) as caught:
            restore.inspect_backup(self.path)
        self.assertNotIn(str(self.path), str(caught.exception))
        link = Path(self.tmp.name) / 'link'
        link.symlink_to(self.path)
        with self.assertRaises(restore.InvalidBackup):
            restore.inspect_backup(link)

    def test_conflicting_entries_and_conflicting_manifest_are_rejected(self):
        self.archive({'filestore/ab': 'file conflicts with a directory'})
        with self.assertRaises(restore.InvalidBackup):
            restore.inspect_backup(self.path)
        self.archive({'manifest.json': json.dumps({'version': '13.0', 'version_info': [14, 0]})})
        with self.assertRaises(restore.InvalidBackup):
            restore.inspect_backup(self.path)

    def test_empty_filestore_directory_is_uncertain_not_ready(self):
        self.archive({'filestore/': ''}, omit=('filestore/ab/example',))
        result = restore.inspect_backup(self.path)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertFalse(result['archive_checks_passed'])
        self.assertIn('filestore completeness', result['unverified'])

    def test_corrupt_member_data_is_rejected(self):
        with zipfile.ZipFile(self.path, 'w', zipfile.ZIP_STORED) as archive:
            archive.writestr('manifest.json', json.dumps({'version': '13.0'}))
            archive.writestr('dump.sql', 'synthetic dump content')
            archive.writestr('filestore/ab/example', 'synthetic attachment')
        content = self.path.read_bytes().replace(b'synthetic dump content', b'corrupted dump content')
        self.path.write_bytes(content)
        with self.assertRaises(restore.InvalidBackup):
            restore.inspect_backup(self.path)

    def test_source_replaced_during_inspection_is_rejected(self):
        self.archive()
        replacement = self.path.with_name('replacement.zip')
        replacement.write_bytes(self.path.read_bytes())
        actual_zip = zipfile.ZipFile

        class ReplacingZip:
            def __init__(self, source):
                self.archive = actual_zip(source)

            def __enter__(self):
                return self.archive

            def __exit__(self, exc_type, exc, tb):
                self.archive.close()
                replacement.replace(self_path)

        self_path = self.path
        with patch.object(restore.zipfile, 'ZipFile', ReplacingZip):
            with self.assertRaises(restore.InvalidBackup):
                restore.inspect_backup(self.path)

    def test_zip_limits_are_checked_before_directory_is_parsed(self):
        self.archive()
        with patch.object(restore.zipfile, 'ZipFile') as zip_parser:
            for limits in ({'max_entries': 1}, {'max_central_bytes': 10},
                           {'max_archive_bytes': 10}):
                with self.subTest(limits=limits):
                    with self.assertRaises(restore.InvalidBackup):
                        restore.inspect_backup(self.path, **limits)
            zip_parser.assert_not_called()

    def test_forged_directory_entry_count_is_rejected_before_parsing(self):
        self.archive()
        content = bytearray(self.path.read_bytes())
        eocd = content.rfind(b'PK\x05\x06')
        struct.pack_into('<HH', content, eocd + 8, 1, 1)
        self.path.write_bytes(content)
        with patch.object(restore.zipfile, 'ZipFile') as zip_parser:
            with self.assertRaises(restore.InvalidBackup):
                restore.inspect_backup(self.path)
            zip_parser.assert_not_called()

    def test_snapshot_is_sealed_and_not_a_persistent_copy(self):
        self.archive()
        expected = self.path.read_bytes()
        snapshot = restore.sealed_snapshot(self.path)
        self.addCleanup(snapshot.close)
        self.assertEqual(snapshot.read(), expected)
        with self.assertRaises(OSError):
            os.write(snapshot.fileno(), b'cannot change sealed source')
        self.assertEqual(sorted(p.name for p in Path(self.tmp.name).iterdir()), ['backup.zip'])

    def test_snapshot_rejects_symlink_and_size_limit(self):
        self.archive()
        with self.assertRaises(restore.InvalidBackup):
            restore.sealed_snapshot(self.path, max_bytes=10)
        link = self.path.with_name('link')
        link.symlink_to(self.path)
        with self.assertRaises(restore.InvalidBackup):
            restore.sealed_snapshot(link)

    def test_sealed_snapshot_can_be_inspected_without_reopening_path(self):
        self.archive()
        with restore.sealed_snapshot(self.path) as snapshot:
            self.path.unlink()
            result = restore.inspect_snapshot(snapshot)
        self.assertTrue(result['archive_checks_passed'])
        self.assertEqual(result['status'], 'BLOCKED')

    def test_unsealed_file_cannot_be_used_as_snapshot(self):
        self.archive()
        with self.path.open('rb') as stream:
            with self.assertRaises(restore.InvalidBackup):
                restore.inspect_snapshot(stream)

    def test_snapshot_rejects_source_replaced_during_copy(self):
        self.archive()
        replacement = self.path.with_name('replacement.zip')
        replacement.write_bytes(self.path.read_bytes())
        read = os.read
        replaced = False

        def swap_after_read(fd, count):
            nonlocal replaced
            data = read(fd, count)
            if data and not replaced:
                replacement.replace(self.path)
                replaced = True
            return data

        with patch.object(restore.os, 'read', side_effect=swap_after_read):
            with self.assertRaises(restore.InvalidBackup):
                restore.sealed_snapshot(self.path)


if __name__ == '__main__':
    unittest.main()
