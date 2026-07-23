from ..models import PlannedTask
from .base import WorkflowState, read_record, write_record


class CreatePlanNode:
    """Create source-specific tasks without performing investigation."""

    async def __call__(self, state: WorkflowState) -> WorkflowState:
        record = read_record(state)
        if record.plan and record.approval_response:
            return write_record(record)

        tasks = [
            PlannedTask(
                task_id="requirements",
                title="Validate the refined requirement",
                agent="requirement-analyst",
                objective="Check story scope and acceptance-criteria testability.",
                status="completed",
                result="Draft story created and ready for evidence-driven validation.",
            )
        ]
        source_tasks = (
            ("jira", "jira-investigator", record.sources.jira_keys),
            ("confluence", "confluence-researcher", record.sources.confluence_pages),
            ("github", "github-impact-analyst", record.sources.repositories),
            ("database", "database-impact-analyst", record.sources.database_connections),
        )
        for source, agent, identifiers in source_tasks:
            for index, identifier in enumerate(identifiers, start=1):
                tasks.append(
                    PlannedTask(
                        task_id=f"{source}-{index}",
                        title=f"Investigate {source}: {identifier}",
                        agent=agent,  # type: ignore[arg-type]
                        objective=f"Collect and analyze authorized {source} evidence for {identifier}.",
                    )
                )
        tasks.extend(
            [
                PlannedTask(
                    task_id="architecture",
                    title="Synthesize the technical design",
                    agent="architecture-designer",
                    objective="Create an evidence-backed, implementation-ready technical design.",
                ),
                PlannedTask(
                    task_id="validation",
                    title="Validate the plan, evidence, design, and sandbox checks",
                    agent="validator",
                    objective="Challenge unsupported claims and verify implementation readiness.",
                ),
            ]
        )
        record.plan = tasks
        record.findings["plan_history"] = [
            {"revision": 0, "reason": "Initial source-specific investigation plan"}
        ]
        return write_record(record)

