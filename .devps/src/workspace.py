"""Read-only workspace targeting until service ownership can be established.

Configuration entries identify a local path and a database name, not a daemon
or a Compose project.  They must not be used as authority to mutate services.
"""

import os
import json
import fcntl
import ipaddress
import re
import selectors
import stat
import subprocess
import time


REQUIRED_SERVICE_IDENTITIES = (
    'daemon_id', 'compose_file', 'compose_project', 'filestore',
    'database_service', 'odoo_service', 'ports', 'secret_reference',
)


def target_from_config(name, settings):
    """Return the declared identity; service-related values remain unverified."""
    if not isinstance(name, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', name):
        raise ValueError('invalid workspace name')
    if not isinstance(settings, dict) or set(settings) != {'path', 'database'}:
        raise ValueError('invalid workspace configuration')
    path, database = settings['path'], settings['database']
    if (not isinstance(path, str) or not os.path.isabs(path)
            or os.path.normpath(path) != path
            or any(ord(char) < 32 or ord(char) == 127 for char in path)):
        raise ValueError('workspace path must be absolute, normalized and printable')
    if not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database):
        raise ValueError('invalid database name')
    result = {'name': name, 'path': path, 'database': database}
    result.update({key: None for key in REQUIRED_SERVICE_IDENTITIES})
    return result


def select_target(workspaces, name):
    """Resolve only an explicit configured name; never infer a different target."""
    if not isinstance(workspaces, dict) or not isinstance(name, str) or name not in workspaces:
        raise ValueError('select an explicit configured workspace')
    return target_from_config(name, workspaces[name])


def find_conflicts(workspaces):
    """Report collisions in declared names, paths and databases, without I/O."""
    if not isinstance(workspaces, dict):
        raise ValueError('invalid workspaces')
    targets = [target_from_config(name, settings) for name, settings in workspaces.items()]
    conflicts = []
    for index, left in enumerate(targets):
        for right in targets[index + 1:]:
            shared = os.path.commonpath((left['path'], right['path']))
            if shared in (left['path'], right['path']):
                conflicts.append('path overlap: {} and {}'.format(left['name'], right['name']))
            if left['database'] == right['database']:
                conflicts.append('database collision: {} and {}'.format(left['name'], right['name']))
    return conflicts


class DockerProbe:
    """Minimal read-only daemon probe. A daemon ID is not ownership evidence."""

    def daemon_id(self):
        try:
            result = subprocess.run(
                ['docker', 'info', '--format', '{{.ID}}'],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, timeout=10, check=False,
            )
        except (OSError, subprocess.TimeoutExpired, UnicodeError):
            return None
        value = result.stdout.strip()
        if result.returncode or not re.fullmatch(r'[A-Za-z0-9:._-]{1,128}', value):
            return None
        return value


def _validate_socket(endpoint):
    if not isinstance(endpoint, str) or not endpoint.startswith('unix://'):
        raise ValueError('explicit Unix Docker socket is required')
    path = endpoint[len('unix://'):]
    if (not re.fullmatch(r'/[A-Za-z0-9_./-]+', path) or os.path.normpath(path) != path
            or path.startswith('//')):
        raise ValueError('invalid Unix Docker socket')
    return endpoint


class DockerContainerAdapter(DockerProbe):
    """Operate only on caller-supplied full IDs, with an immutable CLI environment."""

    def __init__(self, endpoint, *, timeout=30, max_output=4096):
        self.endpoint = _validate_socket(endpoint)
        if (not isinstance(timeout, (float, int)) or isinstance(timeout, bool) or not 0 < timeout <= 60
                or type(max_output) is not int or not 0 < max_output <= 65536):
            raise ValueError('invalid command limits')
        self._timeout = timeout
        self._max_output = max_output
        self._env = dict(os.environ)
        for key in ('DOCKER_HOST', 'DOCKER_CONTEXT', 'DOCKER_TLS', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH'):
            self._env.pop(key, None)

    def _run(self, command, *, input_data=None):
        process = None
        try:
            if input_data is not None and (not isinstance(input_data, bytes) or len(input_data) > 4096):
                raise ValueError('invalid command input')
            process = subprocess.Popen(command, stdin=subprocess.PIPE if input_data is not None else subprocess.DEVNULL,
                                       stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, env=self._env)
            if input_data is not None:
                process.stdin.write(input_data)
                process.stdin.close()
            deadline = time.monotonic() + self._timeout
            chunks = bytearray()
            with selectors.DefaultSelector() as selector:
                selector.register(process.stdout, selectors.EVENT_READ)
                while selector.get_map():
                    remaining = deadline - time.monotonic()
                    if remaining <= 0 or not selector.select(remaining):
                        return None
                    data = os.read(process.stdout.fileno(), min(4096, self._max_output + 1 - len(chunks)))
                    if not data:
                        selector.unregister(process.stdout)
                        break
                    chunks.extend(data)
                    if len(chunks) > self._max_output:
                        return None
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            return process.wait(timeout=remaining), chunks.decode('utf-8')
        except (OSError, subprocess.TimeoutExpired, UnicodeError, ValueError):
            return None
        finally:
            if process is not None:
                if process.poll() is None:
                    process.kill()
                    process.wait()
                if process.stdout is not None:
                    process.stdout.close()
                if process.stdin is not None and not process.stdin.closed:
                    process.stdin.close()

    def _docker(self, *args):
        return self._run(['docker', '--host', self.endpoint, *args])

    def daemon_id(self):
        result = self._docker('info', '--format', '{{.ID}}')
        value = result[1].strip() if result and result[0] == 0 else ''
        return value if re.fullmatch(r'[A-Za-z0-9:._-]{1,128}', value) else None

    def container_id(self, container):
        result = self._docker('inspect', '--type', 'container', '--format', '{{.Id}}', container)
        value = result[1].strip() if result and result[0] == 0 else ''
        return value if re.fullmatch(r'[a-f0-9]{64}', value) else None

    def image_id(self, reference):
        if (not isinstance(reference, str)
                or not re.fullmatch(r'(?:odoo:13\.0|postgres:10)@sha256:[a-f0-9]{64}', reference)):
            raise ValueError('a pinned Odoo 13 or PostgreSQL 10 image is required')
        result = self._docker('image', 'inspect', '--format', '{{.Id}}', reference)
        value = result[1].strip() if result and result[0] == 0 else ''
        return value if re.fullmatch(r'sha256:[a-f0-9]{64}', value) else None

    def _created_id(self, *args):
        result = self._docker(*args)
        value = result[1].strip() if result and result[0] == 0 else ''
        return value if re.fullmatch(r'[a-f0-9]{64}', value) else None

    def create_network(self, name):
        if not isinstance(name, str) or not re.fullmatch(r'devps-[a-z0-9_-]{1,20}-[a-f0-9]{12}_default', name):
            raise ValueError('invalid workspace network name')
        return self._created_id('network', 'create', name)

    def create_volume(self):
        # No name: Docker generates a fresh anonymous volume rather than reusing a name.
        return self._created_id('volume', 'create')

    def _create_workspace_container(self, role, name, network, volume, image, password, code_path=None, database=None):
        if (role not in ('db', 'odoo') or not isinstance(name, str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', name)
                or any(not isinstance(item, str) or not re.fullmatch(r'[a-f0-9]{64}', item) for item in (network, volume))
                or not isinstance(image, str) or not re.fullmatch(r'sha256:[a-f0-9]{64}', image)
                or not isinstance(password, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,256}', password)):
            raise ValueError('invalid workspace creation target')
        command = ['create', '--pull', 'never', '--network', network, '--label', 'com.docker.compose.project=devps-' + name,
                   '--label', 'com.docker.compose.service=' + role, '--env', 'PASSWORD', '--env', 'POSTGRES_PASSWORD']
        if role == 'db':
            command += ['--network-alias', 'db', '--env', 'POSTGRES_USER=odoo', '--env', 'POSTGRES_DB=postgres',
                        '--mount', 'type=volume,src=' + volume + ',dst=/var/lib/postgresql/data', image]
        else:
            if (not isinstance(code_path, str) or not os.path.isabs(code_path) or os.path.normpath(code_path) != code_path
                    or ',' in code_path or any(ord(c) < 32 or ord(c) == 127 for c in code_path)
                    or not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)):
                raise ValueError('invalid workspace code or database')
            command += ['--env', 'HOST=db', '--env', 'USER=odoo', '--mount',
                        'type=volume,src=' + volume + ',dst=/var/lib/odoo', '--mount',
                        'type=bind,src=' + code_path + ',dst=/mnt/extra-addons', image,
                        'odoo', '-d', database, '--db-filter=^' + database + '$']
        old_env = self._env
        try:
            self._env = dict(old_env, PASSWORD=password, POSTGRES_PASSWORD=password)
            return self._created_id(*command)
        finally:
            self._env = old_env

    def create_database_container(self, name, network, volume, image, password):
        return self._create_workspace_container('db', name, network, volume, image, password)

    def create_odoo_container(self, name, network, volume, image, password, code_path, database):
        return self._create_workspace_container('odoo', name, network, volume, image, password, code_path, database)

    def change_state(self, operation, container):
        if operation not in ('start', 'stop') or not re.fullmatch(r'[a-f0-9]{64}', container):
            raise ValueError('invalid container operation')
        result = self._docker(operation, container)
        return result is not None and result[0] == 0

    def database_ready(self, container, *, timeout=30):
        """Wait for PostgreSQL to accept connections without exposing credentials."""
        if (not isinstance(container, str) or not re.fullmatch(r'[a-f0-9]{64}', container)
                or type(timeout) is not int or not 1 <= timeout <= 60):
            raise ValueError('invalid database readiness target')
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.container_id(container) != container:
                return False
            result = self._docker('exec', container, 'pg_isready', '-U', 'odoo', '-d', 'postgres')
            if result is not None and result[0] == 0:
                return True
            remaining = deadline - time.monotonic()
            if remaining > 0:
                time.sleep(min(1, remaining))
        return False

    def odoo_port_open(self, container):
        if not isinstance(container, str) or not re.fullmatch(r'[a-f0-9]{64}', container):
            raise ValueError('invalid Odoo container')
        script = ("import socket,sys; s=socket.socket(); s.settimeout(3); "
                  "result=s.connect_ex(('127.0.0.1',8069)); s.close(); sys.exit(0 if result == 0 else 1)")
        result = self._docker('exec', container, 'python3', '-c', script)
        return result is not None and result[0] == 0

    def module_state(self, container, database, module):
        """Query a bounded state via psql variables; never publish server output."""
        if (not isinstance(container, str) or not re.fullmatch(r'[a-f0-9]{64}', container)
                or not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)
                or not isinstance(module, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', module)):
            raise ValueError('invalid module state target')
        command = ['docker', '--host', self.endpoint, 'exec', '-i', container, 'psql', '-X', '-q',
                   '-v', 'ON_ERROR_STOP=1', '-v', 'module=' + module, '-U', 'odoo', '-d', database, '-A', '-t']
        result = self._run(command, input_data=b"SELECT left(state, 32) FROM ir_module_module WHERE name = :'module' LIMIT 2;\n")
        if result is None or result[0] != 0:
            return {'available': False, 'state': None}
        lines = result[1].strip().splitlines()
        allowed = ('uninstalled', 'installed', 'to install', 'to upgrade', 'to remove', 'uninstallable')
        if len(lines) > 1 or (lines and lines[0] not in allowed):
            return {'available': False, 'state': None}
        return {'available': True, 'state': lines[0] if lines else None}

    def database_exists(self, container, database):
        if (not isinstance(container, str) or not re.fullmatch(r'[a-f0-9]{64}', container)
                or not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)
                or database in ('postgres', 'template0', 'template1')):
            raise ValueError('invalid database target')
        command = ['docker', '--host', self.endpoint, 'exec', '-i', container, 'psql', '-X', '-q',
                   '-v', 'ON_ERROR_STOP=1', '-v', 'database=' + database, '-U', 'odoo', '-d', 'postgres', '-A', '-t']
        query = b"SELECT EXISTS(SELECT 1 FROM pg_database WHERE datname = :'database');\n"
        result = self._run(command, input_data=query)
        if result is None or result[0] != 0 or result[1].strip() not in ('t', 'f'):
            return {'available': False, 'exists': None}
        return {'available': True, 'exists': result[1].strip() == 't'}

    def create_database(self, container, database):
        if (not isinstance(container, str) or not re.fullmatch(r'[a-f0-9]{64}', container)
                or not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)
                or database in ('postgres', 'template0', 'template1')):
            raise ValueError('invalid database target')
        command = ['docker', '--host', self.endpoint, 'exec', '-i', container, 'psql', '-X', '-q',
                   '-v', 'ON_ERROR_STOP=1', '-v', 'database=' + database, '-U', 'odoo', '-d', 'postgres']
        # PostgreSQL's %I quotes the identifier; CREATE DATABASE is atomic and
        # fails if another actor created the database after the preflight.
        query = b"SELECT format('CREATE DATABASE %I OWNER odoo', :'database')\n\\gexec\n"
        result = self._run(command, input_data=query)
        return result is not None and result[0] == 0

    def reserve_filestore(self, container, database):
        if (not isinstance(container, str) or not re.fullmatch(r'[a-f0-9]{64}', container)
                or not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)
                or database in ('postgres', 'template0', 'template1')):
            raise ValueError('invalid filestore target')
        script = ("import os,sys\n"
                  "root=os.open('/var/lib/odoo',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)\n"
                  "try:\n"
                  " try: os.mkdir('filestore',0o700,dir_fd=root)\n"
                  " except FileExistsError: pass\n"
                  " d=os.open('filestore',os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW,dir_fd=root)\n"
                  " try: os.mkdir(sys.argv[1],0o700,dir_fd=d)\n"
                  " finally: os.close(d)\n"
                  "finally: os.close(root)\n")
        result = self._docker('exec', container, 'python3', '-c', script, database)
        return result is not None and result[0] == 0

    def database_link_matches(self, odoo_container, database_container):
        """Check that the Odoo container resolves `db` to the selected DB container."""
        if any(not isinstance(item, str) or not re.fullmatch(r'[a-f0-9]{64}', item)
               for item in (odoo_container, database_container)) or odoo_container == database_container:
            raise ValueError('invalid service identities')
        fmt = '{{json .NetworkSettings.Networks}}'
        try:
            db_result = self._docker('inspect', '--type', 'container', '--format', fmt, database_container)
            app_result = self._docker('inspect', '--type', 'container', '--format', fmt, odoo_container)
            if db_result is None or app_result is None or db_result[0] or app_result[0]:
                return False
            db_networks = json.loads(db_result[1])
            app_networks = json.loads(app_result[1])
            if (not isinstance(db_networks, dict) or not isinstance(app_networks, dict)
                    or len(db_networks) != 1 or set(db_networks) != set(app_networks)):
                return False
            endpoint = next(iter(db_networks.values()))
            if not isinstance(endpoint, dict):
                return False
            addresses = set()
            for key in ('IPAddress', 'GlobalIPv6Address'):
                raw = endpoint.get(key, '')
                if not isinstance(raw, str):
                    return False
                if raw:
                    value = ipaddress.ip_address(raw)
                    if value.is_unspecified or value.is_loopback or value.is_multicast:
                        return False
                    addresses.add(str(value))
            if not addresses:
                return False
            script = ("import json,socket; print(json.dumps(sorted(set(x[4][0] for x in "
                      "socket.getaddrinfo('db',5432,0,socket.SOCK_STREAM)))))")
            resolved = self._docker('exec', odoo_container, 'python3', '-c', script)
            if resolved is None or resolved[0]:
                return False
            values = json.loads(resolved[1])
            if not isinstance(values, list) or not values or len(values) > 32:
                return False
            return {str(ipaddress.ip_address(item)) for item in values} == addresses
        except (ValueError, TypeError, KeyError, StopIteration):
            return False

    def invoke_odoo(self, container, database, module, action, password):
        """Run an addon change with the password only in the subprocess environment."""
        if (not isinstance(container, str) or not re.fullmatch(r'[a-f0-9]{64}', container)
                or not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)
                or not isinstance(module, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', module)
                or action not in ('install', 'update') or not isinstance(password, str)
                or not re.fullmatch(r'[A-Za-z0-9_-]{16,256}', password)):
            raise ValueError('invalid addon operation target or credential')
        return self._run_odoo(container, database, module, action, password)

    def initialize_base(self, container, database, password):
        if (not isinstance(container, str) or not re.fullmatch(r'[a-f0-9]{64}', container)
                or not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)
                or database in ('postgres', 'template0', 'template1') or not isinstance(password, str)
                or not re.fullmatch(r'[A-Za-z0-9_-]{16,256}', password)):
            raise ValueError('invalid initialization target or credential')
        return self._run_odoo(container, database, 'base', 'init', password)

    def _run_odoo(self, container, database, module, action, password):
        command = ['docker', '--host', self.endpoint, 'exec', '--env', 'PGPASSWORD', '--env', 'ODOO_RC', container,
                   'odoo', '-c', '/dev/null', '--db_host=db', '--db_user=odoo',
                   '--data-dir=/var/lib/odoo', '--addons-path=/mnt/extra-addons,/usr/lib/python3/dist-packages/odoo/addons',
                   '-d', database, '-u' if action == 'update' else '-i', module]
        if action == 'init':
            command.append('--without-demo=all')
        command.extend(['--stop-after-init', '--no-http'])
        env = dict(self._env, PGPASSWORD=password, ODOO_RC='/dev/null')
        try:
            result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, env=env, timeout=900, check=False)
            return result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    def interactive_shell(self, container, database, password):
        if (not isinstance(container, str) or not re.fullmatch(r'[a-f0-9]{64}', container)
                or not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)
                or not isinstance(password, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,256}', password)):
            raise ValueError('invalid shell target or credential')
        command = ['docker', '--host', self.endpoint, 'exec', '--interactive', '--tty', '--env', 'PGPASSWORD',
                   '--env', 'ODOO_RC', container, 'odoo', 'shell', '-c', '/dev/null', '--db_host=db',
                   '--data-dir=/var/lib/odoo', '--addons-path=/mnt/extra-addons,/usr/lib/python3/dist-packages/odoo/addons',
                   '--db_user=odoo', '-d', database, '--no-http']
        try:
            result = subprocess.run(command, env=dict(self._env, PGPASSWORD=password, ODOO_RC='/dev/null'), check=False)
            return result.returncode == 0
        except (OSError, KeyboardInterrupt):
            return False

    def debug_prerequisites(self, container):
        if not isinstance(container, str) or not re.fullmatch(r'[a-f0-9]{64}', container):
            raise ValueError('invalid debug container')
        script = ("import importlib.util,os,socket,sys; "
                  "sys.exit(1) if not (importlib.util.find_spec('debugpy') and os.access('/usr/bin/odoo',os.X_OK)) else None; "
                  "s=[socket.socket() for _ in range(2)]; "
                  "[x.bind(('127.0.0.1',p)) for x,p in zip(s,(5678,8070))]; "
                  "[x.close() for x in s]")
        result = self._docker('exec', container, 'python3', '-c', script)
        return result is not None and result[0] == 0

    def interactive_debug(self, container, database, password):
        if (not isinstance(container, str) or not re.fullmatch(r'[a-f0-9]{64}', container)
                or not isinstance(database, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', database)
                or not isinstance(password, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,256}', password)):
            raise ValueError('invalid debug target or credential')
        command = ['docker', '--host', self.endpoint, 'exec', '--interactive', '--tty', '--env', 'PGPASSWORD',
                   '--env', 'ODOO_RC', container, 'python3', '-m', 'debugpy', '--listen', '127.0.0.1:5678',
                   '--wait-for-client', '/usr/bin/odoo', '-c', '/dev/null', '--db_host=db', '--db_user=odoo',
                   '--data-dir=/var/lib/odoo', '--addons-path=/mnt/extra-addons,/usr/lib/python3/dist-packages/odoo/addons',
                   '--http-interface=127.0.0.1', '--http-port=8070', '--max-cron-threads=0',
                   '-d', database, '--dev=xml']
        try:
            result = subprocess.run(command, env=dict(self._env, PGPASSWORD=password, ODOO_RC='/dev/null'), check=False)
            return result.returncode == 0
        except (OSError, KeyboardInterrupt):
            return False

    def open_debug_stream(self, container, port):
        if (not isinstance(container, str) or not re.fullmatch(r'[a-f0-9]{64}', container)
                or type(port) is not int or port not in (5678, 8069, 8070)):
            raise ValueError('invalid debug tunnel target')
        script = '''import os, select, socket, sys
s = socket.create_connection(('127.0.0.1', int(sys.argv[1])), 5)
s.settimeout(None)
input_open = True
while True:
    ready, _, _ = select.select(([0] if input_open else []) + [s], [], [])
    if 0 in ready:
        data = os.read(0, 65536)
        if data:
            s.sendall(data)
        else:
            input_open = False
            s.shutdown(socket.SHUT_WR)
    if s in ready:
        data = s.recv(65536)
        if not data:
            break
        pending = memoryview(data)
        while pending:
            pending = pending[os.write(1, pending):]
s.close()
'''
        command = ['docker', '--host', self.endpoint, 'exec', '-i', container,
                   'python3', '-c', script, str(port)]
        return subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, env=self._env)


def operate_containers(operation, daemon_id, container_ids, adapter):
    """Start/stop explicit containers after checking the daemon and all full IDs.

    The caller must establish and show the binding between these IDs and the
    workspace and get any required authorization. This function does not infer
    ownership, create a workspace, remove resources, or establish readiness.
    """
    if (operation not in ('start', 'stop') or not isinstance(daemon_id, str)
            or not re.fullmatch(r'[A-Za-z0-9:._-]{1,128}', daemon_id)
            or not isinstance(container_ids, list) or not container_ids
            or any(not isinstance(item, str) or not re.fullmatch(r'[a-f0-9]{64}', item)
                   for item in container_ids) or len(set(container_ids)) != len(container_ids)):
        raise ValueError('explicit daemon and unique full container IDs are required')
    changed = []
    if adapter.daemon_id() != daemon_id:
        return {'status': 'BLOCKED', 'changed': changed, 'reason': 'daemon identity does not match'}
    if any(adapter.container_id(item) != item for item in container_ids):
        return {'status': 'BLOCKED', 'changed': changed, 'reason': 'container identity does not match'}
    for index, item in enumerate(container_ids):
        if adapter.daemon_id() != daemon_id or adapter.container_id(item) != item:
            return {'status': 'PARTIAL' if changed else 'BLOCKED', 'changed': changed,
                    'reason': 'target identity changed during operation'}
        if not adapter.change_state(operation, item):
            return {'status': 'PARTIAL', 'changed': changed,
                    'uncertain': item, 'not_attempted': container_ids[index + 1:],
                    'reason': 'container command failed or its result is unknown'}
        changed.append(item)
    return {'status': 'OK', 'changed': changed, 'reason': 'commands completed; readiness not checked'}


def _open_directory(path, private=False):
    """Open each component without following links; optionally secure state path."""
    if (not isinstance(path, str) or not os.path.isabs(path) or os.path.normpath(path) != path
            or any(ord(char) < 32 or ord(char) == 127 for char in path)
            or not hasattr(os, 'O_NOFOLLOW') or not hasattr(os, 'O_DIRECTORY')):
        raise ValueError('directory must be an absolute, secure path')
    fd = None
    try:
        fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        for part in filter(None, path.split('/')):
            next_fd = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = next_fd
            info = os.fstat(fd)
            if private:
                if info.st_uid not in (0, os.getuid()):
                    raise ValueError('state path has an untrusted owner')
                sticky_root = info.st_uid == 0 and bool(info.st_mode & stat.S_ISVTX)
                if info.st_mode & 0o022 and not sticky_root:
                    raise ValueError('state path is writable by others')
        info = os.fstat(fd)
        if private and (info.st_uid != os.getuid() or info.st_mode & 0o077):
            raise ValueError('state directory must be private and owned by user')
        result, fd = fd, None
        return result
    except OSError:
        raise ValueError('directory unavailable or unsafe')
    finally:
        if fd is not None:
            os.close(fd)


def _directory_identity(path):
    fd = _open_directory(path)
    try:
        info = os.fstat(fd)
        return [info.st_dev, info.st_ino]
    finally:
        os.close(fd)


def _validate_binding(daemon_id, container_ids):
    if (not isinstance(daemon_id, str) or not re.fullmatch(r'[A-Za-z0-9:._-]{1,128}', daemon_id)
            or not isinstance(container_ids, list) or not container_ids or len(container_ids) > 128
            or any(not isinstance(item, str) or not re.fullmatch(r'[a-f0-9]{64}', item)
                   for item in container_ids) or len(set(container_ids)) != len(container_ids)):
        raise ValueError('explicit daemon and unique full container IDs are required')


def _validate_resources(name, resources):
    if (not isinstance(resources, dict)
            or set(resources) != {'network', 'network_id', 'db_volume', 'filestore_volume'}
            or not isinstance(resources['network'], str)
            or not re.fullmatch(r'devps-' + re.escape(name[:20]) + r'-[a-f0-9]{12}_default', resources['network'])
            or any(not isinstance(resources[key], str) or not re.fullmatch(r'[a-f0-9]{64}', resources[key])
                   for key in ('network_id', 'db_volume', 'filestore_volume'))
            or resources['db_volume'] == resources['filestore_volume']):
        raise ValueError('invalid workspace resource binding')


def _check_registration_conflicts(directory, target, code_id, daemon_id, container_ids):
    for filename in os.listdir(directory):
        if not filename.startswith('workspace-') or not filename.endswith('.json') or filename.endswith('.compose.json'):
            continue
        other_name = filename[len('workspace-'):-len('.json')]
        if not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}', other_name):
            raise ValueError('existing registration has invalid name')
        other = _read_registration_fd(directory, other_name)
        try:
            other_target = target_from_config(other_name, {'path': other['path'], 'database': other['database']})
            _validate_binding(other['daemon_id'], other['container_ids'])
            _validate_socket(other['endpoint'])
            if other['name'] != other_name or other['version'] != 1:
                raise ValueError('invalid registration identity')
        except (KeyError, TypeError, ValueError):
            raise ValueError('existing registration is invalid')
        shared = os.path.commonpath((target['path'], other_target['path']))
        if shared in (target['path'], other_target['path']):
            raise ValueError('workspace path conflicts with existing registration')
        if code_id == other.get('path_identity'):
            raise ValueError('workspace directory identity conflicts with existing registration')
        if daemon_id == other['daemon_id']:
            if target['database'] == other_target['database']:
                raise ValueError('database conflicts with existing registration')
            if set(container_ids).intersection(other['container_ids']):
                raise ValueError('container conflicts with existing registration')


def preflight_registration(state_dir, name, settings, daemon_id):
    target = target_from_config(name, settings)
    if not isinstance(daemon_id, str) or not re.fullmatch(r'[A-Za-z0-9:._-]{1,128}', daemon_id):
        raise ValueError('invalid daemon identity')
    directory = _open_directory(state_dir, private=True)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        code_id = _directory_identity(target['path'])
        _check_registration_conflicts(directory, target, code_id, daemon_id, [])
        return code_id
    finally:
        os.close(directory)


def register_workspace(state_dir, name, settings, daemon_id, container_ids, adapter, *, confirmed=False, resources=None):
    """Register existing targets explicitly confirmed by the caller, without overwriting.

    Confirmation means the operator has authorized these existing containers;
    it is not evidence that this CLI created or owns them. Display all targets
    to the operator before calling. No Docker resources or code are created.
    """
    target = target_from_config(name, settings)
    _validate_binding(daemon_id, container_ids)
    if resources is not None:
        _validate_resources(name, resources)
    endpoint = _validate_socket(adapter.endpoint)
    if confirmed is not True:
        raise ValueError('explicit confirmation of the workspace targets is required')
    directory = _open_directory(state_dir, private=True)
    try:
        fcntl.flock(directory, fcntl.LOCK_EX)
        code_id = _directory_identity(target['path'])
        if adapter.daemon_id() != daemon_id:
            raise ValueError('daemon identity does not match')
        if any(adapter.container_id(item) != item for item in container_ids):
            raise ValueError('container identity does not match')
        if adapter.daemon_id() != daemon_id or _directory_identity(target['path']) != code_id:
            raise ValueError('target changed during registration')
        _check_registration_conflicts(directory, target, code_id, daemon_id, container_ids)
        record = {'version': 1, 'name': name, 'path': target['path'],
                  'database': target['database'], 'path_identity': code_id,
                  'daemon_id': daemon_id, 'endpoint': endpoint, 'container_ids': list(container_ids)}
        if resources is not None:
            record['resources'] = dict(resources)
        try:
            fd = os.open('workspace-' + name + '.json',
                         os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                         0o600, dir_fd=directory)
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                json.dump(record, stream, sort_keys=True, separators=(',', ':'))
                stream.flush()
                os.fsync(stream.fileno())
            os.fsync(directory)
        except OSError:
            raise ValueError('registration could not be created; it may already exist or be incomplete')
        return record
    finally:
        os.close(directory)


def _read_registration_fd(directory, name):
    try:
        fd = os.open('workspace-' + name + '.json', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
                     dir_fd=directory)
        try:
            info = os.fstat(fd)
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_mode & 0o077 or info.st_nlink != 1 or info.st_size > 32768):
                raise ValueError('registration file is unsafe')
            with os.fdopen(fd, 'r', encoding='utf-8') as stream:
                fd = None
                def unique(pairs):
                    result = {}
                    for key, value in pairs:
                        if key in result:
                            raise ValueError('duplicate registration field')
                        result[key] = value
                    return result
                return json.load(stream, object_pairs_hook=unique)
        finally:
            if fd is not None:
                os.close(fd)
    except (OSError, UnicodeError, json.JSONDecodeError):
        raise ValueError('registration unavailable or invalid')


def _read_registration(state_dir, name):
    directory = _open_directory(state_dir, private=True)
    try:
        return _read_registration_fd(directory, name)
    finally:
        os.close(directory)


def _checked_registration(state_dir, name, settings):
    target = target_from_config(name, settings)
    record = _read_registration(state_dir, name)
    expected_fields = {'version', 'name', 'path', 'database', 'path_identity', 'daemon_id', 'endpoint', 'container_ids'}
    if (not isinstance(record, dict) or set(record) not in (expected_fields, expected_fields | {'resources'})
            or type(record['version']) is not int or record['version'] != 1
            or record['name'] != name or record['path'] != target['path']
            or record['database'] != target['database']
            or record['path_identity'] != _directory_identity(target['path'])):
        raise ValueError('workspace registration no longer matches the configured target')
    _validate_binding(record['daemon_id'], record['container_ids'])
    _validate_socket(record['endpoint'])
    if 'resources' in record:
        _validate_resources(name, record['resources'])
    return record


def inspect_registered(state_dir, name, settings, adapter):
    """Return non-secret target identity and observed connectivity, never readiness."""
    record = _checked_registration(state_dir, name, settings)
    if _validate_socket(adapter.endpoint) != record['endpoint']:
        return {'status': 'BLOCKED', 'name': record['name'], 'path': record['path'],
                'database': record['database'], 'daemon_id': record['daemon_id'],
                'endpoint': record['endpoint'], 'observed_daemon_id': None,
                'container_ids': list(record['container_ids']), 'ready_verified': False}
    observed = adapter.daemon_id()
    matched = observed == record['daemon_id'] and all(
        adapter.container_id(item) == item for item in record['container_ids'])
    result = {'status': 'IDENTIFIED' if matched else 'BLOCKED',
            'name': record['name'], 'path': record['path'], 'database': record['database'],
            'daemon_id': record['daemon_id'], 'endpoint': record['endpoint'], 'observed_daemon_id': observed,
            'container_ids': list(record['container_ids']), 'ready_verified': False}
    if 'resources' in record:
        result['resources'] = dict(record['resources'])
    return result


def operate_registered(operation, state_dir, name, settings, adapter):
    """Operate on explicitly registered container IDs, not names or labels."""
    record = _checked_registration(state_dir, name, settings)
    if _validate_socket(adapter.endpoint) != record['endpoint']:
        return {'status': 'BLOCKED', 'changed': [], 'reason': 'Docker socket does not match registration'}
    return operate_containers(operation, record['daemon_id'], record['container_ids'], adapter)


def _path_status(path):
    """Describe path components without accepting symbolic links as directories."""
    current = '/'
    for part in filter(None, path.split('/')):
        current = os.path.join(current, part)
        try:
            info = os.lstat(current)
        except FileNotFoundError:
            return 'missing'
        except OSError:
            return 'unavailable'
        if stat.S_ISLNK(info.st_mode):
            return 'symlink'
        if not stat.S_ISDIR(info.st_mode):
            return 'not-directory'
    return 'directory'


def inspect_target(target, probe):
    """Inspect daemon connectivity while explicitly withholding readiness."""
    daemon = probe.daemon_id()
    missing = [field for field in REQUIRED_SERVICE_IDENTITIES if not target.get(field)]
    return {
        'status': 'BLOCKED',
        'target': dict(target),
        'observed_daemon_id': daemon,
        'path_status': _path_status(target['path']),
        'missing_identities': missing,
        'reason': 'service identity, ownership and readiness are not verified',
    }


def lifecycle(operation, target):
    """Never guess the daemon or mutate services based on a configuration entry."""
    if operation not in ('init', 'start', 'stop', 'remove'):
        raise ValueError('unsupported workspace operation')
    return {
        'status': 'BLOCKED',
        'reason': 'service identity, ownership and readiness are not verified',
        'missing_identities': [field for field in REQUIRED_SERVICE_IDENTITIES if not target.get(field)],
    }
