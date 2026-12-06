"""Derive expected workspace service metadata from a validated template."""

import re


def build_expectations(name, target, registration, template, adapter, observer):
    """Bind declared template settings to explicit registered containers.

    Compose labels are used only to assign service roles. The resulting
    expected image, network and mounts must still be inspected independently.
    """
    try:
        if (not isinstance(name, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', name)
                or registration['status'] != 'IDENTIFIED' or registration['endpoint'] != adapter.endpoint
                or registration['daemon_id'] != adapter.daemon_id() or template['name'] != 'devps-' + name):
            raise ValueError('workspace or daemon identity mismatch')
        ids = registration['container_ids']
        if (not isinstance(ids, list) or len(ids) != 2 or len(set(ids)) != 2
                or any(not isinstance(item, str) or not re.fullmatch(r'[a-f0-9]{64}', item) for item in ids)):
            raise ValueError('two registered service containers are required')
        images = {role: adapter.image_id(template['services'][role]['image']) for role in ('db', 'odoo')}
        if any(not isinstance(value, str) or not re.fullmatch(r'sha256:[a-f0-9]{64}', value)
               for value in images.values()):
            raise ValueError('pinned image is unavailable locally')
        project = 'devps-' + name
        roles = {}
        for identity in ids:
            actual = observer.inspect_container(identity)
            if (not isinstance(actual, dict) or actual.get('id') != identity or actual.get('project') != project
                    or actual.get('service') not in ('db', 'odoo') or actual['service'] in roles):
                raise ValueError('service role could not be established')
            roles[actual['service']] = identity
        if set(roles) != {'db', 'odoo'} or adapter.daemon_id() != registration['daemon_id']:
            raise ValueError('daemon or service identity changed during inspection')
        resources = registration.get('resources')
        if resources is not None:
            from .workspace import _validate_resources
            _validate_resources(name, resources)
        network = resources['network'] if resources is not None else project + '_default'
        result = {'daemon_id': registration['daemon_id'], 'endpoint': registration['endpoint'],
                'project': project, 'database': target['database'], 'services': [
                    {'name': 'db', 'container_id': roles['db'], 'image_id': images['db'], 'networks': [network],
                     'mounts': [{'purpose': 'database', 'type': 'volume', 'source': resources['db_volume'] if resources else project + '_pgdata',
                                 'target': '/var/lib/postgresql/data', 'read_only': False}]},
                    {'name': 'odoo', 'container_id': roles['odoo'], 'image_id': images['odoo'], 'networks': [network],
                     'mounts': [{'purpose': 'code', 'type': 'bind', 'source': target['path'],
                                 'target': '/mnt/extra-addons', 'read_only': False},
                                {'purpose': 'filestore', 'type': 'volume', 'source': resources['filestore_volume'] if resources else project + '_filestore',
                                 'target': '/var/lib/odoo', 'read_only': False}]},
                ]}
        if resources is not None:
            result['network_ids'] = {network: resources['network_id']}
        return result
    except (KeyError, TypeError, AttributeError, OSError):
        raise ValueError('workspace template evidence is incomplete') from None
