import importlib.util
import os
import stat
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

SPEC = importlib.util.spec_from_file_location('ssh_backup', Path(__file__).resolve().parents[1] / 'src' / 'ssh_backup.py')
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


def string(value):
    return struct.pack('>I', len(value)) + value


class FakeTransport:
    def __init__(self, data=b'synthetic backup', changed=False, permissions=stat.S_IFREG | 0o600):
        self.data = data
        self.changed = changed
        self.permissions = permissions
        self.stats = 0
        self.messages = []
        self.closed = False

    def request(self, payload):
        self.messages.append(payload)
        kind = payload[0]
        if kind == 1:
            return b'\x02' + struct.pack('>I', 3)
        request_id = payload[1:5]
        if kind == 3:
            return b'\x66' + request_id + string(b'opaque-handle')
        if kind == 8:
            self.stats += 1
            mtime = 12 + (self.changed and self.stats > 1)
            if self.permissions is None:
                return b'\x69' + request_id + struct.pack('>IQII', 9, len(self.data), 1, mtime)
            return b'\x69' + request_id + struct.pack('>IQIII', 13, len(self.data), self.permissions, 1, mtime)
        if kind == 5:
            handle_len = struct.unpack_from('>I', payload, 5)[0]
            offset, length = struct.unpack_from('>QI', payload, 9 + handle_len)
            return b'\x67' + request_id + string(self.data[offset:offset + length])
        if kind == 4:
            return b'\x65' + request_id + struct.pack('>I', 0) + string(b'') + string(b'')
        raise AssertionError('unexpected request')

    def close(self):
        self.closed = True


class SSHBackupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.known = Path(self.tmp.name) / 'known_hosts'
        self.known.write_text('synthetic host key')
        self.known.chmod(0o600)

    def fetch(self, fake, **overrides):
        opts = {'host': 'example.test', 'user': 'developer', 'remote_path': '/backup/odoo.zip',
                'known_hosts': str(self.known), 'trusted_source': True}
        opts.update(overrides)
        return module.fetch_backup(**opts, _transport_factory=lambda *args: fake)

    def test_fetch_returns_sealed_anonymous_snapshot_without_claiming_consistency(self):
        fake = FakeTransport()
        snapshot, result = self.fetch(fake)
        self.addCleanup(snapshot.close)
        self.assertEqual(snapshot.read(), b'synthetic backup')
        with self.assertRaises(OSError):
            os.write(snapshot.fileno(), b'overwrite')
        self.assertTrue(fake.closed)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertIn('consistency', result['reason'])
        self.assertEqual(sorted(p.name for p in Path(self.tmp.name).iterdir()), ['known_hosts'])

    def test_changed_source_and_size_limit_are_rejected(self):
        for fake, overrides in ((FakeTransport(changed=True), {}), (FakeTransport(), {'max_bytes': 5})):
            with self.subTest(overrides=overrides):
                with self.assertRaises(module.BackupError):
                    self.fetch(fake, **overrides)
                self.assertTrue(fake.closed)

    def test_permissions_must_prove_a_regular_file(self):
        for permissions in (None, stat.S_IFDIR | 0o700, stat.S_IFIFO | 0o600, 0o600):
            with self.subTest(permissions=permissions):
                fake = FakeTransport(permissions=permissions)
                with self.assertRaises(module.BackupError):
                    self.fetch(fake)
                self.assertTrue(fake.closed)

    def test_close_status_requires_complete_sftp_fields(self):
        class BadClose(FakeTransport):
            def __init__(self, suffix):
                super().__init__()
                self.suffix = suffix

            def request(self, payload):
                if payload[0] == 4:
                    return b'\x65' + payload[1:5] + struct.pack('>I', 0) + self.suffix
                return super().request(payload)

        for suffix in (b'', string(b''), string(b'') + string(b'') + b'extra',
                       string(b'test-only-secret') + b'\x00'):
            with self.subTest(suffix=suffix):
                with self.assertRaises(module.BackupError) as error:
                    self.fetch(BadClose(suffix))
                self.assertNotIn('test-only-secret', str(error.exception))

    def test_unsafe_target_and_untrusted_host_are_rejected_before_network(self):
        for overrides in ({'remote_path': '/../etc/passwd'}, {'remote_path': '/backup/x\nget /'},
                          {'host': '-oProxyCommand=x'}, {'user': 'name@host'}, {'trusted_source': False}):
            with self.subTest(overrides=overrides):
                fake = FakeTransport()
                with self.assertRaises(module.BackupError):
                    self.fetch(fake, **overrides)
                self.assertEqual(fake.messages, [])

    def test_unknown_or_unsafe_known_hosts_file_is_rejected(self):
        self.known.chmod(0o666)
        with self.assertRaises(module.BackupError):
            self.fetch(FakeTransport())
        self.known.chmod(0o600)
        link = self.known.with_name('link')
        link.symlink_to(self.known)
        with self.assertRaises(module.BackupError):
            self.fetch(FakeTransport(), known_hosts=str(link))

    def test_host_key_material_is_an_immutable_snapshot_for_ssh(self):
        fd = module._known_hosts(str(self.known))
        self.addCleanup(os.close, fd)
        self.known.write_text('changed host key')
        self.assertEqual(os.read(fd, 100), b'synthetic host key')
        with self.assertRaises(OSError):
            os.write(fd, b'changed')

    def test_parent_known_hosts_descriptor_lives_until_transport_closes(self):
        fake = FakeTransport()
        observed = {}
        def factory(host, user, port, known_fd, timeout):
            observed['fd'] = known_fd
            original_close = fake.close
            def close():
                os.fstat(known_fd)
                original_close()
            fake.close = close
            return fake
        snapshot, _ = module.fetch_backup(host='example.test', user='odoo',
            remote_path='/backup/db.zip', known_hosts=str(self.known), trusted_source=True,
            _transport_factory=factory)
        snapshot.close()
        self.assertTrue(fake.closed)
        with self.assertRaises(OSError):
            os.fstat(observed['fd'])

    def test_ssh_runs_only_sftp_with_strict_pinned_known_hosts(self):
        process = MagicMock()
        process.poll.return_value = 0
        with patch.object(module.subprocess, 'Popen', return_value=process) as popen:
            transport = module._SSHTransport('example.test', 'developer', 22, 9, 30)
            transport.close()
        command = popen.call_args.args[0]
        self.assertEqual(command[-3:], ['-s', 'developer@example.test', 'sftp'])
        self.assertIn('StrictHostKeyChecking=yes', command)
        self.assertIn('UserKnownHostsFile=/proc/{}/fd/9'.format(os.getpid()), command)
        self.assertNotIn('pass_fds', popen.call_args.kwargs)
        self.assertNotIn('shell', popen.call_args.kwargs)

    def test_target_validator_rejects_credentials_and_reports_no_input(self):
        for host in ('user:secret@host', 'user:secret', '-invalid'):
            with self.subTest(host=host), self.assertRaises(module.BackupError) as raised:
                module.validate_target(host=host, user='odoo', remote_path='/backup/db.zip', port=22)
            self.assertNotIn('secret', str(raised.exception))
        module.validate_target(host='::1', user='odoo', remote_path='/backup/db.zip', port=22)


if __name__ == '__main__':
    unittest.main()
