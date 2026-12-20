# Acceptance criteria

- A trust administrator can add, edit, and remove authorized-party values on the issuer form in draft; values are linked to that issuer.
- The form displays the list alongside Audiences and prevents edits outside draft; backend operations enforce the same restriction.
- Values are nonempty and exact; duplicates for the same issuer are rejected, matching the audience model.
- Other users cannot manage the new records without authorization.
- Existing scalar azp and token validation behavior remain unchanged; newly entered values do not yet govern token acceptance.
- Verify form/ORM/access behavior and document any checks blocked by the runtime.

Owner approval: pending.

Owner approval: user stated "ok lanjutkan" in this conversation after reviewing this draft.
