"""Read an existing remote backup over SFTP without invoking a remote shell.

This returns an anonymous sealed snapshot and a BLOCKED verdict. SFTP metadata
is not evidence that the source was a transactionally consistent Odoo backup.
"""

import fcntl
import ipaddress
import os
import re
import selectors
import stat
import struct
import subprocess
import time


class BackupError(ValueError):
    """A safe, non-sensitive description of a failed acquisition."""


def _string(value):
    return struct.pack('>I', len(value)) + value


def _read_string(data, offset):
    if len(data) < offset + 4:
        raise BackupError('invalid SFTP response')
    length = struct.unpack_from('>I', data, offset)[0]
    offset += 4
    if length > len(data) - offset:
        raise BackupError('invalid SFTP response')
    return data[offset:offset + length], offset + length


def _known_hosts(path):
    if not isinstance(path, str) or not os.path.isabs(path) or os.path.normpath(path) != path or path == '/':
        raise BackupError('invalid known-hosts path')
    if not hasattr(os, 'O_NOFOLLOW') or not hasattr(os, 'O_DIRECTORY'):
        raise BackupError('secure host-key verification unavailable')
    directory = source_fd = frozen_fd = None
    try:
        directory = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        parts = path.split('/')[1:]
        for part in parts[:-1]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = next_fd
            info = os.fstat(directory)
            sticky = info.st_uid == 0 and info.st_mode & stat.S_ISVTX
            if info.st_uid not in (0, os.getuid()) or info.st_mode & 0o022 and not sticky:
                raise BackupError('known-hosts directory is unsafe')
        source_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        info = os.fstat(source_fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid not in (0, os.getuid())
                or info.st_mode & 0o022 or info.st_nlink != 1 or not 0 < info.st_size <= 1024 * 1024):
            raise BackupError('known-hosts file is unsafe')
        frozen_fd = os.memfd_create('devps-known-hosts', os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC)
        copied = 0
        while copied <= 1024 * 1024:
            chunk = os.read(source_fd, min(65536, 1024 * 1024 + 1 - copied))
            if not chunk:
                break
            copied += len(chunk)
            view = memoryview(chunk)
            while view:
                written = os.write(frozen_fd, view)
                if written <= 0:
                    raise BackupError('cannot secure known-hosts file')
                view = view[written:]
        after = os.fstat(source_fd)
        if (copied != info.st_size or copied > 1024 * 1024 or
                (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) !=
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)):
            raise BackupError('known-hosts file changed during inspection')
        seals = fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL
        fcntl.fcntl(frozen_fd, fcntl.F_ADD_SEALS, seals)
        if fcntl.fcntl(frozen_fd, fcntl.F_GET_SEALS) & seals != seals:
            raise BackupError('known-hosts snapshot could not be secured')
        os.lseek(frozen_fd, 0, os.SEEK_SET)
        result, frozen_fd = frozen_fd, None
        return result
    except (OSError, AttributeError):
        raise BackupError('known-hosts file unavailable or unsafe') from None
    finally:
        if source_fd is not None:
            os.close(source_fd)
        if frozen_fd is not None:
            os.close(frozen_fd)
        if directory is not None:
            os.close(directory)


class _SSHTransport:
    def __init__(self, host, user, port, known_fd, timeout):
        self.deadline = time.monotonic() + timeout
        # OpenSSH closes inherited descriptors before reading known_hosts.
        # The sealed descriptor remains open in this process through close().
        known_hosts_path = '/proc/{}/fd/{}'.format(os.getpid(), known_fd)
        options = ['BatchMode=yes', 'StrictHostKeyChecking=yes',
                   'UserKnownHostsFile={}'.format(known_hosts_path),
                   'GlobalKnownHostsFile=/dev/null', 'ForwardAgent=no',
                   'ClearAllForwardings=yes', 'PermitLocalCommand=no',
                   'ProxyCommand=none', 'ControlMaster=no', 'ControlPath=none',
                   'ConnectTimeout={}'.format(min(timeout, 30))]
        command = ['/usr/bin/ssh', '-F', '/dev/null', '-T', '-x', '-p', str(port)]
        for option in options:
            command.extend(('-o', option))
        command.extend(('-s', '{}@{}'.format(user, host), 'sftp'))
        env = {'PATH': '/usr/bin:/bin', 'LANG': 'C'}
        for key in ('HOME', 'SSH_AUTH_SOCK'):
            if key in os.environ:
                env[key] = os.environ[key]
        self.process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, bufsize=0, env=env,
                                        close_fds=True)

    def _transfer(self, fd, data=None, size=0):
        result = bytearray()
        pending = memoryview(data) if data is not None else None
        with selectors.DefaultSelector() as selector:
            selector.register(fd, selectors.EVENT_WRITE if pending is not None else selectors.EVENT_READ)
            while (pending is not None and len(pending)) or (pending is None and len(result) < size):
                remaining = self.deadline - time.monotonic()
                if remaining <= 0 or not selector.select(remaining):
                    raise BackupError('SFTP acquisition timed out')
                if pending is not None:
                    count = os.write(fd, pending[:4096])
                    if count <= 0:
                        raise BackupError('SFTP connection ended')
                    pending = pending[count:]
                else:
                    chunk = os.read(fd, min(4096, size - len(result)))
                    if not chunk:
                        raise BackupError('SFTP connection ended')
                    result.extend(chunk)
        return bytes(result)

    def request(self, payload):
        self._transfer(self.process.stdin.fileno(), struct.pack('>I', len(payload)) + payload)
        header = self._transfer(self.process.stdout.fileno(), size=4)
        size = struct.unpack('>I', header)[0]
        if not 1 <= size <= 1024 * 1024:
            raise BackupError('invalid SFTP response size')
        return self._transfer(self.process.stdout.fileno(), size=size)

    def close(self):
        for pipe in (self.process.stdin, self.process.stdout):
            if pipe:
                pipe.close()
        if self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)


def _attrs(response, request_id):
    if len(response) < 9 or response[:1] != b'\x69' or response[1:5] != struct.pack('>I', request_id):
        raise BackupError('source attributes unavailable')
    flags = struct.unpack_from('>I', response, 5)[0]
    if flags & 13 != 13 or flags & ~15:
        raise BackupError('source size, file type or modification time unavailable')
    pos = 9
    try:
        size = struct.unpack_from('>Q', response, pos)[0]
        pos += 8
        if flags & 2:
            pos += 8
        permissions = struct.unpack_from('>I', response, pos)[0]
        pos += 4
        if not stat.S_ISREG(permissions):
            raise BackupError('backup source is not a regular file')
        _, mtime = struct.unpack_from('>II', response, pos)
        if pos + 8 != len(response):
            raise BackupError('invalid source attributes')
        return size, mtime, permissions
    except struct.error:
        raise BackupError('invalid source attributes') from None


def validate_target(*, host, user, remote_path, port=22):
    """Validate without echoing inputs, so callers can display targets safely."""
    valid_host = False
    if isinstance(host, str) and len(host) <= 253:
        if ':' in host:
            try:
                ipaddress.IPv6Address(host)
                valid_host = True
            except ValueError:
                pass
        else:
            valid_host = bool(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?', host))
    try:
        encoded_path = remote_path.encode('utf-8') if isinstance(remote_path, str) else b''
    except UnicodeError:
        encoded_path = b''
    if (not valid_host or not isinstance(user, str) or not re.fullmatch(r'[a-z_][a-z0-9_-]{0,31}', user)
            or not isinstance(remote_path, str) or not remote_path.startswith('/')
            or remote_path.startswith('//') or os.path.normpath(remote_path) != remote_path or remote_path == '/'
            or any(ord(c) < 32 or ord(c) == 127 for c in remote_path)
            or not 0 < len(encoded_path) <= 4096 or type(port) is not int or not 1 <= port <= 65535):
        raise BackupError('invalid SSH backup target')


def fetch_backup(*, host, user, remote_path, known_hosts, trusted_source=False, port=22,
                 timeout=60, max_bytes=128 * 1024 ** 2, _transport_factory=_SSHTransport):
    """Fetch into a sealed stream; caller closes it. No consistency is asserted."""
    validate_target(host=host, user=user, remote_path=remote_path, port=port)
    if (trusted_source is not True or type(timeout) is not int or not 1 <= timeout <= 600
            or type(max_bytes) is not int or not 1 <= max_bytes <= 2 * 1024 ** 3):
        raise BackupError('invalid or unauthorized SSH backup target')
    known_fd = _known_hosts(known_hosts)
    transport = snapshot_fd = result = None
    try:
        transport = _transport_factory(host, user, port, known_fd, timeout)
        if transport.request(b'\x01' + struct.pack('>I', 3))[:5] != b'\x02\x00\x00\x00\x03':
            raise BackupError('SFTP version unsupported')
        reply = transport.request(b'\x03' + struct.pack('>I', 1) + _string(remote_path.encode()) + struct.pack('>II', 1, 0))
        if len(reply) < 9 or reply[:5] != b'\x66\x00\x00\x00\x01':
            raise BackupError('backup source cannot be opened')
        handle, end = _read_string(reply, 5)
        if not handle or len(handle) > 1024 or end != len(reply):
            raise BackupError('invalid SFTP file handle')
        initial = _attrs(transport.request(b'\x08' + struct.pack('>I', 2) + _string(handle)), 2)
        size, _, _ = initial
        if not 0 < size <= max_bytes:
            raise BackupError('backup source exceeds acquisition limit')
        snapshot_fd = os.memfd_create('devps-ssh-backup', os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC)
        offset, request_id = 0, 3
        while offset < size:
            wanted = min(32768, size - offset)
            payload = b'\x05' + struct.pack('>I', request_id) + _string(handle) + struct.pack('>QI', offset, wanted)
            response = transport.request(payload)
            if len(response) < 9 or response[:1] != b'\x67' or response[1:5] != struct.pack('>I', request_id):
                raise BackupError('backup source read failed')
            data, end = _read_string(response, 5)
            if not data or len(data) > wanted or end != len(response):
                raise BackupError('invalid backup source data')
            view = memoryview(data)
            while view:
                written = os.write(snapshot_fd, view)
                if written <= 0:
                    raise BackupError('snapshot write failed')
                view = view[written:]
            offset += len(data)
            request_id += 1
        current = _attrs(transport.request(b'\x08' + struct.pack('>I', request_id) + _string(handle)), request_id)
        if current != initial:
            raise BackupError('backup source changed during transfer')
        request_id += 1
        response = transport.request(b'\x04' + struct.pack('>I', request_id) + _string(handle))
        if len(response) < 9 or response[:1] != b'\x65' or response[1:5] != struct.pack('>I', request_id) or struct.unpack_from('>I', response, 5)[0] != 0:
            raise BackupError('backup source close failed')
        _, end = _read_string(response, 9)
        _, end = _read_string(response, end)
        if end != len(response):
            raise BackupError('invalid SFTP close status')
        seals = fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL
        fcntl.fcntl(snapshot_fd, fcntl.F_ADD_SEALS, seals)
        if fcntl.fcntl(snapshot_fd, fcntl.F_GET_SEALS) & seals != seals:
            raise BackupError('snapshot seals could not be verified')
        os.lseek(snapshot_fd, 0, os.SEEK_SET)
        result = os.fdopen(snapshot_fd, 'rb')
        snapshot_fd = None
        return result, {'status': 'BLOCKED', 'reason': 'source consistency and restore prerequisites not verified'}
    except BackupError:
        raise
    except (OSError, ValueError, AttributeError, OverflowError, struct.error, subprocess.SubprocessError):
        raise BackupError('SSH backup acquisition failed') from None
    finally:
        try:
            if transport is not None:
                try:
                    transport.close()
                except (OSError, subprocess.SubprocessError):
                    if result is not None:
                        result.close()
                    raise BackupError('SFTP process termination could not be verified') from None
        finally:
            if snapshot_fd is not None:
                os.close(snapshot_fd)
            os.close(known_fd)
