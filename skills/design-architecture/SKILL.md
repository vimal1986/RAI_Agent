---
name: design-architecture
description: Synthesize normalized engineering evidence into current-state and target-state architecture, alternatives, trade-offs, and an implementation-ready recommendation. Use after source investigation or when revising a technical design.
---

# Design Architecture

1. Consume normalized findings and evidence IDs, not unbounded raw connector output.
2. Describe current behavior and unknowns before proposing changes.
3. Produce at least one viable approach; compare alternatives when trade-offs are material.
4. Address API, database, event, infrastructure, configuration, security, observability, testing, rollout, and rollback.
5. Prefer backward-compatible, reversible, observable changes.
6. Label every material claim confirmed, supported, inferred, or unknown.
7. Pause for human selection when options differ materially in cost, risk, or behavior.

Return the recommendation, alternatives, detailed impacts, delivery sequence, estimate range, and approval points.

