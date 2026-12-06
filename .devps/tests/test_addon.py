import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location('devps_addon', Path(__file__).resolve().parents[1] / 'src' / 'addon.py')
addon = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(addon)


class AddonDiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.module = self.root / 'example_addon'
        self.module.mkdir()
        (self.module / '__manifest__.py').write_text("{'name': 'Example', 'version': '13.0.1.0', 'installable': True}")

    def test_finds_installable_addon_at_workspace_root(self):
        result = addon.inspect_addon(str(self.root), 'example_addon')
        self.assertEqual(result['status'], 'found')
        self.assertEqual(result['name'], 'example_addon')

    def test_missing_invalid_and_uninstallable_addons_are_blocked(self):
        for name in ('missing', '../example_addon', 'example_addon;evil'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                addon.inspect_addon(str(self.root), name)
        (self.module / '__manifest__.py').write_text("{'name': 'Example', 'installable': False}")
        with self.assertRaises(ValueError):
            addon.inspect_addon(str(self.root), 'example_addon')

    def test_symlinked_addon_or_manifest_is_rejected(self):
        (self.root / 'linked_addon').symlink_to(self.module, target_is_directory=True)
        with self.assertRaises(ValueError):
            addon.inspect_addon(str(self.root), 'linked_addon')
        (self.module / '__manifest__.py').unlink()
        (self.module / '__manifest__.py').symlink_to('/etc/passwd')
        with self.assertRaises(ValueError):
            addon.inspect_addon(str(self.root), 'example_addon')

    def test_manifest_is_literal_and_bounded(self):
        path = self.module / '__manifest__.py'
        path.write_text("__import__('os').system('false')")
        with self.assertRaises(ValueError):
            addon.inspect_addon(str(self.root), 'example_addon')
        path.write_bytes(b' ' * (1024 * 1024 + 1))
        with self.assertRaises(ValueError):
            addon.inspect_addon(str(self.root), 'example_addon')

    def test_nested_addon_is_not_silently_assumed_on_addons_path(self):
        nested = self.root / 'group'
        nested.mkdir()
        os.rename(self.module, nested / 'example_addon')
        with self.assertRaises(ValueError):
            addon.inspect_addon(str(self.root), 'example_addon')


if __name__ == '__main__':
    unittest.main()
