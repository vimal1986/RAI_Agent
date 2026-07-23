from copy import deepcopy

from discovery_agent.models import AnalysisRecord, AnalysisStatus, PlannedTask, SourceReferences
from discovery_agent.nodes.base import write_record
from discovery_agent.nodes.create_plan import CreatePlanNode
from discovery_agent.nodes.refine_story import route_after_story
from discovery_agent.nodes.replan import ReplanNode


async def test_create_plan_returns_new_state_without_mutating_input():
    record = AnalysisRecord(
        request="Add a configurable retry policy to webhook delivery",
        provider="demo",
        sources=SourceReferences(jira_keys=["DEMO-1"]),
    )
    state = write_record(record)
    original = deepcopy(state)

    output = await CreatePlanNode()(state)

    assert state == original
    assert output is not state
    assert len(output["record"]["plan"]) == 4


async def test_replan_retries_then_blocks_failed_task():
    record = AnalysisRecord(
        request="Add a configurable retry policy to webhook delivery",
        provider="demo",
        plan=[
            PlannedTask(
                task_id="jira-1",
                title="Investigate Jira",
                agent="jira-investigator",
                objective="Collect Jira evidence.",
                status="failed",
                attempts=1,
            )
        ],
    )

    first = await ReplanNode()(write_record(record))
    retried = AnalysisRecord.model_validate(first["record"])
    assert retried.plan[0].status == "pending"

    retried.plan[0].status = "failed"
    retried.plan[0].attempts = 2
    second = await ReplanNode()(write_record(retried))
    blocked = AnalysisRecord.model_validate(second["record"])
    assert blocked.plan[0].status == "blocked"


async def test_story_router_is_pure():
    record = AnalysisRecord(
        request="Add a configurable retry policy to webhook delivery",
        provider="demo",
        status=AnalysisStatus.NEEDS_CLARIFICATION,
    )
    state = write_record(record)
    original = deepcopy(state)
    assert await route_after_story(state) == "stop"
    assert state == original

