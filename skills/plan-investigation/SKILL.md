---
name: plan-investigation
description: Create a bounded, evidence-driven engineering investigation plan with source-specific tasks, dependencies, stopping conditions, and human approval points. Use when starting or revising multi-system story refinement or technical impact analysis.
---

# Plan Investigation

1. Parse the outcome, constraints, and supplied source identifiers.
2. Create one independently verifiable task per source or concern.
3. Assign each task to the narrowest applicable specialist.
4. Record dependencies, expected evidence, completion criteria, and risk.
5. Parallelize independent reads; keep synthesis and approvals sequential.
6. Add human gates for missing critical context, sensitive access, design trade-offs, and writes.
7. Bound retries to two. Mark persistent gaps blocked rather than looping.

Return task IDs, agents, objectives, dependencies, expected evidence, and status.

