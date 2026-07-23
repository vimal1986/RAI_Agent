import json
from dataclasses import asdict
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from ..connectors import FixtureConnectors
from ..models import SourceReferences
from ..sandbox import LocalSandbox


class PathInput(BaseModel):
    path: str = Field(default=".", description="Path relative to the sandbox root")


class CommandInput(BaseModel):
    command: list[str] = Field(description="Allowlisted executable and arguments; no shell syntax")
    cwd: str = Field(default=".", description="Working directory relative to sandbox root")


class SourceInput(BaseModel):
    source: str = Field(pattern="^(jira|confluence|github|database)$")
    identifier: str


class FetchUrlInput(BaseModel):
    url: str = Field(description="HTTPS documentation URL to fetch")


class CentralToolRegistry:
    """The single authorization and discovery point for all agent tools."""

    allowed_fetch_hosts = frozenset({"docs.langchain.com", "agentskills.io"})
    fetch_timeout_seconds = 10
    fetch_max_chars = 60_000

    def __init__(self, workspace: Path, connectors: FixtureConnectors):
        self.sandbox = LocalSandbox(workspace)
        self.connectors = connectors
        self.audit: list[dict[str, Any]] = []

    def _list_files(self, path: str = ".") -> str:
        result = self.sandbox.list_files(path)
        self.audit.append({"tool": "list_files", "path": path, "count": len(result)})
        return json.dumps(result)

    def _read_file(self, path: str) -> str:
        result = self.sandbox.read_text(path)
        self.audit.append({"tool": "read_file", "path": path, "bytes": len(result)})
        return result

    def _run_command(self, command: list[str], cwd: str = ".") -> str:
        result = self.sandbox.run(command, cwd)
        payload = asdict(result)
        self.audit.append({"tool": "run_command", **payload})
        return json.dumps(payload)

    def _read_source(self, source: str, identifier: str) -> str:
        field = {
            "jira": "jira_keys",
            "confluence": "confluence_pages",
            "github": "repositories",
            "database": "database_connections",
        }[source]
        references = SourceReferences(**{field: [identifier]})
        evidence, findings = self.connectors.investigate(references)
        self.audit.append({"tool": "read_source", "source": source, "identifier": identifier})
        return json.dumps(
            {
                "evidence": [item.model_dump(mode="json") for item in evidence],
                "findings": findings,
            },
            default=str,
        )

    def _fetch_url(self, url: str) -> str:
        parsed = urlparse(url)
        if parsed.scheme != "https" or parsed.netloc not in self.allowed_fetch_hosts:
            raise ValueError("fetch_url only permits approved HTTPS documentation hosts")
        with httpx.Client(timeout=self.fetch_timeout_seconds, follow_redirects=True) as client:
            response = client.get(url)
            response.raise_for_status()
        text = response.text[: self.fetch_max_chars]
        self.audit.append(
            {
                "tool": "fetch_url",
                "url": url,
                "status_code": response.status_code,
                "bytes": len(text),
            }
        )
        return text

    def all_tools(self) -> list[StructuredTool]:
        return [
            StructuredTool.from_function(
                self._list_files,
                name="list_files",
                description="List files under a path confined to the approved workspace.",
                args_schema=PathInput,
            ),
            StructuredTool.from_function(
                self._read_file,
                name="read_file",
                description="Read a bounded text file confined to the approved workspace.",
                args_schema=PathInput,
            ),
            StructuredTool.from_function(
                self._run_command,
                name="run_sandbox_command",
                description="Run an allowlisted command without a shell in the approved workspace.",
                args_schema=CommandInput,
            ),
            StructuredTool.from_function(
                self._read_source,
                name="read_engineering_source",
                description="Read one authorized Jira, Confluence, GitHub, or database source.",
                args_schema=SourceInput,
            ),
            StructuredTool.from_function(
                self._fetch_url,
                name="fetch_url",
                description="Fetch approved HTTPS documentation pages for LangGraph or Agent Skills.",
                args_schema=FetchUrlInput,
            ),
        ]

    def tools_for(self, agent_name: str) -> list[StructuredTool]:
        tools = self.all_tools()
        allowed_names = {
            "planner": set(),
            "requirement-analyst": set(),
            "jira-investigator": {"read_engineering_source"},
            "confluence-researcher": {"read_engineering_source"},
            "github-impact-analyst": {"read_engineering_source", "list_files", "read_file"},
            "database-impact-analyst": {"read_engineering_source"},
            "architecture-designer": {"list_files", "read_file"},
            "task-verifier": {"list_files", "read_file"},
            "replanner": set(),
            "validator": {"list_files", "read_file", "run_sandbox_command"},
            "langgraph-docs": {"fetch_url"},
        }.get(agent_name, set())
        return [tool for tool in tools if tool.name in allowed_names]
