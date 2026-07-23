from .base import WorkflowState, read_record, write_record


class ReplanNode:
    """Revise only failed tasks and enforce the bounded retry policy."""

    async def __call__(self, state: WorkflowState) -> WorkflowState:
        record = read_record(state)
        record.replan_count += 1
        changed: list[str] = []
        for task in record.plan:
            if task.status != "failed":
                continue
            if task.attempts < 2:
                task.status = "pending"
                task.objective += " Retry with explicit unknown/conflict reporting."
            else:
                task.status = "blocked"
                task.result = (task.result or "") + " Blocked after bounded retries."
            changed.append(task.task_id)
        record.findings.setdefault("plan_history", []).append(
            {
                "revision": record.replan_count,
                "reason": "Verifier or validator found incomplete evidence or quality gaps",
                "changed_tasks": changed,
            }
        )
        return write_record(record)

