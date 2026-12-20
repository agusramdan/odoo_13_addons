import importlib.util
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('trust_security_helpers', Path(__file__).with_name('test_trust_state.py'))
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)


class TrustSecurityTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = helpers.load_trust_registry()

    def profile(self):
        class Audiences:
            def mapped(self, name):
                return ['api']

        class Profile(self.module.OidcResourceIssuer):
            issuer = 'https://issuer.example'
            client_id = 'client'
            audience_ids = Audiences()
            azp = 'client'
            azp_ids = SimpleNamespace(mapped=lambda name: ['client'])
            allow_missing_azp = False
            def ensure_one(self):
                return self
        return Profile()

    def claims(self):
        return {'iss': 'https://issuer.example', 'sub': 'subject', 'client_id': 'client',
                'jti': 'id', 'aud': 'api', 'azp': 'client',
                'iat': time.time() - 10, 'exp': time.time() + 300}

    def test_claims_accept_exact_trust_and_reject_altered_values(self):
        profile = self.profile()
        original = self.claims()
        self.assertEqual(profile.claims(original), original)
        for name, value in (('iss', 'https://other.example'), ('client_id', 'other'),
                            ('sub', ''), ('aud', ['other']), ('azp', 'other'),
                            ('exp', time.time() - 1), ('iat', time.time() + 300),
                            ('nbf', time.time() + 300), ('exp', True), ('exp', float('nan'))):
            with self.subTest(name=name, value=value):
                claims = dict(original, **{name: value})
                with self.assertRaises(self.module.Unauthorized):
                    profile.claims(claims)
        for name in ('jti', 'exp', 'iat', 'azp'):
            claims = dict(original)
            del claims[name]
            with self.subTest(missing=name), self.assertRaises(self.module.Unauthorized):
                profile.claims(claims)

    def test_opaque_claims_require_active_and_expiry(self):
        profile = self.profile()
        claims = self.claims()
        claims.pop('jti')
        claims['active'] = True
        self.assertEqual(profile.claims(claims, opaque=True), claims)
        for change in ({'active': False}, {'active': 1}, {'exp': None}):
            with self.subTest(change=change), self.assertRaises(self.module.Unauthorized):
                profile.claims(dict(claims, **change), opaque=True)
        del claims['exp']
        with self.assertRaises(self.module.Unauthorized):
            profile.claims(claims, opaque=True)

    def test_azp_uses_allowed_party_list(self):
        profile = self.profile()
        profile.azp_ids = SimpleNamespace(mapped=lambda name: ['client-a', 'client-b'])
        for party in ('client-a', 'client-b'):
            claims = dict(self.claims(), azp=party)
            self.assertEqual(profile.claims(claims), claims)
        for party in ('client', 'Client-a', '', None, ['client-a']):
            with self.subTest(party=party), self.assertRaises(self.module.Unauthorized):
                profile.claims(dict(self.claims(), azp=party))
        profile.azp_ids = SimpleNamespace(mapped=lambda name: [])
        with self.assertRaises(self.module.Unauthorized):
            profile.claims(dict(self.claims(), azp='client-a'))

    def test_missing_azp_remains_explicitly_controlled(self):
        profile = self.profile()
        profile.azp_ids = SimpleNamespace(mapped=lambda name: [])
        claims = self.claims()
        del claims['azp']
        with self.assertRaises(self.module.Unauthorized):
            profile.claims(claims)
        profile.allow_missing_azp = True
        self.assertEqual(profile.claims(claims), claims)
        with self.assertRaises(self.module.Unauthorized):
            profile.claims(dict(claims, azp=''))

    def test_verification_policy_is_owned_by_support_algorithm(self):
        self.assertFalse(hasattr(self.module.OidcResourceIssuer, '_verification_algorithms'))

    def test_verification_requires_enabled_policy_without_mvp_flag(self):
        profile = self.profile()
        profile.env = {'oidc.algorithm': self.module.OidcAlgorithm()}
        profile.algorithm_policy_ids = []
        self.assertFalse(profile.support_algorithm('RS256'))
        profile.algorithm_policy_ids = [SimpleNamespace(algorithm_id=SimpleNamespace(name='RS256'), enabled=True)]
        profile.env = {'oidc.algorithm': self.module.OidcAlgorithm()}
        self.assertTrue(profile.support_algorithm('RS256'))
        profile.algorithm_policy_ids[0].enabled = False
        self.assertFalse(profile.support_algorithm('RS256'))

    def test_snapshot_policy_distinguishes_jwt_and_opaque(self):
        validate = self.module.OidcResourceIssuer._validate_snapshot_algorithms
        validate({'token_profile': 'opaque', 'algorithms': []})
        with self.assertRaises(self.module.ValidationError):
            validate({'token_profile': 'jwt', 'algorithms': []})

    def test_snapshot_policy_requires_unique_supported_enabled_algorithm(self):
        validate = self.module.OidcResourceIssuer._validate_snapshot_algorithms
        validate({'algorithms': [{'name': 'RS256', 'enabled': True}], 'token_profile': 'jwt'})
        for algorithms in (None, [], [{'name': 'RS256', 'enabled': False}],
                           [{'name': 'RS256', 'enabled': 1}],
                           [{'name': 'unknown', 'enabled': True}],
                           [{'name': 'RS256', 'enabled': True}] * 2):
            with self.subTest(algorithms=algorithms), self.assertRaises(self.module.ValidationError):
                validate({'algorithms': algorithms, 'token_profile': 'jwt'})

    def test_token_request_requires_credentials_and_valid_response(self):
        profile = self.profile()
        profile.token_endpoint = 'https://issuer.example/token'
        profile.credential_source = 'none'
        with self.assertRaises(ValueError):
            profile.encode(grant_type='client_credentials')
        profile.credential_source = 'database'
        profile.credential_value = 'test-only-client-secret'
        with patch.object(self.module, 'fetch_json', return_value={'access_token': 'test-token'}) as fetch:
            self.assertEqual(profile.encode(grant_type='client_credentials'), 'test-token')
            self.assertEqual(fetch.call_count, 1)
        for args in ({'grant_type': 'password'}, {'grant_type': 'client_credentials', 'scope': 1},
                     {'grant_type': 'client_credentials', 'extra': 'x'}):
            with self.subTest(args=args), patch.object(self.module, 'fetch_json') as fetch:
                with self.assertRaises(self.module.Unauthorized):
                    profile.encode(**args)
                fetch.assert_not_called()
        with patch.object(self.module, 'fetch_json', return_value={'access_token': ''}):
            with self.assertRaises(self.module.Unauthorized):
                profile.encode(grant_type='client_credentials')

    def test_jwks_rejects_wrong_profile_and_bad_response(self):
        profile = self.profile()
        profile.token_profile = 'opaque'
        profile.jwks_uri = 'https://issuer.example/jwks'
        with patch.object(self.module, 'fetch_json') as fetch:
            with self.assertRaises(self.module.Unauthorized):
                profile.get_jwks_data()
            fetch.assert_not_called()
        profile.token_profile = 'jwt'
        for result in (None, {}, {'keys': 'invalid'}):
            with self.subTest(result=result), patch.object(self.module, 'fetch_json', return_value=result):
                with self.assertRaises(self.module.Unauthorized):
                    profile.get_jwks_data()
        with patch.object(self.module, 'fetch_json', return_value={'keys': []}):
            self.assertEqual(profile.get_jwks_data(), {'keys': []})

    def test_lookup_fails_closed_for_ambiguous_or_wrong_profile(self):
        profile = self.profile()
        class Registry:
            def sudo(self): return self
            def with_context(self, **kwargs): return self
            def search(self, domain): return self.rows
        registry = Registry()
        profile.sudo = registry.sudo
        for rows in ([], [SimpleNamespace(token_profile='jwt'), SimpleNamespace(token_profile='jwt')]):
            registry.rows = rows
            with self.assertRaises(self.module.Unauthorized):
                profile._lookup('https://issuer.example', 'jwt')
        with self.assertRaises(self.module.Unauthorized):
            profile._lookup('', 'jwt')
