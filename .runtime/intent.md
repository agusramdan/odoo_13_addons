# Intent: Feature Authorized Party
Author: Agus Muhammad Ramdan
Date: 2026-12-05
Status: draft

## Problem
Authorized Party dalam bentuk string. ingin dibuat seperti Audience dengan list.

## Proposed Outcome

Penambahan One2many untuk daftar Autorized Party (allow_list).

## Affected Users & Systems
- **Users:** Admin
- **Systems:** Resource

## Constraints
- Kompatibel dengan Odoo 13.0 Community tanpa menambah dependensi Python eksternal baru.
- Agent menulis document directory .runtime
- Perubahan production source hanya berdapak pada amr_resource saja.

## Out of Scope
- Pembatasan enforcement melalui RPC/ORM langsung

## Open Questions
- Hal-hal yang masih berupa asumsi atau perlu dikonfirmasi sebelum masuk ke tahap desain.
