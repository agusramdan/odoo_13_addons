"""Run isolated addon unit tests with the repository's unit-test runner."""
import json
import pathlib
import signal
import time
import uuid

from .archive import addon_archive
from .runner import archive_id, bounded_log, cleanup_resources, local_image_id, verify_container_image


def run_unit(args, module, archive, dockerfile):
    unit_dir = module / 'tests' / 'unit'
    if not unit_dir.is_dir():
        print(json.dumps({'status': 'BLOCKED', 'reason': 'UNIT_TESTS_MISSING'}))
        return 2
    if args.dry_run:
        print(json.dumps({'status': 'NOT_RUN'}))
        return 0

    from testcontainers.core.container import DockerContainer, Reaper
    from testcontainers.core.docker_client import create_labels
    from .reporter import safe_summary, write_reports

    repo = pathlib.Path(args.repo).resolve()
    source = dockerfile or repo / '.agents' / 'skills' / 'odoo-testcontainers' / 'Dockerfile.unittest'
    context = source.parent if dockerfile else repo
    dockerfile_name = source.name if dockerfile else str(source.relative_to(repo))
    skill = repo / '.agents' / 'skills' / 'odoo-unit-test'
    try:
        runner_archive = addon_archive(skill, 'scripts')
    except (OSError, ValueError):
        print(json.dumps({'status': 'BLOCKED', 'reason': 'UNIT_RUNNER_MISSING'}))
        return 2

    run_id = uuid.uuid4().hex
    labels = {'managed-by': 'odoo-testcontainers', 'test-session': run_id}
    result, cleanup, evidence, phase = 'UNKNOWN_ERROR', 'PASS', None, 'provisioning'
    identity = {'addon_archive_id': archive_id(archive)}
    container = None
    uncertain = []
    start = time.monotonic()

    def interrupted(signum, frame):
        if signum == signal.SIGALRM:
            raise TimeoutError('session deadline')
        raise InterruptedError('session interrupted')

    previous = {sig: signal.signal(sig, interrupted) for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGALRM)}
    signal.alarm(args.timeout)
    try:
        container = DockerContainer('placeholder', labels=labels)
        client = container.get_docker_client().client
        built, _ = client.images.build(path=str(context), dockerfile=dockerfile_name, rm=True)
        image = local_image_id(client, built.id)
        identity['odoo_image_id'] = image
        Reaper.get_instance()
        command = [
            '-B', '-c',
            "import runpy,sys; assert sys.version_info[:3] == (3,7,3); "
            "sys.path.insert(0,'/tmp/scripts'); sys.argv=['run_tests.py','--addon',sys.argv[1]]; "
            "runpy.run_path('/tmp/scripts/run_tests.py',run_name='__main__')",
            '/mnt/extra-addons/' + module.name,
        ]
        uncertain.append('NOT_VERIFIED')
        container._container = client.containers.create(
            image, entrypoint=['python3'], command=command, network_mode='none',
            environment={'PYTHONDONTWRITEBYTECODE': '1'},
            labels=create_labels(image, labels), mem_limit='2g', nano_cpus=2000000000,
        )
        uncertain.clear()
        wrapped = container.get_wrapped_container()
        verify_container_image(wrapped, image)
        if not wrapped.put_archive('/mnt/extra-addons', archive) or not wrapped.put_archive('/tmp', runner_archive):
            raise RuntimeError('upload failed')
        phase = 'target'
        wrapped.start()
        exit_code = wrapped.wait(timeout=args.timeout)['StatusCode']
        bounded_log(wrapped)
        if args.trust_addons:
            evidence = {0: 'OBSERVED_SUCCESS_NOT_VERIFIED', 1: 'TEST_ASSERTION_FAILED',
                        5: 'NO_TESTS_EXECUTED'}.get(exit_code, 'UNKNOWN_ERROR')
            if exit_code in (1, 5):
                result = evidence
        else:
            evidence = 'NOT_VERIFIED'
        phase = 'target_evaluated'
    except TimeoutError:
        result = 'TIMEOUT'
    except Exception:
        result = 'UNKNOWN_ERROR'
    finally:
        signal.alarm(0)
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, signal.SIG_IGN)
        cleanup = cleanup_resources((container,), None, uncertain)
        for sig, handler in previous.items():
            signal.signal(sig, handler)

    summary = {'run_id': run_id, 'result': result, 'cleanup': cleanup, 'phase': phase,
               'provisional_evidence': evidence, 'mode': 'unit', 'module': module.name,
               'odoo_version': args.odoo_version, 'postgres_version': args.postgres_version,
               'trusted_addons': args.trust_addons, 'duration_seconds': round(time.monotonic() - start, 2)}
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
