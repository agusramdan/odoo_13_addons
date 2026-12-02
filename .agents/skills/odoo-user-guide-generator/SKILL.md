---
name: odoo-user-guide-generator
description: Generates operational user guides from custom Odoo source code—supporting both per-addon documentation (<addon_root>/docs/user-guides/) and unified repository-wide documentation (<repo_root>/docs/user-guides/) using a flat 1-level directory structure with 4-digit sequence prefixes.
---

# Odoo User Guide Generator

## Objective
Extract functional workflows, access prerequisites, and UI interactions from custom Odoo addons and generate end-user Markdown documentation at two levels:
1. **Per-Addon Scope:** `<addon_root>/docs/user-guides/` (isolated to menus/features introduced or extended by a single addon).
2. **Repository-Wide Scope:** `<repo_root>/docs/user-guides/` (unified across all custom addons in the repository, merging shared Parent Menus and resolving cross-addon menu inheritance).

## Execution Steps

1. **Discover Addons & Parse Manifests**
   - Scan the repository for all valid Odoo addons containing `__manifest__.py`.
   - Read each `__manifest__.py` to identify `depends`, `data` XML files, and `security/ir.model.access.csv`.

2. **Resolve Menu Hierarchy & Cross-Addon Inheritance**
   - Parse all `<menuitem>` definitions across the repository's XML files.
   - Resolve `parent="..."` references (including external IDs from other custom addons in the same repository or standard Odoo core menus).
   - Trace each menu from its top-level Root/Parent Menu down to leaf menus that trigger an `ir.actions.act_window` (or wizard action).
   - Sort menus using their XML `sequence` attribute (defaulting to `10` if omitted).

3. **Apply Flat 1-Level Directory & 4-Digit Naming Rules**
   Apply the exact same layout rules to both target output locations:
   - **Directory Rule (Max 1 Level):** Create exactly one subdirectory per top-level Parent Menu. Do **not** create nested subdirectories for child or grandchild menus.
   - **File Rule (Flattened Leaves):** Place all actionable child and grandchild menus as `.md` files directly inside their corresponding Parent Menu directory.
   - **4-Digit Naming Convention:** Prefix every directory and `.md` file with a zero-padded 4-digit sequence number (`0010_`, `0020_`, `0030_`, incrementing by 10) followed by lowercase `snake_case` derived from the menu's display name:
     - Directory: `<base_docs_path>/<NNNN>_<parent_menu_slug>/`
     - File: `<base_docs_path>/<NNNN>_<parent_menu_slug>/<NNNN>_<leaf_menu_slug>.md`

4. **Generate Dual-Scope Outputs**
   - **Per-Addon Output (`<addon_root>/docs/user-guides/`):**
     - Include only the Parent Menus and leaf menus defined or extended within that specific addon.
     - Assign 4-digit sequence numbers relative to the menus present in that addon.
   - **Repository-Wide Output (`<repo_root>/docs/user-guides/`):**
     - Merge menus from all custom addons under their unified top-level Parent Menus.
     - Recalculate global 4-digit sequence numbers (`0010_`, `0020_`, ...) across all merged child/grandchild files under each Parent Menu based on their effective Odoo menu `sequence`.
     - If multiple addons extend the same form or workflow (via `inherit_id`), consolidate those fields, buttons, and validations into a single cohesive guide for that leaf menu.

5. **Extract Functional Details per Leaf Menu**
   - **Breadcrumb:** Record the full UI path (`Parent > Child > Grandchild`) at the top of the guide.
   - **Access Rights:** Cross-reference the target `res_model` and menu/button `groups` with `security/ir.model.access.csv` and `security/*.xml` to list required business roles.
   - **Form & Fields:** Inspect `<form>`, `<tree>`, and `<search>` views (including inherited views) for visible field labels (`string="..."`), mandatory fields (`required="1"` or `required=True`), and defaults.
   - **Workflow & Actions:** Trace `<field name="state" widget="statusbar"/>` transitions and `<button type="object" ...>` labels to document step-by-step operations.
   - **Validations:** Scan Python models (`models/*.py`, including `_inherit`) for `ValidationError` and `UserError` raises to document business rules and troubleshooting steps.

6. **Write Markdown Documents**
   - Author every `.md` file following the UI-First, jargon-free tone and standard sections defined in the active `ERPManual` soul.
   - Never expose raw variable names, internal endpoints, or credentials.