"""Start or stop explicitly bound workspace services without deleting data.

Metadata comparison detects mismatches but is not ownership or readiness
evidence. The operator must trust the daemon, images and selected services.
"""


def verify_binding(name, target, registration, expected, adapter, inspector):
    """Verify declared metadata against the registration; never mutate services."""
    try:
        if (registration['status'] != 'IDENTIFIED' or registration['endpoint'] != adapter.endpoint
                or expected['endpoint'] != registration['endpoint']
                or expected['daemon_id'] != registration['daemon_id']
                or expected['database'] != target['database']
                or expected['project'] != 'devps-' + name):
            raise ValueError('Workspace, database, or daemon binding does not match.')
        services = expected['services']
        if not isinstance(services, list) or len(services) != 2:
            raise ValueError('Exactly one Odoo and one database service are required.')
        by_name = {service['name']: service for service in services}
        if set(by_name) != {'db', 'odoo'}:
            raise ValueError('Exactly one Odoo and one database service are required.')
        ids = [by_name['db']['container_id'], by_name['odoo']['container_id']]
        if (any(not isinstance(item, str) for item in ids) or len(set(ids)) != 2
                or sorted(ids) != sorted(registration['container_ids'])):
            raise ValueError('Service containers do not match the registration.')
        db_mounts, odoo_mounts = by_name['db']['mounts'], by_name['odoo']['mounts']
        project = 'devps-' + name
        resources = registration.get('resources')
        if resources is not None:
            from .workspace import _validate_resources
            _validate_resources(name, resources)
            if expected.get('network_ids') != {resources['network']: resources['network_id']}:
                raise ValueError('Workspace network identity does not match.')
        expected_db = {'purpose': 'database', 'type': 'volume', 'source': resources['db_volume'] if resources else project + '_pgdata',
                       'target': '/var/lib/postgresql/data', 'read_only': False}
        expected_code = {'purpose': 'code', 'type': 'bind', 'source': target['path'],
                         'target': '/mnt/extra-addons', 'read_only': False}
        expected_filestore = {'purpose': 'filestore', 'type': 'volume', 'source': resources['filestore_volume'] if resources else project + '_filestore',
                              'target': '/var/lib/odoo', 'read_only': False}
        if (not isinstance(db_mounts, list) or not isinstance(odoo_mounts, list)
                or [mount for mount in db_mounts if mount.get('purpose') == 'database'] != [expected_db]
                or [mount for mount in odoo_mounts if mount.get('purpose') == 'filestore'] != [expected_filestore]
                or [mount for mount in odoo_mounts if mount.get('purpose') == 'code'] != [expected_code]):
            raise ValueError('Workspace code, database, or filestore mount does not match.')
        evidence = inspector(expected)
        if not isinstance(evidence, dict) or evidence.get('expected_metadata_matches') is not True:
            raise ValueError('Service metadata does not match the expected targets.')
        daemon = registration['daemon_id']
        if adapter.daemon_id() != daemon or any(adapter.container_id(item) != item for item in ids):
            raise ValueError('Daemon or container identity no longer matches.')
        return ids
    except (KeyError, TypeError, AttributeError, OSError):
        raise ValueError('Workspace binding or service evidence is invalid.') from None


def run_lifecycle(operation, name, target, registration, expected, adapter, inspector, *, authorized=False,
                  service='workspace'):
    def blocked(reason):
        return {'status': 'BLOCKED', 'changed': [], 'reason': reason, 'readiness_verified': False}

    if operation not in ('start', 'stop') or service not in ('workspace', 'odoo') or authorized is not True:
        return blocked('Explicit authorization and a supported operation are required.')
    changed = []
    attempting = None
    try:
        ids = verify_binding(name, target, registration, expected, adapter, inspector)
        daemon = registration['daemon_id']
        if service == 'odoo':
            if operation == 'start' and not adapter.database_ready(ids[0]):
                return blocked('Database is unavailable; Odoo was not started.')
            ordered = [ids[1]]
        else:
            ordered = ids if operation == 'start' else list(reversed(ids))
        for item in ordered:
            if adapter.daemon_id() != daemon or adapter.container_id(item) != item:
                return {'status': 'PARTIAL' if changed else 'BLOCKED', 'changed': changed,
                        'reason': 'Daemon or container identity changed during operation.', 'readiness_verified': False}
            attempting = item
            if not adapter.change_state(operation, item):
                return {'status': 'PARTIAL', 'changed': changed, 'uncertain': item,
                        'reason': 'Container operation failed or its result is unknown.', 'readiness_verified': False}
            changed.append(item)
            attempting = None
            if operation == 'start' and item == ids[0]:
                if not adapter.database_ready(item):
                    return {'status': 'PARTIAL', 'changed': changed,
                            'reason': 'Database readiness check failed; Odoo was not started.', 'readiness_verified': False}
        return {'status': 'OK', 'changed': changed, 'reason': 'Commands completed; Odoo readiness not verified.',
                'readiness_verified': False}
    except (KeyError, TypeError, ValueError, AttributeError, OSError):
        if changed or attempting is not None:
            return {'status': 'PARTIAL', 'changed': changed, 'uncertain': attempting,
                    'reason': 'Operation or follow-up verification failed.', 'readiness_verified': False}
        return blocked('Workspace binding or service evidence is invalid.')
