"""Provision new, isolated workspace resources without reusing or deleting data."""

import re
import secrets


def provision_workspace(name, target, template, password, daemon_id, adapter, journal, register, revalidate, verify_created,
                        *, authorized=False, trusted_code=False, trusted_daemon=False, start_services=None):
    if authorized is not True or trusted_code is not True or trusted_daemon is not True:
        return {'status': 'BLOCKED', 'reason': 'Explicit authorization and trusted code, images and daemon are required.'}
    attempted = None
    resources = {}
    started = False
    try:
        if (not isinstance(name, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', name)
                or not isinstance(daemon_id, str) or not re.fullmatch(r'[A-Za-z0-9:._-]{1,128}', daemon_id)
                or template['name'] != 'devps-' + name or ',' in target['path']
                or not isinstance(password, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,256}', password)
                or adapter.daemon_id() != daemon_id or not revalidate()):
            raise ValueError('workspace preflight failed')
        images = {role: adapter.image_id(template['services'][role]['image']) for role in ('odoo', 'db')}
        if any(not isinstance(value, str) or not re.fullmatch(r'sha256:[a-f0-9]{64}', value)
               for value in images.values()):
            raise ValueError('pinned images must already be available')
        network_name = 'devps-' + name[:20] + '-' + secrets.token_hex(6) + '_default'
        record = {'version': 1, 'workspace': name, 'daemon_id': daemon_id, 'phase': 'preparing',
                  'network_name': network_name, 'resources': {}, 'uncertain': None}
        journal(dict(record), False)
        steps = (
            ('network_id', lambda: adapter.create_network(network_name)),
            ('db_volume', lambda: adapter.create_volume()),
            ('filestore_volume', lambda: adapter.create_volume()),
            ('db_container', lambda: adapter.create_database_container(name, resources['network_id'],
                                                        resources['db_volume'], images['db'], password)),
            ('odoo_container', lambda: adapter.create_odoo_container(name, resources['network_id'],
                resources['filestore_volume'], images['odoo'], password, target['path'], target['database'])),
        )
        for step, create in steps:
            if adapter.daemon_id() != daemon_id or not revalidate():
                raise ValueError('target changed during creation')
            attempted = step
            record.update(phase='creating', uncertain=step, resources=dict(resources))
            journal(dict(record), True)
            started = True
            value = create()
            if not isinstance(value, str) or not re.fullmatch(r'[a-f0-9]{64}', value):
                raise ValueError('creation result could not be identified')
            resources[step] = value
            attempted = None
            record.update(phase='created', uncertain=None, resources=dict(resources))
            journal(dict(record), True)
        if adapter.daemon_id() != daemon_id or not revalidate():
            raise ValueError('target changed before registration')
        binding = {'network': network_name, 'network_id': resources['network_id'],
                   'db_volume': resources['db_volume'], 'filestore_volume': resources['filestore_volume']}
        if not verify_created([resources['db_container'], resources['odoo_container']], binding):
            raise ValueError('created resource metadata did not match')
        attempted = 'registration'
        record.update(phase='registering', uncertain=attempted, resources=dict(resources))
        journal(dict(record), True)
        register([resources['db_container'], resources['odoo_container']], binding)
        attempted = None
        record.update(phase='registered', uncertain=None)
        journal(dict(record), True)
        if start_services is not None:
            if not callable(start_services) or adapter.daemon_id() != daemon_id or not revalidate():
                raise ValueError('target changed before service start')
            attempted = 'service_start'
            record.update(phase='starting', uncertain=attempted)
            journal(dict(record), True)
            start_result = start_services()
            if not isinstance(start_result, dict) or start_result.get('status') != 'OK':
                raise ValueError('service start failed or is uncertain')
            attempted = None
            record.update(phase='started', uncertain=None)
            journal(dict(record), True)
        return {'status': 'CREATED', 'resources': resources, 'network': network_name,
                'services_started': start_services is not None,
                'reason': 'New resources were created and registered; Odoo readiness is not verified.'}
    except (OSError, ValueError, TypeError, KeyError, AttributeError, KeyboardInterrupt):
        return {'status': 'PARTIAL' if started else 'BLOCKED', 'resources': resources, 'uncertain': attempted,
                'reason': 'Creation could not be completed; no resource was removed and manual inspection may be needed.'}
