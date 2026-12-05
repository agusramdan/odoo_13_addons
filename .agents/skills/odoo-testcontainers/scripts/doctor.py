#!/usr/bin/env python3
"""Validate prerequisites without provisioning resources."""
import argparse
import importlib.util
import json
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from odoo_testcontainers.lib.runner import discover


def available_memory():
    try:
        for line in pathlib.Path('/proc/meminfo').read_text().splitlines():
            if line.startswith('MemAvailable:'):
                return int(line.split()[1]) * 1024
    except (OSError, ValueError, IndexError):
        pass
    return 0


def cgroup_available_memory():
    """Return remaining cgroup v2 memory when its limit can be read."""
    try:
        membership = pathlib.Path('/proc/self/cgroup').read_text().splitlines()
        relative = next(line.split(':', 2)[2] for line in membership if line.startswith('0::'))
        root = pathlib.Path('/sys/fs/cgroup')
        group = (root / relative.lstrip('/')).resolve()
        if not group.is_relative_to(root):
            return None
        available = []
        for directory in (group, *group.parents):
            if not directory.is_relative_to(root):
                break
            try:
                limit = (directory / 'memory.max').read_text().strip()
                if limit != 'max':
                    used = int((directory / 'memory.current').read_text().strip())
                    available.append(max(0, int(limit) - used))
            except (OSError, ValueError):
                break
        return min(available) if available else None
    except (OSError, StopIteration, ValueError, IndexError):
        return None


def doctor(repo, version, module=None, config=None, overrides=None, dockerfile=None, unit=False,
           mode=None, odoo_image=None, selenium_image=None, selenium_dockerfile=None):
    checks = {}
    details = {}
    checks['python'] = sys.version_info >= (3, 10)
    checks['dependencies'] = all(importlib.util.find_spec(x) is not None for x in ('docker', 'testcontainers', 'yaml'))
    checks['version'] = version == '13'
    root = pathlib.Path(repo).resolve()
    checks['repository'] = root.is_dir() and root != pathlib.Path('/')
    try:
        checks['disk'] = checks['repository'] and shutil.disk_usage(root).free >= 1024 ** 3
    except OSError:
        checks['disk'] = False
    host_memory = available_memory()
    cgroup_memory = cgroup_available_memory()
    effective_memory = min(host_memory, cgroup_memory) if cgroup_memory is not None else host_memory
    checks['memory'] = effective_memory >= 1024 ** 3
    details['memory'] = {'host_available_bytes': host_memory, 'cgroup_available_bytes': cgroup_memory,
                         'cgroup_status': 'observed' if cgroup_memory is not None else 'unknown_or_unlimited'}
    selected_mode = 'unit' if unit else mode
    remote_browser = bool(selenium_image or selenium_dockerfile)
    root_skill = root / '.agents' / 'skills' / 'odoo-testcontainers'
    default_build = selected_mode in ('unit', 'integration', 'browser') and not (dockerfile or odoo_image)
    if default_build:
        filename = ('Dockerfile.unittest' if selected_mode == 'unit' else
                    'Dockerfile.browser' if selected_mode == 'browser' and not remote_browser else 'Dockerfile.integration')
        dockerfile = root_skill / filename
    build_paths = []
    if dockerfile:
        build_paths.append(pathlib.Path(dockerfile))
        if default_build:
            build_paths.append(root / 'requirements.txt')
            if selected_mode == 'unit':
                build_paths.append(root / '.agents' / 'skills' / 'odoo-unit-test' / 'examples' / 'requirements.txt')
    if selected_mode == 'unit':
        unit_scripts = root / '.agents' / 'skills' / 'odoo-unit-test' / 'scripts'
        build_paths.extend([unit_scripts / 'run_tests.py', unit_scripts / 'isolation.py'])
    if selenium_dockerfile:
        build_paths.append(pathlib.Path(selenium_dockerfile))
    checks['build_inputs'] = all(path.is_file() for path in build_paths)
    details['build'] = {'status': 'not_built' if build_paths else 'not_required',
                        'missing_inputs': [str(path) for path in build_paths if not path.is_file()],
                        'context_contents': 'not_verified' if build_paths else 'not_applicable'}
    try:
        from odoo_testcontainers.lib.config import load_config
        resolved_config = load_config(root, explicit=config, overrides={**(overrides or {}), 'odoo_version': version})
        checks['configuration'] = True
        details['reports'] = {'directory': resolved_config['report_dir'], 'status': 'validated_not_written'}
    except (ValueError, OSError, TypeError, ImportError):
        checks['configuration'] = False
        details['reports'] = {'status': 'invalid_configuration'}
    checks['module'] = module is None
    if checks['repository'] and module:
        try:
            discover(root, module)
            checks['module'] = True
        except (ValueError, OSError):
            checks['module'] = False
    images = [] if selected_mode == 'unit' else ['postgres:10']
    if odoo_image:
        images.append(odoo_image)
    elif not dockerfile and selected_mode != 'unit':
        images.append('odoo:13.0')
    if selenium_image:
        images.append(selenium_image)
    details['images'] = {'required': images, 'missing_or_unavailable': [], 'status': 'not_checked'}
    details['docker_storage'] = {'status': 'unknown'}
    client = None
    try:
        import docker
        client = docker.from_env(timeout=5)
        checks['docker'] = bool(client.ping())
    except Exception:
        checks['docker'] = False
    checks['images'] = False
    if checks['docker']:
        try:
            for image in images:
                try:
                    client.images.get(image)
                except Exception:
                    details['images']['missing_or_unavailable'].append(image)
            checks['images'] = not details['images']['missing_or_unavailable']
            details['images']['status'] = 'checked'
            # A Unix socket can be forwarded, so a local path is only an observation.
            base_url = client.api.base_url
            docker_root = client.info().get('DockerRootDir')
            if base_url.startswith('http+docker://') and docker_root and pathlib.Path(docker_root).is_dir():
                free = shutil.disk_usage(docker_root).free
                details['docker_storage'] = {'status': 'local_path_observed', 'available_bytes': free}
        except Exception:
            details['docker_storage'] = {'status': 'unknown'}
    if client is not None:
        try:
            client.close()
        except Exception:
            pass
    actions = {
        'python': 'Use Python 3.10 or later for the host runner.',
        'dependencies': 'Install the skill dependencies in the active Python environment.',
        'version': 'Use the supported Odoo version 13.',
        'repository': 'Provide an accessible repository directory.',
        'disk': 'Provide at least 1 GiB free on the repository filesystem.',
        'memory': 'Provide at least 1 GiB available memory.',
        'configuration': 'Check the configuration keys, values and report directory.',
        'module': 'Check the addon name and repository discovery.',
        'build_inputs': 'Check the missing build and unit-runner files listed in details.',
        'docker': 'Check Docker daemon access for this process.',
        'images': 'Check local image availability and Docker daemon access.',
    }
    details['suggested_actions'] = {name: actions[name] for name, ok in checks.items() if not ok and name in actions}
    return {'ok': all(checks.values()), 'checks': checks, 'details': details}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True)
    parser.add_argument('--odoo-version', default='13')
    parser.add_argument('--module')
    parser.add_argument('--config', help='Explicit configuration file')
    parser.add_argument('--report-dir', help='Report directory within an allowed repository results root')
    parser.add_argument('--mode', choices=['install', 'integration', 'upgrade', 'browser', 'unit'])
    image = parser.add_mutually_exclusive_group()
    image.add_argument('--dockerfile')
    image.add_argument('--odoo-image', '--browser-image', dest='odoo_image')
    selenium = parser.add_mutually_exclusive_group()
    selenium.add_argument('--selenium-image')
    selenium.add_argument('--selenium-dockerfile')
    args = parser.parse_args()
    if args.odoo_image and args.mode != 'browser':
        parser.error('--odoo-image requires browser mode')
    if (args.selenium_image or args.selenium_dockerfile) and args.mode != 'browser':
        parser.error('Selenium options require browser mode')
    result = doctor(args.repo, args.odoo_version, args.module, args.config,
                    overrides={'report_dir': args.report_dir}, dockerfile=args.dockerfile,
                    mode=args.mode, odoo_image=args.odoo_image, selenium_image=args.selenium_image,
                    selenium_dockerfile=args.selenium_dockerfile)
    print(json.dumps(result))
    return 0 if result['ok'] else 2


if __name__ == '__main__':
    sys.exit(main())
