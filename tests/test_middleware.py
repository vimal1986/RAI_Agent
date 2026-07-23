from langchain.agents.middleware.types import ModelRequest, ModelResponse
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest

from discovery_agent.config import Settings
from discovery_agent.middleware import (
    RedactionMiddleware,
    ToolAuthorizationMiddleware,
    build_deep_agent_middleware,
    profile_for,
    redact_text,
)


def test_redact_text_removes_secret_values():
    text = "api_key=abc123 token: xyz789 Authorization: Bearer secret-token"

    redacted = redact_text(text)

    assert "abc123" not in redacted
    assert "xyz789" not in redacted
    assert "secret-token" not in redacted
    assert "[REDACTED]" in redacted


async def test_redaction_middleware_redacts_model_request():
    middleware = RedactionMiddleware(enabled=True)
    captured = {}

    async def handler(request):
        captured["system"] = request.system_message.content
        captured["message"] = request.messages[0].content
        return ModelResponse(result=[HumanMessage(content="token=leaked")])

    response = await middleware.awrap_model_call(
        ModelRequest(
            model=None,
            system_message=SystemMessage(content="api_key=secret"),
            messages=[HumanMessage(content="token=value")],
        ),
        handler,
    )

    assert "secret" not in captured["system"]
    assert "value" not in captured["message"]
    assert "leaked" not in response.result[0].content


async def test_tool_authorization_middleware_blocks_denied_tool():
    profile = profile_for(Settings(agent_profile="development"))
    middleware = ToolAuthorizationMiddleware(profile)
    request = ToolCallRequest(
        tool_call={"name": "write_file", "args": {}, "id": "call_1", "type": "tool_call"},
        tool=None,
        state={},
        runtime=None,
    )

    async def handler(_request):
        return ToolMessage(content="allowed", tool_call_id="call_1")

    result = await middleware.awrap_tool_call(request, handler)

    assert isinstance(result, ToolMessage)
    assert result.status == "error"
    assert "blocked" in result.content


def test_build_deep_agent_middleware_stack():
    middleware = build_deep_agent_middleware(Settings(agent_profile="secure_enterprise"), [])

    assert [item.__class__.__name__ for item in middleware] == [
        "ProfileMiddleware",
        "RedactionMiddleware",
        "ToolAuthorizationMiddleware",
        "AuditMiddleware",
    ]
