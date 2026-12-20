---
iteration: 1
status: APPROVED
---
Implementer review: claim must be a nonempty string in azp_ids; empty list rejects present claim, allow_missing_azp still applies only to missing claim. Legacy scalar remains stored and is not used for validation; UI hides it. Client ID comparison unchanged. No migration by explicit owner decision. Unit tests passed; native Odoo verification pending. Review is not independent.
