"""Structured interface to the repository's isolated Testcontainers runner.

The runner itself documents UNKNOWN_ERROR and cannot independently attest test
selection or success. File selection is rejected until it can be proved.
"""

import json
import os
from pathlib import Path
import re
import selectors
import subprocess
import sys
import time


def plan_test(repo, addon, mode='integration', selector=None, test_file=None, timeout=900):
    def blocked(reason):
        return {'status': 'blocked', 'reason': reason}
    if (not isinstance(repo, str) or not os.path.isabs(repo) or os.path.normpath(repo) != repo
            or any(ord(char) < 32 or ord(char) == 127 for char in repo)):
        return blocked('Repository path must be absolute and normalized.')
    if not isinstance(addon, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,62}', addon):
        return blocked('Invalid addon name.')
    if mode not in ('integration', 'unit') or type(timeout) is not int or not 1 <= timeout <= 3600:
        return blocked('Unsupported test mode or timeout.')
    if test_file is not None:
        return blocked('File selection cannot be proven by the native runner.')
    if selector is not None:
        pattern = r'/' + re.escape(addon) + r'(?::[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?)?'
        if mode != 'integration' or not isinstance(selector, str) or not re.fullmatch(pattern, selector):
            return blocked('Selector must target this addon, class or method in integration mode.')
    script = Path(repo) / '.agents/skills/odoo-testcontainers/scripts/run_test.py'
    if not script.is_file():
        return blocked('Testcontainers runner is unavailable in the selected repository.')
    command = [sys.executable, str(script), '--repo', repo, '--odoo-version', '13',
               '--module', addon, '--mode', mode, '--timeout', str(timeout), '--trust-addons']
    if selector is not None:
        command.extend(['--test-tags', selector])
    return {'status': 'ready', 'command': command, 'repo': repo, 'addon': addon, 'mode': mode,
            'selector': selector or 'default addon scope', 'timeout': timeout,
            'environment': ('isolated Testcontainers database' if mode == 'integration'
                            else 'network-disabled Testcontainers unit environment'),
            'limitations': 'Daemon ID is not authenticated and its endpoint may change after checking; '
                           'runner output, test selection and cleanup are not independently verified.'}


def _run(args, env, timeout):
    """Read bounded stdout, withholding stderr and giving runner time to clean up."""
    process = None
    try:
        process = subprocess.Popen(args, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        output = bytearray()
        deadline = time.monotonic() + timeout
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0 or not selector.select(remaining):
                    raise TimeoutError()
                chunk = os.read(process.stdout.fileno(), 8192)
                if not chunk:
                    break
                output.extend(chunk)
                if len(output) > 65536:
                    raise ValueError('output limit exceeded')
        code = process.wait(timeout=max(0, deadline - time.monotonic()))
        return code, bytes(output)
    except (OSError, ValueError, TimeoutError, subprocess.TimeoutExpired):
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        return None, b''
    finally:
        if process is not None and process.stdout is not None:
            process.stdout.close()


def execute_test(plan, docker_host, expected_daemon_id, trusted_code=False, trusted_daemon=False, run=None):
    def blocked(reason, cleanup='NOT_VERIFIED'):
        return {'verdict': 'BLOCKED', 'actual_result': 'NOT_VERIFIED',
                'runner_reported_cleanup': cleanup, 'reason': reason}
    if trusted_code is not True or trusted_daemon is not True:
        return blocked('Explicit trust in code, images, dependencies and daemon is required.')
    if not isinstance(plan, dict) or plan.get('status') != 'ready':
        return blocked('Test plan is not valid.')
    selector = None if plan.get('selector') == 'default addon scope' else plan.get('selector')
    fresh = plan_test(plan.get('repo'), plan.get('addon'), plan.get('mode'), selector, timeout=plan.get('timeout'))
    if fresh != plan:
        return blocked('Test plan changed or is invalid.')
    if (not isinstance(docker_host, str) or not docker_host.startswith('unix:///')
            or os.path.normpath(docker_host[7:]) != docker_host[7:]
            or any(ord(char) < 32 or ord(char) == 127 for char in docker_host)
            or not isinstance(expected_daemon_id, str)
            or not re.fullmatch(r'[a-zA-Z0-9:_.-]{1,128}', expected_daemon_id)):
        return blocked('An explicit local Docker endpoint and daemon ID are required.')
    env = os.environ.copy()
    for key in ('DOCKER_HOST', 'DOCKER_CONTEXT', 'DOCKER_TLS', 'DOCKER_TLS_VERIFY', 'DOCKER_CERT_PATH',
                'TESTCONTAINERS_RYUK_DISABLED'):
        env.pop(key, None)
    env['DOCKER_HOST'] = docker_host
    execute = run or _run
    try:
        code, output = execute(['docker', '--host', docker_host, 'info', '--format', '{{.ID}}'], env, 10)
        if code != 0 or len(output) > 65536 or output.decode('ascii').strip() != expected_daemon_id:
            return blocked('Docker daemon access or identity check failed.')
        code, output = execute(fresh['command'], env, fresh['timeout'] + 180)
        if code is None or len(output) > 65536:
            return blocked('Runner did not return a bounded result; cleanup is not verified.')
        result = json.loads(output.decode('utf-8'))
    except (OSError, UnicodeError, ValueError, TypeError):
        return blocked('Runner result unavailable or invalid; cleanup is not verified.')
    if not isinstance(result, dict):
        return blocked('Runner result unavailable or invalid; cleanup is not verified.')
    actual = result.get('result', result.get('status'))
    allowed = {'PASS', 'UNKNOWN_ERROR', 'NO_TESTS_EXECUTED', 'TEST_ASSERTION_FAILED',
               'MODULE_INSTALL_FAILED', 'MODULE_UPGRADE_FAILED', 'ADDON_ORIGIN_CONFLICT', 'TIMEOUT', 'BLOCKED', 'NOT_RUN'}
    cleanup = result.get('cleanup')
    if not isinstance(actual, str) or actual not in allowed:
        return blocked('Runner result or cleanup could not be verified.')
    if cleanup not in ('PASS', 'CLEANUP_FAILED', 'NOT_VERIFIED'):
        cleanup = 'NOT_VERIFIED'
    if (result.get('module') != fresh['addon'] or result.get('mode') != fresh['mode']
            or result.get('odoo_version') != '13'):
        return {'verdict': 'BLOCKED', 'actual_result': 'NOT_VERIFIED',
                'unbound_runner_result': actual, 'runner_reported_cleanup': cleanup,
                'reason': 'Runner result lacks matching addon, mode or version; target and cleanup are not independently verified.'}
    count = result.get('native_test_count')
    if type(count) is not int or not 0 <= count <= 1000000000:
        count = None
    failures = {'TEST_ASSERTION_FAILED', 'MODULE_INSTALL_FAILED', 'MODULE_UPGRADE_FAILED', 'ADDON_ORIGIN_CONFLICT'}
    verdict = ('FAILED' if actual in failures or cleanup == 'CLEANUP_FAILED' else
               'PROVISIONAL' if actual == 'UNKNOWN_ERROR' and result.get('phase') == 'target_evaluated'
               and count and cleanup == 'PASS' and result.get('report_error') is not True else 'BLOCKED')
    safe = {'verdict': verdict, 'actual_result': actual, 'runner_reported_cleanup': cleanup,
            'runner_reported_test_count': count,
            'reason': 'Selector execution, addon origins and runner-reported cleanup are not independently verified; '
                      'the daemon may change after its ID was checked.'}
    diagnostic = result.get('diagnostic')
    if diagnostic in ('IMAGE_BUILD_FAILED', 'IMAGE_RESOLUTION_FAILED', 'CONTAINER_OPERATION_FAILED',
                      'NETWORK_SETUP_FAILED', 'DATABASE_READINESS_FAILED', 'BROWSER_READINESS_FAILED',
                      'BASELINE_SETUP_FAILED', 'RESULT_EVALUATION_FAILED', 'INVALID_RUNTIME',
                      'DEPENDENCY_MISSING', 'TEST_COLLECTION_FAILED'):
        safe['diagnostic'] = diagnostic
    run_id = result.get('run_id')
    if isinstance(run_id, str) and re.fullmatch(r'[a-zA-Z0-9_-]{1,64}', run_id):
        safe['run_id'] = run_id
    archive = result.get('addon_archive_id')
    if isinstance(archive, str) and re.fullmatch(r'sha256:[0-9a-f]{64}', archive):
        safe['addon_archive_id'] = archive
    return safe
