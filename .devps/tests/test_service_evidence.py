import copy
import importlib.util
import json
from pathlib import Path
import unittest
from unittest import mock


SPEC = importlib.util.spec_from_file_location(
    'service_evidence', Path(__file__).resolve().parents[1] / 'src' / 'service_evidence.py')
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class FakeAdapter:
    endpoint = 'unix:///run/docker.sock'

    def __init__(self, snapshots):
        self.snapshots = snapshots
        self.daemon = 'daemon-1'
        self.inspected = []

    def daemon_id(self):
        return self.daemon

    def inspect_container(self, item):
        self.inspected.append(item)
        return copy.deepcopy(self.snapshots.get(item))


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.cid = 'a' * 64
        self.expected = {
            'daemon_id': 'daemon-1', 'endpoint': 'unix:///run/docker.sock',
            'project': 'devps-alpha', 'database': 'alpha_db',
            'services': [{'name': 'odoo', 'container_id': self.cid,
                'image_id': 'sha256:' + 'b' * 64,
                'networks': ['alpha_net'], 'mounts': [
                    {'purpose': 'code', 'type': 'bind', 'source': '/code/private', 'target': '/src', 'read_only': False},
                    {'purpose': 'filestore', 'type': 'volume', 'source': 'alpha-files', 'target': '/files', 'read_only': False},
                    {'purpose': 'database', 'type': 'volume', 'source': 'alpha-db', 'target': '/db', 'read_only': False},
                    {'purpose': 'secret', 'type': 'bind', 'source': '/secret/private', 'target': '/run/secrets/db', 'read_only': True},
                ]}],
        }
        self.snapshot = {'id': self.cid, 'image_id': 'sha256:' + 'b' * 64,
            'state': 'running', 'project': 'devps-alpha', 'service': 'odoo',
            'networks': ['alpha_net'], 'mounts': [
                {'type': m['type'], 'source': m['source'], 'target': m['target'], 'read_only': m['read_only']}
                for m in self.expected['services'][0]['mounts']]}
        self.adapter = FakeAdapter({self.cid: self.snapshot})

    def test_matching_identity_is_evidence_not_readiness(self):
        result = module.inspect_services(self.expected, self.adapter)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertTrue(result['expected_metadata_matches'])
        self.assertIn('database identity', result['unverified'])
        self.assertIn('secret content', result['unverified'])
        self.assertNotIn('/code/private', str(result))
        self.assertNotIn('/secret/private', str(result))

    def test_wrong_daemon_blocks_before_container_inspection(self):
        self.adapter.daemon = 'other-daemon'
        result = module.inspect_services(self.expected, self.adapter)
        self.assertEqual(result['status'], 'BLOCKED')
        self.assertFalse(result['expected_metadata_matches'])
        self.assertEqual(self.adapter.inspected, [])

    def test_wrong_container_mount_project_or_network_fails_closed(self):
        variants = []
        for key, value in [('id', 'c' * 64), ('project', 'other'), ('networks', ['other'])]:
            item = copy.deepcopy(self.snapshot)
            item[key] = value
            variants.append(item)
        item = copy.deepcopy(self.snapshot)
        item['mounts'][3]['read_only'] = False
        variants.append(item)
        for item in variants:
            with self.subTest(item=list(item)):
                self.adapter.snapshots[self.cid] = item
                result = module.inspect_services(self.expected, self.adapter)
                self.assertFalse(result['expected_metadata_matches'])
                self.assertNotIn('/secret/private', str(result))

    def test_missing_mount_role_and_duplicate_containers_are_rejected(self):
        invalid = copy.deepcopy(self.expected)
        invalid['services'][0]['mounts'].pop(2)
        with self.assertRaises(ValueError):
            module.inspect_services(invalid, self.adapter)
        invalid = copy.deepcopy(self.expected)
        invalid['services'].append(copy.deepcopy(invalid['services'][0]))
        with self.assertRaises(ValueError):
            module.inspect_services(invalid, self.adapter)

    def test_secret_env_file_is_not_claimed_as_a_container_mount(self):
        expected = copy.deepcopy(self.expected)
        expected['services'][0]['mounts'].pop()
        self.adapter.snapshots[self.cid]['mounts'].pop()
        result = module.inspect_services(expected, self.adapter)
        self.assertTrue(result['expected_metadata_matches'])
        self.assertIn('secret content', result['unverified'])

    def test_socket_mismatch_does_not_contact_daemon(self):
        self.adapter.endpoint = 'unix:///tmp/other.sock'
        result = module.inspect_services(self.expected, self.adapter)
        self.assertFalse(result['expected_metadata_matches'])
        self.assertEqual(self.adapter.inspected, [])

    def test_real_adapter_selects_only_safe_fields_and_projects_mounts(self):
        client = mock.Mock()
        client.endpoint = 'unix:///run/docker.sock'
        fields = [self.cid, 'sha256:' + 'b' * 64, 'running', 'devps-alpha', 'odoo',
                  [{'Type': 'bind', 'Source': '/secret/private', 'Destination': '/run/secrets/db', 'RW': False}],
                  {'alpha_net': {'NetworkID': 'f' * 64}}]
        client._docker.return_value = (0, '\n'.join(json.dumps(field) for field in fields))
        adapter = module.DockerServiceAdapter(client)
        result = adapter.inspect_container(self.cid)
        self.assertEqual(result['mounts'][0]['target'], '/run/secrets/db')
        command = client._docker.call_args.args
        self.assertEqual(command[:4], ('inspect', '--type', 'container', '--format'))
        self.assertNotIn('Config.Env', command[4])
        self.assertNotIn('Config.Cmd', command[4])
        client._docker.return_value = (0, 'invalid JSON')
        self.assertIsNone(adapter.inspect_container(self.cid))

    def test_invalid_remote_network_types_block_without_exception(self):
        self.snapshot['networks'] = ['alpha_net', None]
        result = module.inspect_services(self.expected, self.adapter)
        self.assertFalse(result['expected_metadata_matches'])

    def test_network_id_must_match_for_provisioned_workspace(self):
        self.expected['network_ids'] = {'alpha_net': 'f' * 64}
        self.snapshot['network_ids'] = {'alpha_net': 'f' * 64}
        self.assertTrue(module.inspect_services(self.expected, self.adapter)['expected_metadata_matches'])
        self.snapshot['network_ids']['alpha_net'] = 'e' * 64
        self.assertFalse(module.inspect_services(self.expected, self.adapter)['expected_metadata_matches'])

    def test_container_inspection_never_echoes_malformed_metadata(self):
        self.adapter.snapshots[self.cid] = {'secret': 'sensitive-value'}
        result = module.inspect_services(self.expected, self.adapter)
        self.assertFalse(result['expected_metadata_matches'])
        self.assertNotIn('sensitive-value', str(result))
