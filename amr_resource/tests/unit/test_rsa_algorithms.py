import importlib.util
import json
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from xml.etree import ElementTree

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

spec = importlib.util.spec_from_file_location('algorithm_test_helpers', Path(__file__).with_name('test_trust_state.py'))
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)


class AlgorithmTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = helpers.load_trust_registry()
        cls.module.request = SimpleNamespace(_get_current_object=lambda: None)
        cls.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.other_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def profile(self, algorithm):
        module = self.module
        class Environment(dict):
            uid = 7
        class Audiences:
            def mapped(self, name):
                return ['api']
        class AuthorizedParties:
            def mapped(self, name):
                return ['client']
        class Profile(module.OidcResourceIssuer):
            allow_list = AuthorizedParties()
            issuer = 'https://issuer.example'
            client_id = 'client'
            audience_ids = Audiences()
            allow_missing_azp = False
            token_profile = 'jwt'
            jwks_uri = 'https://issuer.example/jwks'
            def ensure_one(self):
                return self
            def _lookup(self, issuer, token_profile):
                if issuer != self.issuer or token_profile != 'jwt':
                    raise module.Unauthorized()
                return self
        profile = Profile()
        profile.env = Environment({'oidc.algorithm': module.OidcAlgorithm()})
        profile.algorithm_policy_ids = [SimpleNamespace(algorithm_id=SimpleNamespace(name=algorithm), enabled=True)]
        return profile

    def token(self, algorithm, key=None, **changes):
        claims = {'iss': 'https://issuer.example', 'sub': 'subject', 'client_id': 'client',
                  'jti': 'id', 'aud': 'api', 'azp': 'client',
                  'iat': int(time.time()) - 10, 'exp': int(time.time()) + 300}
        claims.update(changes)
        return jwt.encode(claims, key or self.key, algorithm=algorithm,
                          headers={'kid': 'test-key', 'typ': 'at+jwt'})

    def jwk(self, algorithm):
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(self.key.public_key()))
        jwk.update(kid='test-key', alg=algorithm, use='sig', key_ops=['verify'])
        return jwk

    def test_signed_tokens_and_policy(self):
        for algorithm in ('RS256', 'RS384', 'RS512'):
            with self.subTest(algorithm=algorithm):
                profile = self.profile(algorithm)
                token = self.token(algorithm)
                with patch.object(self.module, 'fetch_json', return_value={'keys': [self.jwk(algorithm)]}) as fetch:
                    result = profile.decode(token)
                    self.assertEqual(result['sub'], 'subject')
                    self.assertEqual(result['alg'], algorithm)
                    fetch.assert_called_once_with(profile.jwks_uri)
                    self.assertTrue(profile.algorithm_policy_ids[0].enabled)
                    with self.assertRaises(jwt.InvalidSignatureError):
                        profile.decode(self.token(algorithm, self.other_key))
                    parts = token.split('.')
                    parts[2] = ('A' if parts[2][0] != 'A' else 'B') + parts[2][1:]
                    with self.assertRaises(jwt.InvalidSignatureError):
                        profile.decode('.'.join(parts))
                    profile.algorithm_policy_ids[0].enabled = False
                    with self.assertRaises(self.module.Unauthorized):
                        profile.decode(token)

    def test_key_metadata_policy_and_claims_rejections(self):
        for algorithm in ('RS384', 'RS512'):
            with self.subTest(algorithm=algorithm):
                profile = self.profile(algorithm)
                policy = profile.env['oidc.algorithm']
                self.assertEqual(policy._policy_algorithms([(algorithm, True)], {'alg': algorithm}), frozenset([algorithm]))
                for rows, metadata in (([(algorithm, False)], {}), ([(algorithm, True)], {'alg': 'RS256'}), ([('none', True)], {})):
                    with self.assertRaises(self.module.ValidationError):
                        policy._policy_algorithms(rows, metadata)
                with patch.object(self.module, 'fetch_json', return_value={'keys': [self.jwk('RS256')]}):
                    with self.assertRaises(self.module.Unauthorized):
                        profile.decode(self.token(algorithm))
                with patch.object(self.module, 'fetch_json', return_value={'keys': [self.jwk(algorithm)]}):
                    with self.assertRaises(jwt.ExpiredSignatureError):
                        profile.decode(self.token(algorithm, exp=int(time.time()) - 1))

    def test_seed_matches_catalog(self):
        root = ElementTree.parse(str(Path(__file__).parents[2] / 'data' / 'oidc_algorithms.xml')).getroot()
        data = root.find('data')
        self.assertEqual(data.get('noupdate'), '1')
        records = {record.get('id'): {field.get('name'): field.text for field in record.findall('field')}
                   for record in data.findall('record')}
        for algorithm in ('RS256', 'RS384', 'RS512'):
            expected = dict(self.module.ALGORITHM_CATALOG[algorithm])
            expected['min_key_bits'] = str(expected['min_key_bits'])
            expected['name'] = algorithm
            self.assertEqual(records['algorithm_' + algorithm.lower()], expected)
