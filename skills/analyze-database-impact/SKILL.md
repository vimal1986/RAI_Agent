---
name: analyze-database-impact
description: Analyze read-only database schemas, constraints, indexes, migrations, and query implications, including safe rollout and rollback. Use when a change may affect persistent data, query behavior, or migration safety.
---

# Analyze Database Impact

1. Confirm the connection and schema are allowlisted and read-only.
2. Prefer catalogs and metadata; request human approval before sensitive sample data or production plans.
3. Inspect tables, columns, types, constraints, indexes, relationships, and migration history.
4. Identify compatibility, locking, performance, backfill, idempotency, and retention risks.
5. Propose expand-migrate-contract sequencing and an explicit rollback.
6. Never execute DDL, DML, or unrestricted SQL.

Return confirmed objects, proposed changes, rollout, rollback, tests, risks, and evidence IDs.

