---
name: odoo-sdlc
description: Use for Feature, Refactor, or Legacy Migration Task lifecycles. Enforces a six-stage, owner-led, artifact-driven workflow in `.runtime/` through an open PR, complete with TDD (>= 80% coverage), atomic green commits, and anti-loop circuit breakers.
---

# Odoo SDLC Workflow

This standard governs the Feature/Task lifecycle and multi-agent coordination from discovery through an open Pull Request (PR). It ends at **PR handoff** (and optional `erpmanual` documentation), not PR merge, release, or production deployment. Follow applicable repository Git/PR branch protection rules and CI/CD pipelines separately.

## Lifecycle Stages & Agent Mapping

A task follows **six ordered stages** (with Stage 0 conditional on brownfield/legacy code):

| Stage | Lifecycle Phase | Assigned Agent | Primary Input(s) | Mandatory Output Artifact(s) in `.runtime/` |
| :--- | :--- | :--- | :--- | :--- |
| **0** *(Conditional)* | **Discovery / Reverse Engineering** | `tracer` | Target legacy module/repo, Graphify graph | `as-is-architecture.md`, `business-rules-extracted.md` |
| **1** | **Analysis** | `analyst` | User prompt or `intent.md` (+ Stage 0 outputs if brownfield) | `intent.md`, `spec.md`, `acceptance-criteria.md` |
| **2** | **Planning & Design** | `planner` | `spec.md`, `acceptance-criteria.md` (+ `as-is-architecture.md`) | `plan.md` |
| **3** | **Development (TDD)** | `developer` | `plan.md`, `spec.md`, `acceptance-criteria.md` (+ feedback reports) | Production code + unit tests ($\ge 80\%$ cov), atomic green commits, `dev-notes.md` |
| **4** | **Static & Security Review** | `reviewer` | `git diff`, `dev-notes.md`, `plan.md`, `spec.md` | `review-report.md` (`APPROVED` / `CHANGES_REQUESTED`) |
| **5** | **Behavioral Verification** | `tester` | `acceptance-criteria.md`, `review-report.md` (`APPROVED`), `odoo-testcontainer` | `test-report.md` (`PASSED` / `FAILED`) |

> **Stage 0 Rule:** Skip Stage 0 (`tracer`) **only** for pure greenfield features starting from `.runtime/intent.md`. For legacy modifications, refactors, or Odoo version migrations, Stage 0 is mandatory before Stage 1 (`analyst`).

---

## Governance & Stage Gate Rules

1. **No Stage Skipping or Reordering:**
   - Do not skip, reorder, or merge stages.
   - `planner` cannot start without `.runtime/spec.md` and `.runtime/acceptance-criteria.md`.
   - `developer` cannot write production code without `.runtime/plan.md`.
   - `tester` cannot run E2E verification until `.runtime/review-report.md` has `status: APPROVED`.
2. **Owner Authority:**
   - The human **Owner** approves `.runtime/intent.md`, `.runtime/spec.md`, `.runtime/acceptance-criteria.md`, and any coverage/process exceptions documented in `.runtime/waiver.md`.
3. **Engineering Standards (Stage 3–5):**
   - **TDD & Coverage:** `developer` must follow `Red -> Green -> Refactor -> Commit` with **$\ge 80\%$ unit test coverage** and an **atomic Git commit on every green milestone** (`feat(...)` or `fix(...)`) on a non-`main`/`master` branch.
   - **Testcontainers E2E:** `tester` must verify all `AC-*` scenarios in isolated containers using the `odoo-testcontainer` skill.
   - **Clean Git Working Tree:** Never commit `.runtime/` scratch artifacts into production PR branches unless explicitly required by repository policy.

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
   - `reviewer` and `tester` may only verify previously flagged items and regression invariants—no new minor nits or scope expansion.

---

## PR Handoff Exit Criteria
A task is ready for **PR Handoff** if and only if:
- All `TASK-*` items in `.runtime/plan.md` are committed as atomic green commits on the feature/worktree branch.
- `.runtime/review-report.md` has `status: APPROVED` (with $\ge 80\%$ coverage or signed `.runtime/waiver.md`).
- `.runtime/test-report.md` has `status: PASSED` (all `AC-*` verified and ephemeral Testcontainers cleaned up).
