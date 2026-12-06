"""Read-only VPS preflight and setup planning.

No probe here changes the host or establishes trust in a Docker daemon. The
returned report never includes subprocess output, credentials, or host paths.
"""

import json
import os
import re
import secrets
import selectors
import shutil
import stat
import subprocess
import time


class HostProbe:
    """Adapter for local observations; methods can be replaced in tests."""

    def os_release(self):
        try:
            values = {}
            with open('/etc/os-release', encoding='utf-8') as stream:
                for line in stream:
                    key, sep, value = line.strip().partition('=')
                    if sep and key in ('ID', 'VERSION_ID'):
                        values[key] = value.strip('"\'')
            return values.get('ID'), values.get('VERSION_ID')
        except (OSError, UnicodeError):
            return None, None

    def exists(self, binary):
        return shutil.which(binary) is not None

    def run(self, args, env=None):
        process = None
        try:
            process = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
            output = bytearray()
            deadline = time.monotonic() + 10
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        raise subprocess.TimeoutExpired(args, 10)
                    chunk = os.read(process.stdout.fileno(), 8192)
                    if not chunk:
                        break
                    output.extend(chunk)
                    if len(output) > 65536:
                        raise ValueError('command output exceeded limit')
            code = process.wait(timeout=max(0, deadline - time.monotonic()))
            return code, output.decode('utf-8', errors='replace')
        except (OSError, ValueError, subprocess.TimeoutExpired):
            if process is not None and process.poll() is None:
                process.kill()
                process.wait()
            return None, ''
        finally:
            if process is not None and process.stdout is not None:
                process.stdout.close()

    def disk_free(self, path):
        try:
            return shutil.disk_usage(path).free
        except OSError:
            return None


def _check(status, detail):
    return {'status': status, 'detail': detail}


def inspect_host(probe=None, network=None, capacity_path='.'):
    """Return sanitized observations. A network name is checked, never created.

    A reachable Docker daemon is not necessarily authorized or trustworthy.
    Existing networks are conflicts because names do not prove ownership.
    """
    if network is not None and (not isinstance(network, str)
                                or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', network)):
        raise ValueError('invalid network name')
    probe = probe or HostProbe()
    system, version = probe.os_release()
    checks = {}
    if system == 'ubuntu' and version in ('22.04', '24.04'):
        checks['os'] = _check('ok', 'Supported Ubuntu {} detected.'.format(version))
    else:
        checks['os'] = _check('blocked', 'Requires Ubuntu 22.04 or 24.04; inspect /etc/os-release.')

    docker_exists = probe.exists('docker')
    docker_ok = docker_exists and probe.run(['docker', '--version'])[0] == 0
    checks['docker'] = _check('ok', 'Docker client available; daemon checked separately.') if docker_ok else _check(
        'blocked', 'Docker unavailable; install Docker Engine using the official Ubuntu instructions with authorization.')
    compose_ok = docker_ok and probe.run(['docker', 'compose', 'version'])[0] == 0
    checks['compose'] = _check('ok', 'Docker Compose plugin available.') if compose_ok else _check(
        'blocked', 'Docker Compose plugin unavailable; install or repair it with authorization.')
    daemon_ok = False
    if docker_ok:
        code, daemon_id = probe.run(['docker', 'info', '--format', '{{.ID}}'])
        daemon_id = daemon_id.strip()
        daemon_ok = code == 0 and bool(re.fullmatch(r'[a-zA-Z0-9:_.-]{1,128}', daemon_id))
    checks['daemon'] = _check('ok', 'Daemon ID: {}; diagnostic only, trust not established.'.format(daemon_id)) if daemon_ok else _check(
        'blocked', 'Daemon unavailable or access denied; ask an administrator to check service and permissions.')

    if network is None:
        checks['network'] = _check('blocked', 'Choose a workspace network and verify its daemon and ownership.')
    elif not daemon_ok:
        checks['network'] = _check('blocked', 'Network conflicts cannot be checked without daemon access.')
    else:
        code, names = probe.run(['docker', 'network', 'ls', '--format', '{{.Name}}'])
        if code != 0:
            checks['network'] = _check('blocked', 'Network conflict inspection failed.')
        elif network in names.splitlines():
            checks['network'] = _check('blocked', 'Network name already exists; ownership is unproven, no changes made.')
        else:
            checks['network'] = _check('info', 'Network name is unused; explicit authorization is required to create it.')

    free = probe.disk_free(capacity_path)
    checks['capacity'] = (_check('blocked', 'Available disk capacity could not be checked.') if free is None else
                          _check('info', 'Available space: {} bytes; required capacity is not established.'.format(free)))
    checks['ssh'] = (_check('info', 'SSH client available; server and remote access not verified.') if probe.exists('ssh') else
                     _check('blocked', 'SSH client unavailable; install it with authorization if remote access is required.'))
    checks['firewall'] = (_check('info', 'UFW executable detected; rules and required ports need review.') if probe.exists('ufw') else
                          _check('info', 'UFW not detected; inspect the actual host firewall and required ports.'))
    return {'checks': checks, 'ready': False}


def plan_setup(report, proxy=False, ai=False):
    """Describe remaining actions without executing installations or host changes."""
    return {
        'status': 'blocked',
        'checks': report['checks'],
        'components': {
            'docker': 'review the checks and official installation instructions; no installation performed',
            'network': 'not created; verify daemon and conflicts before an authorized change',
            'proxy': 'blocked: configuration and conflict checks required' if proxy else 'not selected',
            'ai': 'blocked: configuration and conflict checks required' if ai else 'not selected',
            'ssh_firewall': 'review only; no SSH or firewall changes performed',
        },
    }


class PinnedDocker:
    """Docker operations against an explicitly selected local socket.

    The caller must assess socket and daemon trust. Docker ID, names and labels
    do not authenticate the daemon or prove ownership of existing resources.
    """

    def __init__(self, endpoint):
        if (not isinstance(endpoint, str) or not endpoint.startswith('unix:///')
                or os.path.normpath(endpoint[7:]) != endpoint[7:]
                or any(ord(char) < 32 or ord(char) == 127 for char in endpoint)):
            raise ValueError('an explicit normalized local Docker socket is required')
        self.endpoint = endpoint
        self.probe = HostProbe()

    def _run(self, *args):
        env = os.environ.copy()
        for key in ('DOCKER_HOST', 'DOCKER_CONTEXT', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH'):
            env.pop(key, None)
        return self.probe.run(['docker', '--host', self.endpoint, *args], env=env)

    def daemon_id(self):
        code, value = self._run('info', '--format', '{{.ID}}')
        value = value.strip()
        return value if code == 0 and re.fullmatch(r'[a-zA-Z0-9:_.-]{1,128}', value) else None

    def network_names(self):
        code, value = self._run('network', 'ls', '--format', '{{.Name}}')
        return value.splitlines() if code == 0 else None

    def create_network(self, name):
        code, value = self._run('network', 'create', name)
        value = value.strip()
        return value if code == 0 and re.fullmatch(r'[0-9a-f]{64}', value) else None

    def verify_network(self, network_id, name):
        code, value = self._run('network', 'inspect', '--format', '{{.Id}} {{.Name}}', network_id)
        return code == 0 and value.strip() == '{} {}'.format(network_id, name)


def _journal_write(dir_fd, filename, record, replace=False):
    """Persist records via a private directory descriptor, without unlinking."""
    info = os.fstat(dir_fd)
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError('journal directory is not private or owned by user')
    target = '.network-tmp-' + secrets.token_hex(16) if replace else filename
    fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=dir_fd)
    with os.fdopen(fd, 'w', encoding='utf-8') as stream:
        json.dump(record, stream, sort_keys=True)
        stream.flush()
        os.fsync(stream.fileno())
    if replace:
        os.replace(target, filename, src_dir_fd=dir_fd, dst_dir_fd=dir_fd)
    os.fsync(dir_fd)


def create_workspace_network(adapter, name, expected_daemon_id, authorized=False, trusted_daemon=False,
                             journal_dir_fd=None):
    """Create one network after explicit approval; never remove or reuse one.

    Failure after attempting creation is partial, because a timeout or failed
    verification can leave a resource behind. No automatic cleanup occurs.
    """
    blocked = lambda detail: {'status': 'blocked', 'resource_id': None, 'detail': detail}
    if authorized is not True or trusted_daemon is not True:
        return blocked('Explicit authorization and a trusted selected daemon are required.')
    if (not isinstance(name, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}', name)
            or not isinstance(expected_daemon_id, str)
            or not re.fullmatch(r'[a-zA-Z0-9:_.-]{1,128}', expected_daemon_id)):
        return blocked('Invalid network or daemon identifier.')
    try:
        if adapter.daemon_id() != expected_daemon_id:
            return blocked('Selected daemon did not match the expected ID.')
        names = adapter.network_names()
        if names is None:
            return blocked('Could not inspect existing networks.')
        if name in names:
            return blocked('Network already exists; it will not be reused or changed.')
        if adapter.daemon_id() != expected_daemon_id:
            return blocked('Daemon changed during preflight; network was not created.')
    except (OSError, ValueError):
        return blocked('Network preflight failed; network was not created.')
    journal_name = 'network-' + secrets.token_hex(16) + '.json'
    record = {'version': 1, 'status': 'attempting', 'network': name,
              'daemon_id': expected_daemon_id,
              'endpoint': adapter.endpoint if isinstance(adapter, PinnedDocker) else None,
              'resource_id': None}
    try:
        if journal_dir_fd is None:
            return blocked('A private journal directory is required.')
        _journal_write(journal_dir_fd, journal_name, record)
    except (OSError, ValueError, TypeError):
        return blocked('Could not persist private journal; network was not created.')
    resource_id = None
    status = 'partial'
    try:
        if adapter.daemon_id() != expected_daemon_id:
            record.update(status='blocked')
            _journal_write(journal_dir_fd, journal_name, record, replace=True)
            return {'status': 'blocked', 'resource_id': None, 'journal': journal_name,
                    'detail': 'Daemon changed before creation; network was not created.'}
        candidate = adapter.create_network(name)
        if isinstance(candidate, str) and re.fullmatch(r'[0-9a-f]{64}', candidate):
            resource_id = candidate
        if (resource_id and adapter.daemon_id() == expected_daemon_id
                and adapter.verify_network(resource_id, name)
                and (adapter.network_names() or []).count(name) == 1):
            status = 'created'
    except (OSError, ValueError):
        pass
    record.update(status=status, resource_id=resource_id)
    try:
        _journal_write(journal_dir_fd, journal_name, record, replace=True)
    except (OSError, ValueError, TypeError):
        return {'status': 'partial', 'resource_id': resource_id, 'journal': journal_name,
                'detail': 'Journal update failed; inspect the retained attempt and Docker manually. No cleanup attempted.'}
    detail = ('Network verified on selected daemon; ID and name are not proof of ownership.' if status == 'created'
              else 'Creation or verification uncertain; inspect manually. No cleanup was attempted.')
    return {'status': status, 'resource_id': resource_id, 'journal': journal_name, 'detail': detail}
