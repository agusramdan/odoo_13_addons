"""Probe a disposable, private rootless Docker daemon without using host Docker."""
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time


def main():
    process = None
    with tempfile.TemporaryDirectory(prefix='devps-rootless-probe-') as temporary:
        root = Path(temporary)
        root.chmod(0o700)
        runtime = root / 'runtime'
        runtime.mkdir(mode=0o700)
        config = root / 'daemon.json'
        config.write_text('{}', encoding='utf-8')
        endpoint = 'unix://' + str(runtime / 'docker.sock')
        env = dict(os.environ, XDG_RUNTIME_DIR=str(runtime),
                   DOCKERD_ROOTLESS_ROOTLESSKIT_NET='none',
                   DOCKERD_ROOTLESS_ROOTLESSKIT_PORT_DRIVER='none',
                   DOCKERD_ROOTLESS_ROOTLESSKIT_DETACH_NETNS='false')
        env.pop('DOCKER_HOST', None)
        env.pop('DOCKER_CONTEXT', None)
        command = ['dockerd-rootless.sh', '--host', endpoint, '--data-root', str(root / 'data'),
                   '--exec-root', str(root / 'exec'), '--pidfile', str(root / 'daemon.pid'),
                   '--config-file', str(config), '--storage-driver', 'vfs', '--bridge=none',
                   '--iptables=false', '--ip6tables=false']
        try:
            process = subprocess.Popen(command, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                       stderr=subprocess.PIPE, start_new_session=True)
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline:
                if process.poll() is not None:
                    diagnostic = process.stderr.read(65536).decode('utf-8', errors='replace').lower()
                    if 'operation not permitted' in diagnostic:
                        reason = 'namespace or mount operation denied'
                    elif 'newuidmap' in diagnostic or 'newgidmap' in diagnostic:
                        reason = 'subordinate UID/GID mapping unavailable'
                    elif 'network driver' in diagnostic:
                        reason = 'rootless network driver unavailable'
                    else:
                        reason = 'startup prerequisites unavailable'
                    print('BLOCKED: private rootless daemon: {}'.format(reason))
                    return 2
                if (runtime / 'docker.sock').exists():
                    result = subprocess.run(['docker', '--host', endpoint, 'info', '--format', '{{.ID}}'],
                                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=5, check=False)
                    if result.returncode == 0 and result.stdout.strip():
                        print('PASS: private rootless daemon is available; host daemon was not used')
                        return 0
                time.sleep(0.5)
            print('BLOCKED: private rootless daemon did not become ready')
            return 2
        except (OSError, subprocess.SubprocessError):
            print('BLOCKED: private rootless daemon could not be started')
            return 2
        finally:
            if process is not None and process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=10)


if __name__ == '__main__':
    raise SystemExit(main())
