# AGENTS.md — Repository Engineering & Multi-Agent Governance

This file defines mandatory workspace rules, SDLC workflow gates, and multi-agent coordination contracts for **OpenAI Codex CLI**, **VS Code Custom Agents**, and **Hermes Agent**.

---

## 1. Core Repository & Safety Rules (All Agents)
1. **Branch Protection:** Never commit directly to `main` or `master`. All implementation work must run on a dedicated feature/task branch or isolated Git worktree.
2. **Runtime State Isolation (`.runtime/`):**
   - All dynamic planning, specifications, review logs, and test reports live inside `.runtime/`.
   - **Never commit `.runtime/` scratch artifacts** to production PR branches unless explicitly instructed by the repository Owner.
3. **Security & Odoo Coding Standards:**
   - Enforce access controls (`ir.model.access.csv` and record rules), parameterized queries, and transaction safety (`self.env.cr.savepoint()`).
   - Never hardcode credentials, tokens, or environment-specific URLs.
   - Always sanitize sensitive HTTP headers, authorization tokens, and secrets before persisting exception tracebacks or logs.
4. **Domain Skills (`.agents/skills/`):**
   - Always consult and follow applicable `SKILL.md` files in `.agents/skills/` (including `odoo-sdlc`, `odoo-testcontainer`, and `odoo-user-guide-generator`).

---

## 2. Six-Stage SDLC Workflow (`odoo-sdlc`)
Follow `.agents/skills/odoo-sdlc/SKILL.md`. Do not skip or reorder stages. When invoked as a specific role (via VS Code agent picker or Codex prompt), strictly obey that role's persona file in `.github/agents/<role>.agent.md`:

| Stage | Role | Persona File | Primary Inputs | Mandatory Outputs (`.runtime/`) |
| :--- | :--- | :--- | :--- | :--- |
| **0** *(Conditional)* | **Tracer** *(Read-Only)* | `.github/agents/tracer.agent.md` | Legacy module/repo, Graphify | `as-is-architecture.md`, `business-rules-extracted.md` |
| **1** | **Analyst** *(Read-Only)* | `.github/agents/analyst.agent.md` | User prompt or `intent.md` (+ Stage 0 outputs) | `intent.md`, `spec.md`, `acceptance-criteria.md` |
| **2** | **Planner** *(Read-Only)* | `.github/agents/planner.agent.md` | `spec.md`, `acceptance-criteria.md` (+ `as-is-architecture.md`) | `plan.md` |
| **3** | **Developer** *(Read-Write)* | `.github/agents/developer.agent.md` | `plan.md`, `spec.md`, `acceptance-criteria.md`, feedback reports | Code + unit tests ($\ge 80\%$ cov), atomic green commits, `dev-notes.md` |
| **4** | **Reviewer** *(Read-Only)* | `.github/agents/reviewer.agent.md` | `git diff`, `dev-notes.md`, `plan.md`, `spec.md` | `review-report.md` (`APPROVED` / `CHANGES_REQUESTED`) |
| **5** | **Tester** *(Test Suite Only)* | `.github/agents/tester.agent.md` | `acceptance-criteria.md`, `review-report.md`, `odoo-testcontainer` | `test-report.md` (`PASSED` / `FAILED`) |
| **6** *(Post-Pass)* | **ERPManual** *(Docs Only)* | `.agents/SOUL.erpmanual.md` | Passing module + `odoo-user-guide-generator` | 4-digit end-user guide under `docs/user-guides/` |

> **Stage 0 Rule:** Run `tracer` before `analyst` whenever modifying or migrating existing/legacy modules. Skip Stage 0 only for pure greenfield features starting from `.runtime/intent.md`.

---

## 3. Execution & Verification Standards
- **Test-Driven Development (TDD):** `developer` must follow `Red -> Green -> Refactor -> Commit` for every `TASK-*` in `.runtime/plan.md` and every defect `[DEF-*]` / review finding `[CRIT-*]` / `[MAJ-*]`.
- **Mandatory $\ge 80\%$ Unit Test Coverage:** New or modified Python modules must achieve **at least 80% unit test coverage** (`pytest --cov=<module> --cov-report=term-missing --cov-fail-under=80`) unless a signed exception exists in `.runtime/waiver.md`.
- **Commit Every Green:** Create an atomic Conventional Commit immediately after each green task or fix (`feat(<scope>): TASK-001 ...` or `fix(<scope>): DEF-001 ...`).
- **Isolated E2E Verification:** `tester` must run integration, DB, and browser E2E checks using **Testcontainers** and `.agents/skills/odoo-testcontainer/SKILL.md`, and clean up all ephemeral containers afterward.

---

## 4. Anti-Loop Circuit Breakers
To prevent infinite remediation cycles across `.runtime/dev-notes.md`, `.runtime/review-report.md`, and `.runtime/test-report.md`:
1. **Max Iterations (`max_iterations: 3`):** Track `iteration` in YAML frontmatter. If unresolved at iteration 3, set `status: ESCALATED` (`escalation_target: human`) and halt.
2. **Two-Strike Blocker (`developer`):** If a single `[DEF-*]` or `[CRIT-*]` fails after 2 fix commits or conflicts with `.runtime/plan.md`, halt and escalate to `planner` or `human`.
3. **Root-Cause Triage (`tester`):** Route `[CODE_DEFECT]` to `developer`, `[INFRA_ERROR]` to `human` (after 1 infra retry), and `[SPEC_CONFLICT]` to `analyst` or `planner`.
4. **Scope Freeze (`iteration >= 2`):** On re-reviews and re-tests, verify only previously open findings and regression invariants—do not introduce new minor nits or expand scope.

---

## 5. Codex CLI Quick Invocation Pattern
When running **OpenAI Codex CLI** in a single-role session, start the prompt by binding the target role file:
- `codex "Adopt .github/agents/tracer.agent.md and inspect <module> into .runtime/"`
- `codex "Adopt .github/agents/analyst.agent.md and generate spec.md and acceptance-criteria.md in .runtime/"`
- `codex "Adopt .github/agents/planner.agent.md and generate .runtime/plan.md"`
- `codex "Adopt .github/agents/developer.agent.md and execute .runtime/plan.md"`
- `codex "Adopt .github/agents/reviewer.agent.md and audit current branch into .runtime/review-report.md"`
- `codex "Adopt .github/agents/tester.agent.md and verify .runtime/acceptance-criteria.md into .runtime/test-report.md"`

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

When the user types `/graphify`, use the installed graphify skill or instructions before doing anything else.

Rules:
- When graphify-out/graph.json exists, run `graphify query "<question>"` before your first grep, search or source-file read for a codebase question, and put this rule in every subagent prompt that explores code. Read raw files only for lines the graph or an earlier read already located. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. When the answer is under a Markdown heading, `graphify section "<heading>"` prints that section's text, so the .md need not be opened. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- Dirty graphify-out/ files are expected after hooks or incremental updates; dirty graph files are not a reason to skip graphify. Only skip graphify if the task is about stale or incorrect graph output, or the user explicitly says not to use it.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.
