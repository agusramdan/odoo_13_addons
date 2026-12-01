import io
import pathlib
import sys
import tarfile
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from lib.archive import dependency_archive


class DependencyTests(unittest.TestCase):
    def test_transitive_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for name, deps in [('target', ['local', 'base']), ('local', ['leaf']), ('leaf', []), ('unused', [])]:
                addon = root / name
                addon.mkdir()
                (addon / '__manifest__.py').write_text(repr({'depends': deps}))
            with tarfile.open(fileobj=io.BytesIO(dependency_archive(root, 'target'))) as tar:
                self.assertEqual({x.split('/')[0] for x in tar.getnames()}, {'target', 'local', 'leaf'})

    def test_linked_directory_makes_discovery_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            target = root / 'target'
            target.mkdir()
            (target / '__manifest__.py').write_text(repr({'depends': []}))
            (root / 'linked').symlink_to(target, target_is_directory=True)
            with self.assertRaises(ValueError):
                dependency_archive(root, 'target')

    def test_upgrade_keeps_baseline_only_dependency(self):
        from lib.archive import upgrade_archive
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for folder, deps in [('old', ['legacy']), ('new', [])]:
                addon = root / folder / 'target'
                addon.mkdir(parents=True)
                (addon / '__manifest__.py').write_text(repr({'depends': deps}))
            legacy = root / 'old' / 'legacy'
            legacy.mkdir()
            (legacy / '__manifest__.py').write_text(repr({'depends': []}))
            merged = upgrade_archive(dependency_archive(root / 'old', 'target'), dependency_archive(root / 'new', 'target'), 'target')
            with tarfile.open(fileobj=io.BytesIO(merged)) as tar:
                self.assertIn('legacy/__manifest__.py', tar.getnames())

    def test_upgrade_rejects_conflicting_shared_dependencies(self):
        from lib.archive import upgrade_archive
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for folder in ('old', 'new'):
                for name in ('target', 'shared'):
                    addon = root / folder / name
                    addon.mkdir(parents=True)
                    (addon / '__manifest__.py').write_text(repr({'depends': ['shared'] if name == 'target' else [], 'version': folder}))
            with self.assertRaises(ValueError):
                upgrade_archive(dependency_archive(root / 'old', 'target'), dependency_archive(root / 'new', 'target'), 'target')

    def test_traversal_error_is_propagated(self):
        from unittest.mock import patch
        def failing_walk(root, followlinks, onerror):
            onerror(PermissionError('unreadable'))
            return iter(())
        with tempfile.TemporaryDirectory() as tmp, patch('lib.archive.os.walk', failing_walk):
            with self.assertRaises(PermissionError):
                dependency_archive(tmp, 'target')

    def test_invalid_dependency_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            addon = pathlib.Path(tmp) / 'target'
            addon.mkdir()
            (addon / '__manifest__.py').write_text(repr({'depends': ['../secret']}))
            with self.assertRaises(ValueError):
                dependency_archive(tmp, 'target')
