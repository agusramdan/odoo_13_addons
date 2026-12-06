import importlib.util
import importlib.machinery
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock


SPEC = importlib.util.spec_from_file_location('workspace_template', Path(__file__).resolve().parents[1] / 'src' / 'workspace_template.py')
template = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(template)


class WorkspaceTemplateTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.code = self.root / 'code'
        self.code.mkdir()
        self.secret = self.root / 'secret.env'
        self.secret.write_text('PASSWORD=test-only-secret\nPOSTGRES_PASSWORD=test-only-secret\n')
        self.secret.chmod(0o600)
        self.directory = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, self.directory)
        # The managed sandbox overlays an empty /tmp/.git sentinel. Ignore only
        # that sentinel so temporary test directories can model non-Git state.
        original_stat = os.stat
        tmp_info = original_stat('/tmp')
        def stat_with_tmp_sentinel(path, *args, **kwargs):
            dir_fd = kwargs.get('dir_fd')
            if path == '.git' and dir_fd is not None:
                info = os.fstat(dir_fd)
                if (info.st_dev, info.st_ino) == (tmp_info.st_dev, tmp_info.st_ino):
                    raise FileNotFoundError()
            return original_stat(path, *args, **kwargs)
        patcher = mock.patch.object(template.os, 'stat', side_effect=stat_with_tmp_sentinel)
        patcher.start()
        self.addCleanup(patcher.stop)

    def build(self, name='alpha', database='dev_alpha'):
        return template.build_template(name, str(self.code), database, str(self.secret),
                                       'odoo:13.0@sha256:' + 'a' * 64,
                                       'postgres:10@sha256:' + 'b' * 64)

    def test_workspace_targets_and_secrets_are_separate(self):
        first = self.build()
        other_secret = self.root / 'bravo.env'
        other_secret.write_text('PASSWORD=second-test-secret\nPOSTGRES_PASSWORD=second-test-secret\n')
        other_secret.chmod(0o600)
        second = template.build_template('bravo', str(self.code), 'dev_bravo', str(other_secret),
                                         'odoo:13.0@sha256:' + 'a' * 64,
                                         'postgres:10@sha256:' + 'b' * 64)
        self.assertNotEqual(first['name'], second['name'])
        self.assertEqual(first['services']['odoo']['command'], ['odoo', '-d', 'dev_alpha', '--db-filter=^dev_alpha$$'])
        self.assertEqual(first['services']['db']['env_file'], [str(self.secret)])
        self.assertEqual(first['services']['odoo']['env_file'], [str(self.secret)])
        self.assertNotEqual(first['services']['odoo']['env_file'], second['services']['odoo']['env_file'])
        self.assertNotIn('test-only-secret', json.dumps(first))
        self.assertNotIn('ports', first['services']['odoo'])
        self.assertEqual(set(first['volumes']), {'pgdata', 'filestore'})

    def test_write_is_exclusive_and_does_not_overwrite(self):
        value = self.build()
        template.write_template(self.directory, 'compose.json', value)
        path = self.root / 'compose.json'
        self.assertEqual(json.loads(path.read_text()), value)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        with self.assertRaises(ValueError):
            template.write_template(self.directory, 'compose.json', self.build('bravo', 'dev_bravo'))
        self.assertEqual(json.loads(path.read_text()), value)

    def test_read_template_revalidates_workspace_and_credential_path(self):
        value = self.build()
        template.write_template(self.directory, 'compose.json', value)
        loaded = template.read_template(self.directory, 'compose.json', 'alpha', str(self.code),
                                        'dev_alpha', str(self.secret))
        self.assertEqual(loaded, value)
        with self.assertRaises(ValueError):
            template.read_template(self.directory, 'compose.json', 'alpha', str(self.code),
                                   'other_db', str(self.secret))
        value['services']['odoo']['environment']['EVIL'] = 'unexpected'
        (self.root / 'compose.json').write_text(json.dumps(value))
        with self.assertRaises(ValueError):
            template.read_template(self.directory, 'compose.json', 'alpha', str(self.code),
                                   'dev_alpha', str(self.secret))

    def test_unsafe_paths_secrets_and_unpinned_images_are_rejected(self):
        odoo = 'odoo:13.0@sha256:' + 'a' * 64
        postgres = 'postgres:10@sha256:' + 'b' * 64
        for name, code, db, secret, image in [
            ('../oops', str(self.code), 'dev_alpha', str(self.secret), odoo),
            ('alpha', str(self.code) + '/..', 'dev_alpha', str(self.secret), odoo),
            ('alpha', str(self.code), 'x;bad', str(self.secret), odoo),
            ('alpha', str(self.code), 'dev_alpha', str(self.secret), 'odoo:13.0'),
            ('alpha', str(self.code), 'dev_alpha', str(self.secret) + '$x', odoo),
        ]:
            with self.assertRaises(ValueError):
                template.build_template(name, code, db, secret, image, postgres)

    def test_unsafe_journal_name_cannot_escape_directory(self):
        with self.assertRaises(ValueError):
            template.write_template(self.directory, '../compose.json', self.build())

    def test_secret_must_be_private_and_matching(self):
        self.secret.chmod(0o644)
        with self.assertRaises(ValueError):
            self.build()
        self.secret.chmod(0o600)
        self.secret.write_text('PASSWORD=test-only-secret\nPOSTGRES_PASSWORD=second-test-secret\n')
        with self.assertRaises(ValueError):
            self.build()

    def test_secret_inside_git_worktree_is_rejected(self):
        (self.root / '.git').mkdir()
        with self.assertRaises(ValueError):
            self.build()

    def test_private_secret_flows_to_actual_template_without_leaking(self):
        loader = importlib.machinery.SourceFileLoader('devps_template_cli',
            str(Path(__file__).resolve().parents[1] / 'devps-cli'))
        cli = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
        loader.exec_module(cli)
        state = self.root / 'state'
        state.mkdir(mode=0o700)
        original_lexists = os.path.lexists
        def ignore_tmp_sentinel(path):
            if str(path) == '/tmp/.git':
                return False
            return original_lexists(path)
        password = 'synthetic_password_123'
        with mock.patch.object(cli.os.path, 'lexists', side_effect=ignore_tmp_sentinel):
            cli.create_workspace_secret(str(state), 'alpha', 'db_env',
                'PASSWORD={0}\nPOSTGRES_PASSWORD={0}\n'.format(password))
        secret = state / 'secrets/alpha/db_env'
        value = template.build_template('alpha', str(self.code), 'dev_alpha', str(secret),
            'odoo:13.0@sha256:' + 'a' * 64, 'postgres:10@sha256:' + 'b' * 64)
        template.write_template(self.directory, 'compose.json', value)
        self.assertNotIn(password, (self.root / 'compose.json').read_text())
        self.assertEqual(secret.stat().st_mode & 0o777, 0o600)

    @unittest.skipUnless(shutil.which('docker'), 'Docker CLI unavailable')
    def test_compose_config_parses_without_starting_services(self):
        template.write_template(self.directory, 'compose.json', self.build())
        result = subprocess.run(['docker', 'compose', '-f', str(self.root / 'compose.json'), 'config', '-q'],
                                cwd=str(self.root), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                env={'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'HOME': str(self.root)},
                                timeout=20, check=False)
        self.assertEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main()
