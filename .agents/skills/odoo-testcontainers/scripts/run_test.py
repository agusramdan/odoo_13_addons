#!/usr/bin/env python3
"""Experimental isolated Odoo runner; see SKILL.md for limitations."""
import argparse
import json
import os
import pathlib
import secrets
import signal
import sys
import time
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from odoo_testcontainers.scripts.doctor import doctor
from odoo_testcontainers.lib.archive import dependency_archive, upgrade_archive
from odoo_testcontainers.lib.guard import database_name
from odoo_testcontainers.lib.runner import bounded_log, cleanup_resources, create_resource, discover, evaluate, image_addon_conflicts, odoo_command, target_evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True)
    parser.add_argument('--odoo-version', choices=['13'])
    parser.add_argument('--postgres-version', choices=['10'])
    parser.add_argument('--config')
    parser.add_argument('--keep-on-failure', action='store_true', default=None)
    parser.add_argument('--module', required=True)
    parser.add_argument('--mode', required=True, choices=['install', 'integration', 'upgrade'])
    parser.add_argument('--baseline-dir', help='Directory containing the baseline addon for upgrade')
    parser.add_argument('--timeout', type=int)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--trust-addons', action='store_true', help='Trust all loaded code, image and native logs; not safe for hostile addons')
    parser.add_argument('--report-dir', help='Directory for per-session summary and JUnit reports')
    args = parser.parse_args()
    try:
        from odoo_testcontainers.lib.config import load_config
        config = load_config(args.repo, args.config, {k: getattr(args, k) for k in ('odoo_version', 'postgres_version', 'timeout', 'report_dir', 'keep_on_failure')})
        for key, value in config.items():
            setattr(args, key, value)
    except (OSError, ValueError, ImportError) as exc:
        print(json.dumps({'status': 'BLOCKED', 'reason': 'INVALID_CONFIGURATION'}))
        return 2
    if args.keep_on_failure:
        print(json.dumps({'status': 'BLOCKED', 'reason': 'keep-on-failure not supported with Ryuk'}))
        return 2
    validation = doctor(args.repo, args.odoo_version, args.module, args.config, config)
    if not validation['ok']:
        print(json.dumps({'status': 'BLOCKED', 'reason': 'DOCTOR_FAILED'}))
        return 2
    baseline_archive = None
    try:
        module = discover(pathlib.Path(args.repo), args.module)
        if args.mode == 'upgrade':
            if not args.baseline_dir:
                raise ValueError('baseline directory required')
            baseline = pathlib.Path(args.baseline_dir).resolve(strict=True)
            if baseline.name != args.module or discover(baseline.parent, args.module) != baseline:
                raise ValueError('invalid baseline addon')
            baseline_archive = dependency_archive(baseline.parent, baseline.name)
        elif args.baseline_dir:
            raise ValueError('baseline only supported for upgrade')
        target_archive = dependency_archive(args.repo, module.name)
        if baseline_archive is not None:
            target_archive = upgrade_archive(baseline_archive, target_archive, args.module)
    except (OSError, ValueError):
        print(json.dumps({'status': 'BLOCKED', 'reason': 'invalid addon or baseline'}))
        return 2
    if module.parent == pathlib.Path('/'):
        print(json.dumps({'status': 'BLOCKED', 'reason': 'host root mount forbidden'}))
        return 2
    run_id = uuid.uuid4().hex
    db = database_name('13', args.module)
    command = odoo_command(db, args.module, args.mode)
    if args.dry_run:
        print(json.dumps({'status': 'NOT_RUN'}))
        return 0
    # Reaper owns only its session; it complements finally on abrupt exits.
    os.environ.pop('TESTCONTAINERS_RYUK_DISABLED', None)
    from testcontainers.core.container import DockerContainer
    from testcontainers.core.network import Network
    from testcontainers.core.docker_client import create_labels
    labels = {'managed-by': 'odoo-testcontainers', 'test-session': run_id}
    password = secrets.token_hex(24)
    network = pg = app = None
    result, cleanup, test_count = 'UNKNOWN_ERROR', 'PASS', None
    phase, evidence, origin_conflicts = 'provisioning', None, None
    uncertain = []
    start = time.monotonic()
    def interrupted(signum, frame):
        if signum == signal.SIGALRM:
            raise TimeoutError('session deadline')
        raise InterruptedError('session interrupted')
    previous = {sig: signal.signal(sig, interrupted) for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGALRM)}
    signal.alarm(args.timeout)
    try:
        network = create_resource(uncertain, lambda: Network(docker_network_kw={'labels': labels, 'internal': True}).create())
        uncertain.clear()
        pg = DockerContainer('postgres:10', labels=labels, mem_limit='1g', nano_cpus=1000000000).with_env('POSTGRES_USER', 'odoo').with_env('POSTGRES_PASSWORD', password).with_network(network).with_network_aliases('db')
        create_resource(uncertain, pg.start)
        uncertain.clear()
        deadline = time.monotonic() + min(args.timeout, 120)
        while time.monotonic() < deadline:
            if pg.get_wrapped_container().exec_run(['pg_isready', '-U', 'odoo']).exit_code == 0:
                break
            time.sleep(1)
        else:
            raise TimeoutError('database readiness')
        if args.mode == 'upgrade':
            phase = 'baseline'
            initial = odoo_command(db, args.module, 'install')
            app = DockerContainer('odoo:13.0', labels=labels, mem_limit='2g', nano_cpus=2000000000).with_network(network)
            client = app.get_docker_client().client
            app._container = create_resource(uncertain, lambda: client.containers.create('odoo:13.0', command=initial, environment={'PASSWORD': password}, network=network.name, labels=create_labels('odoo:13.0', labels), mem_limit='2g', nano_cpus=2000000000))
            uncertain.clear()
            baseline_container = app.get_wrapped_container()
            origin_conflicts = image_addon_conflicts(baseline_container, target_archive)
            if origin_conflicts:
                raise ValueError('addon origin conflict')
            if not baseline_container.put_archive('/mnt/extra-addons', baseline_archive):
                raise RuntimeError('baseline upload failed')
            baseline_container.start()
            baseline_exit = baseline_container.wait(timeout=args.timeout)['StatusCode']
            baseline_log = bounded_log(baseline_container)
            baseline_check = pg.get_wrapped_container().exec_run(['psql', '-X', '-v', 'ON_ERROR_STOP=1', '-U', 'odoo', '-d', db, '-At', '-c', "SELECT state FROM ir_module_module WHERE name = '%s'" % args.module])
            baseline_state = baseline_check.output.decode('utf-8', errors='replace').strip() if baseline_check.exit_code == 0 else None
            # Provisional baseline evidence only; the final verdict still requires trust.
            if evaluate(baseline_exit, baseline_log, 'install', baseline_state, args.module, trusted=True, log_complete=True) != 'PASS':
                raise RuntimeError('baseline installation not verified')
            app.stop()
            app = None
        phase = 'target'
        archive = target_archive
        app = DockerContainer('odoo:13.0', labels=labels, mem_limit='2g', nano_cpus=2000000000).with_env('PASSWORD', password).with_network(network).with_command(command)
        client = app.get_docker_client().client
        app._container = create_resource(uncertain, lambda: client.containers.create('odoo:13.0', command=command, environment={'PASSWORD': password}, network=network.name, labels=create_labels('odoo:13.0', labels), mem_limit='2g', nano_cpus=2000000000))
        uncertain.clear()
        wrapped = app.get_wrapped_container()
        origin_conflicts = image_addon_conflicts(wrapped, archive)
        if origin_conflicts:
            raise ValueError('addon origin conflict')
        if not wrapped.put_archive('/mnt/extra-addons', archive):
            raise RuntimeError('source upload failed')
        wrapped.start()
        exit_code = wrapped.wait(timeout=args.timeout)['StatusCode']
        log = bounded_log(wrapped)
        # Identifiers are validated by discover and database_name; no shell is used.
        query = "SELECT state FROM ir_module_module WHERE name = '%s'" % args.module
        check = pg.get_wrapped_container().exec_run(
            ['psql', '-X', '-v', 'ON_ERROR_STOP=1', '-U', 'odoo', '-d', db, '-At', '-c', query])
        state = check.output.decode('utf-8', errors='replace').strip() if check.exit_code == 0 else None
        # ponytail: image addon origins are unverified; inspect all image addon paths before allowing PASS.
        result, evidence, test_count = target_evidence(exit_code, log, args.mode, state, args.module, args.trust_addons, log_complete=True)
        phase = 'target_evaluated'
    except Exception as exc:
        result = 'ADDON_ORIGIN_CONFLICT' if origin_conflicts else ('TIMEOUT' if isinstance(exc, TimeoutError) else 'UNKNOWN_ERROR')
    finally:
        signal.alarm(0)
        # Ignore repeated termination signals while best-effort cleanup runs.
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, signal.SIG_IGN)
        cleanup = cleanup_resources((app, pg), network, uncertain)
        for sig, handler in previous.items():
            signal.signal(sig, handler)
    summary = {'run_id': run_id, 'database': db, 'result': result, 'cleanup': cleanup, 'phase': phase, 'provisional_evidence': evidence, 'native_test_count': test_count, 'trusted_addons': args.trust_addons, 'duration_seconds': round(time.monotonic() - start, 2), 'module': args.module, 'mode': args.mode, 'odoo_version': args.odoo_version, 'postgres_version': args.postgres_version}
    summary['origin_conflicts'] = origin_conflicts
    if args.report_dir:
        try:
            from odoo_testcontainers.lib.reporter import write_reports
            write_reports(args.report_dir, summary)
        except OSError:
            summary['report_error'] = True
    from odoo_testcontainers.lib.reporter import safe_summary
    published = safe_summary(summary)
    if summary.get('report_error'):
        published['report_error'] = True
    print(json.dumps(published))
    return 0 if result == 'PASS' and cleanup == 'PASS' and not summary.get('report_error') else 1


if __name__ == '__main__':
    sys.exit(main())
