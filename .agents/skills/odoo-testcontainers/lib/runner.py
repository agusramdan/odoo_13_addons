"""Small, fail-closed discovery and result helpers."""
import os
import re
from pathlib import Path
from .guard import read_manifest


def bounded_log(container, limit=4 * 1024 * 1024):
    import struct
    from requests.exceptions import Timeout as RequestsTimeout
    from urllib3.exceptions import TimeoutError as UrllibTimeout
    if limit < 0:
        raise ValueError('invalid log limit')
    api = container.client.api
    try:
        response = api._get(api._url('/containers/{0}/logs', container.id),
                            params={'stdout': 1, 'stderr': 1, 'follow': 0, 'tail': 'all'}, stream=True)
    except (RequestsTimeout, UrllibTimeout) as exc:
        raise TimeoutError('log transport timed out') from exc
    data = bytearray()
    try:
        response.raise_for_status()
        tty = container.attrs['Config']['Tty']
        def read_exact(size):
            result = bytearray()
            while len(result) < size:
                chunk = response.raw.read(min(size - len(result), 65536), decode_content=False)
                if not chunk:
                    break
                result.extend(chunk)
            return result
        if tty:
            while True:
                chunk = read_exact(min(65536, limit - len(data) + 1))
                if len(chunk) > limit - len(data):
                    raise ValueError('log limit exceeded')
                data.extend(chunk)
                if not chunk:
                    break
        else:
            while True:
                header = read_exact(8)
                if not header:
                    break
                if len(header) != 8 or header[0] not in (1, 2) or header[1:4] != b'\0\0\0':
                    raise ValueError('invalid log frame header')
                size = struct.unpack('>I', header[4:])[0]
                if size > limit - len(data):
                    raise ValueError('log limit exceeded')
                payload = read_exact(size)
                if len(payload) != size:
                    raise ValueError('truncated log frame')
                data.extend(payload)
    except (RequestsTimeout, UrllibTimeout) as exc:
        raise TimeoutError('log transport timed out') from exc
    finally:
        response.close()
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
    observed = evaluate(exit_code, log, 'integration' if mode == 'upgrade' else mode, state, module, trusted=True, log_complete=log_complete) if trusted else 'NOT_VERIFIED'
    result = evaluate(exit_code, log, mode, state, module, trusted=False, log_complete=log_complete)
    if trusted and observed in ('NO_TESTS_EXECUTED', 'TEST_ASSERTION_FAILED'):
        result = observed
    count = native_count(log, module, allow_error=True) if trusted and log_complete and mode in ('integration', 'upgrade') else None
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
