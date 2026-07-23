from ..agents import SubagentPool
from ..llm import extract_json
from ..models import AnalysisStatus
from .base import WorkflowState, read_record, write_record


class SynthesizeNode:
    """Synthesize normalized evidence into a technical design."""

    def __init__(self, subagents: SubagentPool):
        self.subagents = subagents

    async def __call__(self, state: WorkflowState) -> WorkflowState:
        record = read_record(state)
        evidence_text = "\n".join(
            f"[{item.evidence_id}] {item.status.upper()} {item.title}: {item.excerpt}"
            for item in record.evidence
        ) or "No source-system evidence was available."
        if record.provider == "demo":
            record.findings["design"] = {
                "current_state": "Unknown until repository and system evidence is connected.",
                "repository_impact": [
                    "Possible application and test changes; verify with source access."
                ],
                "recommended_design": (
                    "Use an incremental, backward-compatible change behind a feature flag."
                ),
                "api_changes": "To be confirmed from API specifications and repository evidence.",
                "database_changes": "No database change is confirmed.",
                "event_changes": "No event-contract change is confirmed.",
                "infrastructure_changes": (
                    "Add only the telemetry and configuration required by the approved design."
                ),
                "security": ["Preserve least privilege", "Threat-model new trust boundaries"],
                "testing": ["Unit tests", "Contract tests", "Integration tests", "Rollback test"],
                "delivery": ["Validate scope", "Implement behind a flag", "Test", "Canary", "Roll out"],
                "estimate": "3–8 engineer-days after evidence and scope validation",
                "risks": ["Source evidence is incomplete", "Estimate confidence is low"],
                "assumptions": ["Existing contracts remain backward compatible"],
                "open_questions": record.story.open_questions if record.story else [],
            }
        else:
            response = await self.subagents.run(
                record.provider,
                "architecture-designer",
                "Create an implementation design as JSON with keys current_state, repository_impact, "
                "recommended_design, api_changes, database_changes, event_changes, "
                "infrastructure_changes, security, testing, delivery, estimate, risks, assumptions, "
                "open_questions. Cite evidence IDs inside claims. Unknowns must remain explicit.",
                f"Story:\n{record.story.model_dump_json(indent=2) if record.story else '{}'}\n\n"
                f"Evidence:\n{evidence_text}",
            )
            record.findings["design"] = extract_json(response)

        architecture_task = next(
            (task for task in record.plan if task.agent == "architecture-designer"), None
        )
        if architecture_task:
            architecture_task.status = "completed"
            architecture_task.attempts += 1
            architecture_task.evidence_ids = [item.evidence_id for item in record.evidence]
            architecture_task.result = "Technical design synthesized from normalized evidence."
        record.status = AnalysisStatus.RUNNING
        record.pending_prompt = None
        return write_record(record)

