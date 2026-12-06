"""Stage a validated sealed backup into new private files without restoring it."""

import fcntl
import hashlib
import json
import os
import re
import secrets
import stat
import zipfile


def available_bytes(directory_fd):
    info = os.fstatvfs(directory_fd)
    return info.f_bavail * info.f_frsize


def _write_member(archive, entry, root_fd):
    parts = entry.filename.split('/')
    directory = os.dup(root_fd)
    digest = hashlib.sha256()
    size = 0
    try:
        for part in parts[:-1]:
            try:
                os.mkdir(part, 0o700, dir_fd=directory)
            except FileExistsError:
                pass
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = child
        fd = os.open(parts[-1], os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
        with os.fdopen(fd, 'wb') as output, archive.open(entry) as source:
            while True:
                data = source.read(1024 * 1024)
                if not data:
                    break
                output.write(data)
                digest.update(data)
                size += len(data)
            output.flush()
            os.fsync(output.fileno())
        os.fsync(directory)
        return {'path': entry.filename, 'size': size, 'sha256': digest.hexdigest()}
    finally:
        os.close(directory)


def _write_journal(directory_fd, status, workspace, database, files=None):
    name = '.stage-' + secrets.token_hex(16)
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory_fd)
    with os.fdopen(fd, 'w', encoding='utf-8') as output:
        json.dump({'version': 2, 'status': status, 'workspace': workspace, 'database': database,
                   'files': files or []}, output)
        output.flush()
        os.fsync(output.fileno())
    os.replace(name, 'stage.json', src_dir_fd=directory_fd, dst_dir_fd=directory_fd)
    os.fsync(directory_fd)


def stage_snapshot(snapshot, state_dir_fd, inspect_snapshot, *, workspace, database, authorized=False):
    """Write a new private stage; caller must treat it as persistent sensitive data.

    A successful stage is not a restore. No existing data is overwritten and no
    partial files or directories are deleted automatically on failure.
    """
    if authorized is not True:
        return {'status': 'BLOCKED', 'reason': 'Explicit authorization to store sensitive backup data is required.'}
    stage_name = None
    directory = None
    try:
        if (not isinstance(workspace, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', workspace)
                or not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)):
            raise ValueError('invalid workspace target')
        info = os.fstat(state_dir_fd)
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('private state directory required')
        required_seals = fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL
        if fcntl.fcntl(snapshot.fileno(), fcntl.F_GET_SEALS) & required_seals != required_seals:
            raise ValueError('sealed snapshot required')
        inspection = inspect_snapshot(snapshot)
        if not isinstance(inspection, dict) or inspection.get('archive_checks_passed') is not True:
            raise ValueError('backup inspection is incomplete')
        with zipfile.ZipFile(snapshot) as archive:
            entries = [entry for entry in archive.infolist()
                       if not entry.is_dir() and (entry.filename == 'dump.sql' or entry.filename.startswith('filestore/'))]
            for entry in entries:
                parts = entry.filename.split('/')
                kind = stat.S_IFMT(entry.external_attr >> 16) if entry.create_system == 3 else 0
                if (entry.orig_filename != entry.filename or '\\' in entry.filename
                        or any(part in ('', '.', '..') for part in parts)
                        or any(ord(char) < 32 or ord(char) == 127 for char in entry.filename)
                        or kind not in (0, stat.S_IFREG)):
                    raise ValueError('unsafe staging entry')
            required = sum(entry.file_size for entry in entries)
            if not entries or required <= 0 or available_bytes(state_dir_fd) < required + 16 * 1024 ** 2:
                raise ValueError('insufficient staging capacity')
            candidate = 'restore-' + secrets.token_hex(16)
            os.mkdir(candidate, 0o700, dir_fd=state_dir_fd)
            stage_name = candidate
            directory = os.open(stage_name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=state_dir_fd)
            os.fsync(state_dir_fd)
            _write_journal(directory, 'STAGING', workspace, database)
            files = [_write_member(archive, entry, directory) for entry in entries]
            _write_journal(directory, 'STAGED', workspace, database, files)
        return {'status': 'STAGED', 'stage': stage_name,
                'reason': 'Sensitive backup files staged; database and filestore have not been restored.'}
    except (ValueError, OSError, TypeError, AttributeError, RuntimeError, EOFError, zipfile.BadZipFile):
        if stage_name is not None:
            return {'status': 'PARTIAL', 'stage': stage_name,
                    'reason': 'Staging failed or is uncertain; sensitive files were retained and no cleanup was attempted.'}
        return {'status': 'BLOCKED', 'reason': 'Backup or staging prerequisites could not be verified.'}
    finally:
        if directory is not None:
            os.close(directory)


def _check_stage_tree(directory, names):
    """Reject entries not represented in the journal, including extra directories."""
    expected = {'': {'stage.json'}}
    for name in names:
        parts = name.split('/')
        parent = ''
        for part in parts[:-1]:
            expected.setdefault(parent, set()).add(part)
            parent = parent + '/' + part if parent else part
            expected.setdefault(parent, set())
        expected[parent].add(parts[-1])
    pending = [(os.dup(directory), '')]
    try:
        while pending:
            fd, parent = pending.pop()
            try:
                seen = set()
                with os.scandir(fd) as entries:
                    for entry in entries:
                        if entry.name not in expected[parent] or entry.name in seen:
                            raise ValueError('unexpected stage entry')
                        seen.add(entry.name)
                        path = parent + '/' + entry.name if parent else entry.name
                        if path in expected:
                            child = os.open(entry.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                            info = os.fstat(child)
                            if info.st_uid != os.getuid() or info.st_mode & 0o077:
                                os.close(child)
                                raise ValueError('unsafe stage directory')
                            pending.append((child, path))
                        elif path != 'stage.json' and path not in names:
                            raise ValueError('unexpected stage file')
                if seen != expected[parent]:
                    raise ValueError('missing stage entry')
            finally:
                os.close(fd)
    finally:
        for fd, _ in pending:
            os.close(fd)


def verify_stage(state_dir_fd, stage_name, workspace, database):
    """Check recorded bytes and target, without treating the local journal as an independent witness."""
    directory = None
    try:
        info = os.fstat(state_dir_fd)
        if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077
                or not isinstance(stage_name, str) or not re.fullmatch(r'restore-[a-f0-9]{32}', stage_name)
                or not isinstance(workspace, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', workspace)
                or not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)):
            raise ValueError('invalid staging target')
        directory = os.open(stage_name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=state_dir_fd)
        info = os.fstat(directory)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('unsafe stage directory')
        fd = os.open('stage.json', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077
                    or info.st_nlink != 1 or info.st_size > 32 * 1024 ** 2):
                raise ValueError('unsafe journal')
            contents = stream.read(32 * 1024 ** 2 + 1)
            if len(contents) > 32 * 1024 ** 2:
                raise ValueError('journal exceeds size limit')
            journal = json.loads(contents)
        if (not isinstance(journal, dict) or journal.get('version') != 2 or journal.get('status') != 'STAGED'
                or journal.get('workspace') != workspace or journal.get('database') != database
                or not isinstance(journal.get('files'), list) or not 1 <= len(journal['files']) <= 10000):
            raise ValueError('stage target mismatch')
        names, total = set(), 0
        for item in journal['files']:
            if not isinstance(item, dict) or set(item) != {'path', 'size', 'sha256'}:
                raise ValueError('invalid stage file')
            name, size, digest = item['path'], item['size'], item['sha256']
            if (not isinstance(name, str) or not (name == 'dump.sql' or name.startswith('filestore/'))
                    or '\\' in name or any(part in ('', '.', '..') for part in name.split('/'))
                    or any(ord(char) < 32 or ord(char) == 127 for char in name) or name in names
                    or type(size) is not int or size < 0 or not isinstance(digest, str)
                    or not re.fullmatch(r'[a-f0-9]{64}', digest)):
                raise ValueError('invalid stage file')
            names.add(name)
            total += size
            if total > 2 * 1024 ** 3:
                raise ValueError('staging limit exceeded')
            parent = os.dup(directory)
            try:
                parts = name.split('/')
                for part in parts[:-1]:
                    child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
                    os.close(parent)
                    parent = child
                    info = os.fstat(parent)
                    if info.st_uid != os.getuid() or info.st_mode & 0o077:
                        raise ValueError('unsafe stage directory')
                fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
                with os.fdopen(fd, 'rb') as stream:
                    before = os.fstat(stream.fileno())
                    if (not stat.S_ISREG(before.st_mode) or before.st_uid != os.getuid() or before.st_mode & 0o077
                            or before.st_nlink != 1 or before.st_size != size):
                        raise ValueError('unsafe stage file')
                    value = hashlib.sha256()
                    remaining = size
                    while remaining:
                        chunk = stream.read(min(1024 * 1024, remaining))
                        if not chunk:
                            raise ValueError('staged content truncated')
                        value.update(chunk)
                        remaining -= len(chunk)
                    if stream.read(1):
                        raise ValueError('staged content grew')
                    after = os.fstat(stream.fileno())
                    if ((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
                            != (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
                            or value.hexdigest() != digest):
                        raise ValueError('staged content changed')
            finally:
                os.close(parent)
        if 'dump.sql' not in names or not any(name.startswith('filestore/') for name in names):
            raise ValueError('missing staged dump or filestore')
        _check_stage_tree(directory, names)
        return {'status': 'VERIFIED', 'files': len(names),
                'reason': 'Recorded files match the local journal; its authenticity and restore readiness are not established.'}
    except (OSError, ValueError, TypeError, UnicodeError, json.JSONDecodeError):
        return {'status': 'BLOCKED', 'reason': 'Stage, target or recorded file integrity could not be verified.'}
    finally:
        if directory is not None:
            os.close(directory)
