import json
import time
from types import SimpleNamespace
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from werkzeug.exceptions import Unauthorized

from odoo.tests.common import TransactionCase


class TestRuntimePolicy(TransactionCase):
    def setUp(self):
        super(TestRuntimePolicy, self).setUp()
        self.issuer = self.env['oidc.issuer.register'].create({
            'issuer': 'https://runtime-policy.example', 'client_id': 'synthetic-client',
            'allow_missing_azp': True, 'jwks_uri': 'https://keys.example/jwks',
        })
        self.env['oidc.issuer.register.audience'].create({
            'issuer_id': self.issuer.id, 'value': 'synthetic-audience',
        })
        self.user = self.env['res.users'].create({
            'name': 'Runtime ordinary', 'login': 'runtime-policy-ordinary',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
        self.jwk.update({'kid': 'synthetic-key', 'alg': 'RS256', 'use': 'sig'})
        now = int(time.time())
        self.claims = {'iss': self.issuer.issuer, 'aud': 'synthetic-audience',
                       'client_id': 'synthetic-client', 'sub': 'synthetic-subject',
                       'jti': 'synthetic-jti', 'iat': now, 'exp': now + 600}
        self.token = jwt.encode(self.claims, key, algorithm='RS256',
                                headers={'kid': 'synthetic-key', 'typ': 'at+jwt'})
        if isinstance(self.token, bytes):
            self.token = self.token.decode('ascii')

    def test_azp_matches_configured_authorized_parties(self):
        for value in ('client-a', 'client-b'):
            self.env['oidc.issuer.register.azp'].create({'issuer_id': self.issuer.id, 'value': value})
        for opaque in (False, True):
            for value in ('client-a', 'client-b'):
                claims = dict(self.claims, azp=value)
                if opaque:
                    claims['active'] = True
                self.assertEqual(self.issuer.claims(claims, opaque=opaque), claims)
            claims = dict(self.claims, azp='other')
            if opaque:
                claims['active'] = True
            with self.assertRaises(Unauthorized):
                self.issuer.claims(claims, opaque=opaque)

    def test_signed_jwt_policy_and_key_metadata(self):
        self.issuer.action_to_production()
        runtime = self.env['oidc.issuer.register'].with_user(self.user)
        self.assertFalse(runtime.check_access_rights('read', raise_exception=False))
        with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json', return_value={'keys': [self.jwk]}) as fetch, \
             patch.object(type(self.issuer), 'action_discover_endpoints', side_effect=AssertionError('unexpected discovery')), \
             patch('odoo.addons.amr_resource.models.trust_registry.request') as request:
            request._get_current_object.return_value = SimpleNamespace()
            with self.assertRaises(Unauthorized):
                runtime.decode(self.token)
            fetch.assert_not_called()
            self.issuer.action_to_draft()
            policy = self.env['oidc.issuer.algorithm.policy'].create({
                'issuer_id': self.issuer.id, 'algorithm_id': self.env.ref('amr_resource.algorithm_rs256').id,
                'enabled': True,
            })
            self.issuer.action_to_production()
            verified = runtime.decode(self.token)
            self.assertEqual(verified['sub'], self.claims['sub'])
            fetch.assert_called_once_with(self.issuer.jwks_uri)
            for change in ({'kid': 'other-key'}, {'alg': 'RS512'}, {'use': 'enc'}):
                fetch.return_value = {'keys': [dict(self.jwk, **change)]}
                with self.assertRaises(Unauthorized):
                    runtime.decode(self.token)
            self.issuer.action_to_draft()
            policy.enabled = False
            self.issuer.action_to_production()
            fetch.reset_mock()
            with self.assertRaises(Unauthorized):
                runtime.decode(self.token)
            fetch.assert_not_called()

    def test_opaque_without_policy_runtime_user(self):
        self.issuer.write({'token_profile': 'opaque', 'introspection_endpoint': 'https://issuer.example/introspect'})
        self.assertFalse(self.issuer.algorithm_policy_ids)
        self.issuer.action_to_production()
        runtime = self.env['oidc.issuer.register'].with_user(self.user)
        response = dict(self.claims, active=True)
        with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json', return_value=response) as fetch, \
             patch.object(type(self.issuer), 'action_discover_endpoints', side_effect=AssertionError('unexpected discovery')), \
             patch('odoo.addons.amr_resource.models.trust_registry.request') as request:
            request._get_current_object.return_value = SimpleNamespace()
            verified = runtime.decode('synthetic-opaque-token')
        self.assertEqual(verified['sub'], self.claims['sub'])
        fetch.assert_called_once_with(self.issuer.introspection_endpoint,
                                      data={'token': 'synthetic-opaque-token', 'client_id': self.issuer.client_id})
        self.assertFalse(self.issuer.algorithm_policy_ids)
