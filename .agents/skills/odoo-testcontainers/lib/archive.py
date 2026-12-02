"""Build a confined archive without following links or special files."""
import io
import os
import stat
import tarfile
import ast
import re
from pathlib import Path


def dependency_archive(repo, module):
    root = Path(repo).resolve(strict=True)
    pending = [module]
    seen = set()
    output = BoundedArchive()
    with tarfile.open(fileobj=output, mode='w') as combined:
        while pending:
            name = pending.pop()
            if not isinstance(name, str) or not re.fullmatch(r'[a-z][a-z0-9_]*', name):
                raise ValueError('invalid dependency name')
            if name in seen:
                continue
            seen.add(name)
            candidates = []
            for directory, dirs, files in os.walk(root, followlinks=False, onerror=lambda exc: (_ for _ in ()).throw(exc)):
                for entry in dirs + files:
                    path = Path(directory) / entry
                    if path.is_symlink():
                        raise ValueError('linked path forbidden')
                if name in dirs:
                    candidate = Path(directory) / name
                    manifest = candidate / '__manifest__.py'
                    if os.path.lexists(manifest):
                        candidates.append(candidate)
            if not candidates:
                if name == module:
                    raise ValueError('missing target')
                continue  # Odoo image may provide this dependency.
            if len(candidates) != 1:
                raise ValueError('ambiguous addon')
            candidate = candidates[0]
            fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                for part in candidate.parent.relative_to(root).parts:
                    child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                    os.close(fd)
                    fd = child
                data = addon_archive(fd, name)
            finally:
                os.close(fd)
            with tarfile.open(fileobj=io.BytesIO(data), mode='r:') as source:
                manifest = source.extractfile(name + '/__manifest__.py')
                if manifest is None:
                    raise ValueError('missing manifest')
                try:
                    raw = manifest.read(1024 * 1024 + 1)
                    if len(raw) > 1024 * 1024:
                        raise ValueError('manifest too large')
                    parsed = ast.literal_eval(raw.decode('utf-8'))
                except (SyntaxError, UnicodeError) as exc:
                    raise ValueError('invalid manifest') from exc
                if not isinstance(parsed, dict) or not isinstance(parsed.get('depends', []), list):
                    raise ValueError('invalid dependencies')
                pending.extend(parsed.get('depends', []))
                for entry in source:
                    combined.addfile(entry, source.extractfile(entry) if entry.isfile() else None)
    return output.getvalue()


def upgrade_archive(baseline, target, module):
    def entries(data):
        groups = {}
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:') as source:
            for entry in source:
                name = entry.name.split('/')[0]
                content = source.extractfile(entry).read() if entry.isfile() else None
                groups.setdefault(name, []).append((entry, content))
        return groups

    old, new = entries(baseline), entries(target)
    for name in old.keys() & new.keys() - {module}:
        def signature(group):
            return [(entry.name, entry.type, entry.mode, content) for entry, content in group]
        if signature(old[name]) != signature(new[name]):
            raise ValueError('conflicting baseline dependency: ' + name)
    old.update(new)
    output = BoundedArchive()
    with tarfile.open(fileobj=output, mode='w') as combined:
        for group in old.values():
            for entry, content in group:
                combined.addfile(entry, io.BytesIO(content) if content is not None else None)
    return output.getvalue()


class BoundedArchive(io.BytesIO):
    def write(self, data):
        if self.tell() + len(data) > 64 * 1024 * 1024:
            raise ValueError('archive exceeds 64 MiB')
        return super().write(data)


def addon_archive(parent, module):
    if not module.isidentifier() or '/' in module:
        raise ValueError('invalid module name')
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root = os.dup(parent) if isinstance(parent, int) else os.open(parent, flags)
    output = BoundedArchive()
    try:
        with tarfile.open(fileobj=output, mode='w') as archive:
            def add(directory, name, relative):
                info = os.stat(name, dir_fd=directory, follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode):
                    fd = os.open(name, flags, dir_fd=directory)
                    try:
                        actual = os.fstat(fd)
                        if (actual.st_dev, actual.st_ino) != (info.st_dev, info.st_ino):
                            raise ValueError('source changed during archive')
                        entry = tarfile.TarInfo(relative)
                        entry.type, entry.mode = tarfile.DIRTYPE, 0o755
                        archive.addfile(entry)
                        for child in sorted(os.listdir(fd)):
                            add(fd, child, relative + '/' + child)
                    finally:
                        os.close(fd)
                elif stat.S_ISREG(info.st_mode):
                    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
                    with os.fdopen(fd, 'rb') as source:
                        actual = os.fstat(source.fileno())
                        if not stat.S_ISREG(actual.st_mode) or actual.st_nlink != 1 or (actual.st_dev, actual.st_ino) != (info.st_dev, info.st_ino):
                            raise ValueError('source changed during archive')
                        entry = tarfile.TarInfo(relative)
                        entry.mode, entry.size = 0o644, actual.st_size
                        archive.addfile(entry, source)
                else:
                    raise ValueError('links and special files are forbidden')
            add(root, module, module)
    finally:
        os.close(root)
    return output.getvalue()
