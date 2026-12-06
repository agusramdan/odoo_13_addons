"""Collect limited service observations without asserting Odoo readiness."""


def inspect_readiness(target, adapter, verifier):
    checks = {'postgres_accepting': False, 'database_link_matches': False,
              'database_exists': False, 'base_installed': False, 'odoo_port_open': False}
    result = {'status': 'BLOCKED', 'checks': checks, 'readiness_verified': False,
              'reason': 'Odoo application readiness and loaded database are not independently verified.'}
    try:
        ids = verifier()
        if not isinstance(ids, list) or len(ids) != 2 or len(set(ids)) != 2:
            return result
        checks['postgres_accepting'] = adapter.database_ready(ids[0], timeout=3) is True
        if not checks['postgres_accepting']:
            return result
        checks['database_link_matches'] = adapter.database_link_matches(ids[1], ids[0]) is True
        if not checks['database_link_matches']:
            return result
        status = adapter.database_exists(ids[0], target['database'])
        checks['database_exists'] = (isinstance(status, dict) and status.get('available') is True
                                     and status.get('exists') is True)
        if not checks['database_exists']:
            return result
        base = adapter.module_state(ids[0], target['database'], 'base')
        checks['base_installed'] = (isinstance(base, dict) and base.get('available') is True
                                    and base.get('state') == 'installed')
        if not checks['base_installed']:
            return result
        checks['odoo_port_open'] = adapter.odoo_port_open(ids[1]) is True
        if checks['odoo_port_open'] and verifier() == ids:
            result['status'] = 'OBSERVED'
        return result
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return result
