from ..connectors import FixtureConnectors
from ..models import Evidence
from .base import WorkflowState, read_record, write_record


class CollectEvidenceNode:
    """Collect and normalize source evidence; do not analyze it."""

    def __init__(self, connectors: FixtureConnectors):
        self.connectors = connectors

    async def __call__(self, state: WorkflowState) -> WorkflowState:
        record = read_record(state)
        evidence, findings = self.connectors.investigate(record.sources)
        if clarification := record.findings.get("human_clarification"):
            evidence.append(
                Evidence(
                    source_type="user",
                    source_uri=f"thread://{record.thread_id}/clarification",
                    title="Human clarification",
                    excerpt=str(clarification),
                )
            )
        record.evidence = evidence
        record.findings.update(findings)
        return write_record(record)

