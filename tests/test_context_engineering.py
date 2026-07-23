from discovery_agent.context_engineering import (
    build_context_briefing,
    compress_evidence,
    memory_paths,
)
from discovery_agent.models import AnalysisRecord, Evidence, SourceReferences


def test_context_briefing_contains_all_context_layers(tmp_path):
    record = AnalysisRecord(
        request="Add configurable webhook retry policy with approval workflow",
        provider="demo",
        sources=SourceReferences(jira_keys=["DEMO-1"]),
        evidence=[
            Evidence(
                source_type="jira",
                source_uri="jira://DEMO-1",
                title="Webhook retry request",
                excerpt="Enterprise accounts need retry policies per account.",
            )
        ],
    )

    briefing = build_context_briefing(record)

    assert "## Input context" in briefing
    assert "## System context" in briefing
    assert "## Compressed run context" in briefing
    assert "## Context isolation" in briefing
    assert "## Long-term memory policy" in briefing
    assert "DEMO-1" in briefing


def test_evidence_compression_limits_items():
    evidence = [
        Evidence(
            source_type="jira",
            source_uri=f"jira://DEMO-{index}",
            title=f"Item {index}",
            excerpt="A long but valid evidence item.",
        )
        for index in range(14)
    ]

    compressed = compress_evidence(evidence, max_items=3)

    assert "3 additional" not in compressed
    assert "11 additional evidence item" in compressed


def test_memory_paths_include_approved_files(tmp_path):
    (tmp_path / "AGENTS.md").write_text("# Rules", encoding="utf-8")
    approved = tmp_path / "memory" / "approved"
    approved.mkdir(parents=True)
    (approved / "repository-map.json").write_text("{\"repositories\": []}", encoding="utf-8")

    paths = memory_paths(tmp_path, approved)

    assert "/AGENTS.md" in paths
    assert "/memory/approved/repository-map.json" in paths
