---
name: replan-investigation
description: Revise an engineering investigation plan after failed tasks, missing evidence, conflicts, validator findings, or human feedback. Use when verification fails or the current plan cannot satisfy completion criteria.
---

# Replan Investigation

1. Preserve completed tasks and their evidence.
2. Identify the exact failed assumption, missing source, conflict, or validation gap.
3. Revise only affected objectives, dependencies, tools, or agent assignments.
4. Add a human clarification or authorization gate when automation cannot resolve the gap.
5. Retry each task at most twice.
6. Mark persistent gaps blocked and propagate them into risks and report confidence.

Append a plan-history entry containing revision, reason, changed tasks, and expected resolution.

