import importlib.util
import time
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location('coverage_helpers', Path(__file__).with_name('test_trust_state.py'))
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)


class TrustRegistryCoverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = helpers.load_trust_registry()
        cls.I = cls.m.OidcResourceIssuer

    def test_endpoint_constraints(self):
        record = types.SimpleNamespace(issuer='https://issuer.example/path', client_id='client', jwks_uri='https://keys.example', token_endpoint=None, introspection_endpoint=None)
        self.I._check_endpoints([record])
        for key, value in [('issuer', 'https://issuer.example:bad'), ('client_id', ''), ('jwks_uri', 'http://invalid')]:
            old = getattr(record, key)
            setattr(record, key, value)
            with self.assertRaises(self.m.ValidationError):
                self.I._check_endpoints([record])
            setattr(record, key, old)
        self.assertFalse(self.m._https_url(None))
        self.assertFalse(self.m._https_url('https://example.test:bad'))

    def test_headers_and_credentials(self):
        record = self.I()
        record.client_id = 'client'
        record.credential_source = 'none'
        self.assertEqual(record._headers(), {})
        with self.assertRaises(ValueError):
            record._headers(required=True)
        record.credential_source = 'database'
        record.credential_value = 'test-only-client-secret'
        self.assertTrue(record._headers()['Authorization'].startswith('Basic '))
        record.credential_value = ''
        self.assertEqual(record._headers(), {})
        with self.assertRaises(self.m.Unauthorized):
            record._headers(required=True)
        record.client_id = ''
        with self.assertRaises(self.m.Unauthorized):
            record._headers()
        record.credential_source = 'env'
        record.credential_ref = 'TEST_ONLY_MISSING_SECRET'
        with patch.dict('os.environ', {'TEST_ONLY_MISSING_SECRET': 'value'}):
            self.assertEqual(record._get_credential(), 'value')
        record.credential_source = 'system_parameter'
        config = Mock()
        config.sudo.return_value.get_param.return_value = 'value'
        record.env = {'ir.config_parameter': config}
        self.assertEqual(record._get_credential(), 'value')
        record.credential_source = 'invalid'
        with self.assertRaises(ValueError):
            record._get_credential()

    def test_lookup_and_profile(self):
        record = self.I()
        registry = Mock()
        registry.sudo.return_value.with_context.return_value.search.return_value = []
        record.sudo = registry.sudo
        with self.assertRaises(self.m.Unauthorized):
            record._lookup_default()
        first = types.SimpleNamespace(sequence=1)
        second = types.SimpleNamespace(sequence=1)
        registry.sudo.return_value.with_context.return_value.search.return_value = [first, second]
        with self.assertRaises(self.m.Unauthorized):
            record._lookup_default()
        registry.sudo.return_value.with_context.return_value.search.return_value = [first]
        self.assertIs(record._lookup_default(), first)
        record.env = {'oidc.issuer.register': registry}
        registry._lookup.return_value = first
        self.assertIs(record._profile('https://issuer.example', 'jwt'), first)
        registry.sudo.return_value.search.return_value = []
        with self.assertRaises(self.m.Unauthorized):
            record._profile()
        rows = [first]
        class Rows(list):
            issuer = 'https://issuer.example'
        registry.sudo.return_value.search.return_value = Rows(rows)
        self.assertIs(record._profile(), first)

    def test_token_requests(self):
        record = self.I()
        record.ensure_one = lambda: record
        record.client_id = 'client'
        record.token_endpoint = None
        with self.assertRaises(self.m.Unauthorized):
            record.encode(grant_type='client_credentials')
        record.introspection_endpoint = 'https://example.test/introspect'
        with patch.object(self.m, 'fetch_json', return_value={'active': True}) as fetch:
            self.assertEqual(record.introspect_token('opaque'), {'active': True})
        fetch.assert_called_once_with(record.introspection_endpoint, data={'token': 'opaque', 'client_id': 'client'})
        record.client_id = ''
        with self.assertRaises(self.m.Unauthorized):
            record.introspect_token('opaque')
        self.assertFalse(record.is_local_token())
        with self.assertRaises(self.m.Unauthorized):
            record.local_decode('x')
        record.issuer = 'https://issuer.example'
        self.assertEqual(record.get_jwks_uri_default(), 'https://issuer.example/.well-known/jwks.json')
        self.assertEqual(record.get_openid_configuration_default(), 'https://issuer.example/.well-known/openid-configuration')

    def test_verified_claims_are_request_bound_and_tamper_evident(self):
        record = self.I()
        record.env = types.SimpleNamespace(uid=42)
        record._profile = Mock()
        current = types.SimpleNamespace()
        request = Mock()
        request._get_current_object.return_value = current
        with patch.object(self.m, 'request', request):
            claims = self.m._VerifiedClaims({'iss': 'https://issuer.example', 'exp': time.time() + 60}, 42)
            self.assertTrue(record._verified(claims))
            rebound = record._rebind_verified(claims, 43)
            self.assertEqual(rebound._uid, 43)
            claims['iss'] = 'https://other.example'
            self.assertFalse(record._verified(claims))
            with self.assertRaises(self.m.Unauthorized):
                record._rebind_verified(claims, 43)
            self.m._invalidate_request_policy()
            self.assertEqual(current._trust_generation, 1)
            self.assertFalse(record._verified(rebound))
        request._get_current_object.side_effect = RuntimeError()
        with patch.object(self.m, 'request', request):
            self.m._invalidate_request_policy()

    def test_user_eligibility_and_resolver(self):
        record = self.I()
        class User:
            _name = 'res.users'
            id = 42
            active = True
            share = False
            def __len__(self): return 1
            def sudo(self): return self
            def exists(self): return self
            def has_group(self, group): return False
        user = User()
        self.assertIs(record._eligible_user(user), user)
        user.share = True
        with self.assertRaises(self.m.Unauthorized):
            record._eligible_user(user)
        user.share = False
        record.env = {'res.users': types.SimpleNamespace(browse=lambda uid: user)}
        record._verified = lambda payload: True
        record._profile = lambda issuer: record
        record.resolver_mode = 'fixed_user'
        record.fixed_user_id = types.SimpleNamespace(id=42)
        self.assertIs(record.get_user_match({'iss': 'x'}), user)
        record.resolver_mode = 'invalid'
        with self.assertRaises(self.m.Unauthorized):
            record.get_user_match({'iss': 'x'})
        record._verified = lambda payload: False
        with self.assertRaises(self.m.Unauthorized):
            record.get_user_match({'iss': 'x'})

    def test_audience_and_binding_constraints(self):
        audience = self.m.OidcResourceAudience
        audience._check_value([types.SimpleNamespace(value='api')])
        with self.assertRaises(self.m.ValidationError):
            audience._check_value([types.SimpleNamespace(value='bad value')])
        user = types.SimpleNamespace(active=True, id=42, share=False, has_group=lambda group: False)
        binding = types.SimpleNamespace(sub='subject', user_id=user)
        self.m.OidcResourceBinding._check_binding([binding])
        user.active = False
        with self.assertRaises(self.m.ValidationError):
            self.m.OidcResourceBinding._check_binding([binding])
        binding.sub = ''
        with self.assertRaises(self.m.ValidationError):
            self.m.OidcResourceBinding._check_binding([binding])

    def test_find_mapping_users_exact_and_unique(self):
        record = self.I()
        users = [types.SimpleNamespace(id=2, login='alice'), types.SimpleNamespace(id=2, login='alice'), types.SimpleNamespace(id=3, login='Alice')]
        model = Mock()
        model.sudo.return_value.with_context.return_value.search.return_value = users
        record.env = {'res.users': model}
        self.assertEqual(record._find_mapping_users('login', 'alice'), [users[0]])
        with self.assertRaises(self.m.Unauthorized):
            record._find_mapping_users('password', 'alice')
        with self.assertRaises(self.m.Unauthorized):
            record._mapping_claim_value('bad-key', 'alice')

    def test_snapshot_immutable(self):
        snapshot = self.m.OidcPolicySnapshot()
        with self.assertRaises(self.m.AccessError):
            snapshot.create([])
        with self.assertRaises(self.m.AccessError):
            snapshot.write({})
        with self.assertRaises(self.m.AccessError):
            snapshot.unlink()
