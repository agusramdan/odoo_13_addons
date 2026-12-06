"""Build narrowly scoped Odoo commands after target verification.

The builders do not establish container ownership, addon origin, or success;
callers must verify those separately before executing anything.
"""
import re


def odoo_exec_command(container_id, database, operation, module=None):
    if not isinstance(container_id, str) or not re.fullmatch(r'[0-9a-f]{64}', container_id):
        raise ValueError('a full container ID is required')
    if not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database):
        raise ValueError('invalid database')
    if operation not in ('init', 'install', 'update', 'shell', 'debug'):
        raise ValueError('unsupported operation')
    if operation in ('install', 'update'):
        if not isinstance(module, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', module):
            raise ValueError('invalid addon name')
    elif module is not None:
        raise ValueError('addon name is not applicable')
    prefix = ['docker', 'exec', container_id]
    if operation == 'debug':
        return prefix + ['python3', '-m', 'debugpy', '--listen', '127.0.0.1:5678', '/usr/bin/odoo',
                         '-c', '/etc/odoo/odoo.conf', '-d', database, '--dev=xml']
    command = prefix + ['odoo']
    if operation == 'shell':
        command.append('shell')
    command.extend(['-c', '/etc/odoo/odoo.conf', '-d', database])
    if operation == 'init':
        command.extend(['-i', 'base', '--without-demo=all', '--stop-after-init'])
    elif operation == 'install':
        command.extend(['-i', module, '--stop-after-init'])
    elif operation == 'update':
        command.extend(['-u', module, '--stop-after-init'])
    return command


def module_state_command(database_container_id, database, module):
    """Return argv and SQL for stdin; callers must verify target and result.

    Supplying SQL via stdin allows psql to perform its quoted variable
    substitution; no shell or database credential is included in argv.
    """
    if not isinstance(database_container_id, str) or not re.fullmatch(r'[0-9a-f]{64}', database_container_id):
        raise ValueError('a full database container ID is required')
    if not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database):
        raise ValueError('invalid database')
    if not isinstance(module, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', module):
        raise ValueError('invalid addon name')
    return (['docker', 'exec', '-i', database_container_id, 'psql', '-X', '-v', 'ON_ERROR_STOP=1',
             '-v', 'module=' + module, '-U', 'odoo', '-d', database, '-A', '-t'],
            "SELECT state FROM ir_module_module WHERE name = :'module';\n")
