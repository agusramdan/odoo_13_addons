# Specification: Authorized Parties form

- Add azp_ids One2many to oidc.issuer.register with a child model containing issuer_id and a required value.
- Provide an Authorized Parties tab with an editable list of values, following Audiences; restrict access to trust administrators and allow edits only in draft, including direct ORM operations.
- Follow the audience pattern for exact nonempty values and uniqueness per issuer.
- Preserve the existing scalar azp and token validation until a separate decision specifies their replacement and migration. The new list is configuration storage only; it does not affect token acceptance in this scope.
- Do not infer that an empty list changes allow_missing_azp or access policy.

Owner approval: pending.

Owner approval: user stated "ok lanjutkan" in this conversation after reviewing this draft.
