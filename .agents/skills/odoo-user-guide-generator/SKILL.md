---
name: odoo-user-guide-generator
description: Create or update evidence-based operational guides for a requested Odoo feature, addon, or repository, preserving existing documentation and reporting unverified behavior.
---

# Odoo User Guide Generator

Produce clear, source-grounded user documentation for the requested Odoo scope. Use the ERPManual persona at `.github/agents/erpmanual.agent.md` for audience and structure. In an SDLC task, supplementary user guides are optional and follow successful verification; standalone documentation requests may be handled directly. Do not treat a guide as a default PR handoff gate.

## Scope and existing documentation

- Follow the user's stated feature, addon, repository, language and output location. If scope is unspecified, infer the smallest useful scope from the task; do not generate repository-wide and per-addon guides together unless requested.
- Inventory relevant existing guides, links, local changes and output conventions before writing. Prefer updating an appropriate existing guide, including existing `docs/user.md` files, rather than duplicating it. Preserve manual content, local changes and unrelated documentation; do not blindly overwrite or delete files.
- For a new guide, use the established project layout. If no convention exists, use `docs/user-guides/` under the selected addon or repository. A flat directory per top-level menu and four-digit prefixes may be used where already established or explicitly requested; they are not mandatory for existing guides.
- Preserve existing names and numbers where possible. For new files choose stable, unique names and break collisions deterministically using the menu's addon and external ID. Do not renumber existing files solely to reflect menu order. If a rename is necessary, inspect and update affected local links within the authorized scope and report unresolved references.

## Gather and qualify evidence

1. Inspect the selected addon's manifest, declared data and dependencies, relevant menus, actions, views, model methods, security groups, ACLs and record rules. Follow local dependencies and view inheritance where necessary. Do not treat an XML file as loaded merely because it exists.
2. Trace menu parent and action references, including other action types and wizards when relevant. Inspect inherited views, `groups`, `attrs`, state, field values, context and action methods. Trace validation exceptions to the operation and conditions that can actually trigger them.
3. Distinguish source evidence from configuration-dependent behavior and UI-verified behavior. Cite relevant source paths and record unresolved assumptions in a task report or review notes, without burdening end users with internal implementation details. Check effective groups, record rules, installed modules, translations and runtime configuration when available; static declarations alone do not prove effective access or visibility.
4. If Odoo core, dependent addons, translations, effective views or runtime data are unavailable, explicitly report the affected labels, access, navigation or behavior as unverified. Do not invent a breadcrumb, user role, operation or validation. UI verification is useful when available and relevant; report whether it was performed and in which context. Do not imply it happened based solely on source inspection.

## Write and validate

Use the requested language; if none is specified, follow the existing guide's language or the user's language. Preserve verified UI labels as displayed. When only source labels are available, identify their verification limitation in the report. Describe the feature, prerequisites and access, navigation, relevant fields, conditional actions and troubleshooting as supported by evidence. Omit irrelevant sections rather than fabricate content. Do not expose credentials, tokens, sensitive fixtures or internal endpoints.

Review each changed guide against the evidence and scope. Check local Markdown links and anchors affected by changes, identify unresolved external or dynamic references, and report created or updated files, verification performed and remaining uncertainties. Never claim an unavailable runtime or UI check passed.
