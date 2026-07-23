from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import re
from typing import Any

from langchain.agents.middleware.types import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import BaseMessage, SystemMessage, ToolMessage
from langgraph.prebuilt.tool_node import ToolCallRequest
from langgraph.types import Command

from discovery_agent.config import AgentProfile, Settings


SECRET_PATTERNS = (
    re.compile(r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*['\"]?[^'\"\s,}]+"),
    re.compile(r"(?i)(authorization:\s*bearer\s+)[a-z0-9._\-]+"),
)


@dataclass(frozen=True)
class DeepAgentProfile:
    name: AgentProfile
    approval_required: bool
    redact_secrets: bool
    audit_enabled: bool
    max_model_messages: int
    denied_tools: frozenset[str]

    def system_context(self) -> str:
        denied = ", ".join(sorted(self.denied_tools)) or "none"
        return (
            "Active Deep Agent profile:\n"
            f"- name: {self.name}\n"
            f"- approval_required: {self.approval_required}\n"
            f"- redact_secrets: {self.redact_secrets}\n"
            f"- audit_enabled: {self.audit_enabled}\n"
            f"- max_model_messages: {self.max_model_messages}\n"
            f"- denied_tools: {denied}\n"
        )


def profile_for(settings: Settings) -> DeepAgentProfile:
    common_denied = frozenset({"write_file", "edit_file", "execute"})
    if settings.shell_access == "disabled":
        common_denied = common_denied | {"run_sandbox_command"}
    profiles: dict[AgentProfile, DeepAgentProfile] = {
        "demo": DeepAgentProfile(
            name="demo",
            approval_required=True,
            redact_secrets=True,
            audit_enabled=True,
            max_model_messages=12,
            denied_tools=common_denied,
        ),
        "development": DeepAgentProfile(
            name="development",
            approval_required=True,
            redact_secrets=True,
            audit_enabled=True,
            max_model_messages=20,
            denied_tools=common_denied,
        ),
        "production": DeepAgentProfile(
            name="production",
            approval_required=True,
            redact_secrets=True,
            audit_enabled=True,
            max_model_messages=16,
            denied_tools=common_denied,
        ),
        "secure_enterprise": DeepAgentProfile(
            name="secure_enterprise",
            approval_required=True,
            redact_secrets=True,
            audit_enabled=True,
            max_model_messages=10,
            denied_tools=common_denied | {"fetch_url"},
        ),
    }
    return profiles[settings.agent_profile]


def redact_text(value: str) -> str:
    redacted = value
    for pattern in SECRET_PATTERNS:
        redacted = pattern.sub(lambda match: match.group(1) + "[REDACTED]", redacted)
    return redacted


def _redact_content(content: Any) -> Any:
    if isinstance(content, str):
        return redact_text(content)
    if isinstance(content, list):
        return [_redact_content(item) for item in content]
    if isinstance(content, dict):
        return {key: _redact_content(value) for key, value in content.items()}
    return content


def _redact_message(message: BaseMessage) -> BaseMessage:
    content = _redact_content(message.content)
    return message.model_copy(update={"content": content})


class ProfileMiddleware(AgentMiddleware):
    """Inject profile metadata into the system prompt for each model call."""

    def __init__(self, profile: DeepAgentProfile):
        self.profile = profile

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        existing = request.system_message.content if request.system_message else ""
        system_message = SystemMessage(
            content=f"{existing}\n\n{self.profile.system_context()}".strip()
        )
        return await handler(request.override(system_message=system_message))


class RedactionMiddleware(AgentMiddleware):
    """Redact obvious secret patterns before and after model calls."""

    def __init__(self, enabled: bool = True):
        self.enabled = enabled

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        if not self.enabled:
            return await handler(request)
        system_message = (
            _redact_message(request.system_message) if request.system_message is not None else None
        )
        messages = [_redact_message(message) for message in request.messages]
        response = await handler(
            request.override(system_message=system_message, messages=messages)
        )
        return ModelResponse(
            result=[_redact_message(message) for message in response.result],
            structured_response=response.structured_response,
        )


class ToolAuthorizationMiddleware(AgentMiddleware):
    """Block tools that violate the active profile before they execute."""

    def __init__(self, profile: DeepAgentProfile):
        self.profile = profile

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command[Any]]],
    ) -> ToolMessage | Command[Any]:
        tool_name = request.tool_call["name"]
        if tool_name in self.profile.denied_tools:
            return ToolMessage(
                content=f"Tool '{tool_name}' is blocked by profile '{self.profile.name}'.",
                name=tool_name,
                tool_call_id=request.tool_call["id"],
                status="error",
            )
        return await handler(request)


class AuditMiddleware(AgentMiddleware):
    """Append lightweight model/tool middleware decisions to the central tool audit."""

    def __init__(self, audit: list[dict[str, Any]], profile: DeepAgentProfile):
        self.audit = audit
        self.profile = profile

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        self.audit.append(
            {
                "middleware": "model_call",
                "profile": self.profile.name,
                "message_count": len(request.messages),
                "tool_count": len(request.tools),
            }
        )
        return await handler(request)

    async def awrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command[Any]]],
    ) -> ToolMessage | Command[Any]:
        tool_name = request.tool_call["name"]
        self.audit.append(
            {
                "middleware": "tool_call",
                "profile": self.profile.name,
                "tool": tool_name,
            }
        )
        return await handler(request)


def build_deep_agent_middleware(settings: Settings, audit: list[dict[str, Any]]):
    profile = profile_for(settings)
    return [
        ProfileMiddleware(profile),
        RedactionMiddleware(enabled=profile.redact_secrets),
        ToolAuthorizationMiddleware(profile),
        AuditMiddleware(audit, profile),
    ]
