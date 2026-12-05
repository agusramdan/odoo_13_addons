# Odoo Testcontainers (experimental)

This runner is incomplete, not a test gate. Read [SKILL.md](SKILL.md) for the trust boundary, fail-closed verdicts and known limitations. Docker daemon access is privileged; containers are not a sandbox. Never use production databases or untrusted addons, images or Docker daemons.

## Install CLI

Python 3.10+, pip, Docker Engine and sufficient disk space are required. From this skill directory:

```sh
./scripts/bootstrap.sh
. .venv/bin/activate
python scripts/doctor.py --repo /workspace --odoo-version 13s
python scripts/run_test.py --repo /workspace --odoo-version 13 --postgres-version 10 --module addon_name --mode integration
```

The bootstrap accepts an optional venv path. If Python's venv lacks pip, install your OS's venv/pip package or use `uv venv .venv && uv pip install --python .venv/bin/python .`. The CLI also runs without an agent: `python scripts/doctor.py --repo /path/to/project --odoo-version 13`, then `python scripts/run_test.py --repo /path/to/project --odoo-version 13 --module addon_name --mode install`. Install requirements first. Doctor currently requires local `odoo:13.0` and `postgres:10` images. A successful runner invocation is not proof of a passing test: inspect its JSON and the limitations in SKILL.md.

Upgrade the CLI by updating this source and rerunning bootstrap with the same venv path. To uninstall, remove that dedicated venv; remove a separately installed project skill only after confirming its destination. Never delete shared environments or unrelated skills.

## Agent discovery

Source is `.agents/skills/odoo-testcontainers` at the Git repository root. Copy the entire directory, not SKILL.md alone, when installing in another project. Review the code before trusting it.

- Hermes: project discovery requires a trusted Git checkout. From the target checkout, run `hermes skills trust /path/to/project`; restart the session. This trusts project skills generally, not just this skill. Revoke with `hermes skills untrust /path/to/project`. Hermes also supports profile-local skills under `$HERMES_HOME/skills/`; the active profile determines this path. Do not assume that is Codex's user directory.
- Codex: repository discovery scans `.agents/skills` from the working directory up to the Git root. For user-wide installation Codex documents `$HOME/.agents/skills`. Restart the Codex session after changes.

Codex CLI 0.172.0 `debug prompt-input` included this project's skill. Hermes `skill_view` detected it but quarantined it after its security scan, so Hermes loading is NOT VERIFIED. Review and resolve the flagged content before using it; do not bypass the quarantine. The Hermes trusted-project mechanism is documented in its installed CLI and source. These checks do not prove discovery on every version or profile.

Sources: [Codex skills](https://developers.openai.com/codex/skills/), [Hermes documentation](https://hermes-agent.nousresearch.com/docs/). Skill discovery does not install Python dependencies.

## Recommended AGENTS.md policy

```markdown
## Odoo Testing Policy
Use the odoo-testcontainers skill for Odoo integration tests.
Do not create ad-hoc Docker environments. Run the environment doctor first.
Never connect to production databases. Diagnose infrastructure failures before retrying.
Store test artifacts in .test-results/, AI technical documentation in .runtime/testing/,
and user documentation in docs/user/. Report success only when execution and results are verified.
```

## Scope and structure

The current runner is experimental; smoke/security modes, Git baseline, verified migration effects, reliable result attestation, authenticated manual cleanup and complete diagnostics/reporting remain incomplete. Browser mode is experimental: supply `--mode browser --browser-image LOCAL_IMAGE --test-tags /module:Class.method`; the local Odoo 13 image must include Chromium and Python websocket-client. Native HttpCase runs in the Odoo container; one real project test has been observed, not independently verified. No image build/provisioning workflow, screenshots, browser logs, video, retention or reliable browser-only test counting is provided. Missing tests may return UNKNOWN_ERROR. See SKILL.md. No additional Odoo version is claimed. The CLI and library install under `odoo_testcontainers`; the prompt's planned module split and reference files have not yet been implemented.
