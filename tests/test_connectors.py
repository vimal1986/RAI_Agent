import json

from discovery_agent.connectors import FixtureConnectors
from discovery_agent.models import SourceReferences


def test_fixture_connector_tracks_available_and_missing_sources(tmp_path):
    source_dir = tmp_path / "jira"
    source_dir.mkdir()
    (source_dir / "ABC-1.json").write_text(
        json.dumps({"title": "Known issue", "excerpt": "Verified requirement"}),
        encoding="utf-8",
    )
    evidence, _ = FixtureConnectors(tmp_path).investigate(
        SourceReferences(jira_keys=["ABC-1", "ABC-2"])
    )
    assert evidence[0].status == "confirmed"
    assert evidence[1].status == "unknown"

