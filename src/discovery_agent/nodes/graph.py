"""Deterministic policy graph used as the Deep Agent supervisor's execution runtime."""

from langgraph.graph import END, START, StateGraph

from ..agents import SubagentPool
from ..connectors import FixtureConnectors
from ..llm import LLMGateway
from ..tools import CentralToolRegistry
from .base import WorkflowState
from .collect_evidence import CollectEvidenceNode
from .create_plan import CreatePlanNode
from .execute_tasks import ExecuteTasksNode
from .refine_story import RefineStoryNode, route_after_story
from .render_report import RenderReportNode
from .replan import ReplanNode
from .synthesize import SynthesizeNode
from .validate import ValidateNode, route_after_validation
from .verify_tasks import VerifyTasksNode, route_after_verification


def build_policy_graph(
    llm: LLMGateway,
    connectors: FixtureConnectors,
    tools: CentralToolRegistry,
    subagents: SubagentPool,
    checkpointer=None,
):
    """Compile explicit safety, retry, validation, and human-approval transitions."""

    graph = StateGraph(WorkflowState)
    graph.add_node("refine_story", RefineStoryNode(llm))
    graph.add_node("create_plan", CreatePlanNode())
    graph.add_node("collect_evidence", CollectEvidenceNode(connectors))
    graph.add_node("execute_tasks", ExecuteTasksNode(subagents, tools))
    graph.add_node("verify_tasks", VerifyTasksNode())
    graph.add_node("replan", ReplanNode())
    graph.add_node("synthesize", SynthesizeNode(subagents))
    graph.add_node("validate", ValidateNode(subagents, tools))
    graph.add_node("render_report", RenderReportNode())

    graph.add_edge(START, "refine_story")
    graph.add_conditional_edges(
        "refine_story", route_after_story, {"stop": END, "continue": "create_plan"}
    )
    graph.add_edge("create_plan", "collect_evidence")
    graph.add_edge("collect_evidence", "execute_tasks")
    graph.add_edge("execute_tasks", "verify_tasks")
    graph.add_conditional_edges(
        "verify_tasks",
        route_after_verification,
        {"replan": "replan", "continue": "synthesize"},
    )
    graph.add_edge("replan", "execute_tasks")
    graph.add_edge("synthesize", "validate")
    graph.add_conditional_edges(
        "validate",
        route_after_validation,
        {"replan": "replan", "stop": END, "continue": "render_report"},
    )
    graph.add_edge("render_report", END)
    return graph.compile(checkpointer=checkpointer)
