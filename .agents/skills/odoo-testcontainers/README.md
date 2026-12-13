# Odoo Testcontainers

This experimental skill runs selected Odoo 13 addon checks in disposable Docker containers. It supports isolated Python unit tests, Odoo installation and native integration tests, upgrades, Odoo `HttpCase` browser tests, and pytest tests using a separate Selenium Remote server.

Completed execution without independently verified evidence returns `UNVERIFIED` and exit code 1 because the runner cannot independently verify the origins and behavior of all loaded addon code. Its reports are diagnostic evidence and cannot establish a passing test gate. Read [SKILL.md](SKILL.md) for the verification, cleanup, and trust boundaries.

## Requirements and setup

- Python 3.10 or later on the host, a working Docker Engine, and enough disk and memory for the selected images. The runner checks for at least 1 GiB of available disk and memory.
- Trusted addon code, dependencies, Dockerfiles, images, and Docker daemon. Docker access is privileged and the containers do not provide a security boundary for hostile code.
- The selected repository contains this skill under `.agents/skills/odoo-testcontainers`. Unit mode also requires `.agents/skills/odoo-unit-test/scripts` and its default Dockerfile requires that skill's `examples/requirements.txt`.
- Odoo 13 and PostgreSQL 10 are the supported versions. PostgreSQL is required for every mode except `unit`. The local `postgres:10` image must already exist. `install` and `upgrade` also require local `odoo:13.0` unless `--dockerfile` is supplied.
- Default Dockerfiles use the repository root as build context and require its `requirements.txt`. Custom Dockerfiles use the Dockerfile's parent directory as context. A build can access its context and the network. Built images remain in Docker's image cache.

From the repository root, install the CLI into a dedicated virtual environment:

```sh
cd .agents/skills/odoo-testcontainers
./scripts/bootstrap.sh
. .venv/bin/activate
cd ../../..
```

The bootstrap accepts an optional virtual-environment path. If Python's `venv` has no pip, install the appropriate OS package or use `uv venv .venv && uv pip install --python .venv/bin/python .` from the skill directory. Updating the source and rerunning bootstrap updates that environment. Remove the dedicated virtual environment to uninstall it.

Check the host and run the CLI from the repository root:

```sh
python .agents/skills/odoo-testcontainers/scripts/doctor.py \
  --repo . --odoo-version 13 --module amr_service_client --mode integration
python .agents/skills/odoo-testcontainers/scripts/run_test.py \
  --repo . --module amr_service_client --mode integration
```

Doctor accepts `--report-dir`, `--mode`, and the same image selectors as the runner: `--dockerfile`, `--odoo-image` (or `--browser-image`), `--selenium-image`, and `--selenium-dockerfile`. Specify the same mode and selectors for equivalent image and build-input checks. Without `--mode`, doctor preserves the general check for local `odoo:13.0` and `postgres:10`.

For example, verify a separate Selenium setup with:

```sh
python .agents/skills/odoo-testcontainers/scripts/doctor.py \
  --repo . --module amr_resource --mode browser \
  --odoo-image odoo-test:local --selenium-image selenium-test:local
```

Doctor returns boolean `checks` and `details` as JSON. `details.images` lists required local images, missing or unavailable images, and whether they were checked. `details.build` lists missing input files and indicates `not_built`: doctor does not build images, parse custom Dockerfiles, verify `.dockerignore` contents, install dependencies, or prove a build can succeed. `details.reports` contains the validated report directory and its `validated_not_written` status; doctor does not create reports. `details.suggested_actions` explains failed checks. When doctor blocks a run, the runner includes the same result under its `doctor` field. CLI argument errors and configuration validation can stop the runner before doctor is called.

Memory checks use the lower of host available memory and remaining cgroup v2 memory when readable. A readable finite limit is marked `observed`. An unreadable or unlimited cgroup reading is marked `unknown_or_unlimited`. Unreadable ancestor limits can leave the observed value incomplete. Docker storage is `unknown` unless a local Docker root path can be observed. `local_path_observed` is only a filesystem observation because a Unix socket can be forwarded. Neither an unknown Docker storage location nor a local path observation proves daemon storage capacity. No build or container is started by doctor.

The Python package also installs `odoo-testcontainers` and `odoo-testcontainers-doctor` entry points. Discovery as an agent skill does not install Python dependencies.

## Modes

| Mode | Purpose and default image | Test selection |
| --- | --- | --- |
| `unit` | Builds `Dockerfile.unittest` and runs the repository's isolated unit-test runner without PostgreSQL or a network. | All tests in `<addon>/tests/unit`. |
| `install` | Installs the addon in a fresh database using local `odoo:13.0`. | No tests are requested. |
| `integration` | Builds `Dockerfile.integration` and installs the addon in a fresh database. | Native Odoo tests default to `/<module>` and can be restricted with `--test-tags`. |
| `upgrade` | Installs a baseline, then upgrades the target on the same database using local `odoo:13.0`. | Native Odoo tests default to `/<module>` and can be restricted with `--test-tags`. |
| `browser` | Builds `Dockerfile.browser` for Odoo `HttpCase`, or uses separate Odoo and Selenium containers when a Selenium option is given. | HttpCase requires `--test-tags`. Selenium mode runs pytest in `<addon>/tests/browser`. |

The three default Dockerfiles live in `.agents/skills/odoo-testcontainers`. Integration and browser defaults use a digest-pinned Odoo 13 base. The unit Dockerfile uses the `odoo:13.0` tag and checks Python 3.7.3 during its build. Unit mode requires Python 3.7.3, pytest, and the addon's Python dependencies in the image. It runs the separate `odoo-unit-test` skill's isolation hook. The unit runner does not expose coverage options through this CLI.

```sh
# Isolated unit tests
python .agents/skills/odoo-testcontainers/scripts/run_test.py \
  --repo . --module amr_service_client --mode unit

# Native Odoo integration tests, with an explicit selector
python .agents/skills/odoo-testcontainers/scripts/run_test.py \
  --repo . --module amr_service_client --mode integration \
  --test-tags /amr_service_client

# Install the addon only
python .agents/skills/odoo-testcontainers/scripts/run_test.py \
  --repo . --module amr_service_client --mode install

# Upgrade from a local baseline addon directory
python .agents/skills/odoo-testcontainers/scripts/run_test.py \
  --repo . --module amr_service_client --mode upgrade \
  --baseline-dir /path/to/baseline/amr_service_client

# Upgrade from a local Git tag, branch, or commit
python .agents/skills/odoo-testcontainers/scripts/run_test.py \
  --repo . --module amr_service_client --mode upgrade \
  --baseline-git origin/main

# Native HttpCase browser test in the Odoo container
python .agents/skills/odoo-testcontainers/scripts/run_test.py \
  --repo . --module amr_resource --mode browser \
  --test-tags /amr_resource:TestIssuerBrowser.test_lifecycle
```

For upgrade, choose either `--baseline-dir` or `--baseline-git`. The baseline addon and target must have the same technical name. Directory baseline dependencies are discovered under its parent. A Git baseline resolves a locally available commit, tag, or branch to an immutable commit and discovers baseline dependencies in that commit under `--repo`. It uses committed files only, does not fetch, and does not modify the checkout. Target files come from the current working tree, including local modifications. Fetch any remote ref before invoking the runner. A dependency present in both archives must have identical contents. Baseline-only local dependencies remain available to the target. Symlinks and submodules in the scanned Git tree are rejected. Git LFS pointers are read as committed blobs and LFS objects are not downloaded. The report includes `baseline_git_commit` when a Git baseline was used. Migration effects are not independently verified.

The runner discovers local addons recursively and copies the selected addon and its transitive local dependencies into the container. Duplicate names, symlinks anywhere in the scanned tree, hardlinks in copied addons, and special files can block discovery or archiving. Missing local dependencies must be available in the image. The copied files are writable in the container. Conflicts with addon names in standard Odoo image paths cause `ADDON_ORIGIN_CONFLICT`; other image paths and the actual loaded origins are not verified.

## Separate Selenium browser container

Select Selenium Remote with one of `--selenium-image LOCAL_IMAGE` or `--selenium-dockerfile /path/to/Dockerfile`. The runner starts PostgreSQL, Odoo, a Selenium server, and a pytest container on an internal network. Select the Odoo image independently with `--odoo-image LOCAL_IMAGE` or `--dockerfile /path/to/Dockerfile`. Without either, the runner builds `Dockerfile.integration` for Odoo. `--browser-image` is an alias of `--odoo-image` retained for compatibility.

```sh
python .agents/skills/odoo-testcontainers/scripts/run_test.py \
  --repo . --module my_addon --mode browser \
  --odoo-image odoo-test:local \
  --selenium-image selenium-test:local

# Build Odoo and Selenium images from separate custom Dockerfiles
python .agents/skills/odoo-testcontainers/scripts/run_test.py \
  --repo . --module my_addon --mode browser \
  --dockerfile /path/to/odoo/Dockerfile \
  --selenium-dockerfile /path/to/selenium/Dockerfile
```

The Selenium image must start a Selenium server on port 4444 and contain `python3`, pytest, and the Python `selenium` package. A second container from that image runs all pytest tests in `<addon>/tests/browser`. Tests receive `ODOO_URL`, `ODOO_DATABASE`, and `SELENIUM_REMOTE_URL`. They must use those values, select the database where necessary, and manage their own login and fixtures. This mode does not accept `--test-tags`. Existing native `HttpCase` tests require separate pytest/Selenium tests for this path.

A minimal Selenium pytest test can use the provided connection values:

```python
import os
from selenium import webdriver
from selenium.webdriver.chrome.options import Options


def test_login_page():
    driver = webdriver.Remote(
        command_executor=os.environ['SELENIUM_REMOTE_URL'],
        options=Options(),
    )
    try:
        driver.get(os.environ['ODOO_URL'] + '/web/login?db=' + os.environ['ODOO_DATABASE'])
        assert driver.find_element('name', 'login').is_displayed()
    finally:
        driver.quit()
```

Readiness checks verify the Odoo login endpoint and Selenium status, but do not independently verify that the addon is installed or that its expected browser test was collected. The separate Selenium workflow is experimental and has only been exercised with mocked Docker operations. A real Selenium image download was stopped because the environment's Docker storage grew rapidly, so real browser execution remains unverified.

## CLI options

| Option | Meaning |
| --- | --- |
| `--repo PATH` | Required repository root used for addon discovery, configuration, reports, and default build contexts. |
| `--module NAME` | Required addon technical name. |
| `--mode MODE` | Required `unit`, `install`, `integration`, `upgrade`, or `browser`. |
| `--odoo-version 13`, `--postgres-version 10` | Override the supported versions. Both already default to these values. |
| `--config PATH` | Read an explicit YAML configuration file. Otherwise use `.odoo-testcontainers.yaml` at the repository root when present. |
| `--dockerfile PATH` | Build the Odoo or unit-test image from this file using its parent as context. Mutually exclusive with `--odoo-image` and `--browser-image`. |
| `--odoo-image IMAGE`, `--browser-image IMAGE` | Aliases for a local Odoo image in browser mode. In native HttpCase mode it must include Chromium and Python websocket-client. |
| `--selenium-image IMAGE` | Use a local image for the separate Selenium server and pytest containers. Browser mode only. |
| `--selenium-dockerfile PATH` | Build that Selenium image from a Dockerfile using its parent as context. Mutually exclusive with `--selenium-image`. |
| `--baseline-dir PATH` | Baseline addon directory for `upgrade`. Mutually exclusive with `--baseline-git`. |
| `--baseline-git REF` | Locally available Git commit, tag, or branch used as the upgrade baseline. Mutually exclusive with `--baseline-dir`. |
| `--test-tags SELECTOR` | Odoo native test selector for `integration`, `upgrade`, or HttpCase browser mode. Not accepted in Selenium mode. |
| `--timeout SECONDS` | Provisioning and execution deadline, from 1 to 3600 seconds. Default 900. Validation and cleanup have separate timing. |
| `--report-dir PATH` | Report directory within the repository's `.runtime/test-results` or legacy `.test-results` root. Default `.runtime/test-results`. Doctor accepts the same option. |
| `--dry-run` | Run doctor and validate addon discovery and archive, then return `NOT_RUN` without building or starting test containers. Docker and doctor prerequisites are still required. The preflight checks local Selenium image availability and required unit-runner scripts, but does not build images or inspect custom build contexts. |
| `--trust-addons` | Permit provisional interpretation of trusted test output and exit status. Use only when all loaded code, images, and the daemon are trusted. It does not enable verified PASS. |
| `--keep-on-failure` | Currently rejected because retained containers conflict with Ryuk cleanup. |

## Configuration

Configuration defaults to Odoo `13`, PostgreSQL `10`, a 900-second timeout, `.runtime/test-results` for reports, and `keep_on_failure: false`. Version values must be strings. Unsupported keys and invalid values are rejected. CLI values override YAML values.

Both `run_test.py` and `doctor.py` accept `--report-dir PATH`. Relative paths are interpreted from the repository root. The report directory must resolve within `.runtime/test-results` or the legacy `.test-results` directory; the latter remains available for existing configuration. Existing reports are not moved. A symlink at a selected report root is rejected. When using `.runtime/test-results`, `.runtime` must also be a real directory. As with other path validation, concurrent filesystem replacement is not prevented.

For example, check and then run unit tests using the same custom report directory:

```sh
python .agents/skills/odoo-testcontainers/scripts/doctor.py \
  --repo . --module amr_service_client --mode unit \
  --report-dir .runtime/test-results/service-client

python .agents/skills/odoo-testcontainers/scripts/run_test.py \
  --repo . --module amr_service_client --mode unit \
  --report-dir .runtime/test-results/service-client
```

Doctor reports the resolved directory in `details.reports.directory` with status `validated_not_written`. A run writes each session beneath the selected directory as `<run_id>`. Omitting `--report-dir` uses `reports.directory` from YAML when configured, otherwise `.runtime/test-results`.

```yaml
odoo:
  version: '13'
postgres:
  version: '10'
testing:
  timeout_seconds: 900
  keep_on_failure: false
reports:
  directory: .runtime/test-results
```

## Results and cleanup

Inspect `result`, `provisional_evidence`, `diagnostic`, and `cleanup` together. A typical trusted unit run with an incompatible Python image can return:

```json
{
  "result": "UNKNOWN_ERROR",
  "phase": "target",
  "diagnostic": "INVALID_RUNTIME",
  "provisional_evidence": "UNKNOWN_ERROR",
  "cleanup": "PASS"
}
```

`INVALID_RUNTIME` identifies a wrapper-observed version mismatch; pytest was not reached. Without `--trust-addons`, test-controlled exit codes and output are not classified as runtime or test evidence. A successful pytest run can instead report `OBSERVED_SUCCESS_NOT_VERIFIED` while `result` is `UNVERIFIED`.

The runner prints JSON and normally writes `.runtime/test-results/<run_id>/summary.json`, `environment.json`, `diagnostics.json`, `report.md`, and a synthetic `junit.xml` containing one session-level case. The `odoo.log` and `postgres.log` files contain placeholders. The runner reads bounded container logs for result analysis, but does not retain their raw contents. Screenshots, videos, individual JUnit test cases, and detailed failure bodies are not collected. `native_test_count` is based on Odoo log output where available and does not prove a browser ran. Image IDs and archive hashes identify selected bytes, not provenance or loaded addon origins.

`UNVERIFIED` means execution completed without independently verified evidence; it is not a pass. `UNKNOWN_ERROR` represents an infrastructure failure or an ambiguous test outcome. When an operation raises an exception, `diagnostic` identifies the operation being attempted with a bounded category such as `IMAGE_BUILD_FAILED`, `IMAGE_RESOLUTION_FAILED`, `NETWORK_SETUP_FAILED`, `DATABASE_READINESS_FAILED`, `BROWSER_READINESS_FAILED`, `BASELINE_SETUP_FAILED`, `CONTAINER_OPERATION_FAILED`, or `RESULT_EVALUATION_FAILED`. These categories indicate where a failure was observed; they do not identify the underlying cause. The same field is included in `diagnostics.json`; it can be absent from the printed summary and is `null` in the diagnostics file when no category is assigned. Raw exception messages are withheld. With `--trust-addons`, `provisional_evidence` may report `OBSERVED_SUCCESS_NOT_VERIFIED`, `TEST_ASSERTION_FAILED`, or `NO_TESTS_EXECUTED`; these rely on trusted process output and are not independent verification. For unit mode, `INVALID_RUNTIME` and `DEPENDENCY_MISSING` diagnostics require `--trust-addons` and identify the wrapper-observed Python version or pytest dependency. Selenium mode can report `DEPENDENCY_MISSING` when a trusted pytest process reports that pytest cannot be imported. With trusted logs, `TEST_COLLECTION_FAILED` identifies an observed pytest collection error. For unit and Selenium modes, `TEST_ASSERTION_FAILED` requires exit code 1 and a recognized pytest failure summary; an unrecognized failure remains `UNKNOWN_ERROR`. These observations are not independently attested. Other possible results include `ADDON_ORIGIN_CONFLICT`, `MODULE_INSTALL_FAILED`, `MODULE_UPGRADE_FAILED`, and `TIMEOUT`. `cleanup` reports `PASS`, `CLEANUP_FAILED`, or `NOT_VERIFIED`. A blocked preflight returns status `BLOCKED` and exit code 2. A normal run returns exit code 0 only for a verified `PASS`, successful cleanup, and successful report writing. Currently, observed successes remain unverified and return exit code 1. `--dry-run` returns exit code 0 with `NOT_RUN`.

Resources are cleaned up on a best-effort basis. Interrupted or uncertain Docker operations may leave resources behind. List labeled resources with:

```sh
python .agents/skills/odoo-testcontainers/scripts/list_sessions.py
```

The automated cleanup command is disabled because labels do not authenticate ownership. Inspect and remove leftover resources through trusted Docker administration procedures. The runner relies on exclusive `SIGALRM` and `ITIMER_REAL` use in the main thread. Raw Docker logs can contain sensitive test data and should be handled accordingly.

## Troubleshooting and validation

- `INVALID_CONFIGURATION` can mean an unsupported key, an unquoted numeric version, an invalid timeout, or a report path outside the permitted report roots.
- `DOCTOR_FAILED` can result from missing host dependencies, Docker access, disk or memory, image availability, module discovery, or configuration. Inspect the included `doctor` checks and suggested actions, or run standalone doctor with the same mode and image options.
- A failed `build_inputs` check identifies missing Dockerfiles or required default build and unit-runner files. The `not_built` status does not confirm that the Dockerfile or dependencies can be built.
- Default Odoo images contain an older Python trust store. In environments using a TLS-intercepting proxy, pip can fail certificate verification. Configure the build with the environment's trusted CA and keep TLS verification enabled. Browser image builds additionally need access to `archive.debian.org` for Debian Buster packages. In the current cloud environment, that destination returned HTTP 403 under the restricted network policy.
- `UNKNOWN_ERROR` and `TIMEOUT` do not identify the failing test. Check `diagnostic`, the selected image, repository requirements, image build and daemon availability. The report intentionally withholds raw logs.

Run the skill's unit tests after installing its dependencies:

```sh
python -m unittest discover -s .agents/skills/odoo-testcontainers/tests/unit -v
```

Tests under `tests/integration` use Docker. Verify the target image, network policy, and resources before running them. The current separate Selenium path has not been validated with a real browser. Native upgrade has been exercised with a Git baseline and a single Odoo test, with provisional evidence and cleanup PASS; migration effects remain unverified. Only Odoo 13 has been exercised.

## Agent discovery

Copy the entire skill directory when installing it in another project. The default Dockerfiles and unit runner additionally expect the repository files described above.

- Codex discovers repository skills under `.agents/skills` between the working directory and Git root. Restart the session after changes. [Codex skills](https://developers.openai.com/codex/skills/)
- Hermes project discovery uses `hermes skills trust /path/to/project` and a session restart. This trusts project skills generally. `hermes skills untrust /path/to/project` revokes it. The active profile can also have its own skills directory. Hermes detected but quarantined this skill in a prior security scan, so Hermes loading remains unverified. [Hermes documentation](https://hermes-agent.nousresearch.com/docs/)
