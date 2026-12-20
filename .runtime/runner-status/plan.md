# Runner status change

Owner requested the proposed distinction in conversation: UNVERIFIED for completed but unverified runs; UNKNOWN_ERROR for ambiguous failures; PASS only with verified evidence. Treat this as approval of this scope. Keep exit code 1 and JUnit failure for UNVERIFIED so gates cannot mistake it for PASS. Preserve untrusted logs policy, failure categories, timeout, cleanup and independent evidence requirements. Cover native, unit and Selenium modes, safe reports, docs and consumers. TDD: add failing checks, implement, run focused and full runner unit suites, review and report. This work is separate from the existing AZP change.

Verification: 108 runner unit tests passed; red regression demonstrated; live Odoo session 00714af31ad943c981ffb0748387544c returned UNVERIFIED, cleanup PASS, exit 1 as designed. Commit attempt failed because Git author identity is not configured; runner changes are staged. Graphify unavailable.
