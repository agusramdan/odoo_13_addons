"""Non-executing restore plan with explicitly unverified observations.

Probe results are caller-supplied assertions, not independent evidence. No
result from this module authorizes a database, filestore or Odoo mutation.
"""

import os
import re


class RestorePlanError(ValueError):
    """Invalid planning input; contains no source or target values."""


def _valid_target(target):
    if not isinstance(target, dict) or set(target) != {'workspace', 'daemon_id', 'daemon_socket', 'database', 'filestore'}:
        return False
    workspace, daemon, socket, database, filestore = (
        target[k] for k in ('workspace', 'daemon_id', 'daemon_socket', 'database', 'filestore'))
    return (isinstance(workspace, str) and re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', workspace)
            and isinstance(daemon, str) and re.fullmatch(r'[A-Za-z0-9:._-]{1,128}', daemon)
            and isinstance(socket, str) and socket.startswith('unix:///')
            and os.path.normpath(socket[7:]) == socket[7:] and socket[7:] != '/'
            and not any(ord(char) < 32 or ord(char) == 127 for char in socket)
            and isinstance(database, str) and re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)
            and database not in ('postgres', 'template0', 'template1')
            and isinstance(filestore, str) and os.path.isabs(filestore) and filestore != '/'
            and os.path.normpath(filestore) == filestore
            and not any(ord(char) < 32 or ord(char) == 127 for char in filestore))


def plan_restore(source, target, probe, *, required_bytes):
    """Describe intended actions and reported prerequisites without mutation.

    ``source`` contains caller assertions about archive inspection and seals;
    ``probe`` exposes read-only database_exists, filestore_exists,
    available_bytes and outbound_isolation methods. The size is a caller
    estimate, not proof of capacity on all volumes. Results remain BLOCKED
    even when every assertion is positive because their provenance, source
    compatibility, exclusivity and isolation have not been established.
    """
    if (not isinstance(source, dict) or source.get('archive_checks_passed') is not True
            or source.get('snapshot_sealed') is not True or not _valid_target(target)
            or type(required_bytes) is not int or required_bytes <= 0):
        raise RestorePlanError('invalid or incomplete restore planning input')
    observations = {}
    conflicts = []
    for key, method in (('database_exists', 'database_exists'), ('filestore_exists', 'filestore_exists'),
                        ('available_bytes', 'available_bytes'), ('outbound_isolation', 'outbound_isolation')):
        try:
            value = getattr(probe, method)(dict(target))
            if key.endswith('_exists'):
                value = value if type(value) is bool else None
            elif key == 'available_bytes':
                value = value if type(value) is int and value >= 0 else None
            else:
                value = value if value in ('verified', 'unknown', 'not_isolated') and isinstance(value, str) else None
            observations[key] = value
        except Exception:
            observations[key] = None
    for key, label in (('database_exists', 'database'), ('filestore_exists', 'filestore')):
        if observations[key] is True:
            conflicts.append(label + ' target already exists')
        elif observations[key] is None:
            conflicts.append(label + ' target availability unknown')
    if observations['available_bytes'] is None:
        conflicts.append('available capacity unknown')
    elif observations['available_bytes'] < required_bytes:
        conflicts.append('reported capacity is below the estimate')
    if observations['outbound_isolation'] != 'verified':
        conflicts.append('outbound isolation not established')
    steps = [
        {'id': 'verify_outbound_isolation', 'action': 'Verify an isolated restore environment without outbound access.'},
        {'id': 'create_database', 'action': 'Create the named database only if it does not already exist.'},
        {'id': 'restore_dump', 'action': 'Restore the inspected database dump in the isolated environment.'},
        {'id': 'restore_filestore', 'action': 'Restore the filestore to a newly created target without overwriting.'},
        {'id': 'disable_outbound_integrations', 'action': 'Disable email, cron and webhooks before starting Odoo.'},
        {'id': 'verify_integrations_disabled', 'action': 'Verify isolation and disabled integrations independently.'},
        {'id': 'start_odoo', 'action': 'Start Odoo only after the preceding checks have been proven.'},
    ]
    for step in steps:
        step['status'] = 'BLOCKED'
    return {'status': 'BLOCKED', 'changes_made': False, 'target': dict(target),
            'required_bytes_estimate': required_bytes, 'observations_unverified': observations,
            'conflicts': conflicts, 'steps': steps,
            'reason': 'Restore adapter, target binding and independent isolation evidence are not verified.'}
