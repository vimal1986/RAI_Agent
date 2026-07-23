import pytest

from discovery_agent.connectors import FixtureConnectors
from discovery_agent.tools import CentralToolRegistry


def test_fetch_url_rejects_unapproved_hosts(tmp_path):
    registry = CentralToolRegistry(tmp_path, FixtureConnectors(tmp_path))

    with pytest.raises(ValueError, match="approved HTTPS documentation hosts"):
        registry._fetch_url("https://example.com")


def test_fetch_url_requires_https(tmp_path):
    registry = CentralToolRegistry(tmp_path, FixtureConnectors(tmp_path))

    with pytest.raises(ValueError, match="approved HTTPS documentation hosts"):
        registry._fetch_url("http://docs.langchain.com/llms.txt")
