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
from odoo_testcontainers.lib.archive import dependency_archive, git_dependency_archive, upgrade_archive
from odoo_testcontainers.lib.guard import database_name
from odoo_testcontainers.lib.runner import archive_id, bounded_log, cleanup_resources, create_resource, discover, evaluate, image_addon_conflicts, odoo_command, runtime_identity, target_evidence, verify_container_image, verify_daemon


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True)
    parser.add_argument('--odoo-version', choices=['13'])
    parser.add_argument('--postgres-version', choices=['10'])
    parser.add_argument('--config')
    parser.add_argument('--keep-on-failure', action='store_true', default=None)
    parser.add_argument('--module', required=True)
    parser.add_argument('--mode', required=True, choices=['install', 'integration', 'upgrade', 'browser', 'unit'])
    image_source = parser.add_mutually_exclusive_group()
    image_source.add_argument('--browser-image', '--odoo-image', dest='browser_image', help='Local Odoo 13 image for browser mode; HttpCase requires Chromium and websocket-client')
    image_source.add_argument('--dockerfile', help='Build the Odoo image from this Dockerfile; its parent is the build context')
    selenium_source = parser.add_mutually_exclusive_group()
    selenium_source.add_argument('--selenium-image', help='Local Selenium server image with Python, pytest and selenium')
    selenium_source.add_argument('--selenium-dockerfile', help='Build the separate Selenium server and pytest image')
    baseline_source = parser.add_mutually_exclusive_group()
    baseline_source.add_argument('--baseline-dir', help='Directory containing the baseline addon for upgrade')
    baseline_source.add_argument('--baseline-git', help='Local Git commit, tag or branch for the upgrade baseline')
    parser.add_argument('--test-tags', help='Odoo native test selector (integration or upgrade)')
    parser.add_argument('--timeout', type=int)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--trust-addons', action='store_true', help='Trust all loaded code, image and native logs; not safe for hostile addons')
    parser.add_argument('--report-dir', help='Directory for per-session summary and JUnit reports')
    args = parser.parse_args()
    if args.test_tags is not None and (args.mode in ('install', 'unit') or not args.test_tags.strip()):
        parser.error('--test-tags requires a nonempty selector and integration or upgrade mode')
    remote_browser = bool(args.selenium_image or args.selenium_dockerfile)
    if remote_browser and args.mode != 'browser':
        parser.error('--selenium-image and --selenium-dockerfile require browser mode')
    if remote_browser and args.test_tags:
        parser.error('--test-tags applies to HttpCase, not Selenium pytest')
    if args.mode == 'browser' and not args.test_tags and not remote_browser:
        parser.error('browser requires --test-tags')
    if args.mode != 'browser' and args.browser_image:
        parser.error('--browser-image requires browser mode')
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
    dockerfile = None
    if args.dockerfile:
        try:
            dockerfile = pathlib.Path(args.dockerfile).resolve(strict=True)
            if not dockerfile.is_file():
                raise ValueError('Dockerfile is not a file')
        except (OSError, ValueError):
            print(json.dumps({'status': 'BLOCKED', 'reason': 'INVALID_DOCKERFILE'}))
            return 2
    selenium_dockerfile = None
    if args.selenium_dockerfile:
        try:
            selenium_dockerfile = pathlib.Path(args.selenium_dockerfile).resolve(strict=True)
            if not selenium_dockerfile.is_file():
                raise ValueError('Dockerfile is not a file')
        except (OSError, ValueError):
            print(json.dumps({'status': 'BLOCKED', 'reason': 'INVALID_SELENIUM_DOCKERFILE'}))
            return 2
    default_dockerfile = args.mode in ('integration', 'browser') and not (dockerfile or args.browser_image)
    if default_dockerfile:
        dockerfile = pathlib.Path(args.repo).resolve() / '.agents' / 'skills' / 'odoo-testcontainers' / ('Dockerfile.browser' if args.mode == 'browser' and not remote_browser else 'Dockerfile.integration')
        if not dockerfile.is_file():
            print(json.dumps({'status': 'BLOCKED', 'reason': 'INVALID_DOCKERFILE'}))
            return 2
    doctor_options = {'dockerfile': dockerfile or args.browser_image} if dockerfile or args.browser_image else {}
    if args.mode == 'unit':
        doctor_options['unit'] = True
    validation = doctor(args.repo, args.odoo_version, args.module, args.config, config, **doctor_options)
    if not validation['ok']:
        print(json.dumps({'status': 'BLOCKED', 'reason': 'DOCTOR_FAILED'}))
        return 2
    baseline_archive = None
    baseline_git_commit = None
    try:
        module = discover(pathlib.Path(args.repo), args.module)
        if args.mode == 'upgrade':
            if args.baseline_git:
                baseline_git_commit, baseline_archive = git_dependency_archive(args.repo, args.baseline_git, args.module)
            else:
                if not args.baseline_dir:
                    raise ValueError('baseline directory or Git revision required')
                baseline = pathlib.Path(args.baseline_dir).resolve(strict=True)
                if baseline.name != args.module or discover(baseline.parent, args.module) != baseline:
                    raise ValueError('invalid baseline addon')
                baseline_archive = dependency_archive(baseline.parent, baseline.name)
        elif args.baseline_dir or args.baseline_git:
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
    if args.mode == 'unit':
        from odoo_testcontainers.lib.unit import run_unit
        return run_unit(args, module, target_archive, dockerfile)
    if remote_browser:
        from odoo_testcontainers.lib.selenium import run_selenium
        return run_selenium(args, module, target_archive, dockerfile, default_dockerfile, selenium_dockerfile)
    run_id = uuid.uuid4().hex
    db = database_name('13', args.module)
    command = odoo_command(db, args.module, args.mode, args.test_tags)
    if args.dry_run:
        print(json.dumps({'status': 'NOT_RUN'}))
        return 0
    # Reaper owns only its session; it complements finally on abrupt exits.
    os.environ.pop('TESTCONTAINERS_RYUK_DISABLED', None)
    from requests.exceptions import Timeout as RequestsTimeout
    from urllib3.exceptions import TimeoutError as UrllibTimeout
    from testcontainers.core.container import DockerContainer
    from testcontainers.core.network import Network
    from testcontainers.core.docker_client import create_labels
    from testcontainers.core.container import Reaper
    from docker.types import EndpointConfig
    from docker import version as docker_version
    labels = {'managed-by': 'odoo-testcontainers', 'test-session': run_id}
    password = secrets.token_hex(24)
    network_candidate = network = pg = app = None
    result, cleanup, test_count = 'UNKNOWN_ERROR', 'PASS', None
    phase, evidence, origin_conflicts = 'provisioning', None, None
    uncertain = []
    identity = {}
    start = time.monotonic()
    def interrupted(signum, frame):
        if signum == signal.SIGALRM:
            raise TimeoutError('session deadline')
        raise InterruptedError('session interrupted')
    previous = {sig: signal.signal(sig, interrupted) for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGALRM)}
    signal.alarm(args.timeout)
    try:
        network_candidate = Network(docker_network_kw={'labels': labels, 'internal': True})
        client = network_candidate._docker.client
        daemon_id = client.info().get('ID')
        verify_daemon(client, daemon_id)
        image_reference = args.browser_image if args.mode == 'browser' else 'odoo:13.0'
        if dockerfile:
            context = pathlib.Path(args.repo).resolve() if default_dockerfile else dockerfile.parent
            dockerfile_name = str(dockerfile.relative_to(context))
            built_image, _ = client.images.build(path=str(context), dockerfile=dockerfile_name, rm=True)
            image_reference = built_image.id
        identity = runtime_identity(client, image_reference, target_archive)
        network = create_resource(uncertain, network_candidate.create)
        uncertain.clear()
        pg = DockerContainer(identity['postgres_image_id'], labels=labels, mem_limit='1g', nano_cpus=1000000000).with_env('POSTGRES_USER', 'odoo').with_env('POSTGRES_PASSWORD', password).with_network(network).with_network_aliases('db')
        verify_daemon(pg.get_docker_client().client, daemon_id)
        create_resource(uncertain, Reaper.get_instance)
        uncertain.clear()
        pg_client = pg.get_docker_client().client
        pg._container = create_resource(uncertain, lambda: pg_client.containers.create(identity['postgres_image_id'], environment={'POSTGRES_USER': 'odoo', 'POSTGRES_PASSWORD': password}, network=network.name, networking_config={network.name: EndpointConfig(docker_version.__version__, aliases=['db'])}, labels=create_labels(identity['postgres_image_id'], labels), mem_limit='1g', nano_cpus=1000000000))
        uncertain.clear()
        verify_container_image(pg.get_wrapped_container(), identity['postgres_image_id'])
        pg.get_wrapped_container().start()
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
            image = identity['odoo_image_id']
            app = DockerContainer(image, labels=labels, mem_limit='2g', nano_cpus=2000000000).with_network(network)
            client = app.get_docker_client().client
            verify_daemon(client, daemon_id)
            app._container = create_resource(uncertain, lambda: client.containers.create(image, command=initial, environment={'PASSWORD': password}, network=network.name, labels=create_labels(image, labels), mem_limit='2g', nano_cpus=2000000000))
            uncertain.clear()
            baseline_container = app.get_wrapped_container()
            verify_container_image(baseline_container, image)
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
        image = identity['odoo_image_id']
        app = DockerContainer(image, labels=labels, mem_limit='2g', nano_cpus=2000000000).with_env('PASSWORD', password).with_network(network).with_command(command)
        client = app.get_docker_client().client
        verify_daemon(client, daemon_id)
        app._container = create_resource(uncertain, lambda: client.containers.create(image, command=command, environment={'PASSWORD': password}, network=network.name, labels=create_labels(image, labels), mem_limit='2g', nano_cpus=2000000000))
        uncertain.clear()
        wrapped = app.get_wrapped_container()
        verify_container_image(wrapped, image)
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
        pending: list[BaseException] = [exc]
        seen = set()
        timed_out = False
        while pending and len(seen) < 32:
            current = pending.pop()
            if id(current) in seen:
                continue
            seen.add(id(current))
            if isinstance(current, (TimeoutError, RequestsTimeout, UrllibTimeout)):
                timed_out = True
                break
            if current.__cause__ is not None:
                pending.append(current.__cause__)
            elif not current.__suppress_context__ and current.__context__ is not None:
                pending.append(current.__context__)
        result = 'ADDON_ORIGIN_CONFLICT' if origin_conflicts else ('TIMEOUT' if timed_out or time.monotonic() - start >= args.timeout else 'UNKNOWN_ERROR')
    finally:
        signal.alarm(0)
        # Ignore repeated termination signals while best-effort cleanup runs.
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, signal.SIG_IGN)
        cleanup = cleanup_resources((app, pg), network, uncertain, network_candidate=network_candidate)
        for sig, handler in previous.items():
            signal.signal(sig, handler)
    summary = {'run_id': run_id, 'database': db, 'result': result, 'cleanup': cleanup, 'phase': phase, 'provisional_evidence': evidence, 'native_test_count': test_count, 'trusted_addons': args.trust_addons, 'duration_seconds': round(time.monotonic() - start, 2), 'module': args.module, 'mode': args.mode, 'odoo_version': args.odoo_version, 'postgres_version': args.postgres_version}
    summary.update(identity)
    if baseline_archive is not None:
        summary['baseline_archive_id'] = archive_id(baseline_archive)
    if baseline_git_commit is not None:
        summary['baseline_git_commit'] = baseline_git_commit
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
