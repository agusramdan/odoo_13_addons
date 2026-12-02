"""Small, fail-closed discovery and result helpers."""
import os
import re
from pathlib import Path
from .guard import read_manifest


def bounded_log(container, limit=4 * 1024 * 1024):
    # ponytail: bounded in memory; larger logs require an independently bounded sink.
    data = bytearray()
    stream = container.logs(stream=True, follow=False)
    try:
        for chunk in stream:
            if len(chunk) > limit - len(data):
                raise ValueError('log limit exceeded')
            data.extend(chunk)
    finally:
        close = getattr(stream, 'close', None)
        if close:
            close()
    return data.decode('utf-8', errors='replace')


def cleanup_resources(resources, network, uncertain, timeout=15):
    import signal

    class CleanupTimeout(BaseException):
        pass

    def expired(signum, frame):
        raise CleanupTimeout()

    previous = signal.signal(signal.SIGALRM, expired)
    signal.alarm(timeout)
    status = 'PASS'
    try:
        for resource in resources:
            if resource is not None and resource._container is not None:
                try:
                    resource.stop()
                except Exception:
                    status = 'CLEANUP_FAILED'
        if network is not None:
            try:
                network.remove()
            except Exception:
                status = 'CLEANUP_FAILED'
    except CleanupTimeout:
        status = 'NOT_VERIFIED'
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, previous)
    return 'NOT_VERIFIED' if uncertain else status


def create_resource(uncertain, operation):
    uncertain.append('NOT_VERIFIED')
    return operation()


def discover(repo, module):
    if not re.fullmatch(r'[a-z][a-z0-9_]*', module):
        raise ValueError('invalid module')
    repo = Path(repo).resolve(strict=True)
    matches = []
    def fail(exc):
        raise exc

    for directory, dirs, files in os.walk(repo, followlinks=False, onerror=fail):
        for entry in dirs + files:
            if (Path(directory) / entry).is_symlink():
                raise ValueError('linked path forbidden')
        if Path(directory).name == module and '__manifest__.py' in dirs + files:
            data = read_manifest(Path(directory) / '__manifest__.py')
            if not isinstance(data.get('depends', []), list):
                raise ValueError('invalid dependencies')
            matches.append(Path(directory))
    if len(matches) != 1:
        raise ValueError('module missing or ambiguous')
    return matches[0]


def image_addon_conflicts(container, archive):
    """Check image addons before source upload; errors other than missing paths fail closed."""
    import io
    import tarfile
    from docker.errors import NotFound
    with tarfile.open(fileobj=io.BytesIO(archive), mode='r:') as source:
        names = sorted({entry.name.split('/')[0] for entry in source})
    conflicts = []
    for name in names:
        if not re.fullmatch(r'[a-z][a-z0-9_]*', name):
            raise ValueError('invalid archive addon')
        # These are the configured paths and Odoo 13 data path in the standard image.
        # ponytail: image-specific dynamic paths remain unverified; never use this as origin proof.
        for path in ('/usr/lib/python3/dist-packages/odoo/addons', '/var/lib/odoo/addons/13.0', '/mnt/extra-addons'):
            for suffix in ('', '.zip'):
                try:
                    stream, _ = container.get_archive(path + '/' + name + suffix)
                    close = getattr(stream, 'close', None)
                    if close:
                        close()
                    conflicts.append(name)
                    break
                except NotFound:
                    continue
            if name in conflicts:
                break
    return conflicts


def odoo_command(database, module, mode):
    if not re.fullmatch(r'test_odoo13_[a-z0-9_]+', database) or not re.fullmatch(r'[a-z][a-z0-9_]*', module):
        raise ValueError('invalid database or module')
    if mode not in ('install', 'integration', 'upgrade'):
        raise ValueError('unsupported mode')
    command = ['odoo', '--database=' + database, '--db_host=db', '--db_user=odoo',
               '--addons-path=/mnt/extra-addons,/usr/lib/python3/dist-packages/odoo/addons',
               ('--update=' if mode == 'upgrade' else '--init=') + module, '--without-demo=all', '--stop-after-init', '--no-http']
    if mode in ('integration', 'upgrade'):
        command += ['--test-enable', '--test-tags=/' + module]
    return command


def native_count(log, module, allow_error=False):
    events = re.finditer(r'odoo\.modules\.module: (?:odoo\.addons\.([\w]+)\.tests\.[\w.]+ running tests\.|Ran (\d+) tests? in [\d.]+s)', log)
    pending = None
    count = None
    for event in events:
        name, number = event.groups()
        if name is not None:
            if pending is not None:
                return None
            pending = name
        else:
            if pending is None:
                return None
            if pending == module:
                count = (count or 0) + int(number)
            pending = None
    if pending is not None or re.search(r': skipped |unexpected success for ', log) or (not allow_error and re.search(r' ERROR ', log)):
        return None
    return count


def target_evidence(exit_code, log, mode, state, module, trusted, log_complete=False):
    log_complete = log_complete or trusted
    observed = evaluate(exit_code, log, 'integration' if mode == 'upgrade' else mode, state, module, trusted=True, log_complete=log_complete) if trusted else 'NOT_VERIFIED'
    result = evaluate(exit_code, log, mode, state, module, trusted=False, log_complete=log_complete)
    if trusted and observed in ('NO_TESTS_EXECUTED', 'TEST_ASSERTION_FAILED'):
        result = observed
    count = native_count(log, module, allow_error=True) if trusted and mode in ('integration', 'upgrade') else None
    return result, 'OBSERVED_SUCCESS_NOT_VERIFIED' if observed == 'PASS' else observed, count


def evaluate(exit_code, log, mode, state=None, module=None, trusted=False, log_complete=False):
    # Logs and database are evidence only when every loaded addon and image is trusted.
    if not log_complete:
        if trusted and state is not None and state != 'installed':
            return 'MODULE_UPGRADE_FAILED' if mode == 'upgrade' else 'MODULE_INSTALL_FAILED'
        return 'UNKNOWN_ERROR'
    # ponytail: assertion summary is reliable failure evidence even with bounded logs;
    # require state to be known so isolated summaries without context stay UNKNOWN_ERROR.
    if trusted and module and state is not None and mode in ('integration', 'upgrade'):
        summaries = re.findall(r'odoo\.modules\.module: Module ' + re.escape(module) + r': (\d+) failures, (\d+) errors', log)
        if any(int(errors) for _, errors in summaries):
            return 'UNKNOWN_ERROR'
        if any(int(failures) for failures, _ in summaries):
            return 'TEST_ASSERTION_FAILED'
    if exit_code == 0 and trusted and state == 'installed' and 'odoo.modules.loading: Modules loaded.' in log and not re.search(r' (?:ERROR|CRITICAL) ', log):
        if mode == 'install':
            return 'PASS'
        if 'odoo.service.server: All post-tested in ' not in log:
            return 'UNKNOWN_ERROR'
        count = native_count(log, module)
        if count == 0:
            return 'NO_TESTS_EXECUTED'
        if count is not None:
            # ponytail: script logs cannot prove migration effects; add an effect verifier.
            return 'UNKNOWN_ERROR' if mode == 'upgrade' else 'PASS'
    if exit_code:
        # ponytail: nonzero exit is ambiguous without a matched summary or log context.
        return 'UNKNOWN_ERROR'
    if not trusted or state is None:
        return 'UNKNOWN_ERROR'
    if state != 'installed':
        return 'MODULE_UPGRADE_FAILED' if mode == 'upgrade' else 'MODULE_INSTALL_FAILED'
    if 'odoo.modules.loading: Modules loaded.' not in log or re.search(r' (?:ERROR|CRITICAL) ', log):
        return 'UNKNOWN_ERROR'
    # ponytail: addon code controls logs and database; require an independent
    # trusted observer before any successful verdict or test count is issued.
    return 'UNKNOWN_ERROR'
