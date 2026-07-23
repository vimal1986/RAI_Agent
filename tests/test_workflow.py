from discovery_agent.config import Settings
from discovery_agent.connectors import FixtureConnectors
from discovery_agent.llm import LLMGateway
from discovery_agent.models import AnalysisRecord, AnalysisStatus, SourceReferences
from discovery_agent.tools import CentralToolRegistry
from discovery_agent.workflow import AnalysisWorkflow, SKILL_NAMES


def make_workflow(tmp_path):
    connectors = FixtureConnectors(tmp_path)
    return AnalysisWorkflow(
        LLMGateway(Settings()), connectors, CentralToolRegistry(tmp_path, connectors)
    )


async def test_demo_workflow_requires_approval(tmp_path):
    workflow = make_workflow(tmp_path)
    record = AnalysisRecord(
        request="Add a configurable retry policy to webhook delivery",
        provider="demo",
        sources=SourceReferences(jira_keys=["DEMO-1"]),
    )
    result = await workflow.run(record)
    assert result.status == AnalysisStatus.NEEDS_APPROVAL
    assert result.story is not None
    assert "design" in result.findings
    assert result.plan
    assert result.replan_count == 2
    assert result.validation is not None


async def test_approved_demo_workflow_renders_report(tmp_path):
    workflow = make_workflow(tmp_path)
    record = AnalysisRecord(
        request="Add a configurable retry policy to webhook delivery",
        provider="demo",
        sources=SourceReferences(jira_keys=["DEMO-1"]),
        approval_response="APPROVED: reviewed",
    )
    result = await workflow.run(record)
    assert result.status == AnalysisStatus.COMPLETED
    assert result.report
    assert "# Technical Impact Analysis" in result.report
    assert "## Evidence and confidence" in result.report
    assert "## Agent task plan" in result.report
    assert "## Validator result" in result.report


async def test_workflow_requests_source_clarification(tmp_path):
    workflow = make_workflow(tmp_path)
    record = AnalysisRecord(
        request="Add a configurable retry policy to webhook delivery",
        provider="demo",
    )
    result = await workflow.run(record)
    assert result.status == AnalysisStatus.NEEDS_CLARIFICATION


def test_workflow_creates_deep_agent_supervisor(tmp_path):
    connectors = FixtureConnectors(tmp_path)
    workflow = AnalysisWorkflow(
        LLMGateway(Settings(openai_api_key="test-key")),
        connectors,
        CentralToolRegistry(tmp_path, connectors),
    )
    supervisor = workflow.create_supervisor("openai")
    assert supervisor.name == "engineering-discovery-supervisor"
    assert "tools" in supervisor.nodes


def test_workflow_skill_paths_include_top_level_skills():
    skill_paths = [f"/skills/{name}" for name in SKILL_NAMES]

    assert "/skills/langgraph-docs" in skill_paths
    assert "/skills/plan-investigation" in skill_paths
