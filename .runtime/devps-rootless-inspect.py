"""Read-only inventory of one explicitly selected retained private Docker root."""
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r'/tmp/devps-pg-integration-[a-zA-Z0-9_]+', sys.argv[1]):
        print('BLOCKED: explicit private integration directory required')
        return 2
    root = Path(sys.argv[1])
    if root.is_symlink() or not root.is_dir() or root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077:
        print('BLOCKED: private directory ownership or permissions are invalid')
        return 2
    runtime = root / 'runtime'
    config = root / 'daemon.json'
    if runtime.is_symlink() or not runtime.is_dir() or config.is_symlink() or config.read_text() != '{}':
        print('BLOCKED: private daemon configuration is invalid')
        return 2
    endpoint = 'unix://' + str(runtime / 'docker.sock')
    env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime), DOCKERD_ROOTLESS_ROOTLESSKIT_NET='none',
               DOCKERD_ROOTLESS_ROOTLESSKIT_PORT_DRIVER='none', DOCKERD_ROOTLESS_ROOTLESSKIT_DETACH_NETNS='false')
    for key in ('DOCKER_HOST', 'DOCKER_CONTEXT', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH'):
        env.pop(key, None)
    command = ['dockerd-rootless.sh', '--host', endpoint, '--data-root', str(root / 'data'),
               '--exec-root', str(root / 'exec'), '--pidfile', str(root / 'daemon.pid'),
               '--config-file', str(config), '--storage-driver', 'vfs', '--bridge=none',
               '--iptables=false', '--ip6tables=false']
    process = None
    try:
        process = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, start_new_session=True)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline and process.poll() is None:
            if (runtime / 'docker.sock').exists():
                result = subprocess.run(['docker', '--host', endpoint, 'image', 'ls', '--all', '--no-trunc',
                                         '--format', '{{.ID}}'], env=env, stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, timeout=10, check=False)
                if result.returncode == 0:
                    ids = [value for value in result.stdout.decode('ascii', errors='replace').splitlines()
                           if re.fullmatch(r'sha256:[a-f0-9]{64}', value)]
                    print('Private image inventory contains {} entries.'.format(len(ids)))
                    for identity in ids:
                        print(identity)
                    if len(ids) == 1:
                        def identity_material(socket, image):
                            checked = subprocess.run(['docker', '--host', socket, 'image', 'inspect', image,
                                '--format', '{{json .RootFS.Layers}}\n{{json .Config}}\n{{.Os}}\n{{.Architecture}}'],
                                env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=15, check=False)
                            if checked.returncode:
                                return None
                            lines = checked.stdout.decode('utf-8').splitlines()
                            if len(lines) != 4:
                                return None
                            layers, configuration, system, architecture = lines
                            payload = json.dumps([json.loads(layers), json.loads(configuration), system, architecture],
                                                 sort_keys=True, separators=(',', ':')).encode()
                            return hashlib.sha256(payload).hexdigest()
                        host_material = identity_material('unix:///var/run/docker.sock', 'postgres:10')
                        private_material = identity_material(endpoint, ids[0])
                        print('Layer and configuration fingerprints match: {}'.format(
                            host_material is not None and host_material == private_material))
                    return 0
            time.sleep(0.5)
        print('BLOCKED: private daemon could not be inspected')
        return 2
    except (OSError, subprocess.SubprocessError):
        print('BLOCKED: private daemon inspection failed')
        return 2
    finally:
        if process is not None and process.poll() is None:
            try:
                os.killpg(process.pid, signal.SIGTERM)
                process.wait(timeout=15)
            except (OSError, subprocess.SubprocessError):
                print('Private daemon shutdown: NOT_VERIFIED')


if __name__ == '__main__':
    raise SystemExit(main())
