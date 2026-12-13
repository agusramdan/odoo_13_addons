"""Preserve RS256 verification for existing JWT issuers without a policy."""


def migrate(cr, version):
    if not version:
        return
    with cr.savepoint():
        cr.execute("""
            SELECT algorithm.id
              FROM ir_model_data AS data
              JOIN oidc_algorithm AS algorithm ON algorithm.id = data.res_id
             WHERE data.module = %s AND data.name = %s AND data.model = %s
               AND algorithm.name = %s AND algorithm.support_state = %s
               AND algorithm.key_family = %s AND algorithm.min_key_bits = %s
               AND algorithm.purpose = %s
        """, ('amr_resource', 'algorithm_rs256', 'oidc.algorithm',
              'RS256', 'supported', 'RSA', 2048, 'access_token_verification'))
        row = cr.fetchone()
        if not row:
            raise ValueError('Expected supported RS256 algorithm is unavailable.')
        # Upgrade data must be restored for production issuers; ORM creation
        # intentionally rejects changes outside draft. Serialize policy writes.
        cr.execute('LOCK TABLE oidc_issuer_algorithm_policy IN SHARE ROW EXCLUSIVE MODE')
        cr.execute("""
            INSERT INTO oidc_issuer_algorithm_policy
                (issuer_id, algorithm_id, enabled, create_uid, create_date, write_uid, write_date)
            SELECT issuer.id, %s, TRUE, %s, NOW(), %s, NOW()
              FROM oidc_issuer_register AS issuer
             WHERE issuer.token_profile = %s
               AND NOT EXISTS (
                   SELECT 1 FROM oidc_issuer_algorithm_policy AS policy
                    WHERE policy.issuer_id = issuer.id
               )
        """, (row[0], 1, 1, 'jwt'))
