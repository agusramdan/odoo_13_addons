---
name: odoo-testcontainers
description: Run isolated Odoo addon tests using Docker, PostgreSQL and Testcontainers.
---

# Testcontainers Python Skill

A preliminary doctor and runner provision PostgreSQL and Odoo through Testcontainers, using an internal network
and Docker API archive upload into the container filesystem. Only the selected
addon and its discovered transitive local dependencies are copied; symlinks,
hardlinks and special files are rejected. The copy is not read-only. Discovery
searches the repository recursively; duplicate local names are rejected. Missing
local dependencies are left for the Odoo image to resolve and can fail installation.
For upgrade using `--baseline-dir`, baseline dependency discovery is limited to the baseline parent. `--baseline-git REF` uses committed addon and dependency files from the resolved local commit within `--repo`, without fetching or changing the checkout. The target uses the repository working tree. Baseline-only
local dependencies remain available during upgrade. Shared dependencies must be
identical or the run is blocked; only the target addon may differ.
Archive addon names conflicting with the standard image paths
`/usr/lib/python3/dist-packages/odoo/addons`, `/var/lib/odoo/addons/13.0`,
or `/mnt/extra-addons` (including `.zip` files) are rejected as
`ADDON_ORIGIN_CONFLICT` before upload. Dynamic or altered image paths are not
verified; this check does not prove the origin actually loaded. Successful runs return UNKNOWN_ERROR, including
with `--trust-addons`, because loaded origins are not verified. Addon-controlled logs and
SQL state cannot establish trustworthy results against hostile code. Even after origin
verification, PASS requires all loaded addon code, dependencies, images and the
Docker daemon to be trusted not to manipulate those signals. This is not an
independent observer or a security boundary; even accidental log imitation may
mislead it. Never use this flag for untrusted code or as a security guarantee.
Report directories must resolve within the repository's `.runtime/test-results` root or the legacy `.test-results` root;
configuration validation is not safe against concurrent filesystem replacement by
an adversary. Cleanup is NOT_VERIFIED if resource creation had an uncertain outcome.
Reports default to `.runtime/test-results/{run_id}`; JUnit is synthetic session-level,
not individual test cases. Logs are withheld, not redacted, because addon output
can contain arbitrary secrets. Reports and diagnostics remain incomplete. Upgrade
accepts `--mode upgrade --baseline-dir /path/to/addon` or `--baseline-git REF`; it installs that baseline,
then updates the target on the same database and runs target native tests. Baseline
and target must have the same technical name. Baseline signals are provisional;
upgrade runs cannot return PASS, even with `--trust-addons`: migration-script
logs and generic test counts do not establish migration effects. An explicit
migration-effect verification mechanism is required before enabling upgrade PASS.
Logs and database state are not independent evidence.
Git baseline references resolve locally to an immutable commit, reported as `baseline_git_commit`. The Git tree must not contain symlinks or submodules within the scanned repository scope. Git LFS pointers are not expanded. Config supports only `odoo.version`, `postgres.version`,
`testing.timeout_seconds`, `testing.keep_on_failure`, and `reports.directory`;
unknown keys fail validation. Defaults are Odoo 13 and PostgreSQL 10; YAML version values must be strings.
`--keep-on-failure` is rejected because Ryuk would remove retained containers.
List labeled resources with `scripts/list_sessions.py`; automated manual cleanup
is disabled because no authenticated ownership inventory exists. Inspect and
remove resources independently using trusted Docker administration procedures.
Labels are spoofable and cannot prove ownership. SIGINT, SIGTERM and the
provisioning deadline trigger best-effort cleanup; validation and cleanup are
outside the deadline, and abrupt termination or Docker failures can leave
resources behind. Ryuk requires Docker socket access and may not track every
resource created through the Docker API. Labels can be spoofed by another
Docker daemon user; they are not sufficient authorization to delete resources.

Source is `.agents/skills/odoo-testcontainers`. Codex 0.172.0 discovered the
skill in `debug prompt-input`; Hermes detected but quarantined it in a security
scan, so Hermes loading is NOT VERIFIED. See [README.md](README.md) for setup,
CLI installation and discovery details. Docker daemon access is privileged;
containers are not a sandbox for untrusted addons.

Docker logs are read through the SDK's streamed HTTP response with bounded application
reads and frame-length checks. The application limit does not prove bounds on HTTP
library or transport buffering, nor an absolute deadline inside every transport.
The runner is a standalone CLI and requires exclusive use of SIGALRM and ITIMER_REAL;
embedding main() in a process with an existing alarm is unsupported. The cleanup helper
rejects an active ITIMER_REAL rather than replacing it, and requires exclusive SIGALRM
use in the main thread during cleanup.
Only the local Docker Unix-socket path has been exercised here; TCP, TLS, SSH,
proxies and other SDK/library versions are NOT VERIFIED. Incomplete responses,
timeouts and oversized frames fail closed; the session alarm is best effort.
Trusting addons does not establish log completeness. Do not treat this mechanism
as a security or resource-exhaustion boundary.

Run preliminary unit tests from the repository root:

```sh
python3 -m unittest discover -s .agents/skills/odoo-testcontainers/tests/unit -v
```

Integration and browser modes build the skill’s `Dockerfile.integration` and `Dockerfile.browser` using the repository as the build context. Native HttpCase browser mode requires `--test-tags` and can use an explicit local `--browser-image`; it enables HTTP and runs native tests in the Odoo container. The separate Selenium pytest path uses the integration Dockerfile for Odoo and does not accept `--test-tags`. Generic native test counts do not establish browser execution and cannot produce provisional browser success. Before provisioning, the runner resolves both local image IDs and pins them for container creation; reports include those IDs and the SHA-256 of the uploaded addon archive. Image IDs are config digests, not registry manifest digests or proof of provenance. The archive hash identifies copied local bytes, not image-provided dependencies or loaded origins. Upgrade reports also include the baseline archive SHA-256. Native upgrade has been exercised with Docker and reported image IDs and archive hashes; the separate Selenium path remains unverified with a real browser. Image resolution uses the Testcontainers network client; container clients must report the same nonempty daemon ID before creation. Created container image IDs, including PostgreSQL, are checked before start; PostgreSQL uses Docker create rather than run to prevent an automatic image pull. Daemon IDs are daemon-reported, not authenticated, and do not protect against a hostile daemon or endpoint replacement. In upgrade mode `addon_archive_id` hashes the combined target upload, including baseline-only dependencies; `baseline_archive_id` hashes the separate baseline upload. Image provenance and browser execution are not independently verified. Raw logs and screenshots are withheld, not collected. No video, retention, browser failure classification or browser-specific no-tests guarantee is implemented. A real project selector returned UNKNOWN_ERROR, native count 1 and cleanup PASS; this does not prove browser execution. Only Odoo 13 was exercised.

Skill-specific Docker integration tests are available at `tests/integration`; run them
only when authorized. Current integration verification is NOT RUN, not PASS. Historical probes do not establish the current
result. Provisional evidence assumes trusted logs and state; it does not verify addon
origins or migration effects. Infrastructure or cleanup failures fail the tests.

Use `--dockerfile /path/to/Dockerfile` to build the Odoo image from a trusted Dockerfile. Its parent directory is the build context. For native HttpCase browser mode the image must contain Chromium and websocket-client. PostgreSQL is required outside unit mode. The built image remains in the Docker image cache.

`--mode unit` runs the repository's `odoo-unit-test` runner for the selected addon's `tests/unit` in a network-disabled container, without PostgreSQL. By default it builds `.agents/skills/odoo-testcontainers/Dockerfile.unittest` using the repository as context. `--dockerfile` overrides that Dockerfile and uses its parent directory as context. The image must contain Python 3.7.3, pytest and the required addon dependencies. The repository must include `.agents/skills/odoo-unit-test/scripts`. Results are provisional and successful execution still yields UNKNOWN_ERROR, as addon output is not independently attested. Unit mode does not support Odoo `--test-tags`.

For separate Selenium Remote browser tests, use `--mode browser` and either `--selenium-image LOCAL_IMAGE` or `--selenium-dockerfile /path/to/Dockerfile`. Select the Odoo image separately using `--dockerfile` or `--odoo-image` (also spelled `--browser-image`); the integration Dockerfile is the default Odoo image. The Selenium image must start a Selenium server on port 4444 and contain Python 3, pytest, and the selenium Python package. The runner starts Odoo, PostgreSQL, Selenium and a pytest container on an internal network, runs `<addon>/tests/browser/`, and supplies `ODOO_URL`, `ODOO_DATABASE`, and `SELENIUM_REMOTE_URL`. Its readiness checks do not verify the addon installation state. Tests must use those values and manage their own login and fixtures. This pytest path does not run native HttpCase tests or accept `--test-tags`. It is experimental and results are provisional; see README.md for details.

Both runner and doctor support `--report-dir` and honor `reports.directory`; doctor validates the path without writing reports. Doctor supports `--mode`, `--dockerfile`, `--odoo-image`/`--browser-image`, `--selenium-image`, and `--selenium-dockerfile`. Supply the same mode and image choices as the runner. A runner blocked by doctor includes its result with failed checks, required images, missing inputs, and suggested actions. Argument and configuration failures may stop before doctor runs. Build contexts and resulting images are not verified by preflight. Host and readable cgroup v2 memory are checked; Docker storage may be unknown, and a local Docker-root path observation does not prove daemon storage capacity. See README.md for details.

The sanitized `diagnostic` field identifies the operation active when an infrastructure exception occurred. In trusted unit mode, `INVALID_RUNTIME` and `DEPENDENCY_MISSING` identify wrapper-observed Python or pytest prerequisites. In unit and Selenium pytest modes a trusted pytest failure summary is required for `TEST_ASSERTION_FAILED`, and collection errors may be marked `TEST_COLLECTION_FAILED`. These observations are not independently attested; raw logs and exception messages remain withheld. See README.md.
