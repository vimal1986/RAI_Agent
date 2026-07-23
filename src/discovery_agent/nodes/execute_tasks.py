from ..agents import SubagentPool
from ..tools import CentralToolRegistry
from .base import WorkflowState, read_record, write_record


class ExecuteTasksNode:
    """Execute pending investigation tasks with role-specific subagents."""

    def __init__(self, subagents: SubagentPool, tools: CentralToolRegistry):
        self.subagents = subagents
        self.tools = tools

    async def __call__(self, state: WorkflowState) -> WorkflowState:
        record = read_record(state)
        for task in record.plan:
            if task.status != "pending" or task.agent in {"architecture-designer", "validator"}:
                continue
            task.status = "running"
            task.attempts += 1
            source = task.task_id.split("-", 1)[0]
            matching = [
                item
                for item in record.evidence
                if item.source_type == source
                and str(item.metadata.get("identifier", "")) in task.objective
            ]
            task.evidence_ids = [item.evidence_id for item in matching]
            context = "\n".join(
                f"[{item.evidence_id}] {item.status}: {item.excerpt}" for item in matching
            ) or "No evidence was returned for this task."
            try:
                if record.provider == "demo":
                    if matching and any(item.status != "unknown" for item in matching):
                        task.result = f"Evidence reviewed: {context}"
                        task.status = "completed"
                    else:
                        task.result = "The source could not be verified; additional input is required."
                        task.status = "failed"
                else:
                    task.result = await self.subagents.run(
                        record.provider, task.agent, task.objective, context
                    )
                    task.status = "completed" if matching else "failed"
            except Exception as exc:
                task.status = "failed"
                task.result = f"Subagent failed: {exc}"
        record.sandbox_audit = list(self.tools.audit)
        return write_record(record)

