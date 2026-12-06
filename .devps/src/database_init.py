"""Initialize a new development database without replacing existing data."""


def initialize_database(target, adapter, verifier, read_secret, *, authorized=False, trusted_code=False):
    def blocked(reason):
        return {'status': 'BLOCKED', 'reason': reason}

    if authorized is not True or trusted_code is not True:
        return blocked('Explicit authorization and trusted code are required.')
    attempted = False
    reserved = False
    created = False
    try:
        database = target['database']
        if database in ('postgres', 'template0', 'template1'):
            return blocked('System databases cannot be initialized.')
        ids = verifier()
        if not isinstance(ids, list) or len(ids) != 2 or len(set(ids)) != 2:
            return blocked('Workspace service identities could not be established.')
        if not adapter.database_ready(ids[0]) or not adapter.database_link_matches(ids[1], ids[0]):
            return blocked('Selected database server is unavailable or does not match Odoo.')
        status = adapter.database_exists(ids[0], database)
        if not isinstance(status, dict) or status.get('available') is not True or status.get('exists') is not False:
            return blocked('Database already exists or its absence could not be established.')
        password = read_secret()
        if not isinstance(password, str) or not password:
            return blocked('Database credential is unavailable.')
        if verifier() != ids or not adapter.database_link_matches(ids[1], ids[0]):
            return blocked('Workspace target changed before initialization.')
        attempted = True
        if not adapter.reserve_filestore(ids[1], database):
            return {'status': 'PARTIAL', 'reason': 'Filestore reservation failed or is uncertain; no cleanup was attempted.'}
        reserved = True
        if verifier() != ids or not adapter.database_link_matches(ids[1], ids[0]):
            return {'status': 'PARTIAL', 'reason': 'Target changed after filestore reservation; no database was created.'}
        if not adapter.create_database(ids[0], database):
            return {'status': 'PARTIAL', 'reason': 'Database creation failed or is uncertain; reserved filestore was retained.'}
        created = True
        if verifier() != ids or not adapter.database_link_matches(ids[1], ids[0]):
            return {'status': 'PARTIAL', 'reason': 'Target changed after database creation; database and filestore were retained.'}
        if not adapter.initialize_base(ids[1], database, password):
            return {'status': 'PARTIAL', 'reason': 'Base initialization failed or is uncertain; database and filestore were retained.'}
        password = None
        if verifier() != ids or not adapter.database_link_matches(ids[1], ids[0]):
            return {'status': 'PARTIAL', 'reason': 'Target changed before initialization verification.'}
        state = adapter.module_state(ids[0], database, 'base')
        if not isinstance(state, dict) or state.get('available') is not True or state.get('state') != 'installed':
            return {'status': 'PARTIAL', 'reason': 'Base installation state could not be verified.'}
        return {'status': 'PROVISIONAL', 'observed_module_state': 'installed',
                'reason': 'Base state was observed; Odoo readiness and loaded origins are not independently verified.'}
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        if attempted:
            return {'status': 'PARTIAL', 'reason': 'Initialization failed or is uncertain; resources were retained.',
                    'filestore_reserved': reserved, 'database_created': created}
        return blocked('Database target or credential verification failed.')
