import importlib.util
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('discovery_test_helpers', Path(__file__).with_name('test_trust_state.py'))
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)
load_trust_registry = helpers.load_trust_registry


class DiscoveryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load_trust_registry()

    def issuer(self, issuer='https://issuer.example/path/'):
        module = self.module

        class Issuer(module.OidcResourceIssuer):
            id = 1
            state = 'draft'
            active = True
            def __init__(self):
                self.issuer = issuer
                self.values = {}
                self.env = Mock()
                self.env.cr.fetchone.return_value = (self.id,)
            def invalidate_cache(self, fields):
                pass
            def ensure_one(self):
                return self
            def _registry_role(self, group):
                return True
            def check_access_rights(self, operation):
                pass
            def check_access_rule(self, operation):
                pass
            def write(self, values):
                self.values.update(values)
        return Issuer()

    def test_archived_issuer_rejected_before_fetch(self):
        record = self.issuer()
        record.active = False
        with patch.object(self.module, 'fetch_json') as fetch, \
                self.assertRaises(self.module.ValidationError):
            record.action_discover_endpoints()
        fetch.assert_not_called()
        self.assertEqual(record.values, {})

    def test_discovery_overwrites_valid_endpoints(self):
        record = self.issuer()
        response = {'issuer': record.issuer, 'jwks_uri': 'https://keys.example/jwks',
                    'token_endpoint': 'https://keys.example/token',
                    'introspection_endpoint': 'https://keys.example/introspect'}
        with patch.object(self.module, 'fetch_json', return_value=response) as fetch, \
                patch.object(self.module, 'preflight_endpoint', create=True):
            action = getattr(record, 'action_discover_endpoints', None)
            self.assertTrue(callable(action), 'Discovery action missing')
            action()
        fetch.assert_called_once_with('https://issuer.example/path/.well-known/openid-configuration')
        self.assertEqual(record.values, {key: value for key, value in response.items() if key != 'issuer'})

    def test_discovery_url_preserves_all_but_one_trailing_slash(self):
        # OpenID Connect Discovery 1.0 section 4.1 removes one terminal slash.
        for issuer, expected in (
                ('https://issuer.example', 'https://issuer.example/.well-known/openid-configuration'),
                ('https://issuer.example/', 'https://issuer.example/.well-known/openid-configuration'),
                ('https://issuer.example/path//', 'https://issuer.example/path//.well-known/openid-configuration')):
            with self.subTest(issuer=issuer):
                record = self.issuer(issuer)
                with patch.object(self.module, 'fetch_json', return_value={'issuer': issuer}) as fetch:
                    record.action_discover_endpoints()
                fetch.assert_called_once_with(expected)

    def test_catalog_documentation_explains_effective_limits(self):
        readme = (Path(__file__).resolve().parents[2] / 'README.md').read_text(encoding='utf-8')
        for statement in (
                'Katalog RS256 tidak menjamin kemampuan verifikasi setiap issuer',
                'policy algoritma yang aktif',
                'metadata kunci',
                'Discovery tidak membuat atau mengaktifkan policy'):
            self.assertIn(statement, readme)

    def test_legacy_public_discovery_fetch_is_absent(self):
        self.assertFalse(hasattr(self.module.OidcResourceIssuer, 'get_openid_configuration'))

    def test_missing_and_null_preserve_values(self):
        record = self.issuer()
        with patch.object(self.module, 'fetch_json', return_value={
                'issuer': record.issuer, 'jwks_uri': 'https://keys.example/jwks',
                'introspection_endpoint': None}), patch.object(self.module, 'preflight_endpoint'):
            record.action_discover_endpoints()
        self.assertEqual(record.values, {'jwks_uri': 'https://keys.example/jwks'})

    def test_invalid_endpoints_are_reported_together_without_writing(self):
        record = self.issuer()
        response = {'issuer': record.issuer, 'jwks_uri': 'http://private',
                    'token_endpoint': 'https://valid.example', 'introspection_endpoint': 'http://private'}
        def validate(value):
            if value.startswith('http:'):
                raise self.module.TransportError('sensitive network detail')
        with patch.object(self.module, 'fetch_json', return_value=response), \
                patch.object(self.module, 'preflight_endpoint', side_effect=validate), \
                self.assertRaises(self.module.ValidationError) as error:
            record.action_discover_endpoints()
        self.assertIn('jwks_uri', str(error.exception))
        self.assertIn('introspection_endpoint', str(error.exception))
        self.assertNotIn('private', str(error.exception))
        self.assertEqual(record.values, {})

    def test_bad_response_or_transport_error_fails_closed(self):
        for response in ([], {}, {'issuer': 'https://wrong.example'}):
            record = self.issuer()
            with patch.object(self.module, 'fetch_json', return_value=response), \
                    self.assertRaises(self.module.ValidationError):
                record.action_discover_endpoints()
            self.assertEqual(record.values, {})
        record = self.issuer()
        with patch.object(self.module, 'fetch_json', side_effect=self.module.TransportError('private detail')), \
                self.assertRaises(self.module.ValidationError) as error:
            record.action_discover_endpoints()
        self.assertNotIn('private', str(error.exception))
        self.assertEqual(record.values, {})

    def test_state_change_during_fetch_rejects_write(self):
        record = self.issuer()
        def fetch(url):
            record.state = 'production'
            return {'issuer': record.issuer, 'jwks_uri': 'https://keys.example/jwks'}
        with patch.object(self.module, 'fetch_json', side_effect=fetch), \
                patch.object(self.module, 'preflight_endpoint'), \
                self.assertRaises(self.module.ValidationError):
            record.action_discover_endpoints()
        self.assertEqual(record.values, {})

    def test_archived_during_fetch_rejects_write(self):
        record = self.issuer()
        def fetch(url):
            record.active = False
            return {'issuer': record.issuer, 'jwks_uri': 'https://keys.example/jwks'}
        with patch.object(self.module, 'fetch_json', side_effect=fetch), \
                patch.object(self.module, 'preflight_endpoint'), \
                self.assertRaises(self.module.ValidationError):
            record.action_discover_endpoints()
        self.assertEqual(record.values, {})

    def test_changed_issuer_during_fetch_rejects_write(self):
        record = self.issuer()
        original = record.issuer
        def fetch(url):
            record.issuer = 'https://other.example'
            return {'issuer': original, 'jwks_uri': 'https://keys.example/jwks'}
        with patch.object(self.module, 'fetch_json', side_effect=fetch), \
                patch.object(self.module, 'preflight_endpoint'), \
                self.assertRaises(self.module.ValidationError):
            record.action_discover_endpoints()
        self.assertEqual(record.values, {})

    def test_archived_button_is_hidden(self):
        import ast
        import xml.etree.ElementTree as ET
        view = ET.parse(str(Path(__file__).resolve().parents[2] / 'views' / 'trust_registry_views.xml'))
        button = view.find(".//button[@name='action_discover_endpoints']")
        invisible = ast.literal_eval(button.attrib['attrs'])['invisible']
        self.assertIn(('active', '=', False), invisible)
        self.assertIn(('state', '!=', 'draft'), invisible)

    def test_stale_active_cache_is_invalidated_before_fetch(self):
        record = self.issuer()
        def invalidate(fields):
            if 'active' in fields:
                record.active = False
        record.invalidate_cache = invalidate
        with patch.object(self.module, 'fetch_json') as fetch, \
                self.assertRaises(self.module.ValidationError):
            record.action_discover_endpoints()
        fetch.assert_not_called()
        self.assertEqual(record.values, {})

    def test_stale_draft_cache_is_invalidated_before_fetch(self):
        record = self.issuer()
        record.invalidate_cache = lambda fields: setattr(record, 'state', 'production')
        with patch.object(self.module, 'fetch_json') as fetch, \
                self.assertRaises(self.module.ValidationError):
            record.action_discover_endpoints()
        fetch.assert_not_called()

    def test_unauthorized_and_non_draft_do_not_request(self):
        for unauthorized, state in ((True, 'draft'), (False, 'production')):
            record = self.issuer()
            record.state = state
            record._registry_role = lambda group: not unauthorized
            with patch.object(self.module, 'fetch_json') as fetch, \
                    self.assertRaises((self.module.AccessError, self.module.ValidationError)):
                record.action_discover_endpoints()
            fetch.assert_not_called()
            self.assertEqual(record.values, {})
