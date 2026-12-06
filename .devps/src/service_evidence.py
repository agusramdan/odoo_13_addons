"""Read-only comparison of explicitly expected Docker service metadata.

Inspection is not proof of ownership, readiness, database identity, secret
contents or outbound isolation. Inputs must come from a trusted template or
configuration and from the operator's explicitly selected daemon and IDs.
"""

import json
import os
import re


UNVERIFIED = ('resource ownership', 'database identity', 'filestore contents',
              'secret content', 'service readiness', 'outbound isolation')
_ID = re.compile(r'[a-f0-9]{64}')
_NAME = re.compile(r'[a-z][a-z0-9_-]{0,62}')


class DockerServiceAdapter:
    """Read only selected Docker fields through a socket-pinned Docker adapter."""

    def __init__(self, docker_adapter):
        self._docker_adapter = docker_adapter
        self.endpoint = docker_adapter.endpoint

    @classmethod
    def from_socket(cls, endpoint):
        from .workspace import DockerContainerAdapter
        return cls(DockerContainerAdapter(endpoint, max_output=65536))

    def daemon_id(self):
        return self._docker_adapter.daemon_id()

    def inspect_container(self, container_id):
        if not isinstance(container_id, str) or not _ID.fullmatch(container_id):
            return None
        # Do not request Config.Env, command, whole configuration, or secret data.
        template = ('{{json .Id}}\n{{json .Image}}\n{{json .State.Status}}\n'
                    '{{json (index .Config.Labels "com.docker.compose.project")}}\n'
                    '{{json (index .Config.Labels "com.docker.compose.service")}}\n'
                    '{{json .Mounts}}\n{{json .NetworkSettings.Networks}}')
        result = self._docker_adapter._docker('inspect', '--type', 'container', '--format', template, container_id)
        if result is None or result[0] != 0:
            return None
        try:
            fields = result[1].splitlines()
            if len(fields) != 7:
                return None
            cid, image, state, project, service, mounts, networks = [json.loads(line) for line in fields]
            if not isinstance(mounts, list) or not isinstance(networks, dict):
                return None
            projected = []
            for item in mounts:
                kind = item['Type']
                if kind not in ('bind', 'volume') or type(item['RW']) is not bool:
                    return None
                projected.append({'type': kind, 'source': item['Name'] if kind == 'volume' else item['Source'],
                                  'target': item['Destination'], 'read_only': not item['RW']})
            network_ids = {name: value['NetworkID'] for name, value in networks.items()}
            if any(not isinstance(value, str) or not _ID.fullmatch(value) for value in network_ids.values()):
                return None
            return {'id': cid, 'image_id': image, 'state': state, 'project': project,
                    'service': service, 'mounts': projected, 'networks': sorted(networks), 'network_ids': network_ids}
        except (ValueError, KeyError, TypeError, AttributeError):
            return None


def _valid_expected(expected):
    fields = {'daemon_id', 'endpoint', 'project', 'database', 'services'}
    if not isinstance(expected, dict) or set(expected) not in (fields, fields | {'network_ids'}):
        raise ValueError('incomplete expected service identity')
    if 'network_ids' in expected and (not isinstance(expected['network_ids'], dict)
            or not expected['network_ids'] or len(expected['network_ids']) > 32
            or any(not isinstance(key, str) or not _NAME.fullmatch(key) or not isinstance(value, str)
                   or not _ID.fullmatch(value) for key, value in expected['network_ids'].items())):
        raise ValueError('invalid expected network identities')
    daemon, endpoint, project, database, services = (expected[key] for key in
        ('daemon_id', 'endpoint', 'project', 'database', 'services'))
    if (not isinstance(daemon, str) or not re.fullmatch(r'[A-Za-z0-9:._-]{1,128}', daemon)
            or not isinstance(endpoint, str) or not endpoint.startswith('unix:///')
            or not isinstance(project, str) or not _NAME.fullmatch(project)
            or not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)
            or not isinstance(services, list) or not 1 <= len(services) <= 32):
        raise ValueError('invalid expected service identity')
    names, ids, purposes = set(), set(), set()
    for item in services:
        if (not isinstance(item, dict) or set(item) != {'name', 'container_id', 'image_id', 'networks', 'mounts'}
                or not isinstance(item['name'], str) or not _NAME.fullmatch(item['name'])
                or not isinstance(item['container_id'], str) or not _ID.fullmatch(item['container_id'])
                or not isinstance(item['image_id'], str) or not re.fullmatch(r'sha256:[a-f0-9]{64}', item['image_id'])
                or not isinstance(item['networks'], list) or not 1 <= len(item['networks']) <= 32
                or not isinstance(item['mounts'], list) or not 1 <= len(item['mounts']) <= 64):
            raise ValueError('invalid expected service identity')
        if item['name'] in names or item['container_id'] in ids:
            raise ValueError('duplicate expected service identity')
        names.add(item['name'])
        ids.add(item['container_id'])
        if (any(not isinstance(net, str) or not _NAME.fullmatch(net) for net in item['networks'])
                or len(set(item['networks'])) != len(item['networks'])):
            raise ValueError('invalid expected network identity')
        targets = set()
        for mount in item['mounts']:
            if (not isinstance(mount, dict) or set(mount) != {'purpose', 'type', 'source', 'target', 'read_only'}
                    or mount['purpose'] not in ('code', 'database', 'filestore', 'secret')
                    or mount['type'] not in ('bind', 'volume') or type(mount['read_only']) is not bool
                    or not isinstance(mount['source'], str) or not isinstance(mount['target'], str)
                    or not mount['target'].startswith('/') or os.path.normpath(mount['target']) != mount['target']
                    or any(ord(c) < 32 or ord(c) == 127 for c in mount['source'] + mount['target'])):
                raise ValueError('invalid expected mount identity')
            if (mount['type'] == 'bind' and (not mount['source'].startswith('/')
                    or os.path.normpath(mount['source']) != mount['source'])):
                raise ValueError('invalid expected bind mount')
            if mount['type'] == 'volume' and not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,127}', mount['source']):
                raise ValueError('invalid expected volume')
            if mount['target'] in targets:
                raise ValueError('duplicate expected mount target')
            targets.add(mount['target'])
            purposes.add(mount['purpose'])
    if not {'code', 'database', 'filestore'}.issubset(purposes):
        raise ValueError('expected code, database and filestore mounts are required')


def inspect_services(expected, adapter):
    """Compare only expected fields; do not print raw inspect data or secrets."""
    _valid_expected(expected)
    verdict = {'status': 'BLOCKED', 'expected_metadata_matches': False,
               'unverified': UNVERIFIED, 'checks': []}
    if adapter.endpoint != expected['endpoint'] or adapter.daemon_id() != expected['daemon_id']:
        verdict['checks'].append('daemon identity mismatch or unavailable')
        return verdict
    matched = True
    for item in expected['services']:
        actual = adapter.inspect_container(item['container_id'])
        if not isinstance(actual, dict):
            verdict['checks'].append('service metadata unavailable')
            matched = False
            continue
        expected_mounts = [{key: mount[key] for key in ('type', 'source', 'target', 'read_only')}
                           for mount in item['mounts']]
        service_match = (actual.get('id') == item['container_id']
                         and actual.get('image_id') == item['image_id']
                         and actual.get('project') == expected['project']
                         and actual.get('service') == item['name']
                         and isinstance(actual.get('mounts'), list)
                         and len(actual['mounts']) == len(expected_mounts)
                         and all(mount in actual['mounts'] for mount in expected_mounts)
                         and isinstance(actual.get('networks'), list)
                         and all(isinstance(network, str) for network in actual['networks'])
                         and sorted(actual['networks']) == sorted(item['networks']))
        if 'network_ids' in expected:
            service_match = service_match and actual.get('network_ids') == {
                name: expected['network_ids'].get(name) for name in item['networks']}
        verdict['checks'].append('service metadata matched' if service_match else 'service metadata mismatch')
        matched = matched and service_match
    if adapter.daemon_id() != expected['daemon_id']:
        verdict['checks'].append('daemon identity changed during inspection')
        matched = False
    verdict['expected_metadata_matches'] = matched
    return verdict
