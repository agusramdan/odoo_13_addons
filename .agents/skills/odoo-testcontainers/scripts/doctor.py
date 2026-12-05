#!/usr/bin/env python3
"""Validate prerequisites without provisioning resources."""
import argparse
import importlib.util
import json
import pathlib
import shutil
import subprocess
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


def doctor(repo, version, module=None, config=None, overrides=None, dockerfile=None, unit=False):
    checks = {}
    checks['python'] = sys.version_info >= (3, 10)
    checks['dependencies'] = all(importlib.util.find_spec(x) is not None for x in ('docker', 'testcontainers', 'yaml'))
    checks['version'] = version == '13'
    root = pathlib.Path(repo).resolve()
    checks['repository'] = root.is_dir() and root != pathlib.Path('/')
    try:
        checks['disk'] = checks['repository'] and shutil.disk_usage(root).free >= 1024 ** 3
    except OSError:
        checks['disk'] = False
    checks['memory'] = available_memory() >= 1024 ** 3
    try:
        from odoo_testcontainers.lib.config import load_config
        load_config(root, explicit=config, overrides={**(overrides or {}), 'odoo_version': version})
        checks['configuration'] = True
    except (ValueError, OSError, TypeError, ImportError):
        checks['configuration'] = False
    checks['module'] = module is None
    if checks['repository'] and module:
        try:
            discover(root, module)
            checks['module'] = True
        except (ValueError, OSError):
            checks['module'] = False
    try:
        import docker
        client = docker.from_env(timeout=5)
        checks['docker'] = bool(client.ping())
    except Exception:
        checks['docker'] = False
    checks['images'] = False
    if checks['docker']:
        try:
            images = () if unit else (('postgres:10',) if dockerfile else ('postgres:10', 'odoo:13.0'))
            checks['images'] = all(client.images.get(image) for image in images)
        except Exception:
            pass
    return {'ok': all(checks.values()), 'checks': checks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True)
    parser.add_argument('--odoo-version', required=True)
    parser.add_argument('--module')
    parser.add_argument('--config', help='Explicit configuration file')
    args = parser.parse_args()
    result = doctor(args.repo, args.odoo_version, args.module, args.config)
    print(json.dumps(result))
    return 0 if result['ok'] else 2


if __name__ == '__main__':
    sys.exit(main())
