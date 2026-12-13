"""Reports use only bounded runner metadata; addon output is never persisted."""
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path


def safe_summary(result):
    run_id = result['run_id']
    if not isinstance(run_id, str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', run_id):
        raise ValueError('invalid run ID')
    # ponytail: only known runner fields are safe to publish; add validated fields
    # when their provenance and secrecy are established.
    enums = {
        'result': ('PASS', 'UNVERIFIED', 'UNKNOWN_ERROR', 'NO_TESTS_EXECUTED', 'TEST_ASSERTION_FAILED', 'MODULE_INSTALL_FAILED', 'MODULE_UPGRADE_FAILED', 'ADDON_ORIGIN_CONFLICT', 'TIMEOUT'),
        'cleanup': ('PASS', 'CLEANUP_FAILED', 'NOT_VERIFIED'),
        'phase': ('provisioning', 'baseline', 'target', 'target_evaluated'),
        'diagnostic': ('IMAGE_BUILD_FAILED', 'IMAGE_RESOLUTION_FAILED', 'CONTAINER_OPERATION_FAILED', 'NETWORK_SETUP_FAILED',
                       'DATABASE_READINESS_FAILED', 'BROWSER_READINESS_FAILED', 'BASELINE_SETUP_FAILED',
                       'RESULT_EVALUATION_FAILED', 'INVALID_RUNTIME', 'DEPENDENCY_MISSING',
                       'TEST_COLLECTION_FAILED'),
        'provisional_evidence': ('NOT_VERIFIED', 'OBSERVED_SUCCESS_NOT_VERIFIED', 'UNKNOWN_ERROR', 'NO_TESTS_EXECUTED', 'TEST_ASSERTION_FAILED', 'MODULE_INSTALL_FAILED', 'MODULE_UPGRADE_FAILED'),
        'mode': ('install', 'integration', 'upgrade', 'browser', 'unit'), 'odoo_version': ('13',), 'postgres_version': ('10',),
    }
    safe: dict = {'run_id': run_id}
    for key, allowed in enums.items():
        value = result.get(key)
        if value is not None:
            if not isinstance(value, str) or value not in allowed:
                raise ValueError('invalid report field')
            safe[key] = value
    if 'result' not in safe:
        raise ValueError('invalid report field')
    for key in ('native_test_count', 'duration_seconds', 'trusted_addons'):
        if key not in result:
            continue
        value = result[key]
        valid = (value is None or (type(value) is bool if key == 'trusted_addons' else
                 type(value) is int and 0 <= value <= 1000000000 if key == 'native_test_count' else
                 type(value) in (int, float) and 0 <= value <= 1000000000))
        if not valid:
            raise ValueError('invalid report field')
        safe[key] = value
    # ponytail: arbitrary identifiers may themselves be secrets; withhold until provenance is verified.
    for key in ('database', 'module', 'origin_conflicts'):
        if key in result and result[key] is not None:
            value = result[key]
            if key == 'origin_conflicts':
                if not isinstance(value, list) or not all(isinstance(x, str) and re.fullmatch(r'[a-z][a-z0-9_]{0,62}', x) for x in value):
                    raise ValueError('invalid report field')
            elif not isinstance(value, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', value):
                raise ValueError('invalid report field')
    for key, pattern in (('git_commit', r'(?:[0-9a-f]{40}|[0-9a-f]{64})'),
                         ('baseline_git_commit', r'(?:[0-9a-f]{40}|[0-9a-f]{64})'),
                         ('odoo_image_id', r'sha256:[0-9a-f]{64}'),
                         ('postgres_image_id', r'sha256:[0-9a-f]{64}'),
                         ('selenium_image_id', r'sha256:[0-9a-f]{64}'),
                         ('addon_archive_id', r'sha256:[0-9a-f]{64}'),
                         ('baseline_archive_id', r'sha256:[0-9a-f]{64}')):
        value = result.get(key)
        if isinstance(value, str) and re.fullmatch(pattern, value):
            safe[key] = value
    return safe


def write_reports(directory, result):
    safe = safe_summary(result)
    run_id = safe['run_id']
    path = Path(directory) / run_id
    path.mkdir(parents=True, exist_ok=False, mode=0o700)
    (path / 'summary.json').write_text(json.dumps(safe, indent=2) + '\n', encoding='utf-8')
    suite = ET.Element('testsuite', name='odoo-session-synthetic', tests='1', failures='0', errors='0')
    case = ET.SubElement(suite, 'testcase', name='session-result')
    if result['result'] != 'PASS' or result.get('cleanup') != 'PASS':
        suite.set('errors', '1')
        ET.SubElement(case, 'error', message=result['result'] + '; cleanup=' + result.get('cleanup', 'unknown'))
    ET.ElementTree(suite).write(path / 'junit.xml', encoding='utf-8', xml_declaration=True)
    for name in ('odoo.log', 'postgres.log'):
        (path / name).write_text('Unavailable: raw logs withheld to prevent secret disclosure.\n', encoding='utf-8')
    diagnostics = {'classification': safe['result'], 'phase': safe.get('phase'),
                   'diagnostic': safe.get('diagnostic'),
                   'provisional_evidence': safe.get('provisional_evidence'),
                   'cleanup': safe.get('cleanup'), 'fingerprint': None,
                   'retry_history': None, 'raw_logs': 'withheld'}
    (path / 'diagnostics.json').write_text(json.dumps(diagnostics, indent=2) + '\n', encoding='utf-8')
    keys = ('run_id', 'module', 'mode', 'database', 'odoo_version', 'postgres_version',
            'trusted_addons', 'project', 'git_branch', 'git_commit', 'odoo_image_id',
            'postgres_image_id', 'selenium_image_id', 'addon_archive_id', 'baseline_archive_id', 'baseline_git_commit', 'start_timestamp', 'finish_timestamp', 'duration_seconds')
    (path / 'environment.json').write_text(json.dumps({k: safe.get(k) for k in keys}, indent=2) + '\n', encoding='utf-8')
    (path / 'report.md').write_text('# Test session\n\nResult: %s\n\nCleanup: %s\n\nJUnit contains one synthetic session case, not native test cases.\n\nRaw logs withheld; not redacted. Fingerprint and retry history unavailable.\n' % (result['result'], result.get('cleanup', 'unknown')), encoding='utf-8')
    return path
