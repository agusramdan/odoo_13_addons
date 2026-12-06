"""Open an interactive Odoo shell only after explicit target verification."""


def run_shell(target, adapter, verifier, read_secret, *, authorized=False, terminal=False):
    if authorized is not True or terminal is not True:
        return {'status': 'BLOCKED', 'reason': 'Explicit authorization and an interactive terminal are required.'}
    attempted = False
    try:
        ids = verifier()
        if not isinstance(ids, list) or len(ids) != 2 or len(set(ids)) != 2:
            return {'status': 'BLOCKED', 'reason': 'Workspace service identities could not be established.'}
        if not adapter.database_ready(ids[0]) or not adapter.database_link_matches(ids[1], ids[0]):
            return {'status': 'BLOCKED', 'reason': 'Selected database is unavailable or does not match Odoo.'}
        password = read_secret()
        if not isinstance(password, str) or not password:
            return {'status': 'BLOCKED', 'reason': 'Database credential is unavailable.'}
        if verifier() != ids or not adapter.database_link_matches(ids[1], ids[0]):
            return {'status': 'BLOCKED', 'reason': 'Workspace target changed before opening the shell.'}
        attempted = True
        success = adapter.interactive_shell(ids[1], target['database'], password)
        password = None
        if not success:
            return {'status': 'PARTIAL', 'reason': 'Shell ended unsuccessfully; interactive changes may have occurred.'}
        return {'status': 'OK', 'reason': 'Interactive shell exited; user changes are not independently verified.'}
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return ({'status': 'PARTIAL', 'reason': 'Shell or follow-up failed; interactive changes may have occurred.'}
                if attempted else {'status': 'BLOCKED', 'reason': 'Shell target or credential verification failed.'})
