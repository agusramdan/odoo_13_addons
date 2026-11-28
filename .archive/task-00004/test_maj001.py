#!/usr/bin/env python3
"""MAJ-001 isolated diagnostic. Requires docker Python SDK and local base images.

Run: /home/dev/.hermes/cache/scratch/odoo-tc-stage3/bin/python .runtime/test_maj001.py
Image/addon provenance and daemon integrity are not verified; output is provisional.
"""
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile
import uuid

import docker

ROOT = pathlib.Path('/workspace')
BASELINE_COMMIT = 'bf16d9196d0b8bba0c88222b1696d011177f1b0a'
BASE = 'sha256:487514270bff6f4a37cfb7532a2f513cfca7ea4ce996f628c6d9edd4502be2a6'
POSTGRES = 'sha256:b2baf8998630663d21370da06387c950e587071bdd307ee34e661cdcc7442bcc'


def main():
    client = docker.from_env(timeout=120)
    network = pg = app = image = None
    cleanup = []
    baseline_dir = None
    run_id = uuid.uuid4().hex
    labels = {'maj001-run': run_id}
    password = uuid.uuid4().hex
    scratch = os.environ.get('TMPDIR', '/home/dev/.hermes/cache/scratch')
    try:
        client.images.get(BASE)
        client.images.get(POSTGRES)
        existing_images = {item.id for item in client.images.list(all=True)}
        with tempfile.TemporaryDirectory(dir=scratch) as directory:
            p = pathlib.Path(directory)
            baseline_tar = subprocess.check_output(['git', 'archive', BASELINE_COMMIT, 'amr_resource'], cwd=ROOT)
            baseline_dir = tempfile.TemporaryDirectory(dir=scratch)
            with tarfile.open(fileobj=io.BytesIO(baseline_tar)) as archive:
                archive.extractall(path=baseline_dir.name, filter='data')
            baseline = pathlib.Path(baseline_dir.name) / 'amr_resource'
            (p / 'Dockerfile').write_text('FROM ' + BASE + '\nUSER root\nRUN pip3 install --no-cache-dir pip==24.0 && pip3 install --no-cache-dir PyJWT==2.8.0 cryptography==39.0.2\nUSER odoo\n')
            try:
                image, _ = client.images.build(path=directory, rm=True, forcerm=True, network_mode='default')
            except docker.errors.BuildError as exc:
                text = ' '.join(str(item.get('stream', '')) for item in exc.build_log)
                reasons = [s for s in ('pip3: not found', 'No matching distribution found', 'Temporary failure in name resolution', 'Connection refused', 'externally-managed-environment', 'network is unreachable') if s.lower() in text.lower()]
                raise RuntimeError('Build image gagal; indikator: ' + (', '.join(reasons) or 'tidak teridentifikasi')) from None
        print(json.dumps({'derived_image_id': image.id, 'base_image_id': BASE, 'postgres_image_id': POSTGRES, 'provenance': 'NOT_VERIFIED'}), flush=True)
        network = client.networks.create('maj001-' + run_id, internal=True, labels=labels)
        pg = client.containers.create(POSTGRES, name='maj001-pg-' + run_id, network=network.name,
                                      environment={'POSTGRES_USER': 'odoo', 'POSTGRES_PASSWORD': password,
                                                   'POSTGRES_DB': 'postgres'}, labels=labels)
        pg.start()
        app = client.containers.create(image.id, name='maj001-app-' + run_id, network=network.name,
                                       entrypoint=['sleep'], command=['infinity'], labels=labels)
        app.start()
        def execute(container, command, user=None):
            result = container.exec_run(command, user=user)
            if result.exit_code:
                # Do not expose logs: they may contain credentials or addon data.
                detail = ''
                if command[0] == 'psql':
                    text = result.output.decode(errors='replace')
                    import re
                    match = re.search(r'ERROR:\s+(column|relation) "([a-z_]+)" (does not exist|of relation "[a-z_]+" does not exist)', text)
                    constraint = re.search(r'(?:null value in column "[a-z_]+"[^\n]*violates not-null constraint|violates (?:foreign key|check|unique) constraint(?: "[a-z_]+")?)', text)
                    detail = ': ' + (match.group(0) if match else constraint.group(0) if constraint else 'detail withheld')
                raise RuntimeError('Command gagal: {} (exit {}){}'.format(command[0], result.exit_code, detail))
            return result.output.decode().strip()
        import time
        for _ in range(60):
            if pg.exec_run(['pg_isready', '-U', 'odoo']).exit_code == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError('PostgreSQL tidak siap')
        def upload(addon):
            archive = io.BytesIO()
            with tarfile.open(fileobj=archive, mode='w') as tar:
                for path in sorted(addon.rglob('*')):
                    if path.is_symlink():
                        raise RuntimeError('Symlink addon ditolak')
                    if not (path.is_file() or path.is_dir()):
                        raise RuntimeError('File khusus addon ditolak')
                    tar.add(str(path), arcname='amr_resource/' + str(path.relative_to(addon)), recursive=False)
            archive.seek(0)
            execute(app, ['rm', '-rf', '/mnt/extra-addons/amr_resource'], user='root')
            if not app.put_archive('/mnt/extra-addons', archive.read()):
                raise RuntimeError('Upload addon gagal')
        def odoo(db, action):
            execute(app, ['odoo', '--db_host', pg.name, '--db_user', 'odoo', '--db_password', password,
                          '-d', db, '--without-demo=all', '--stop-after-init', action, 'amr_resource'])
        def sql(db, query):
            return execute(pg, ['psql', '-U', 'odoo', '-d', db, '-At', '-v', 'ON_ERROR_STOP=1', '-c', query])
        seed = "SELECT d.name||':'||a.name||':'||a.key_family||':'||a.min_key_bits||':'||a.purpose||':'||a.support_state||':'||d.noupdate FROM ir_model_data d JOIN oidc_algorithm a ON a.id=d.res_id WHERE d.module='amr_resource' AND d.model='oidc.algorithm' AND d.name IN ('algorithm_rs384','algorithm_rs512') ORDER BY d.name;"
        expected = '\n'.join('algorithm_{}:{}:RSA:2048:access_token_verification:supported:true'.format(n.lower(), n) for n in ('RS384', 'RS512'))
        def check(db):
            actual = sql(db, seed)
            if actual != expected:
                raise AssertionError('Seed/XML ID berbeda: ' + actual)
            if sql(db, "SELECT count(*) FROM oidc_algorithm WHERE name IN ('RS384','RS512')") != '2':
                raise AssertionError('Duplikasi seed')
        upload(ROOT / 'amr_resource')
        odoo('majfresh', '-i')
        check('majfresh')
        print('fresh_install_seed: OBSERVED', flush=True)
        upload(baseline)
        odoo('majupgrade', '-i')
        # Fixture deliberately uses SQL in isolated DB; policy is captured as actual rows.
        sql('majupgrade', "INSERT INTO oidc_issuer_register (issuer,client_id,state,active,token_profile,credential_source,create_uid,write_uid,create_date,write_date) VALUES ('https://maj001.invalid','maj001','draft',true,'jwt','none',1,1,now(),now()); INSERT INTO oidc_issuer_algorithm_policy (issuer_id,algorithm_id,enabled,create_uid,write_uid,create_date,write_date) SELECT i.id,a.id,true,1,1,now(),now() FROM oidc_issuer_register i JOIN oidc_algorithm a ON a.name='RS256' WHERE i.issuer='https://maj001.invalid';")
        policy = "SELECT p.id||':'||p.issuer_id||':'||p.algorithm_id||':'||p.enabled FROM oidc_issuer_algorithm_policy p JOIN oidc_issuer_register i ON i.id=p.issuer_id WHERE i.issuer='https://maj001.invalid' ORDER BY p.id"
        before = sql('majupgrade', policy)
        if not before or len(before.splitlines()) != 1:
            raise AssertionError('Fixture policy tidak terbentuk')
        upload(ROOT / 'amr_resource')
        for n in (1, 2):
            odoo('majupgrade', '-u')
            check('majupgrade')
            if sql('majupgrade', policy) != before:
                raise AssertionError('Policy berubah saat upgrade {}'.format(n))
            print('upgrade_{}_seed_policy: OBSERVED'.format(n), flush=True)
        helper = ROOT / '.agents/skills/odoo-unit-test/scripts/mock_odoo.py'
        execute(app, ['mkdir', '-p', '/mnt/extra-addons/.agents/skills/odoo-unit-test/scripts'], user='root')
        helper_archive = io.BytesIO()
        with tarfile.open(fileobj=helper_archive, mode='w') as tar:
            tar.add(str(helper), arcname='mock_odoo.py')
        if not app.put_archive('/mnt/extra-addons/.agents/skills/odoo-unit-test/scripts', helper_archive.getvalue()):
            raise RuntimeError('Upload helper gagal')
        execute(app, ['python3', '-m', 'unittest', 'discover', '-s', '/mnt/extra-addons/amr_resource/tests/unit', '-p', 'test_rsa_algorithms.py'])
        print('JWT_signed_unit: OBSERVED; ORM/DB JWT NOT_RUN; hasil provisional, bukan PASS', flush=True)
    finally:
        for kind, obj in [('app', app), ('postgres', pg), ('network', network)]:
            if obj is not None:
                try:
                    obj.remove(force=True) if kind != 'network' else obj.remove()
                    cleanup.append(kind + ':REMOVED')
                except Exception:
                    cleanup.append(kind + ':NOT_VERIFIED')
        if image is not None:
            if image.id in existing_images:
                cleanup.append('derived_image:PREEXISTING_NOT_REMOVED')
            else:
                try:
                    client.images.remove(image.id)
                    cleanup.append('derived_image:REMOVED')
                except Exception:
                    cleanup.append('derived_image:NOT_VERIFIED')
        print(json.dumps({'cleanup': cleanup, 'creation_failures': 'NOT_VERIFIED if Docker outcome uncertain'}), flush=True)
        if baseline_dir is not None:
            baseline_dir.cleanup()
        client.close()


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(json.dumps({'result': 'BLOCKED_OR_FAILED', 'error_type': type(exc).__name__, 'message': str(exc) if isinstance(exc, (RuntimeError, AssertionError)) else 'Details withheld; may contain secrets'}), file=sys.stderr)
        sys.exit(1)
