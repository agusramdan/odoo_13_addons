---
name: odoo-sdlc
description: Use for Feature, Refactor, or Legacy Migration Task lifecycles. Provides an owner-led workflow through a PR-ready handoff, with verification, coverage and bounded remediation gates.
---

# Odoo SDLC Workflow

This standard governs the Feature/Task lifecycle and coordination from discovery through **PR-ready handoff**. Handoff provides the reviewed changes, verification results, outstanding waivers and blockers, and proposed target branch; it does not require an open PR. Opening a PR, push, merge, release, and deployment are separate actions subject to authorization and repository policy. Optional `erpmanual` documentation can follow verification.

## Lifecycle Stages & Agent Mapping

A task follows **six ordered stages** (with Stage 0 conditional on brownfield/legacy code):

| Stage | Lifecycle Phase | Assigned Agent | Primary Input(s) | Mandatory Output Artifact(s) in `.runtime/` |
| :--- | :--- | :--- | :--- | :--- |
| **0** *(Conditional)* | **Discovery / Reverse Engineering** | `tracer` | Target legacy module/repo, Graphify graph | `as-is-architecture.md`, `business-rules-extracted.md` |
| **1** | **Analysis** | `analyst` | User prompt or `intent.md` (+ Stage 0 outputs if brownfield) | `intent.md`, `spec.md`, `acceptance-criteria.md` |
| **2** | **Planning & Design** | `planner` | `spec.md`, `acceptance-criteria.md` (+ `as-is-architecture.md`) | `plan.md` |
| **3** | **Development (TDD)** | `developer` | `plan.md`, `spec.md`, `acceptance-criteria.md` (+ feedback reports) | Production code + unit tests ($\ge 80\%$ cov), atomic green commits, `dev-notes.md` |
| **4** | **Static & Security Review** | `reviewer` | `git diff`, `dev-notes.md`, `plan.md`, `spec.md` | `review-report.md` (`APPROVED` / `CHANGES_REQUESTED`) |
| **5** | **Behavioral Verification** | `tester` | `acceptance-criteria.md`, `review-report.md` (`APPROVED`), `odoo-testcontainers` | `test-report.md` (`PASSED` / `PASSED_WITH_WAIVER` / `FAILED` / `ESCALATED`) |

> **Stage 0 Rule:** For the full workflow skip Stage 0 (`tracer`) for pure greenfield features. For legacy modifications, refactors, or Odoo version migrations, Stage 0 is mandatory before Stage 1 (`analyst`).

---

## Governance & Stage Gate Rules

1. **No Stage Skipping or Reordering:**
   - For the full workflow do not skip or reorder applicable stages. The light workflow below uses a compact set of artifacts.
   - `planner` cannot start without `.runtime/spec.md` and `.runtime/acceptance-criteria.md`.
   - `developer` cannot write production code without `.runtime/plan.md`.
   - `tester` cannot run E2E verification until `.runtime/review-report.md` has `status: APPROVED`.
2. **Owner Authority:**
   - The human **Owner** approves `.runtime/intent.md`, `.runtime/spec.md`, and `.runtime/acceptance-criteria.md` before planning relies on them, and approves each applicable waiver before it is used to satisfy a gate. Record the Owner identity, decision, artifact and version or content approved, and time or conversation context in the relevant `.runtime/` artifact. Existing explicit instructions and approvals count within their stated scope; silence does not.
   - If approval is pending or denied, mark dependent work blocked and continue independent work. A change to an approved decision requires approval of that change before dependent work proceeds.
3. **Engineering Standards (Stage 3–5):**
   - **TDD & Coverage:** `developer` follows `Red -> Green -> Refactor` with **$\ge 80\%$ unit test coverage when applicable**. When commits are authorized, create an atomic green commit per milestone on a non-`main`/`master` branch using applicable repository conventions.
   - **Testcontainers E2E:** `tester` must verify each `AC-*` using tests appropriate to its risk; run applicable integration, DB and browser tests in isolated containers using `odoo-testcontainers`. Record omitted test types and reasons.
   - **Clean Git Working Tree:** Never commit `.runtime/` scratch artifacts into production PR branches unless explicitly required by repository policy.

**Commit authorization applies to both workflows.** Follow user instructions and applicable repository policy. If commits are not authorized or cannot be created, record the green milestones and their evidence in `dev-notes.md` (or the light workflow plan), leave changes reviewable, and mark any commit-dependent handoff criterion blocked. Authorization to implement does not itself authorize push or publication.

---

## Bounded Remediation Loops & Circuit Breakers

To prevent infinite ping-pong loops between `developer`, `reviewer`, and `tester`:

1. **Max Iterations Cap (`max_iterations: 3`):**
   - Both `.runtime/review-report.md` and `.runtime/test-report.md` track `iteration` (1 to 3). If unresolved after **3 iterations**, status becomes `ESCALATED` (`escalation_target: human`) and automated handoff halts.
2. **Two-Strike Blocker Rule (`developer`):**
   - If a single `[DEF-*]` or `[CRIT-*]` fails after **2 remediation commits**, or violates `.runtime/plan.md`, `developer` halts and escalates to `planner` or `human`.
3. **Root-Cause Triage (`tester`):**
   - `[CODE_DEFECT]` $\rightarrow$ route back to `developer`.
   - `[INFRA_ERROR]` $\rightarrow$ retry environment once, then escalate to `human` (never route to `developer`).
   - `[SPEC_CONFLICT]` $\rightarrow$ escalate to `analyst` or `planner`.
4. **Scope Freeze on Re-Runs (`iteration >= 2`):**
   - `reviewer` and `tester` focus on previously flagged items and regression invariants; report new critical issues and regressions, but avoid new minor nits or unrelated scope expansion.

---

## PR Handoff Exit Criteria
For the full workflow a task is ready for **PR Handoff** if and only if:
- All `TASK-*` items in `.runtime/plan.md` are committed as atomic green commits on the feature/worktree branch.
- `.runtime/review-report.md` has `status: APPROVED` for the current changes (with applicable coverage passed or an approved waiver; coverage is NOT APPLICABLE when no Python script is added or modified).
- `.runtime/test-report.md` has `status: PASSED` when all applicable checks pass, or `PASSED_WITH_WAIVER` when every unmet requirement is covered by valid waivers; unwaived failures or blocked checks prevent handoff. Created ephemeral containers must be cleaned up.

## Light workflow
Use this path for bounded, low-risk changes with clear requirements and no material change to security, data models, migrations, integrations or user-facing business behavior (for example a documentation correction). If uncertain or impact expands, use the full workflow. Record intent, impact, acceptance criteria, compact plan and relevant checks in `.runtime/plan.md`; inspect affected existing behavior. Full-workflow artifacts and TASK IDs are not required. Review the resulting diff and verification evidence and record a verdict in `.runtime/review-report.md` and actual checks in `.runtime/test-report.md`. For handoff require an approved review of current changes, all applicable checks passed or covered by valid waivers, and no unwaived blockers. Record not-applicable checks and reasons. Commit only when authorized and follow branch policy. The same security, waiver and honest reporting rules apply.

## Review, verification and documentation
Tester may prepare tests before review; final behavioral verification requires an approved review of the current code and tests. Changes to tests after approval require another review of those changes before handoff. Select tests from the acceptance criteria and impact; browser and database tests apply when their behavior is affected. Report failed, skipped and unrun checks separately. Optional user guides and other supplementary documentation may be produced after verification passes; they are not a default PR handoff gate.

## Coverage and waiver
For each addon containing new or modified Python, require at least 80% statement coverage of that addon's production Python source from relevant isolated unit tests, or an approved waiver. Start the denominator with all Python files under that addon, including unimported files. Exclude files under `tests/`, `fixtures/` and `__pycache__/` directories, and other files only when repository configuration or documented file purpose establishes that they are test, fixture, generated or otherwise non-production code; record every exclusion and its evidence. Resolve uncertain classifications before claiming the threshold is met. Report each addon separately. Coverage of changed lines is useful additional evidence but does not replace this whole-addon threshold. Branch coverage is encouraged but is not a separate gate.

Follow `odoo-unit-test`: run `.agents/skills/odoo-unit-test/scripts/run_tests_in_docker.sh --coverage --coverage-min 80 --addon <addon-path>` in its documented runtime. The direct unit runner and Testcontainers unit mode are distinct; do not transfer the latter's status to the former. Compare the actual coverage file list and omissions with the defined denominator, including unimported files. The runner omits `tests` and `__pycache__`; check separately for fixtures or other non-production files outside those paths. If the denominator or required runtime cannot be established, the gate is blocked unless an applicable waiver is approved. Record the tested commit and any uncommitted change identity, command, interpreter/environment, source and file list, exclusions, test counts, coverage, actual result and evidence limitations. If no Python script is added or modified, mark coverage NOT APPLICABLE with the reason; neither a coverage run nor a waiver is required. Still perform other relevant checks.

An Owner may explicitly approve a scoped waiver for a requirement that cannot be met or is not applicable after investigation; a failing test is not automatically grounds for waiver. Record in `.runtime/waiver.md` the requirement, scope, reason, evidence, risk, mitigation, follow-up and due date if applicable, and Owner identity and explicit approval. Pending or expired waivers do not satisfy gates. Review and test reports must cite applicable waivers and retain actual failed, skipped and unrun results; no waiver turns them into passes. Waivers cannot override user instructions, access controls, secret protection, or applicable higher-priority policy. Handoff must state whether gates passed, were waived, or remain blocked.

When required tooling is unavailable, diagnose and record the attempted commands and resulting blocker. Do not represent unrun checks as passed. If Graphify is unavailable, inspect source directly and report that the graph was not updated. If Testcontainers is unavailable, investigate the environment and report affected checks as blocked unless a valid scoped waiver applies.

## Evidence and gate verdicts

Report each check's actual result separately from the gate verdict: **verified pass**, **provisional**, **failed**, **skipped**, or **not run/blocked**. A waiver is a separate Owner decision, not a test result. Preserve failures and unrun checks even when waived. `PASSED` requires verified passes for all applicable checks; `PASSED_WITH_WAIVER` requires valid waivers for every unmet requirement and no unwaived blockers. Otherwise report `FAILED` for actual failures or `ESCALATED` for blocked verification, with the reason and target.

Evidence is independently verified for a particular claim only when a trusted observer outside the addon under test controls the runner and result collection, binds results to the tested code and environment, and establishes that the selected checks actually exercised the claimed behavior. Record the source, identity of the tested changes and environment, commands, scope, result and trust limitations. A CI name, exit code, log text, or test count alone does not establish these properties. Assess the trust of the runner, dependencies, images and execution environment; do not claim independence against hostile code without an appropriate isolation and observation mechanism. The same rule applies to coverage claims. If adequate evidence is unavailable, block the affected gate or use a valid scoped waiver.

The current `odoo-testcontainers` runner documents that successful execution returns `UNKNOWN_ERROR` and does not independently establish a PASS. Preserve that status as provisional; a successful process, logs, test counts or coverage number from it do not by themselves satisfy a gate. Separate independent evidence can support a specific gate without changing the runner's reported status. The direct `odoo-unit-test` runner has its own runtime and evidence limitations; evaluate its results on their own merits rather than assuming either runner's trust properties apply to the other.
