"""Inspect one addon at the workspace's configured addons root."""

import ast
import os
import re
import stat


def inspect_addon(root, name):
    if (not isinstance(root, str) or not os.path.isabs(root) or os.path.normpath(root) != root
            or not isinstance(name, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', name)
            or any(ord(char) < 32 or ord(char) == 127 for char in root)):
        raise ValueError('invalid addon target')
    directory = manifest = None
    try:
        directory = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        for component in [part for part in root.split('/') if part] + [name]:
            next_fd = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = next_fd
        manifest = os.open('__manifest__.py', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        info = os.fstat(manifest)
        if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= 1024 * 1024:
            raise ValueError('addon manifest unavailable or too large')
        chunks = bytearray()
        while len(chunks) <= 1024 * 1024:
            data = os.read(manifest, min(65536, 1024 * 1024 + 1 - len(chunks)))
            if not data:
                break
            chunks.extend(data)
        if len(chunks) > 1024 * 1024:
            raise ValueError('addon manifest unavailable or too large')
        values = ast.literal_eval(bytes(chunks).decode('utf-8'))
        if (not isinstance(values, dict) or not isinstance(values.get('name'), str)
                or type(values.get('installable', True)) is not bool or not values.get('installable', True)):
            raise ValueError('addon is not installable or its manifest is invalid')
        return {'status': 'found', 'name': name}
    except (OSError, UnicodeError, SyntaxError, TypeError, RecursionError, ValueError):
        raise ValueError('addon or manifest unavailable or unsafe') from None
    finally:
        if manifest is not None:
            os.close(manifest)
        if directory is not None:
            os.close(directory)
