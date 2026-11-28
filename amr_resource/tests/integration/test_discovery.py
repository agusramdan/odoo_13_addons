from unittest.mock import patch

from odoo.exceptions import AccessError, ValidationError
from odoo.tests.common import TransactionCase


class TestDiscoveryIntegration(TransactionCase):
    def setUp(self):
        super(TestDiscoveryIntegration, self).setUp()
        self.issuer = self.env['oidc.issuer.register'].create({
            'issuer': 'https://issuer.example/path/', 'client_id': 'synthetic',
            'jwks_uri': 'https://old.example/jwks',
            'token_endpoint': 'https://old.example/token',
            'introspection_endpoint': 'https://old.example/introspect',
        })
        self.fields = ('jwks_uri', 'token_endpoint', 'introspection_endpoint')

    def test_overwrite_and_missing_profiles(self):
        for profile in ('jwt', 'opaque'):
            self.issuer.token_profile = profile
            result = {'issuer': self.issuer.issuer, 'jwks_uri': 'https://new.example/jwks',
                      'token_endpoint': 'https://new.example/token',
                      'introspection_endpoint': 'https://new.example/introspect'}
            with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json', return_value=result) as fetch, \
                 patch('odoo.addons.amr_resource.models.trust_registry.preflight_endpoint'):
                self.issuer.action_discover_endpoints()
                fetch.assert_called_once_with('https://issuer.example/path/.well-known/openid-configuration')
            self.assertEqual([self.issuer[name] for name in self.fields], [result[name] for name in self.fields])
            result = {'issuer': self.issuer.issuer, 'jwks_uri': 'https://other.example/jwks', 'introspection_endpoint': None}
            with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json', return_value=result), \
                 patch('odoo.addons.amr_resource.models.trust_registry.preflight_endpoint'):
                self.issuer.action_discover_endpoints()
            self.assertEqual([self.issuer[name] for name in self.fields], [result['jwks_uri'], 'https://new.example/token', 'https://new.example/introspect'])

    def test_response_without_endpoints_preserves_values(self):
        before = [self.issuer[name] for name in self.fields]
        for profile in ('jwt', 'opaque'):
            self.issuer.token_profile = profile
            with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json',
                       return_value={'issuer': self.issuer.issuer}), \
                 patch('odoo.addons.amr_resource.models.trust_registry.preflight_endpoint') as preflight:
                self.assertTrue(self.issuer.action_discover_endpoints())
                preflight.assert_not_called()
            self.assertEqual([self.issuer[name] for name in self.fields], before)

    def test_archived_draft_and_invalid_discovery(self):
        from odoo.addons.amr_resource.transport import TransportError
        self.issuer.active = False
        before = [self.issuer[name] for name in self.fields]
        response = {'issuer': self.issuer.issuer, 'jwks_uri': 'https://new.example/jwks'}
        with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json', return_value=response) as fetch, \
             self.assertRaises(ValidationError):
            self.issuer.with_context(active_test=False).action_discover_endpoints()
        fetch.assert_not_called()
        self.assertEqual([self.issuer[name] for name in self.fields], before)
        self.issuer.active = True
        with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json', return_value=response), \
             patch('odoo.addons.amr_resource.models.trust_registry.preflight_endpoint'):
            self.issuer.action_discover_endpoints()
        self.assertEqual(self.issuer.jwks_uri, response['jwks_uri'])
        before[0] = response['jwks_uri']
        for invalid in ([], {}, {'issuer': self.issuer.issuer + 'x'}):
            with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json', return_value=invalid), \
                 self.assertRaises(ValidationError) as error:
                self.issuer.action_discover_endpoints()
            self.assertNotIn(self.issuer.issuer, str(error.exception))
            self.assertNotIn('https://', str(error.exception))
            self.assertEqual([self.issuer[name] for name in self.fields], before)
        with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json', side_effect=TransportError('internal detail')), \
             self.assertRaises(ValidationError) as error:
            self.issuer.action_discover_endpoints()
        self.assertNotIn('internal detail', str(error.exception))
        self.assertEqual([self.issuer[name] for name in self.fields], before)

    def test_discovery_failure_messages_are_safe_and_atomic(self):
        from odoo.addons.amr_resource.transport import TransportError

        before = [self.issuer[name] for name in self.fields]
        for failure in ('synthetic network error https://private.example 10.0.0.1',
                        'synthetic timeout https://private.example 10.0.0.1',
                        'synthetic redirect https://private.example 10.0.0.1',
                        'synthetic response too large https://private.example 10.0.0.1'):
            with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json',
                       side_effect=TransportError(failure)), \
                 self.assertRaises(ValidationError) as error:
                self.issuer.action_discover_endpoints()
            for secret in (failure, 'https://', 'private.example', '10.0.0.1'):
                self.assertNotIn(secret, str(error.exception))
            self.assertEqual([self.issuer[name] for name in self.fields], before)

    def test_dns_preflight_each_endpoint_is_atomic(self):
        import socket

        before = [self.issuer[name] for name in self.fields]
        public = (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('8.8.8.8', 443))
        private = (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, '', ('10.0.0.1', 443))
        for field in self.fields:
            for addresses in ([private], [public, private]):
                result = {'issuer': self.issuer.issuer}
                result.update({name: 'https://%s.example/path' % name.replace('_', '-')
                               for name in self.fields})
                bad_host = field.replace('_', '-') + '.example'

                def resolve(host, *args):
                    return addresses if host == bad_host else [public]

                with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json', return_value=result), \
                     patch('odoo.addons.amr_resource.transport.socket.getaddrinfo', side_effect=resolve) as dns, \
                     self.assertRaises(ValidationError) as error:
                    self.issuer.action_discover_endpoints()
                self.assertIn(field, str(error.exception))
                self.assertNotIn(bad_host, str(error.exception))
                self.assertIn(bad_host, [call[0][0] for call in dns.call_args_list])
                self.assertEqual([self.issuer[name] for name in self.fields], before)

    def test_invalid_endpoint_matrix_is_atomic(self):
        before = [self.issuer[name] for name in self.fields]
        public = (2, 1, 6, '', ('8.8.8.8', 443))
        invalid_urls = ('http://bad.example/path', 'https://bad.example:444/path',
                        'https://127.0.0.1/path')
        for field in self.fields:
            for invalid in invalid_urls:
                result = {'issuer': self.issuer.issuer}
                result.update({name: 'https://valid.example/' + name for name in self.fields})
                result[field] = invalid
                with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json', return_value=result), \
                     patch('odoo.addons.amr_resource.transport.socket.getaddrinfo', return_value=[public]), \
                     self.assertRaises(ValidationError) as error:
                    self.issuer.action_discover_endpoints()
                self.assertIn(field, str(error.exception))
                self.assertNotIn(invalid, str(error.exception))
                self.assertNotIn('bad.example', str(error.exception))
                self.assertNotIn('127.0.0.1', str(error.exception))
                self.assertEqual([self.issuer[name] for name in self.fields], before)

    def test_trust_admin_acl_and_rule_deny_before_fetch(self):
        user = self.env['res.users'].create({
            'name': 'Discovery trust', 'login': 'discovery-trust-acl',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id,
                                  self.env.ref('amr_resource.group_oidc_trust_admin').id])],
        })
        issuer = self.issuer.with_user(user)
        before = [self.issuer[name] for name in self.fields]
        self.assertTrue(user.has_group('amr_resource.group_oidc_trust_admin'))
        access = self.env.ref('amr_resource.access_oidc_issuer_trust')
        access.write({'perm_write': False})
        self.assertFalse(issuer.check_access_rights('write', raise_exception=False))
        with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json') as fetch, \
             patch.object(type(issuer), 'write', side_effect=AssertionError('unexpected write')):
            with self.assertRaises(AccessError):
                issuer.action_discover_endpoints()
            fetch.assert_not_called()
        self.assertEqual([self.issuer[name] for name in self.fields], before)
        access.write({'perm_write': True})
        self.assertTrue(issuer.check_access_rights('write', raise_exception=False))
        self.env['ir.rule'].create({
            'name': 'Discovery test deny write',
            'model_id': self.env.ref('amr_resource.model_oidc_issuer_register').id,
            'domain_force': "[('id', '!=', %d)]" % self.issuer.id,
            'perm_read': False, 'perm_write': True, 'perm_create': False, 'perm_unlink': False,
        })
        with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json') as fetch, \
             patch.object(type(issuer), 'write', side_effect=AssertionError('unexpected write')):
            with self.assertRaises(AccessError):
                issuer.action_discover_endpoints()
            fetch.assert_not_called()
        self.assertEqual([self.issuer[name] for name in self.fields], before)

    def test_orm_algorithm_policy_and_discovery(self):
        algorithm = self.env.ref('amr_resource.algorithm_rs256')
        self.assertFalse(self.issuer.algorithm_policy_ids)
        self.assertFalse(self.issuer.support_algorithm('RS256'))

        policy = self.env['oidc.issuer.algorithm.policy'].create({
            'issuer_id': self.issuer.id, 'algorithm_id': algorithm.id, 'enabled': True,
        })
        self.assertTrue(self.issuer.support_algorithm('RS256'))
        self.assertFalse(self.issuer.support_algorithm('HS256'))
        with self.assertRaises(ValidationError):
            self.env['oidc.algorithm']._policy_algorithms([('RS256', True)], {'alg': 'HS256'})
        result = {'issuer': self.issuer.issuer, 'jwks_uri': 'https://new.example/jwks',
                  'id_token_signing_alg_values_supported': ['HS256'],
                  'token_endpoint_auth_methods_supported': ['none'],
                  'authorization_endpoint': 'https://ignored.example/authorize'}
        before = self.issuer.read()[0]
        with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json', return_value=result), \
             patch('odoo.addons.amr_resource.models.trust_registry.preflight_endpoint'):
            self.issuer.action_discover_endpoints()
        after = self.issuer.read()[0]
        for field in before:
            if field not in ('jwks_uri', 'write_date', 'write_uid', '__last_update'):
                self.assertEqual(after[field], before[field], field)
        self.assertEqual(self.issuer.algorithm_policy_ids, policy)
        self.assertTrue(policy.enabled)
        policy.write({'enabled': False})
        self.assertFalse(self.issuer.support_algorithm('RS256'))

    def test_opaque_production_without_algorithm_policy(self):
        self.issuer.token_profile = 'opaque'
        self.assertFalse(self.issuer.algorithm_policy_ids)
        self.issuer.action_to_production()
        self.assertEqual(self.issuer.state, 'production')
        self.assertFalse(self.issuer.algorithm_policy_ids)

    def test_guard_and_atomic_validation(self):
        from odoo.addons.amr_resource.transport import TransportError
        before = [self.issuer[name] for name in self.fields]
        user = self.env['res.users'].create({'name': 'Ordinary', 'login': 'discovery-ordinary',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id])]})
        result = {'issuer': self.issuer.issuer, 'jwks_uri': 'https://bad.example/jwks',
                  'token_endpoint': 'https://bad.example/token'}
        with patch('odoo.addons.amr_resource.models.trust_registry.fetch_json', return_value=result) as fetch, \
             patch('odoo.addons.amr_resource.models.trust_registry.preflight_endpoint', side_effect=TransportError('internal')):
            with self.assertRaises(AccessError):
                self.issuer.with_user(user).action_discover_endpoints()
            fetch.assert_not_called()
            with self.assertRaises(ValidationError) as error:
                self.issuer.action_discover_endpoints()
            self.assertIn('jwks_uri', str(error.exception))
            self.assertIn('token_endpoint', str(error.exception))
            self.assertNotIn('bad.example', str(error.exception))
            self.assertEqual([self.issuer[name] for name in self.fields], before)
            self.issuer.action_to_production()
            fetch.reset_mock()
            with self.assertRaises(ValidationError):
                self.issuer.action_discover_endpoints()
            fetch.assert_not_called()
            self.assertEqual([self.issuer[name] for name in self.fields], before)
