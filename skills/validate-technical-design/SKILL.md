---
name: validate-technical-design
description: Validate an engineering technical design for evidence coverage, compatibility, security, testability, operability, rollout safety, and implementation readiness. Use before human approval, publication, or controlled write-back.
---

# Validate Technical Design

1. Check story presence and acceptance-criteria testability.
2. Confirm all investigation tasks are completed or explicitly blocked.
3. Verify design claims against evidence IDs and expose unsupported claims.
4. Review API compatibility, data migration reversibility, event idempotency, access control, secrets, and prompt-injection boundaries.
5. Check observability, failure handling, tests, deployment, and rollback.
6. Run only allowlisted sandbox checks through centralized tools.
7. Return a score, per-check results, issues, and recommendations.
8. Require human approval when gaps remain or publication/write-back is requested.

