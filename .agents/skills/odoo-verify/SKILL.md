---
name: odoo-verify
description: Use when preparing Odoo verification, including UAT. Check offline and fail closed.
---

# Odoo verification offline preflight

Read `odoo-integration-test` and `odoo-browser-test` first. Never execute a UAT runner based on this preflight. It always exits 1/BLOCKED; it neither authorizes UAT nor verifies the existence of a shared controller. Browser UAT is blocked until a separately verified controller binds the approved candidate and shared ledger. Integration reserves its own attempt; a future controller must not reserve it twice. Preserve prior attempts and never create or reset a ledger without authorization.

Run `python3 .agents/skills/odoo-verify/scripts/preflight.py /absolute/path/evidence.json`. Use no secrets. Input JSON contains `task` (identifier), `candidate` (artifact), `max_attempts` (positive integer), `historical_attempts` (nonnegative integer), `ledger` (absolute path to existing integer-with-newline file), `dependencies` (nonempty array of artifacts), and `cases` (nonempty mapping of case IDs to nonempty arrays of test artifacts). An artifact is `{"path":"/absolute/file", "sha256":"<lowercase SHA-256>"}`. The ledger must have at least the historical count and remain below the cap. The script checks file bytes, not approval or semantics. No implicit cap, history, or ledger creation. Example data must be synthetic.

Inputs must be absolute paths without empty, dot, or dot-dot components. Each component is opened without following symlinks; only regular files are read. Limits: JSON 1 MiB, each artifact 32 MiB, ledger 1024 bytes. Ledger format is ASCII decimal followed by LF, not CRLF.

These checks do not establish task acceptance, completeness of the case list or assertions, test discovery, dependency closure, runtime compatibility, image provenance, atomic candidate snapshots, ledger ownership, authorization, or history completeness. Paths and JSON are operator-provided; hashes prove only bytes read. Concurrent file modification, directory renames, hard links, mount changes, device open side effects, and blocking regular-file or network filesystem operations are not prevented. Do not use this diagnostic on untrusted or concurrently modified files. The implementation requires POSIX dirfd, O_NOFOLLOW, O_DIRECTORY and O_NONBLOCK support. Revalidate all gates in a separately authorized controller; no such controller is included. No UAT results can be inferred from offline checks.

`scripts/controller.py` provides an offline binding comparison only. A trusted operator must independently verify the Owner's current explicit decision and provide it to `prepare`; a task config, hash, or caller-supplied callback alone is not proof of authorization. The comparison checks task, candidate tree hash, ledger path, and budget against the runner config. It does not check ledger generation or history, accepted coverage, dependency closure, image provenance, candidate immutability, or runner invocation. It must not be used as authorization to execute. Shared UID and Docker access remain an operational trust boundary, not anti-bypass enforcement. Browser UAT remains blocked pending a verified live controller and all unresolved gates.

For repository Compose UAT procedures and authorization boundaries, see [Guarded Compose UAT](references/guarded-compose-uat.md).

## Offline verification tools

`scripts/auto_uat.py [task]` always reports BLOCKED and never runs UAT. Its fake-only in-memory model tests gate ordering, not authorization, atomic locking, evidence, isolation or execution. No trusted dispatcher or live adapter exists. Never interpret SIMULATED_PASS as a UAT result.

`scripts/resolve_uat.py --repo <root> --task-id <id> --profile <repo-relative-json> --profile-sha256 <sha256>` proposes configuration from a committed JSON profile and planner inventory. Profile fields: `task_id`, `database`, `runtime`, `max_runs`, `profile` (`uat-native` or `uat-offline`), `data` (`synthetic`), `egress` (`denied`), `host_ports` (`disabled`), `database_lifecycle` (`disposable`), `cleanup` (`exact-run-owned-only`). The hash proves byte identity, not acceptance; profiles remain unverified. The resolver verifies neither Compose isolation, other artifacts, occupancy, wrapper, ledger nor authorization. It cannot execute or approve UAT, create or reset ledgers. Never pass secrets.

For preliminary read-only inventory, run `python "$HERMES_HOME/skills/odoo-verify/scripts/plan_uat.py" --repo <repository-root> --task-id <task-id>`. See `--help` for optional non-secret bindings. The planner inspects Git, hashes staged and worktree changes and blocks sensitive changed paths; it never approves or executes UAT. Repeated inventory is a race check, not an atomic snapshot; revalidate before separately authorized action. Inspect hidden Git index flags and reject incomplete inventories; use literal staged pathspecs and do not follow symlinked parent directories when hashing worktree files. Ignored files and resource occupancy are not verified. Do not supply secrets. The planner does not initialize or reset ledgers.

Run offline tests: `python3 -m unittest discover -s .agents/skills/odoo-verify/tests -v`.
