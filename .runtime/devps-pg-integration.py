"""Exercise PostgreSQL adapter on a fresh private rootless Docker daemon.

The shared VPS daemon is accessed read-only to export the existing PostgreSQL
image. All created containers, volumes and images belong to the private daemon
whose socket and data root are in a newly created mode-0700 temporary directory.
Only synthetic credentials and data are used. Raw logs are not retained.
"""
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time


PROJECT = Path('/home/ubuntu/odoo_13_addons')
HOST = 'unix:///var/run/docker.sock'


def docker(endpoint, *args, timeout=30):
    env = os.environ.copy()
    for key in ('DOCKER_HOST', 'DOCKER_CONTEXT', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH'):
        env.pop(key, None)
    return subprocess.run(['docker', '--host', endpoint, *args], stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, timeout=timeout, check=False)


def image_fingerprint(endpoint, image):
    result = docker(endpoint, 'image', 'inspect', image, '--format',
                    '{{json .RootFS.Layers}}\n{{json .Config}}\n{{.Os}}\n{{.Architecture}}')
    if result.returncode:
        return None
    lines = result.stdout.decode('utf-8').splitlines()
    if len(lines) != 4:
        return None
    payload = json.dumps([json.loads(lines[0]), json.loads(lines[1]), lines[2], lines[3]],
                         sort_keys=True, separators=(',', ':')).encode()
    return hashlib.sha256(payload).hexdigest()


def matching_private_image(endpoint, fingerprint):
    listing = docker(endpoint, 'image', 'ls', '--all', '--no-trunc', '--format', '{{.ID}}')
    if listing.returncode or len(listing.stdout) > 16384 or fingerprint is None:
        return None
    identities = {line for line in listing.stdout.decode('ascii').splitlines()
                  if re.fullmatch(r'sha256:[a-f0-9]{64}', line)}
    matches = [identity for identity in identities if image_fingerprint(endpoint, identity) == fingerprint]
    return matches[0] if len(matches) == 1 else None


def main():
    process = None
    container = None
    endpoint = None
    private_id = None
    retain_private_data = False
    temporary = None
    if len(sys.argv) == 3 and sys.argv[1] == '--resume-private':
        root = Path(sys.argv[2])
        if (not re.fullmatch(r'/tmp/devps-pg-integration-[a-zA-Z0-9_]+', str(root))
                or root.is_symlink() or not root.is_dir()
                or root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077):
            print('BLOCKED: invalid private data directory')
            return 2
        runtime = root / 'runtime'
        config = root / 'daemon.json'
        if runtime.is_symlink() or not runtime.is_dir() or config.is_symlink() or config.read_text() != '{}':
            print('BLOCKED: private daemon data is invalid')
            return 2
        retain_private_data = True
    elif len(sys.argv) == 1:
        temporary = tempfile.TemporaryDirectory(prefix='devps-pg-integration-')
        root = Path(temporary.name)
        root.chmod(0o700)
        runtime = root / 'runtime'
        runtime.mkdir(mode=0o700)
        config = root / 'daemon.json'
        config.write_text('{}', encoding='utf-8')
    else:
        print('BLOCKED: invalid integration arguments')
        return 2
    endpoint = 'unix://' + str(runtime / 'docker.sock')
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), DOCKERD_ROOTLESS_ROOTLESSKIT_NET='none',
               DOCKERD_ROOTLESS_ROOTLESSKIT_PORT_DRIVER='none', DOCKERD_ROOTLESS_ROOTLESSKIT_DETACH_NETNS='false')
    env.pop('DOCKER_HOST', None)
    env.pop('DOCKER_CONTEXT', None)
    command = ['dockerd-rootless.sh', '--host', endpoint, '--data-root', str(root / 'data'),
               '--exec-root', str(root / 'exec'), '--pidfile', str(root / 'daemon.pid'),
               '--config-file', str(config), '--storage-driver', 'vfs', '--bridge=none',
               '--iptables=false', '--ip6tables=false']
    try:
        if shutil.disk_usage(root).free < 2 * 1024 ** 3:
            print('BLOCKED: insufficient space for the private PostgreSQL integration')
            return 2
        shared = docker(HOST, 'info', '--format', '{{.ID}}')
        image = docker(HOST, 'image', 'inspect', 'postgres:10', '--format', '{{.Id}}')
        shared_id = shared.stdout.decode('ascii').strip()
        image_id = image.stdout.decode('ascii').strip()
        if shared.returncode or image.returncode or not re.fullmatch(r'sha256:[0-9a-f]{64}', image_id):
            print('BLOCKED: trusted local PostgreSQL image or shared daemon unavailable')
            return 2
        process = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, start_new_session=True)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if process.poll() is not None:
                print('BLOCKED: private rootless daemon exited before readiness')
                return 2
            if (runtime / 'docker.sock').exists():
                probe = docker(endpoint, 'info', '--format', '{{.ID}}', timeout=5)
                if probe.returncode == 0:
                    private_id = probe.stdout.decode('ascii').strip()
                    if private_id and private_id != shared_id:
                        break
            time.sleep(0.5)
        if not private_id or private_id == shared_id:
            print('BLOCKED: independent private daemon could not be established')
            return 2
        print('Private rootless daemon established; host daemon remains read-only.', flush=True)
        fingerprint = image_fingerprint(HOST, image_id)
        private_image_id = matching_private_image(endpoint, fingerprint)
        if private_image_id:
            print('Existing private image matches source layers and configuration.', flush=True)
        else:
            print('Importing the pinned PostgreSQL image into the private daemon.', flush=True)
        docker_env = os.environ.copy()
        for key in ('DOCKER_HOST', 'DOCKER_CONTEXT', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH'):
            docker_env.pop(key, None)
        if not private_image_id:
            export = subprocess.Popen(['docker', '--host', HOST, 'image', 'save', image_id], stdout=subprocess.PIPE,
                                      stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, env=docker_env)
            load = subprocess.Popen(['docker', '--host', endpoint, 'image', 'load'], stdin=export.stdout,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=docker_env)
            export.stdout.close()
            try:
                load_result = load.wait(timeout=240)
                export_result = export.wait(timeout=30)
            except subprocess.TimeoutExpired:
                load.kill()
                export.kill()
                load.wait()
                export.wait()
                retain_private_data = True
                print('BLOCKED: image transfer timed out')
                return 2
            private_image_id = matching_private_image(endpoint, fingerprint)
            if load_result or export_result or not private_image_id:
                retain_private_data = True
                print('BLOCKED: image transfer or layer/configuration verification failed')
                return 2
        retain_private_data = True
        creation = docker(endpoint, 'create', '--network', 'none', '--env', 'POSTGRES_USER=odoo',
                          '--env', 'POSTGRES_PASSWORD=synthetic_test_password', private_image_id, timeout=60)
        container = creation.stdout.decode('ascii').strip()
        if creation.returncode or not re.fullmatch(r'[a-f0-9]{64}', container):
            container = None
            print('BLOCKED: private PostgreSQL container creation failed')
            return 2
        retain_private_data = False
        if docker(endpoint, 'start', container, timeout=60).returncode:
            state = docker(endpoint, 'inspect', '--type', 'container', '--format', '{{.State.Error}}', container)
            diagnostic = state.stdout.decode('utf-8', errors='replace').lower()
            reason = ('permission or namespace denied' if 'operation not permitted' in diagnostic or 'permission denied' in diagnostic
                      else 'cgroup setup failed' if 'cgroup' in diagnostic
                      else 'container mount setup failed' if 'mount' in diagnostic
                      else 'container runtime startup failed')
            print('BLOCKED: private PostgreSQL container did not start ({})'.format(reason))
            return 2
        spec = importlib.util.spec_from_file_location('devps_workspace_integration', PROJECT / '.devps/src/workspace.py')
        workspace = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(workspace)
        adapter = workspace.DockerContainerAdapter(endpoint, timeout=30)
        database = 'devps_synthetic_test'
        if not adapter.database_ready(container, timeout=60):
            print('BLOCKED: private PostgreSQL did not become ready')
            return 2
        initial = adapter.database_exists(container, database)
        first = adapter.create_database(container, database)
        after = adapter.database_exists(container, database)
        duplicate = adapter.create_database(container, database)
        missing_module_table = adapter.module_state(container, database, 'base')
        if (initial != {'available': True, 'exists': False} or not first
                or after != {'available': True, 'exists': True} or duplicate
                or missing_module_table != {'available': False, 'state': None}):
            print('FAILED: PostgreSQL creation, duplicate protection or state check did not match expectations')
            return 1
        print('PASS: synthetic PostgreSQL database creation and duplicate protection verified.', flush=True)
        return 0
    except (OSError, UnicodeError, ValueError, subprocess.SubprocessError):
        print('BLOCKED: private integration could not complete')
        return 2
    finally:
        if container and private_id:
            try:
                current = docker(endpoint, 'info', '--format', '{{.ID}}')
                if current.returncode == 0 and current.stdout.decode('ascii').strip() == private_id:
                    cleanup = docker(endpoint, 'rm', '--force', '--volumes', container, timeout=60)
                    print('Private test container cleanup: {}'.format('PASS' if cleanup.returncode == 0 else 'NOT_VERIFIED'))
                    if cleanup.returncode != 0:
                        retain_private_data = True
                else:
                    print('Private test container cleanup: NOT_VERIFIED (daemon identity changed)')
                    retain_private_data = True
            except (OSError, UnicodeError, subprocess.SubprocessError):
                print('Private test container cleanup: NOT_VERIFIED')
                retain_private_data = True
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=15)
            except (OSError, subprocess.TimeoutExpired):
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=10)
                except (OSError, subprocess.SubprocessError):
                    print('Private daemon cleanup: NOT_VERIFIED')
                    retain_private_data = True
        if temporary is None:
            retain_private_data = True
        if retain_private_data:
            if temporary is not None:
                temporary._finalizer.detach()
            print('Private data retained for inspection: {}'.format(root))
        else:
            try:
                if temporary is not None:
                    temporary.cleanup()
            except OSError:
                print('Private data directory cleanup: NOT_VERIFIED; retained at {}'.format(root))


if __name__ == '__main__':
    raise SystemExit(main())
