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
   - Always consult and follow applicable `SKILL.md` files in `.agents/skills/` (including `odoo-sdlc` and `odoo-testcontainers` where applicable; `odoo-user-guide-generator` is optional).

---

## 2. Six-Stage SDLC Workflow (`odoo-sdlc`)
Follow `.agents/skills/odoo-sdlc/SKILL.md`. For full workflows follow the stage gates; use the light workflow defined in the skill when eligible. Source read-only roles may write their assigned `.runtime/` artifacts. One agent may perform multiple roles sequentially when delegation is unavailable or not requested. When invoked as a specific role (via VS Code agent picker or Codex prompt), strictly obey that role's persona file in `.github/agents/<role>.agent.md`:

| Stage | Role | Persona File | Primary Inputs | Mandatory Outputs (`.runtime/`) |
| :--- | :--- | :--- | :--- | :--- |
| **0** *(Conditional)* | **Tracer** *(source read-only)* | `.github/agents/tracer.agent.md` | Legacy module/repo, Graphify | `as-is-architecture.md`, `business-rules-extracted.md` |
| **1** | **Analyst** *(source read-only)* | `.github/agents/analyst.agent.md` | User prompt or `intent.md` (+ Stage 0 outputs) | `intent.md`, `spec.md`, `acceptance-criteria.md` |
| **2** | **Planner** *(source read-only)* | `.github/agents/planner.agent.md` | `spec.md`, `acceptance-criteria.md` (+ `as-is-architecture.md`) | `plan.md` |
| **3** | **Developer** *(Read-Write)* | `.github/agents/developer.agent.md` | `plan.md`, `spec.md`, `acceptance-criteria.md`, feedback reports | Code + unit tests ($\ge 80\%$ cov), atomic green commits, `dev-notes.md` |
| **4** | **Reviewer** *(source read-only)* | `.github/agents/reviewer.agent.md` | `git diff`, `dev-notes.md`, `plan.md`, `spec.md` | `review-report.md` (`APPROVED` / `CHANGES_REQUESTED`) |
| **5** | **Tester** *(Test Suite Only)* | `.github/agents/tester.agent.md` | `acceptance-criteria.md`, `review-report.md`, `odoo-testcontainers` | `test-report.md` (`PASSED` / `PASSED_WITH_WAIVER` / `FAILED` / `ESCALATED`) |
| **6** *(Optional, post-pass)* | **ERPManual** *(Docs Only)* | `.github/agents/erpmanual.agent.md` | Passing module + `odoo-user-guide-generator` | Optional end-user guide under `docs/user-guides/` |

> **Stage 0 Rule:** For full workflows run `tracer` before `analyst` when modifying legacy modules; skip Stage 0 for greenfield work. Light workflows follow the skill's impact assessment instead.

---

## 3. Execution & Verification Standards
- **Test-Driven Development (TDD):** `developer` must follow `Red -> Green -> Refactor -> Commit` for every `TASK-*` in `.runtime/plan.md` and every defect `[DEF-*]` / review finding `[CRIT-*]` / `[MAJ-*]`.
- **Mandatory $\ge 80\%$ Unit Test Coverage:** Each affected addon with new or modified Python must achieve **at least 80% statement coverage** across addon Python source using its isolated unit tests, excluding tests and fixtures, or an approved waiver. Follow `odoo-unit-test` and run `.agents/skills/odoo-unit-test/scripts/run_tests_in_docker.sh --coverage --coverage-min 80 --addon <addon-path>` in its documented runtime. Record interpreter, exact scope, omitted files, test counts, command and results. Branch coverage is encouraged but not a separate gate. If no Python script is added or modified, mark coverage NOT APPLICABLE with the reason; no coverage run or waiver is required. Other relevant checks still apply.
- **Commit Every Green:** Create an atomic Conventional Commit immediately after each green task or fix (`feat(<scope>): TASK-001 ...` or `fix(<scope>): DEF-001 ...`).
- **Isolated E2E Verification:** Select unit, integration, DB and browser tests based on acceptance criteria and impact; record rationale for omitted types. Run applicable integration, DB and browser checks with `.agents/skills/odoo-testcontainers/SKILL.md` in isolated containers and clean up resources created by the run. If unavailable, diagnose and report blocked checks; never claim unrun checks passed.

---

## 4. Anti-Loop Circuit Breakers
To prevent infinite remediation cycles across `.runtime/dev-notes.md`, `.runtime/review-report.md`, and `.runtime/test-report.md`:
1. **Max Iterations (`max_iterations: 3`):** Track `iteration` in YAML frontmatter. If unresolved at iteration 3, set `status: ESCALATED` (`escalation_target: human`) and halt.
2. **Two-Strike Blocker (`developer`):** If a single `[DEF-*]` or `[CRIT-*]` fails after 2 fix commits or conflicts with `.runtime/plan.md`, halt and escalate to `planner` or `human`.
3. **Root-Cause Triage (`tester`):** Route `[CODE_DEFECT]` to `developer`, `[INFRA_ERROR]` to `human` (after 1 infra retry), and `[SPEC_CONFLICT]` to `analyst` or `planner`.
4. **Scope Freeze (`iteration >= 2`):** On re-reviews and re-tests, focus on previously open findings and regression invariants; report newly discovered critical issues and regressions, but avoid new minor nits or unrelated scope.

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
- After modifying code, run `graphify update .` when Graphify is available. If the graph or command is unavailable, inspect the repository directly and report that the graph was not updated.
- A committed graphify-out/graph.json is rewritten whole on every build, so a large diff to it in a pull request is expected. Do not flag it as churn or suggest skipping the graph rebuild or its hooks.

Optional user guides and other supplementary documentation are produced after verification passes when requested or useful. They are not a PR handoff gate by default. If the optional generator skill is unavailable, report it and use the ERPManual persona and source evidence as appropriate.
