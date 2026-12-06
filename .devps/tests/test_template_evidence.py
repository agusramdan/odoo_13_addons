import importlib.util
import importlib
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

SPEC = importlib.util.spec_from_file_location('template_evidence',
    Path(__file__).resolve().parents[1] / 'src' / 'template_evidence.py')
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)


class TemplateEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.db, self.odoo = 'a' * 64, 'b' * 64
        self.registration = {'status': 'IDENTIFIED', 'endpoint': 'unix:///run/docker.sock',
                             'daemon_id': 'daemon-1', 'container_ids': [self.odoo, self.db]}
        self.target = {'path': '/srv/alpha', 'database': 'alpha_db'}
        self.template = {'name': 'devps-alpha', 'services': {'db': {'image': 'postgres-pinned'},
                                                              'odoo': {'image': 'odoo-pinned'}}}
        self.adapter = Mock(endpoint='unix:///run/docker.sock')
        self.adapter.daemon_id.return_value = 'daemon-1'
        self.adapter.image_id.side_effect = lambda image: 'sha256:' + ('c' if image == 'postgres-pinned' else 'd') * 64
        self.observer = Mock()
        self.observer.inspect_container.side_effect = lambda item: {
            'id': item, 'project': 'devps-alpha', 'service': 'db' if item == self.db else 'odoo'}

    def build(self):
        return module.build_expectations('alpha', self.target, self.registration, self.template,
                                         self.adapter, self.observer)

    def test_derives_service_targets_from_template_and_registered_ids(self):
        result = self.build()
        self.assertEqual(result['project'], 'devps-alpha')
        self.assertEqual(result['database'], 'alpha_db')
        services = {service['name']: service for service in result['services']}
        self.assertEqual(services['db']['container_id'], self.db)
        self.assertEqual(services['odoo']['container_id'], self.odoo)
        self.assertEqual(services['odoo']['mounts'][0]['source'], '/srv/alpha')
        self.assertEqual(services['db']['networks'], ['devps-alpha_default'])

    def test_missing_or_duplicate_service_labels_fail_closed(self):
        self.observer.inspect_container.side_effect = lambda item: {'id': item, 'project': 'devps-alpha', 'service': 'db'}
        with self.assertRaises(ValueError):
            self.build()

    def test_daemon_change_or_missing_image_fails_closed(self):
        self.adapter.daemon_id.return_value = 'different'
        with self.assertRaises(ValueError):
            self.build()
        self.adapter.daemon_id.return_value = 'daemon-1'
        self.adapter.image_id.side_effect = None
        self.adapter.image_id.return_value = None
        with self.assertRaises(ValueError):
            self.build()

    def test_created_resources_are_bound_to_exact_network_and_volumes(self):
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        self.addCleanup(sys.path.remove, str(Path(__file__).resolve().parents[1]))
        package_module = importlib.import_module('src.template_evidence')
        lifecycle = importlib.import_module('src.lifecycle')
        resources = {'network': 'devps-alpha-012345abcdef_default', 'network_id': 'e' * 64,
                     'db_volume': '1' * 64, 'filestore_volume': '2' * 64}
        self.registration['resources'] = resources
        result = package_module.build_expectations('alpha', self.target, self.registration, self.template,
                                                   self.adapter, self.observer)
        self.assertEqual(result['network_ids'], {resources['network']: resources['network_id']})
        self.adapter.container_id.side_effect = lambda item: item
        self.assertEqual(lifecycle.verify_binding('alpha', self.target, self.registration, result,
                                                 self.adapter, lambda _: {'expected_metadata_matches': True}),
                         [self.db, self.odoo])
        result['network_ids'][resources['network']] = 'f' * 64
        with self.assertRaises(ValueError):
            lifecycle.verify_binding('alpha', self.target, self.registration, result,
                                     self.adapter, lambda _: {'expected_metadata_matches': True})


if __name__ == '__main__':
    unittest.main()
