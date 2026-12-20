# Cleanup verification waiver

- Requirement: verified cleanup of ephemeral Testcontainers resources after the affected integration attempts.
- Scope: cleanup verification for runs a8ed78949e0741acba1ec6685f60062e, 0a33fd86ca7247d7beb8b6704ab30f23, and 69611eedb14e4cee9a3847f4e1f45b03.
- Reason: runner reported cleanup NOT_VERIFIED after uncertain provisioning; owner explicitly requested this not block progress in conversation ("Pembersih Han kontainer bisa diabaikan tidak perlu jadi blocker").
- Evidence: Docker inspection showed no remaining containers or networks carrying the managed-by=odoo-testcontainers label; labels cannot prove complete ownership or cleanup. Subsequent run ec736723dabe4fc2a09b36409704b61f separately reported cleanup PASS.
- Risk: unobserved resources may remain and consume resources. Mitigation: inspect Docker resources as appropriate; do not remove resources based on labels alone. Follow-up: investigate any resources subsequently identified as belonging to the runs; due date not specified.
- Decision: owner approved cleanup not being a blocker in this conversation. This waiver does not establish a test result or waive behavioral verification.
