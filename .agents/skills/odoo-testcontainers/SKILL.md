---
name: odoo-testcontainers
description: Run isolated Odoo addon tests using Docker, PostgreSQL and Testcontainers.
---

# Status: incomplete

Experimental only; do not use as a test gate. A preliminary doctor and runner
provision PostgreSQL and Odoo through Testcontainers, using an internal network
and Docker API archive upload into the container filesystem. Only the selected
addon and its discovered transitive local dependencies are copied; symlinks,
hardlinks and special files are rejected. The copy is not read-only. Discovery
searches the repository recursively; duplicate local names are rejected. Missing
local dependencies are left for the Odoo image to resolve and can fail installation.
For upgrade, baseline dependency discovery is limited to the baseline parent;
provide the baseline dependencies there. The target uses the repository. Baseline-only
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
Report directories must resolve within the repository's `.test-results` root;
configuration validation is not safe against concurrent filesystem replacement by
an adversary. Cleanup is NOT_VERIFIED if resource creation had an uncertain outcome.
Reports default to `.test-results/{run_id}`; JUnit is synthetic session-level,
not individual test cases. Logs are withheld, not redacted, because addon output
can contain arbitrary secrets. Reports and diagnostics remain incomplete. Upgrade
accepts `--mode upgrade --baseline-dir /path/to/addon`; it installs that baseline,
then updates the target on the same database and runs target native tests. Baseline
and target must have the same technical name. Baseline signals are provisional;
upgrade runs cannot return PASS, even with `--trust-addons`: migration-script
logs and generic test counts do not establish migration effects. An explicit
migration-effect verification mechanism is required before enabling upgrade PASS.
Logs and database state are not independent evidence.
Git baseline references are not implemented. Config supports only `odoo.version`, `postgres.version`,
`testing.timeout_seconds`, `testing.keep_on_failure`, and `reports.directory`;
unknown keys fail validation. Set Odoo version explicitly or in configuration.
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
Only the local Docker Unix-socket path has been exercised here; TCP, TLS, SSH,
proxies and other SDK/library versions are NOT VERIFIED. Incomplete responses,
timeouts and oversized frames fail closed; the session alarm is best effort.
Trusting addons does not establish log completeness. Do not treat this mechanism
as a security or resource-exhaustion boundary.

Run preliminary unit tests from the repository root:

```sh
python3 -m unittest discover -s .agents/skills/odoo-testcontainers/tests/unit -v
```

Skill-specific Docker integration tests are available at `tests/integration`; run them
only when authorized. Current integration verification, browser tests and HttpCase
verification are NOT RUN, not PASS. Historical probes do not establish the current
result. Provisional evidence assumes trusted logs and state; it does not verify addon
origins or migration effects. Infrastructure or cleanup failures fail the tests.
