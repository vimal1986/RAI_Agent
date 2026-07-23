from pathlib import Path
from typing import Any

from discovery_agent.config import Settings
from discovery_agent.connectors import FixtureConnectors
from discovery_agent.tools import CentralToolRegistry


def create_mcp_server(settings: Settings | None = None) -> Any:
    """Create an MCP server that exposes the centralized tool registry.

    The MCP dependency is optional so the FastAPI, Streamlit, and test flows do not need an MCP
    runtime installed. Install `mcp` before running this module as a standalone MCP server.
    """
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        message = "Install the optional `mcp` package to run the discovery agent MCP server."
        raise RuntimeError(message) from exc

    active_settings = settings or Settings()
    connectors = FixtureConnectors(Path("fixtures"))
    registry = CentralToolRegistry(active_settings.sandbox_root, connectors)
    server = FastMCP("engineering-discovery-agent")

    @server.tool()
    def list_files(path: str = ".") -> str:
        """List files under a path confined to the approved sandbox root."""
        return registry._list_files(path)

    @server.tool()
    def read_file(path: str) -> str:
        """Read a bounded text file confined to the approved sandbox root."""
        return registry._read_file(path)

    @server.tool()
    def read_engineering_source(source: str, identifier: str) -> str:
        """Read one authorized Jira, Confluence, GitHub, or database source."""
        return registry._read_source(source, identifier)

    @server.tool()
    def run_sandbox_command(command: list[str], cwd: str = ".") -> str:
        """Run an allowlisted command without shell syntax inside the sandbox root."""
        return registry._run_command(command, cwd)

    @server.tool()
    def fetch_url(url: str) -> str:
        """Fetch approved HTTPS documentation pages."""
        return registry._fetch_url(url)

    return server


def main() -> None:
    server = create_mcp_server()
    server.run()


if __name__ == "__main__":
    main()
