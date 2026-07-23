from typing import Literal

from ..llm import LLMGateway, extract_json
from ..models import AnalysisStatus, Story
from .base import SUPERVISOR_PROMPT, WorkflowState, read_record, write_record


class RefineStoryNode:
    """Convert the request into a story and decide whether clarification is required."""

    def __init__(self, llm: LLMGateway):
        self.llm = llm

    async def __call__(self, state: WorkflowState) -> WorkflowState:
        record = read_record(state)
        if record.provider == "demo":
            title = record.request.strip().split(".")[0][:100]
            record.story = Story(
                title=title,
                story=(
                    f"As an engineering stakeholder, I want {record.request.strip()} so that the "
                    "requested business outcome can be delivered safely."
                ),
                business_goal="Deliver the requested capability with traceable engineering impact.",
                acceptance_criteria=[
                    "Given the approved scope, when the change is delivered, then the requested behavior is available.",
                    "Given existing consumers, when the change is released, then backward compatibility is verified.",
                    "Given operational failure, when rollback is initiated, then the previous behavior can be restored.",
                ],
                scope=["Refine behavior", "Analyze implementation impact", "Define verification"],
                exclusions=["Unapproved production writes"],
                open_questions=[],
            )
        else:
            response = await self.llm.ask(
                record.provider,
                SUPERVISOR_PROMPT,
                "Convert this request into JSON with keys title, story, business_goal, "
                "acceptance_criteria, scope, exclusions, open_questions. Acceptance criteria must "
                f"be testable. Request:\n{record.request}",
            )
            record.story = Story.model_validate(extract_json(response))

        no_references = not any(record.sources.model_dump().values())
        clarified = bool(record.findings.get("human_clarification"))
        if no_references and not clarified:
            record.status = AnalysisStatus.NEEDS_CLARIFICATION
            record.pending_prompt = (
                "Provide at least one Jira key, Confluence page, repository, database connection, "
                "or explain that the analysis should proceed without source-system evidence."
            )
        else:
            record.status = AnalysisStatus.RUNNING
            record.pending_prompt = None
        return write_record(record)


async def route_after_story(state: WorkflowState) -> Literal["stop", "continue"]:
    record = read_record(state)
    return "stop" if record.status == AnalysisStatus.NEEDS_CLARIFICATION else "continue"

