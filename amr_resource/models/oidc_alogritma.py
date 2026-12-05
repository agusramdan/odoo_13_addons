"""Access-token verification with opt-in metadata sources; no cache or stored code."""
import re


from odoo import api, fields, models, SUPERUSER_ID
from odoo.http import request
from odoo.exceptions import AccessError, ValidationError
from werkzeug.exceptions import Unauthorized

ALGORITHM_CATALOG = __import__('types').MappingProxyType({
    name: __import__('types').MappingProxyType({
        'key_family': 'RSA', 'min_key_bits': 2048,
        'purpose': 'access_token_verification', 'support_state': 'supported'})
    for name in ('RS256', 'RS384', 'RS512')
})

class OidcAlgorithm(models.Model):
    _name = 'oidc.algorithm'
    _description = 'Code-Owned OIDC Verification Algorithm'
    _rec_name = 'name'
    _inherit = ['mail.thread']
    
    name = fields.Char(required=True, index=True)
    key_family = fields.Selection([('RSA', 'RSA')], required=True, readonly=True)
    min_key_bits = fields.Integer(required=True, readonly=True, default=2048)
    purpose = fields.Selection([('access_token_verification', 'Access Token Verification')],
                               required=True, readonly=True)
    support_state = fields.Selection([('supported', 'Supported'), ('target', 'Target')],
                                     required=True, readonly=True)

    _sql_constraints = [('algorithm_name_unique', 'unique(name)', 'Algorithm must be unique.')]

    @api.model
    def _policy_algorithms(self, policy, key_metadata):
        """Return algorithms supported by code, enabled for issuer and key."""
        if not isinstance(policy, (list, tuple)) or not isinstance(key_metadata, dict):
            raise ValidationError('Algorithm policy is invalid.')
        enabled = set()
        for row in policy:
            if (not isinstance(row, (list, tuple)) or len(row) != 2
                    or not isinstance(row[0], str) or type(row[1]) is not bool
                    or row[0] not in ALGORITHM_CATALOG):
                raise ValidationError('Algorithm policy is invalid.')
            if row[1]:
                enabled.add(row[0])
        allowed = {name for name in enabled
                   if ALGORITHM_CATALOG[name]['support_state'] == 'supported'}
        key_algorithm = key_metadata.get('alg')
        if key_algorithm is not None:
            allowed = {name for name in allowed if name == key_algorithm}
        if not allowed:
            raise ValidationError('No configured algorithm is supported by the trusted key.')
        return frozenset(allowed)

    @api.model_create_multi
    def create(self, vals_list):
        expected = ALGORITHM_CATALOG
        for values in vals_list:
            name = values.get('name') if isinstance(values, dict) else None
            if name not in expected or any(
                    values.get(field) != value for field, value in expected[name].items()):
                raise AccessError('Algorithm catalog is code-owned.')
        return super(OidcAlgorithm, self).create(vals_list)

    def write(self, values):
        raise AccessError('Algorithm catalog is immutable; update it in code.')

    def unlink(self):
        raise AccessError('Algorithm catalog is immutable; update it in code.')
