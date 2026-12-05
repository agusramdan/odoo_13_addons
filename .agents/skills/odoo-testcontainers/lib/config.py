"""Strict configuration for the implemented runner options."""
from pathlib import Path
import yaml

DEFAULTS = {'odoo_version': '13', 'postgres_version': '10', 'timeout': 900,
            'report_dir': '.runtime/test-results', 'keep_on_failure': False}
SECTIONS = {
    'odoo': {'version': 'odoo_version'},
    'postgres': {'version': 'postgres_version'},
    'testing': {'timeout_seconds': 'timeout', 'keep_on_failure': 'keep_on_failure'},
    'reports': {'directory': 'report_dir'},
}


def load_config(repo, explicit=None, overrides=None):
    root = Path(repo).resolve(strict=True)
    path = Path(explicit) if explicit else root / '.odoo-testcontainers.yaml'
    result = DEFAULTS.copy()
    if explicit or path.exists():
        with path.open(encoding='utf-8') as stream:
            try:
                data = yaml.safe_load(stream)
            except yaml.YAMLError as exc:
                raise ValueError('invalid YAML') from exc
        if not isinstance(data, dict):
            raise ValueError('configuration must be a mapping')
        for section, values in data.items():
            if section not in SECTIONS or not isinstance(values, dict):
                raise ValueError('unsupported configuration section')
            for key, value in values.items():
                if key not in SECTIONS[section]:
                    raise ValueError('unsupported configuration option')
                result[SECTIONS[section][key]] = value
    if set(overrides or {}) - DEFAULTS.keys():
        raise ValueError('unsupported configuration override')
    result.update({k: v for k, v in (overrides or {}).items() if v is not None})
    if result['odoo_version'] != '13' or result['postgres_version'] != '10':
        raise ValueError('unsupported version')
    if type(result['timeout']) is not int or not 1 <= result['timeout'] <= 3600:
        raise ValueError('invalid timeout')
    if type(result['keep_on_failure']) is not bool:
        raise ValueError('invalid keep_on_failure')
    if not isinstance(result['report_dir'], str) or not result['report_dir']:
        raise ValueError('invalid report directory')
    report = Path(result['report_dir'])
    runtime = root / '.runtime'
    allowed_roots = [(runtime / 'test-results', (runtime, runtime / 'test-results')),
                     (root / '.test-results', (root / '.test-results',))]
    report = (report if report.is_absolute() else root / report).resolve()
    if not any(report.is_relative_to(safe_root) and not any(path.is_symlink() for path in parents)
               for safe_root, parents in allowed_roots):
        raise ValueError('report directory outside allowed roots')
    result['report_dir'] = str(report)
    return result
