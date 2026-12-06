"""Generate a non-secret Compose document; never create Docker resources.

The caller must independently verify image provenance, target daemon, resource
conflicts, and secret accessibility before any service is started. Compose
env_file values become container environment variables visible to Docker users.
"""

import json
import os
import re
import stat


def _safe_path(path):
    return (isinstance(path, str) and os.path.isabs(path) and path != '/'
            and os.path.normpath(path) == path and '$' not in path
            and not any(ord(char) < 32 or ord(char) == 127 for char in path))


def _check_secret_env(path):
    """Inspect a private no-symlink env file outside any Git working tree."""
    if not _safe_path(path) or not hasattr(os, 'O_NOFOLLOW'):
        raise ValueError('invalid secret file path')
    fd = None
    try:
        fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        parts = path.split('/')[1:]
        for part in parts[:-1]:
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
            info = os.fstat(fd)
            sticky_root = info.st_uid == 0 and bool(info.st_mode & stat.S_ISVTX)
            if info.st_uid not in (0, os.getuid()) or (info.st_mode & 0o022 and not sticky_root):
                raise ValueError('secret directory has unsafe ownership or permissions')
            try:
                os.stat('.git', dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise ValueError('secret file must be outside Git worktrees')
        secret_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        try:
            info = os.fstat(secret_fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077
                    or info.st_nlink != 1 or not 0 < info.st_size <= 4096):
                raise ValueError('secret file must be private and owned by the user')
            with os.fdopen(secret_fd, 'r', encoding='utf-8') as stream:
                secret_fd = None
                lines = stream.read(4097).splitlines()
        finally:
            if secret_fd is not None:
                os.close(secret_fd)
        if len(lines) != 2:
            raise ValueError('secret env file must have matching PASSWORD and POSTGRES_PASSWORD entries')
        values = {}
        for line in lines:
            key, sep, value = line.partition('=')
            if (not sep or key not in ('PASSWORD', 'POSTGRES_PASSWORD') or key in values
                    or not re.fullmatch(r'[A-Za-z0-9_-]{16,256}', value)):
                raise ValueError('secret env file has an invalid format')
            values[key] = value
        if set(values) != {'PASSWORD', 'POSTGRES_PASSWORD'} or values['PASSWORD'] != values['POSTGRES_PASSWORD']:
            raise ValueError('database secret entries must match')
        return values['PASSWORD']
    except (OSError, UnicodeError):
        raise ValueError('secret file unavailable or unsafe')
    finally:
        if fd is not None:
            os.close(fd)


def build_template(name, code_path, database, secret_env_file, odoo_image, postgres_image):
    """Construct a Compose JSON mapping; no credential value is returned."""
    if not isinstance(name, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', name):
        raise ValueError('invalid workspace name')
    if not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database):
        raise ValueError('invalid database name')
    if (not _safe_path(code_path) or not os.path.isdir(code_path)
            or os.path.realpath(code_path) != code_path):
        raise ValueError('workspace code path must be an existing no-symlink directory')
    if (not isinstance(odoo_image, str) or not re.fullmatch(r'odoo:13\.0@sha256:[a-f0-9]{64}', odoo_image)
            or not isinstance(postgres_image, str) or not re.fullmatch(r'postgres:10@sha256:[a-f0-9]{64}', postgres_image)):
        raise ValueError('versioned Odoo 13 and PostgreSQL 10 digest references are required')
    if not _safe_path(secret_env_file) or os.path.commonpath((code_path, secret_env_file)) == code_path:
        raise ValueError('secret must be outside the workspace code directory')
    _check_secret_env(secret_env_file)
    return {
        'name': 'devps-' + name,
        'services': {
            'db': {'image': postgres_image, 'env_file': [secret_env_file],
                   'environment': {'POSTGRES_USER': 'odoo', 'POSTGRES_DB': 'postgres'},
                   'volumes': ['pgdata:/var/lib/postgresql/data']},
            'odoo': {'image': odoo_image, 'env_file': [secret_env_file],
                     'environment': {'HOST': 'db', 'USER': 'odoo'},
                     'command': ['odoo', '-d', database, '--db-filter=^' + database + '$$'],
                     'depends_on': ['db'],
                     'volumes': [{'type': 'bind', 'source': code_path, 'target': '/mnt/extra-addons',
                                  'bind': {'create_host_path': False}}, 'filestore:/var/lib/odoo']},
        },
        'volumes': {'pgdata': {}, 'filestore': {}},
    }


def write_template(directory_fd, filename, value):
    """Write a validated candidate exclusively, preserving pre-existing files."""
    if not isinstance(filename, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}', filename):
        raise ValueError('invalid output filename')
    try:
        services = value['services']
        expected = build_template(value['name'][len('devps-'):], services['odoo']['volumes'][0]['source'],
                                  services['odoo']['command'][2], services['db']['env_file'][0],
                                  services['odoo']['image'], services['db']['image'])
        if value != expected:
            raise ValueError('template was modified or is invalid')
        info = os.fstat(directory_fd)
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022:
            raise ValueError('output directory is unsafe')
        fd = os.open(filename, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory_fd)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(value, stream, indent=2, sort_keys=True)
            stream.write('\n')
            stream.flush()
            os.fsync(stream.fileno())
        os.fsync(directory_fd)
    except (OSError, KeyError, IndexError, TypeError):
        raise ValueError('template could not be written; file may exist or be incomplete')


def read_template(directory_fd, filename, name, code_path, database, secret_env_file):
    """Read a private template and reconstruct it from the configured target."""
    if not isinstance(filename, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,127}', filename):
        raise ValueError('invalid template filename')

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate template field')
            result[key] = value
        return result

    try:
        info = os.fstat(directory_fd)
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('private template directory required')
        fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
        with os.fdopen(fd, 'rb') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or info.st_nlink != 1 or info.st_size > 65536):
                raise ValueError('unsafe template file')
            contents = stream.read(65537)
        if len(contents) > 65536:
            raise ValueError('unsafe template file')
        value = json.loads(contents, object_pairs_hook=unique)
        services = value['services']
        expected = build_template(name, code_path, database, secret_env_file,
                                  services['odoo']['image'], services['db']['image'])
        if value != expected:
            raise ValueError('template no longer matches workspace configuration')
        return value
    except (OSError, UnicodeError, KeyError, TypeError, json.JSONDecodeError):
        raise ValueError('workspace template unavailable or invalid') from None
