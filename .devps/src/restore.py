"""Read-only, bounded inspection of an Odoo 13 ZIP backup.

Inspection does not authorize a restore: the source can change afterwards, and
target identity, capacity, authorization and outbound isolation remain unchecked.
"""

import fcntl
import json
import os
import stat
import struct
import zipfile
import zlib


class InvalidBackup(ValueError):
    """Backup is unavailable, malformed, unsupported, or exceeds limits."""


def sealed_snapshot(path, *, max_bytes=128 * 1024 ** 2):
    """Copy a bounded local source into a sealed anonymous Linux memory file.

    The caller must close the returned stream. This does not establish source
    authorization or confidentiality against swap, a privileged process, or a
    concurrently modified source whose metadata changes are hidden.
    """
    if (type(max_bytes) is not int or max_bytes <= 0 or not hasattr(os, 'memfd_create')
            or not hasattr(os, 'MFD_ALLOW_SEALING') or not hasattr(os, 'O_NOFOLLOW')
            or any(not hasattr(fcntl, name) for name in ('F_ADD_SEALS', 'F_GET_SEALS',
                       'F_SEAL_SEAL', 'F_SEAL_WRITE', 'F_SEAL_GROW', 'F_SEAL_SHRINK'))):
        raise InvalidBackup('sealed source snapshot unavailable')
    source_fd = snapshot_fd = None
    try:
        source_fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        before = os.fstat(source_fd)
        if not stat.S_ISREG(before.st_mode) or not 0 < before.st_size <= max_bytes:
            raise InvalidBackup('backup source unavailable or exceeds snapshot limit')
        snapshot_fd = os.memfd_create('devps-backup', os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC)
        copied = 0
        while True:
            chunk = os.read(source_fd, min(1024 * 1024, max_bytes + 1 - copied))
            if not chunk:
                break
            copied += len(chunk)
            if copied > max_bytes:
                raise InvalidBackup('backup exceeds snapshot limit')
            view = memoryview(chunk)
            while view:
                written = os.write(snapshot_fd, view)
                if written <= 0:
                    raise InvalidBackup('cannot create sealed source snapshot')
                view = view[written:]
        after = os.fstat(source_fd)
        path_after = os.stat(path, follow_symlinks=False)
        if (copied != before.st_size or
                (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) !=
                (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns) or
                (path_after.st_dev, path_after.st_ino) != (after.st_dev, after.st_ino)):
            raise InvalidBackup('backup source changed during snapshot')
        seals = fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL
        fcntl.fcntl(snapshot_fd, fcntl.F_ADD_SEALS, seals)
        if fcntl.fcntl(snapshot_fd, fcntl.F_GET_SEALS) & seals != seals:
            raise InvalidBackup('snapshot seals could not be verified')
        os.lseek(snapshot_fd, 0, os.SEEK_SET)
        result = os.fdopen(snapshot_fd, 'rb')
        snapshot_fd = None
        return result
    except InvalidBackup:
        raise
    except (OSError, ValueError, OverflowError):
        raise InvalidBackup('cannot create sealed source snapshot') from None
    finally:
        if source_fd is not None:
            os.close(source_fd)
        if snapshot_fd is not None:
            os.close(snapshot_fd)


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidBackup('duplicate manifest key')
        result[key] = value
    return result


def _valid_name(name):
    if (not name or name.startswith('/') or '\\' in name
            or any(ord(char) < 32 or ord(char) == 127 for char in name)):
        return False
    parts = name.rstrip('/').split('/')
    return bool(parts) and all(part not in ('', '.', '..') for part in parts)


def _check_central_directory(source, file_size, max_archive_bytes, max_central_bytes, max_entries):
    """Bound and count the directory before ZipFile allocates its entry list.

    This accepts ordinary single-disk ZIP files only. ZIP64 and appended data
    are deliberately blocked until their metadata can be validated safely.
    """
    if file_size > max_archive_bytes or file_size < 22:
        raise InvalidBackup('archive size outside inspection limits')
    tail_size = min(file_size, 22 + 65535)
    source.seek(file_size - tail_size)
    tail = source.read(tail_size)
    offset = tail.rfind(b'PK\x05\x06')
    if offset < 0 or len(tail) - offset < 22:
        raise InvalidBackup('archive directory record missing')
    _, disk, directory_disk, disk_count, count, size, start, comment = struct.unpack_from(
        '<4s4H2LH', tail, offset)
    eocd_offset = file_size - tail_size + offset
    if (offset + 22 + comment != len(tail) or disk or directory_disk or disk_count != count
            or count == 0xffff or size == 0xffffffff or start == 0xffffffff
            or count > max_entries or size > max_central_bytes or start + size != eocd_offset):
        raise InvalidBackup('archive directory exceeds limits or uses unsupported format')
    source.seek(start)
    position = start
    actual_count = 0
    while position < eocd_offset:
        header = source.read(46)
        if len(header) != 46 or header[:4] != b'PK\x01\x02':
            raise InvalidBackup('archive directory is malformed')
        name_len, extra_len, comment_len = struct.unpack_from('<HHH', header, 28)
        position += 46 + name_len + extra_len + comment_len
        actual_count += 1
        if position > eocd_offset or actual_count > max_entries:
            raise InvalidBackup('archive directory exceeds limits')
        source.seek(position)
    if actual_count != count:
        raise InvalidBackup('archive entry count is inconsistent')
    source.seek(0)


def inspect_backup(path, *, max_uncompressed=2 * 1024 ** 3, max_entries=10000,
                   max_archive_bytes=2 * 1024 ** 3, max_central_bytes=16 * 1024 ** 2,
                   _snapshot=None):
    """Inspect a local ZIP without extracting it; always return BLOCKED on success.

    Exceptions deliberately contain no path, manifest content or archive member
    names. The limits are conservative inspection bounds, not capacity checks.
    """
    if (type(max_uncompressed) is not int or max_uncompressed <= 0
            or type(max_entries) is not int or max_entries <= 0
            or type(max_archive_bytes) is not int or max_archive_bytes <= 0
            or type(max_central_bytes) is not int or max_central_bytes <= 0
            or not hasattr(os, 'O_NOFOLLOW')):
        raise InvalidBackup('invalid inspection limits or unsupported platform')
    try:
        if _snapshot is None:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        else:
            seals = fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL
            if fcntl.fcntl(_snapshot.fileno(), fcntl.F_GET_SEALS) & seals != seals:
                raise InvalidBackup('snapshot is not sealed')
            fd = os.dup(_snapshot.fileno())
        with os.fdopen(fd, 'rb') as source:
            before = os.fstat(source.fileno())
            if not stat.S_ISREG(before.st_mode):
                raise InvalidBackup('backup source is not a regular file')
            _check_central_directory(source, before.st_size, max_archive_bytes, max_central_bytes, max_entries)
            with zipfile.ZipFile(source) as archive:
                entries = archive.infolist()
                if not entries or len(entries) > max_entries:
                    raise InvalidBackup('archive entry limit exceeded')
                names = set()
                files = set()
                total = 0
                for entry in entries:
                    name = entry.filename
                    kind = stat.S_IFMT(entry.external_attr >> 16) if entry.create_system == 3 else 0
                    normalized = name.rstrip('/')
                    if (entry.orig_filename != name or not _valid_name(name) or normalized in names or entry.flag_bits & 1
                            or kind not in (0, stat.S_IFREG, stat.S_IFDIR)
                            or (kind == stat.S_IFDIR and not entry.is_dir())
                            or (kind == stat.S_IFREG and entry.is_dir())
                            or entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
                        raise InvalidBackup('archive contains an unsafe or unsupported entry')
                    names.add(normalized)
                    if not entry.is_dir():
                        files.add(normalized)
                    total += entry.file_size
                    if total > max_uncompressed:
                        raise InvalidBackup('archive size limit exceeded')
                if any('/'.join(name.split('/')[:i]) in files for name in names
                       for i in range(1, len(name.split('/')))):
                    raise InvalidBackup('archive contains conflicting entry paths')
                has_filestore_files = any(name.startswith('filestore/') for name in files)
                if 'manifest.json' not in files or 'dump.sql' not in files:
                    raise InvalidBackup('archive lacks required backup components')
                manifest_info = archive.getinfo('manifest.json')
                if manifest_info.file_size > 1024 * 1024 or archive.getinfo('dump.sql').file_size == 0:
                    raise InvalidBackup('backup metadata or database dump is invalid')
                manifest = json.loads(archive.read(manifest_info).decode('utf-8'), object_pairs_hook=_unique_object)
                if not isinstance(manifest, dict) or manifest.get('version') not in ('13.0', '13.0+e'):
                    raise InvalidBackup('backup version is unsupported or unverified')
                version_info = manifest.get('version_info')
                if version_info is not None and (not isinstance(version_info, list)
                                                  or len(version_info) < 2
                                                  or version_info[:2] != [13, 0]):
                    raise InvalidBackup('backup version metadata conflicts')
                # Read every file to check CRC and decompression errors without
                # writing backup content or allocating an entire dump in memory.
                for entry in entries:
                    if not entry.is_dir():
                        with archive.open(entry) as member:
                            while member.read(1024 * 1024):
                                pass
            after = os.fstat(source.fileno())
            path_after = os.stat(path, follow_symlinks=False) if _snapshot is None else after
            if (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) != (
                    after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns):
                raise InvalidBackup('backup changed during inspection')
            if (path_after.st_dev, path_after.st_ino) != (after.st_dev, after.st_ino):
                raise InvalidBackup('backup source changed during inspection')
    except InvalidBackup:
        raise
    except (OSError, ValueError, UnicodeError, RuntimeError, EOFError, zipfile.BadZipFile,
            NotImplementedError, OverflowError, zlib.error):
        raise InvalidBackup('backup unavailable, malformed or unsupported') from None
    unverified = ('target identity and conflicts', 'source authorization', 'capacity',
                  'database compatibility', 'filestore completeness', 'outbound isolation',
                  'disabled email, cron and webhook')
    return {'status': 'BLOCKED', 'archive_checks_passed': has_filestore_files,
            'reason': 'restore prerequisites not verified',
            'unverified': unverified}


def inspect_snapshot(snapshot, **limits):
    """Inspect a sealed snapshot without reopening its original source path."""
    return inspect_backup(None, _snapshot=snapshot, **limits)
