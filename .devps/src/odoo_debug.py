"""Run a foreground debug server after checking the selected workspace."""


def run_debug(target, adapter, verifier, read_secret, *, authorized=False, trusted_code=False, terminal=False):
    if authorized is not True or trusted_code is not True or terminal is not True:
        return {'status': 'BLOCKED', 'reason': 'Explicit authorization, trusted code and a terminal are required.'}
    attempted = False
    try:
        database = target['database']
        ids = verifier()
        if not isinstance(ids, list) or len(ids) != 2 or len(set(ids)) != 2:
            return {'status': 'BLOCKED', 'reason': 'Workspace service identities could not be established.'}
        if not adapter.database_ready(ids[0]) or not adapter.database_link_matches(ids[1], ids[0]):
            return {'status': 'BLOCKED', 'reason': 'Selected database is unavailable or does not match Odoo.'}
        exists = adapter.database_exists(ids[0], database)
        state = adapter.module_state(ids[0], database, 'base')
        if (not isinstance(exists, dict) or exists.get('available') is not True or exists.get('exists') is not True
                or not isinstance(state, dict) or state.get('available') is not True or state.get('state') != 'installed'):
            return {'status': 'BLOCKED', 'reason': 'Selected Odoo database is missing or not initialized.'}
        if not adapter.debug_prerequisites(ids[1]):
            return {'status': 'BLOCKED', 'reason': 'debugpy, Odoo or loopback debug ports are unavailable.'}
        password = read_secret()
        if not isinstance(password, str) or not password:
            return {'status': 'BLOCKED', 'reason': 'Database credential is unavailable.'}
        if verifier() != ids or not adapter.database_link_matches(ids[1], ids[0]):
            return {'status': 'BLOCKED', 'reason': 'Workspace target changed before debug startup.'}
        attempted = True
        success = adapter.interactive_debug(ids[1], database, password)
        password = None
        if not success:
            return {'status': 'PARTIAL', 'reason': 'Debug process failed or was interrupted; changes and process exit are uncertain.'}
        return {'status': 'PROVISIONAL', 'reason': 'Debug process exited; debugger attachment and changes were not independently verified.'}
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return ({'status': 'PARTIAL', 'reason': 'Debug process or follow-up failed; changes may have occurred.'}
                if attempted else {'status': 'BLOCKED', 'reason': 'Debug target or prerequisites could not be verified.'})
