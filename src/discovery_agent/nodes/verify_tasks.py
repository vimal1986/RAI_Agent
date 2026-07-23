from typing import Literal

from .base import WorkflowState, read_record, write_record


class VerifyTasksNode:
    """Verify task terminal states and expose incomplete task IDs."""

    async def __call__(self, state: WorkflowState) -> WorkflowState:
        record = read_record(state)
        incomplete = [
            task
            for task in record.plan
            if task.agent not in {"architecture-designer", "validator"}
            and task.status not in {"completed", "blocked"}
        ]
        record.findings["task_verification"] = {
            "passed": not incomplete,
            "incomplete_task_ids": [task.task_id for task in incomplete],
            "checked_tasks": len(record.plan),
        }
        return write_record(record)


async def route_after_verification(state: WorkflowState) -> Literal["replan", "continue"]:
    record = read_record(state)
    passed = bool(record.findings.get("task_verification", {}).get("passed"))
    return "continue" if passed or record.replan_count >= 2 else "replan"

