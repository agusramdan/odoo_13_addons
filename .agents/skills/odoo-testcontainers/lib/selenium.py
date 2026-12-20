"""Run pytest browser tests against isolated Odoo and Selenium containers."""
import json
import pathlib
import re
import secrets
import signal
import time
import uuid

from .guard import database_name
from .runner import (archive_id, bounded_log, cleanup_resources, create_resource,
                     image_addon_conflicts, local_image_id, verify_container_image,
                     verify_daemon)


def run_selenium(args, module, archive, dockerfile, default_dockerfile, selenium_dockerfile):
    if not (module / 'tests' / 'browser').is_dir():
        print(json.dumps({'status': 'BLOCKED', 'reason': 'BROWSER_TESTS_MISSING'}))
        return 2
    if args.dry_run:
        print(json.dumps({'status': 'NOT_RUN'}))
        return 0

    from docker.types import EndpointConfig
    from docker import version as docker_version
    from testcontainers.core.container import DockerContainer, Reaper
    from testcontainers.core.docker_client import create_labels
    from testcontainers.core.network import Network
    from .reporter import safe_summary, write_reports

    run_id = uuid.uuid4().hex
    db = database_name('13', module.name)
    password = secrets.token_hex(24)
    labels = {'managed-by': 'odoo-testcontainers', 'test-session': run_id}
    result, evidence, cleanup, phase = 'UNKNOWN_ERROR', None, 'PASS', 'provisioning'
    diagnostic = None
    stage = 'NETWORK_SETUP_FAILED'
    uncertain, resources, identity = [], [], {'addon_archive_id': archive_id(archive)}
    network_candidate = network = pg = odoo = browser = tests = None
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
        odoo_ref = args.browser_image or 'odoo:13.0'
        if dockerfile:
            stage = 'IMAGE_BUILD_FAILED'
            context = pathlib.Path(args.repo).resolve() if default_dockerfile else dockerfile.parent
            built, _ = client.images.build(path=str(context), dockerfile=str(dockerfile.relative_to(context)), rm=True)
            odoo_ref = built.id
        selenium_ref = args.selenium_image
        if selenium_dockerfile:
            stage = 'IMAGE_BUILD_FAILED'
            built, _ = client.images.build(path=str(selenium_dockerfile.parent), dockerfile=selenium_dockerfile.name, rm=True)
            selenium_ref = built.id
        stage = 'IMAGE_RESOLUTION_FAILED'
        pg_image = local_image_id(client, 'postgres:10')
        odoo_image = local_image_id(client, odoo_ref)
        selenium_image = local_image_id(client, selenium_ref)
        identity.update(postgres_image_id=pg_image, odoo_image_id=odoo_image,
                        selenium_image_id=selenium_image)
        stage = 'NETWORK_SETUP_FAILED'
        network = create_resource(uncertain, network_candidate.create)
        uncertain.clear()
        create_resource(uncertain, Reaper.get_instance)
        uncertain.clear()

        def prepare(image, alias, **kwargs):
            container = DockerContainer(image, labels=labels)
            container_client = container.get_docker_client().client
            verify_daemon(container_client, daemon_id)
            endpoint = {network.name: EndpointConfig(docker_version.__version__, aliases=[alias])}
            container._container = create_resource(uncertain, lambda: container_client.containers.create(
                image, network=network.name, networking_config=endpoint,
                labels=create_labels(image, labels), mem_limit='2g', nano_cpus=2000000000, **kwargs))
            uncertain.clear()
            resources.insert(0, container)
            verify_container_image(container.get_wrapped_container(), image)
            return container

        stage = 'CONTAINER_OPERATION_FAILED'
        pg = prepare(pg_image, 'db', environment={'POSTGRES_USER': 'odoo', 'POSTGRES_PASSWORD': password})
        pg.get_wrapped_container().start()
        stage = 'DATABASE_READINESS_FAILED'
        deadline = time.monotonic() + min(args.timeout, 120)
        while time.monotonic() < deadline:
            if pg.get_wrapped_container().exec_run(['pg_isready', '-U', 'odoo']).exit_code == 0:
                break
            time.sleep(1)
        else:
            raise TimeoutError('database readiness')

        stage = 'CONTAINER_OPERATION_FAILED'
        command = ['odoo', '--database=' + db, '--db_host=db', '--db_user=odoo',
                   '--addons-path=/mnt/extra-addons,/usr/lib/python3/dist-packages/odoo/addons',
                   '--init=' + module.name, '--without-demo=all', '--http-interface=0.0.0.0']
        odoo = prepare(odoo_image, 'odoo', command=command, environment={'PASSWORD': password})
        app = odoo.get_wrapped_container()
        if image_addon_conflicts(app, archive):
            result = 'ADDON_ORIGIN_CONFLICT'
            raise ValueError('addon origin conflict')
        if not app.put_archive('/mnt/extra-addons', archive):
            raise RuntimeError('addon upload failed')
        app.start()
        browser = prepare(selenium_image, 'selenium')
        browser.get_wrapped_container().start()
        stage = 'BROWSER_READINESS_FAILED'
        # The Selenium image must provide Python, pytest and selenium for its test container.
        readiness = ("import json,urllib.request; "
                     "urllib.request.urlopen('http://odoo:8069/web/login', timeout=3); "
                     "assert json.load(urllib.request.urlopen('http://selenium:4444/status', timeout=3))['value']['ready']")
        deadline = time.monotonic() + min(args.timeout, 120)
        while time.monotonic() < deadline:
            if browser.get_wrapped_container().exec_run(['python3', '-c', readiness]).exit_code == 0:
                break
            time.sleep(2)
        else:
            raise TimeoutError('Odoo or Selenium readiness')

        phase = 'target'
        stage = 'CONTAINER_OPERATION_FAILED'
        path = '/tmp/' + module.name + '/tests/browser'
        tests = prepare(selenium_image, 'browser-tests', entrypoint=['python3'],
                        command=['-m', 'pytest', '-q', '--import-mode=importlib', '--rootdir=' + path,
                                 '--confcutdir=' + path, path],
                        environment={'ODOO_URL': 'http://odoo:8069',
                                     'ODOO_DATABASE': db,
                                     'SELENIUM_REMOTE_URL': 'http://selenium:4444/wd/hub',
                                     'PYTHONDONTWRITEBYTECODE': '1'})
        test_container = tests.get_wrapped_container()
        if not test_container.put_archive('/tmp', archive):
            raise RuntimeError('test upload failed')
        test_container.start()
        exit_code = test_container.wait(timeout=args.timeout)['StatusCode']
        stage = 'RESULT_EVALUATION_FAILED'
        log = bounded_log(test_container)
        if exit_code == 0:
            result = 'UNVERIFIED'
        if args.trust_addons:
            evidence = {0: 'OBSERVED_SUCCESS_NOT_VERIFIED', 5: 'NO_TESTS_EXECUTED'}.get(exit_code, 'UNKNOWN_ERROR')
            if exit_code == 1 and re.search(r'(?m)^(?:=+\s*)?[^\n]*\b[1-9][0-9]* failed\b[^\n]*\bin [0-9.]+s(?:\s*=+)?$', log):
                evidence = 'TEST_ASSERTION_FAILED'
            elif exit_code == 1 and re.search(r'(?m)^.*No module named pytest$', log):
                diagnostic = 'DEPENDENCY_MISSING'
            if exit_code == 2 and re.search(r'(?m)^_+ ERROR collecting .+ _+$', log):
                diagnostic = 'TEST_COLLECTION_FAILED'
            if evidence in ('TEST_ASSERTION_FAILED', 'NO_TESTS_EXECUTED'):
                result = evidence
        else:
            evidence = 'NOT_VERIFIED'
        if diagnostic != 'DEPENDENCY_MISSING':
            phase = 'target_evaluated'
    except TimeoutError:
        result = 'TIMEOUT'
        diagnostic = stage
    except Exception:
        if result != 'ADDON_ORIGIN_CONFLICT':
            diagnostic = stage
    finally:
        signal.alarm(0)
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, signal.SIG_IGN)
        cleanup = cleanup_resources(resources, network, uncertain, network_candidate=network_candidate)
        for sig, handler in previous.items():
            signal.signal(sig, handler)

    summary = {'run_id': run_id, 'result': result, 'cleanup': cleanup, 'phase': phase,
               'provisional_evidence': evidence, 'mode': 'browser', 'module': module.name,
               'odoo_version': args.odoo_version, 'postgres_version': args.postgres_version,
               'trusted_addons': args.trust_addons, 'duration_seconds': round(time.monotonic() - start, 2)}
    summary['diagnostic'] = diagnostic
    summary.update(identity)
    if args.report_dir:
        try:
            write_reports(args.report_dir, summary)
        except OSError:
            summary['report_error'] = True
    published = safe_summary(summary)
    if summary.get('report_error'):
        published['report_error'] = True
    print(json.dumps(published))
    return 1
