import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    'trust_state_helpers', Path(__file__).with_name('test_trust_state.py'))
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)


class AuthorizedPartyTest(unittest.TestCase):
    def test_issuer_exposes_authorized_party_list(self):
        module = helpers.load_trust_registry()
        self.assertTrue(hasattr(module.OidcResourceIssuer, 'allow_list'))

    def test_authorized_party_validates_exact_value(self):
        module = helpers.load_trust_registry()
        model = module.OidcAuthorizedParty
        for value in ('app', 'é', 'App'):
            model._check_value([type('Row', (), {'value': value})()])
        for value in ('', ' bad ', 'bad\x7f', None):
            with self.assertRaises(module.ValidationError):
                model._check_value([type('Row', (), {'value': value})()])

    def test_access_and_form_configuration(self):
        import csv
        from xml.etree import ElementTree
        addon = Path(__file__).resolve().parents[2]
        with (addon / 'security' / 'ir.model.access.csv').open() as source:
            rows = [row for row in csv.DictReader(source)
                    if row['model_id:id'] == 'model_oidc_issuer_register_authorized_party']
        rights = {row['group_id:id']: tuple(row['perm_' + action] for action in
                  ('read', 'write', 'create', 'unlink')) for row in rows}
        self.assertEqual(rights, {'base.group_user': ('1', '0', '0', '0'),
                                  'amr_resource.group_oidc_trust_admin': ('1', '1', '1', '1')})
        tree = ElementTree.parse(str(addon / 'views' / 'trust_registry_views.xml'))
        fields = tree.findall(".//field[@name='allow_list']")
        self.assertEqual(len(fields), 1)
        self.assertIn("('state', '!=', 'draft')", fields[0].get('attrs'))
        self.assertFalse(tree.findall(".//field[@name='azp']"))

    def test_claims_use_exact_allow_list(self):
        spec = importlib.util.spec_from_file_location(
            'trust_security_test', Path(__file__).with_name('test_trust_security.py'))
        security = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(security)
        security.TrustSecurityTest.setUpClass()
        case = security.TrustSecurityTest()
        profile = case.profile()

        class Values(list):
            def mapped(self, field):
                return list(self)

        for opaque in (False, True):
            claims = case.claims()
            if opaque:
                claims.update(active=True)
            for missing_allowed in (False, True):
                profile.allow_missing_azp = missing_allowed
                profile.allow_list = Values(['app-a', 'app-b'])
                for value in ('app-a', 'app-b'):
                    self.assertEqual(profile.claims(dict(claims, azp=value), opaque=opaque)['azp'], value)
                for value in (None, '', 1, 'app-c', 'App-A', 'app a', 'app\x7f'):
                    with self.subTest(opaque=opaque, value=value), self.assertRaises(case.module.Unauthorized):
                        profile.claims(dict(claims, azp=value), opaque=opaque)
                absent = dict(claims)
                del absent['azp']
                if missing_allowed:
                    profile.claims(absent, opaque=opaque)
                else:
                    with self.assertRaises(case.module.Unauthorized):
                        profile.claims(absent, opaque=opaque)
                profile.allow_list = Values()
                for value in (None, '', 1, 'app a'):
                    profile.claims(dict(claims, azp=value), opaque=opaque)
                profile.claims(absent, opaque=opaque)
                with self.assertRaises(case.module.Unauthorized):
                    profile.claims(dict(claims, aud='wrong'), opaque=opaque)
