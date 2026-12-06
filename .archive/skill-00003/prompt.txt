# Task: Build Odoo Testcontainers Agent Skill

## 1. Role

You are a Senior Python Developer, Odoo Technical Architect, QA Automation Engineer, and DevOps Engineer specializing in Docker, Testcontainers, and AI Agent Skills.

Your task is to design, implement, test, and document a reusable Agent Skill named `odoo-testcontainers`.

The skill must be usable by Hermes Agent, OpenAI Codex, and other AI agents supporting the SKILL.md convention.

## 2. Objective

Build a deterministic, reusable, isolated, and automated integration testing framework for Odoo addons using Python Testcontainers.

The skill must eliminate the need for AI agents to manually create Docker containers, configure PostgreSQL, initialize databases, and troubleshoot repetitive environment problems.

The AI agent determines what to test. The skill determines how to execute the test.

Do not deliver only a design, documentation, or pseudocode. Implement a working skill with executable scripts.

## 3. Technology Stack

- Python 3.10 or newer for the external test runner.
- Python Testcontainers.
- Docker Engine.
- PostgreSQL.
- Pytest.
- Odoo native testing framework.
- PyYAML.
- Docker SDK for Python, where necessary.
- JUnit XML and JSON reporting.

Initial supported version:

- Odoo 13 Community Edition.

Design the architecture to support additional Odoo versions through configuration profiles without modifying the core runner.

Do not claim support for an Odoo version unless it has been verified.

The Python runtime inside the Odoo container must remain compatible with the selected Odoo version.

## 4. Skill Directory Structure

Create the following structure in .agents/skills:

```text
odoo-testcontainers/
├── SKILL.md
├── README.md
├── CHANGELOG.md
├── requirements.txt
├── pyproject.toml
├── scripts/
│   ├── bootstrap.sh
│   ├── doctor.py
│   ├── run_test.py
│   ├── diagnose.py
│   ├── cleanup.py
│   └── list_sessions.py
├── lib/
│   ├── __init__.py
│   ├── config.py
│   ├── environment.py
│   ├── postgres.py
│   ├── odoo.py
│   ├── network.py
│   ├── database.py
│   ├── discovery.py
│   ├── guard.py
│   ├── session.py
│   ├── diagnostics.py
│   └── reporter.py
├── config/
│   ├── default.yaml
│   └── versions/
│       └── odoo13.yaml
├── templates/
│   ├── transaction_case.py
│   ├── savepoint_case.py
│   ├── http_case.py
│   └── project-config.yaml
├── references/
│   ├── architecture.md
│   ├── odoo-testing.md
│   ├── database-policy.md
│   ├── troubleshooting.md
│   ├── security-policy.md
│   └── error-catalog.md
├── examples/
│   └── test_demo_addon/
└── tests/
    ├── unit/
    └── integration/
```

You may improve the directory structure when technically necessary. Document the reason for any deviation.

## 5. SKILL.md Requirements

Create a valid SKILL.md with YAML frontmatter.

```yaml
---
name: odoo-testcontainers
description: Run isolated Odoo addon installation, upgrade, integration, regression, ORM, and security tests using Docker, PostgreSQL, and Python Testcontainers.
---
```

The SKILL.md must explain:

- When the agent should use this skill.
- When the agent should not use this skill.
- Prerequisites.
- Supported Odoo versions.
- Standard execution commands.
- Configuration discovery.
- Mandatory safety rules.
- Failure handling.
- Anti-loop policy.
- Output locations.
- Definition of done.

Keep SKILL.md concise. Move detailed technical explanations into references.

Use progressive disclosure so the agent does not need to load all documentation into its context.

## 6. Core Capabilities

Implement the following capabilities.

### 6.1 Environment Doctor

Validate:

- Docker availability.
- Docker daemon connectivity.
- Python version.
- Required Python dependencies.
- Available disk space.
- Available memory.
- Required Docker images.
- Repository accessibility.
- Odoo addon paths.
- Target module existence.
- Module manifest validity.
- PostgreSQL compatibility.
- Project configuration validity.

Return machine-readable JSON and meaningful exit codes.

Do not start the test environment if mandatory validation fails.

### 6.2 Repository Discovery

Automatically discover:

- Git repository root.
- Current Git branch.
- Current commit hash.
- Odoo addon directories.
- `__manifest__.py` files.
- Legacy manifests where applicable.
- Module technical names.
- Module dependencies.
- Existing Odoo configuration.
- Existing project test configuration.

Never execute manifest files as arbitrary Python code.

Allow explicit configuration to override automatic discovery.

Do not guess the Odoo version when it cannot be reliably determined.

### 6.3 Environment Provisioning

Automatically provision:

- Isolated Docker network.
- PostgreSQL container.
- Odoo container.
- Unique test database.
- Temporary volumes where required.
- Explicit addon mounts.
- Container ownership labels.
- Resource limits.
- Readiness checks.

Do not expose PostgreSQL ports to the host unless explicitly required.

Use Docker network aliases for communication between Odoo and PostgreSQL.

Avoid fixed host ports and fixed container names.

Mount source code read-only whenever possible.

Do not modify the source repository during testing except for designated test report directories.

### 6.4 Database Naming Policy

Database names must follow this convention:

```text
test_odoo{version}_{module}_{run_id}
```

Example:

```text
test_odoo13_payroll_a82f01
```

Requirements:

- Always generate a unique run ID.
- Use lowercase alphanumeric characters and underscores.
- Respect PostgreSQL identifier length limitations.
- Require the `test_odoo` prefix.
- Never use a production database.
- Never use an existing development database.
- Never silently fall back to another database.
- Always pass the database name explicitly to Odoo.
- Validate database ownership before destructive operations.

Use a sufficiently collision-resistant run ID.

### 6.5 Resource Naming Policy

Use predictable resource names with unique session identifiers.

```text
tc-odoo-{run_id}
tc-pg-{run_id}
tc-net-{run_id}
tc-vol-{run_id}
```

Apply ownership labels:

```text
managed-by=odoo-testcontainers
test-session={run_id}
project={project_name}
git-branch={branch_name}
```

Cleanup operations must only affect resources owned by the specified session.

## 7. Test Execution Modes

Implement the following modes.

### Install

- Create a clean database.
- Initialize Odoo.
- Install the target module and dependencies.
- Verify module installation state.
- Collect logs.
- Report installation errors.

### Integration

- Create a clean database.
- Install required modules.
- Enable Odoo native tests.
- Execute selected test cases.
- Support version-compatible test tags.
- Verify the number of executed tests.
- Collect failures and errors.

### Upgrade

- Install the baseline version of the addon.
- Preserve the same test database.
- Switch to the target addon version.
- Execute module upgrade.
- Verify migration results.
- Execute regression tests.

Require an explicit baseline Git reference or baseline addon directory.

Do not simulate upgrade testing using only a fresh installation.

### Smoke

- Verify Odoo startup.
- Verify PostgreSQL connectivity.
- Verify registry initialization.
- Verify target module availability.
- Verify basic application health.

### Security

Support testing:

- Access control lists.
- Record rules.
- Multi-company isolation.
- User permissions.
- Unauthorized ORM operations.

Security test cases must be supplied by the project or explicitly generated and reviewed. Do not claim security coverage based only on successful module installation.

## 8. Odoo Native Test Support

Support the native testing classes available in the selected Odoo version, including where applicable:

- TransactionCase.
- SavepointCase.
- HttpCase.

Support testing:

- ORM create, write, unlink, and search.
- Computed fields.
- Constraints.
- Transaction rollback.
- Workflow transitions.
- Approval workflows.
- Access rights.
- Record rules.
- Multi-company behavior.
- Cron methods.
- JSON-RPC endpoints.
- Module installation.
- Module upgrade.

Use version-specific Odoo command-line arguments.

For batch tests, use `--stop-after-init` where appropriate.

Do not assume that test flags and test classes are identical across Odoo versions.

## 9. Standard CLI Interface

Implement a consistent CLI.

Environment validation:

```bash
python scripts/doctor.py \
  --repo /workspace/project \
  --odoo-version 13
```

Installation test:

```bash
python scripts/run_test.py \
  --repo /workspace/project \
  --odoo-version 13 \
  --postgres-version 10 \
  --module target_module \
  --mode install
```

Integration test:

```bash
python scripts/run_test.py \
  --repo /workspace/project \
  --odoo-version 13 \
  --postgres-version 10 \
  --module target_module \
  --mode integration
```

Upgrade test:

```bash
python scripts/run_test.py \
  --repo /workspace/project \
  --odoo-version 13 \
  --postgres-version 10 \
  --module target_module \
  --mode upgrade \
  --baseline-ref main
```

Session management:

```bash
python scripts/list_sessions.py
```

Diagnostics:

```bash
python scripts/diagnose.py --session RUN_ID
```

Cleanup:

```bash
python scripts/cleanup.py --session RUN_ID
```

Support additional arguments where appropriate:

- `--config`
- `--addons-path`
- `--test-tags`
- `--timeout`
- `--max-retries`
- `--report-dir`
- `--dry-run`
- `--keep-on-failure`
- `--json`
- `--verbose`

Provide meaningful help messages.

## 10. Project Configuration

Support an optional repository-level configuration file named:

```text
.odoo-testcontainers.yaml
```

Example:

```yaml
odoo:
  version: "13"
  edition: community
  image: "odoo:13.0"

postgres:
  version: "10"
  image: "postgres:10"

addons:
  paths:
    - "."
    - "./addons"
    - "./oca"

testing:
  timeout_seconds: 900
  max_retries: 1
  demo_data: false
  keep_on_failure: false

resources:
  memory_limit: "2g"
  cpu_limit: 2

reports:
  directory: ".test-results"
  documentation: ".runtime/testing"
  formats:
    - json
    - junit
    - markdown

security:
  allow_external_database: false
  allow_privileged_container: false
  allow_host_network: false
```

Treat the image tags above as initial examples. Verify availability and compatibility before using them.

Use pinned image versions or digests for reproducible testing where possible.

Configuration precedence:

1. Explicit CLI arguments.
2. Repository configuration.
3. Odoo version profile.
4. Skill defaults.

Validate all configuration before execution.

## 11. Anti-Loop and Failure Handling

Implement deterministic failure classification.

Supported error categories:

- DOCKER_UNAVAILABLE
- IMAGE_NOT_FOUND
- IMAGE_PULL_FAILED
- DATABASE_NOT_READY
- DATABASE_CONNECTION_FAILED
- INVALID_DATABASE_NAME
- INVALID_CONFIGURATION
- ADDON_NOT_FOUND
- ADDON_DEPENDENCY_MISSING
- PYTHON_DEPENDENCY_MISSING
- MODULE_INSTALL_FAILED
- MODULE_UPGRADE_FAILED
- ODOO_STARTUP_FAILED
- TEST_ASSERTION_FAILED
- NO_TESTS_EXECUTED
- TEST_TIMEOUT
- OUT_OF_MEMORY
- CLEANUP_FAILED
- UNKNOWN_ERROR

For every failure:

1. Collect relevant logs.
2. Capture the process exit code.
3. Classify the error.
4. Generate an error fingerprint.
5. Determine whether the error is retryable.
6. Record the diagnosis.
7. Retry only when a justified corrective action exists.
8. Stop when the retry limit is reached.

Never repeat the same failed operation without a changed condition.

Do not retry assertion failures automatically.

Do not automatically modify application source code to make a test pass.

Do not hide errors or disable tests.

## 12. Test Result Verification

A test must not be considered successful based solely on a container exit code.

Verify:

- Odoo process exit status.
- Database initialization status.
- Module installation state.
- Test execution summary.
- Number of executed tests.
- Number of failures.
- Number of errors.
- Relevant Odoo logs.
- Cleanup status.

If integration testing is requested and zero tests are executed, report `NO_TESTS_EXECUTED`.

Use explicit result statuses:

- PASS
- FAIL
- ERROR
- BLOCKED
- TIMEOUT
- NOT_RUN

Keep cleanup status separate from the actual test result.

Do not fabricate test counts when the runner cannot determine them.

## 13. Reporting

Generate reports under:

```text
.test-results/{run_id}/
```

Required artifacts:

```text
summary.json
junit.xml
odoo.log
postgres.log
diagnostics.json
environment.json
report.md
```

Generate human-readable technical documentation under:

```text
.runtime/testing/
```

Include:

- Run ID.
- Project name.
- Git branch.
- Git commit.
- Odoo version.
- PostgreSQL version.
- Docker image identifiers.
- Target module.
- Database name.
- Execution mode.
- Start and finish timestamps.
- Duration.
- Test counts.
- Failure classification.
- Diagnostic information.
- Retry history.
- Cleanup status.
- Final result.

Never include passwords, tokens, or other secrets in reports.

Do not write AI-generated technical reports into `docs/user/`.

## 14. Automatic Cleanup

Use context managers and try-finally mechanisms to ensure cleanup.

Handle:

- Successful execution.
- Test failure.
- Timeout.
- Python exceptions.
- SIGINT.
- SIGTERM.

Never execute global destructive commands such as:

```bash
docker system prune
docker volume prune
docker network prune
```

Only remove containers, networks, and volumes belonging to the current test session.

Implement orphan session detection for resources left behind after unexpected process termination.

Require explicit session selection for manual cleanup.

When `--keep-on-failure` is enabled, retain only the failed session resources and provide exact cleanup instructions.

## 15. Parallel Execution and DevPod and Coder Integration

The skill must support multiple concurrent agents and repositories.

Each task must have:

- Unique run ID.
- Independent Git workspace.
- Independent Docker network.
- Independent PostgreSQL container.
- Independent Odoo container.
- Independent database.
- Independent reports.
- Independent cleanup lifecycle.

Do not use shared mutable global state.

Do not rely on fixed host ports.

Support execution from isolated DevPod and Coder environments.

Support configurable concurrency and resource limits to prevent resource exhaustion.

Document the implications of accessing a host Docker daemon from inside a DevPod and Coder.

## 16. Security Requirements

Mandatory restrictions:

- Never connect to production systems.
- Never use production credentials.
- Never mount the host root filesystem.
- Never mount the Docker socket into Odoo test containers.
- Never create privileged Odoo containers.
- Never use host networking by default.
- Never delete resources owned by another session.
- Never execute arbitrary shell commands from untrusted configuration.
- Never execute arbitrary repository manifests during discovery.
- Never disclose secrets in logs.

Treat Docker daemon access as privileged infrastructure access.

Do not treat Docker containers as a complete security boundary for untrusted code.

Document a separate trusted test runner architecture for AI agents that must not have direct Docker access.

## 17. Testing the Skill Itself

Create unit tests for:

- Configuration validation.
- Database naming.
- Resource naming.
- Session isolation.
- Manifest discovery.
- Error classification.
- Retry policy.
- Cleanup ownership validation.
- Secret redaction.
- Report generation.

Use mocks for Docker operations in unit tests.

Create real integration tests for:

- PostgreSQL startup.
- Odoo startup.
- Demo addon installation.
- Successful Odoo test execution.
- Intentionally failing Odoo test.
- Zero-test detection.
- Automatic cleanup.
- Concurrent session isolation.

Provide a minimal demo addon containing both successful and intentionally failing test scenarios.

The intentionally failing scenario must be explicitly selected and must not break the normal success test suite.

Do not claim real integration tests passed if Docker is unavailable.

## 18. Installation and Distribution

Provide:

- Python virtual environment setup.
- Dependency installation.
- Bootstrap script.
- Skill installation instructions.
- Hermes Agent integration instructions.
- Codex integration instructions.
- Manual CLI usage.
- Upgrade instructions.
- Uninstallation instructions.

Verify the actual skill discovery conventions of each supported agent.

Do not assume Hermes and Codex use identical installation directories.

The core test runner must also work independently of any AI agent.

## 19. AGENTS.md Integration

Provide a recommended AGENTS.md snippet:

```markdown
## Odoo Testing Policy

Use the odoo-testcontainers skill for all
Odoo integration tests.

Do not create ad-hoc Docker environments.

Always run the environment doctor first.

Never connect to production databases.

Never repeat failed infrastructure operations
without a new diagnosis.

Store test artifacts in .test-results/.

Store AI-generated technical documentation
in .runtime/testing/.

Store user documentation in docs/user/.

Do not report a test as successful unless
its execution and results are verified.
```

## 20. Implementation Workflow

Execute the task in phases:

Phase 1: Inspect the environment and available tools.

Phase 2: Design the architecture and configuration schema.

Phase 3: Implement session management, guards, and environment provisioning.

Phase 4: Implement Odoo installation and native integration testing.

Phase 5: Implement diagnostics, anti-loop handling, and reporting.

Phase 6: Implement cleanup and concurrency support.

Phase 7: Write and execute unit tests.

Phase 8: Execute real Docker integration tests when available.

Phase 9: Write SKILL.md, README.md, and technical documentation.

Phase 10: Perform final review and package the skill.

Do not stop after the design phase.

If a feature cannot be implemented or verified, clearly document the blocker.

## 21. Definition of Done

The skill is considered complete when:

- SKILL.md is valid.
- CLI scripts are executable.
- Configuration is validated.
- Odoo 13 and PostgreSQL can be provisioned.
- Demo addon installation can be verified.
- Native Odoo tests can be executed.
- Failed tests are correctly detected.
- Zero-test execution is correctly detected.
- Database naming is enforced.
- Concurrent sessions do not conflict.
- Cleanup respects resource ownership.
- Reports are generated.
- Unit tests pass.
- Integration test results are documented.
- Installation instructions are complete.

Unverified features must be explicitly marked as unverified.

## 22. Final Deliverables

Deliver:

1. Complete `odoo-testcontainers` skill directory.
2. Executable Python implementation.
3. Configuration profiles.
4. Demo Odoo addon.
5. Unit and integration tests.
6. SKILL.md.
7. README.md.
8. Technical documentation.
9. Test execution reports.
10. Known limitations and unresolved issues.

Provide a final implementation summary containing:

- Implemented features.
- Verified features.
- Unverified features.
- Test results.
- Security considerations.
- Known limitations.
- Installation commands.
- Example execution commands.

Prioritize correctness, reproducibility, safety, maintainability, and deterministic execution over unnecessary complexity.

Begin implementation now.