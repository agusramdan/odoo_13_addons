"""Run narrowly scoped addon operations after workspace verification."""


def run_addon_operation(action, target, module, adapter, verifier, inspect_addon, read_secret,
                        *, authorized=False, trusted_code=False):
    def blocked(reason):
        return {'status': 'BLOCKED', 'reason': reason}

    if action not in ('install', 'update') or authorized is not True or trusted_code is not True:
        return blocked('Explicit authorization and trusted addon code are required.')
    attempted = False
    try:
        found = inspect_addon(target['path'], module)
        if found.get('status') != 'found' or found.get('name') != module:
            return blocked('Selected addon could not be established.')
        ids = verifier()
        if not isinstance(ids, list) or len(ids) != 2 or len(set(ids)) != 2:
            return blocked('Workspace service identities could not be established.')
        if not adapter.database_ready(ids[0]):
            return blocked('Database is not accepting connections.')
        if not adapter.database_link_matches(ids[1], ids[0]):
            return blocked('Odoo database host does not match the selected database container.')
        before = adapter.module_state(ids[0], target['database'], module)
        if not isinstance(before, dict) or before.get('available') is not True:
            return blocked('Database or addon state could not be checked.')
        state = before.get('state')
        if action == 'install' and state not in (None, 'uninstalled'):
            return blocked('Addon is already installed or in an unsupported state.')
        if action == 'update' and state != 'installed':
            return blocked('Addon must already be installed before an update.')
        password = read_secret()
        if not isinstance(password, str) or not password:
            return blocked('Database credential is unavailable.')
        if verifier() != ids or not adapter.database_link_matches(ids[1], ids[0]):
            return blocked('Workspace target changed before addon operation.')
        attempted = True
        completed = adapter.invoke_odoo(ids[1], target['database'], module, action, password)
        password = None
        if not completed:
            return {'status': 'PARTIAL', 'reason': 'Addon command failed or its result is unknown.'}
        if verifier() != ids or not adapter.database_link_matches(ids[1], ids[0]):
            return {'status': 'PARTIAL', 'reason': 'Target changed before addon result verification.'}
        after = adapter.module_state(ids[0], target['database'], module)
        if not isinstance(after, dict) or after.get('available') is not True or after.get('state') != 'installed':
            return {'status': 'PARTIAL', 'reason': 'Addon state after execution was not verified as installed.'}
        return {'status': 'PROVISIONAL', 'observed_module_state': 'installed',
                'reason': 'Command completed and module state was observed; loaded addon origin is not independently verified.'}
    except (ValueError, KeyError, TypeError, AttributeError, OSError):
        return ({'status': 'PARTIAL', 'reason': 'Addon operation or follow-up verification failed.'} if attempted else
                blocked('Addon, workspace, credential or database verification failed.'))
