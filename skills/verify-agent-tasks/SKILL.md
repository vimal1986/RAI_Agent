---
name: verify-agent-tasks
description: Verify specialist-agent task completion, evidence references, scope adherence, and stopping conditions before synthesis. Use after delegated investigation tasks or whenever agent output may be incomplete or unsupported.
---

# Verify Agent Tasks

For every planned task:

1. Confirm the assigned agent returned a terminal status.
2. Match the result to the objective and required output.
3. Verify cited evidence exists, is attributable, and supports the claim.
4. Reject write actions, permission expansion, or conclusions outside scope.
5. Mark the task completed, failed, or blocked with a concrete reason.
6. Send failed retryable tasks to replanning; never silently repair their conclusions.

Return verification status, failed task IDs, evidence gaps, and recommended next action.

