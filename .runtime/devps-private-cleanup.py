"""Clean only the private test daemon created by devps-pg-integration.py."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time


HOST = 'unix:///var/run/docker.sock'
EXPECTED_IMAGE = 'sha256:1cad456b3a24ef930138f26a5f8e389d367083d6c1482781ea4c5ff7a14c6b1e'


def main():
    if len(sys.argv) != 3 or sys.argv[2] != '--confirm-private-test-cleanup':
        print('BLOCKED: explicit private test directory and confirmation are required')
        return 2
    root = Path(sys.argv[1])
    if (not re.fullmatch(r'/tmp/devps-pg-integration-[a-zA-Z0-9_]+', str(root))
            or root.is_symlink() or not root.is_dir() or root.stat().st_uid != os.getuid()
            or root.stat().st_mode & 0o077 or os.path.realpath(root) != str(root)):
        print('BLOCKED: private test directory identity or permissions are invalid')
        return 2
    runtime, config = root / 'runtime', root / 'daemon.json'
    if runtime.is_symlink() or not runtime.is_dir() or config.is_symlink() or config.read_text() != '{}':
        print('BLOCKED: private test daemon configuration is invalid')
        return 2
    endpoint = 'unix://' + str(runtime / 'docker.sock')
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), DOCKERD_ROOTLESS_ROOTLESSKIT_NET='none',
               DOCKERD_ROOTLESS_ROOTLESSKIT_PORT_DRIVER='none', DOCKERD_ROOTLESS_ROOTLESSKIT_DETACH_NETNS='false')
    for key in ('DOCKER_HOST', 'DOCKER_CONTEXT', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH'):
        env.pop(key, None)

    def docker(socket, *args):
        return subprocess.run(['docker', '--host', socket, *args], env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=30, check=False)

    def fingerprint(socket, image):
        result = docker(socket, 'image', 'inspect', image, '--format',
                        '{{json .RootFS.Layers}}\n{{json .Config}}\n{{.Os}}\n{{.Architecture}}')
        if result.returncode:
            return None
        lines = result.stdout.decode('utf-8').splitlines()
        if len(lines) != 4:
            return None
        data = json.dumps([json.loads(lines[0]), json.loads(lines[1]), lines[2], lines[3]],
                          sort_keys=True, separators=(',', ':')).encode()
        return hashlib.sha256(data).hexdigest()

    command = ['dockerd-rootless.sh', '--host', endpoint, '--data-root', str(root / 'data'),
               '--exec-root', str(root / 'exec'), '--pidfile', str(root / 'daemon.pid'),
               '--config-file', str(config), '--storage-driver', 'vfs', '--bridge=none',
               '--iptables=false', '--ip6tables=false']
    process = None
    ready_to_remove_directory = False
    try:
        process = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, start_new_session=True)
        deadline = time.monotonic() + 30
        private_id = None
        while time.monotonic() < deadline and process.poll() is None:
            if (runtime / 'docker.sock').exists():
                result = docker(endpoint, 'info', '--format', '{{.ID}}')
                if result.returncode == 0:
                    private_id = result.stdout.decode('ascii').strip()
                    break
            time.sleep(0.5)
        host = docker(HOST, 'info', '--format', '{{.ID}}')
        if host.returncode or not private_id or private_id == host.stdout.decode('ascii').strip():
            print('BLOCKED: private daemon identity cannot be established')
            return 2
        containers = docker(endpoint, 'ps', '--all', '--quiet', '--no-trunc')
        volumes = docker(endpoint, 'volume', 'ls', '--quiet')
        images = docker(endpoint, 'image', 'ls', '--all', '--quiet', '--no-trunc')
        image_ids = set(images.stdout.decode('ascii').splitlines())
        if (containers.returncode or containers.stdout.strip() or volumes.returncode or volumes.stdout.strip()
                or images.returncode or image_ids != {EXPECTED_IMAGE}
                or fingerprint(HOST, 'postgres:10') != fingerprint(endpoint, EXPECTED_IMAGE)
                or fingerprint(endpoint, EXPECTED_IMAGE) is None):
            print('BLOCKED: private resources do not match the known test inventory; nothing removed')
            return 2
        removed = docker(endpoint, 'image', 'rm', EXPECTED_IMAGE)
        remaining = docker(endpoint, 'image', 'ls', '--all', '--quiet', '--no-trunc')
        if removed.returncode or remaining.returncode or remaining.stdout.strip():
            print('BLOCKED: private image removal was not verified; directory retained')
            return 2
        ready_to_remove_directory = True
    except (OSError, UnicodeError, ValueError, subprocess.SubprocessError):
        print('BLOCKED: private cleanup could not be verified; directory retained')
        return 2
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=15)
            except (OSError, subprocess.SubprocessError):
                ready_to_remove_directory = False
                print('BLOCKED: private daemon shutdown was not verified; directory retained')
    if not ready_to_remove_directory:
        return 2
    try:
        shutil.rmtree(root)
    except OSError:
        print('BLOCKED: private directory cleanup incomplete: {}'.format(root))
        return 2
    print('PASS: known private image and private test directory removed; host Docker resources unchanged')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
