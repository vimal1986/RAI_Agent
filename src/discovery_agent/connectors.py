import json
from pathlib import Path
from typing import Any

from .models import Evidence, SourceReferences


class FixtureConnectors:
    """Read-only connector implementation for local development and contract tests.

    Files follow ``fixtures/<source>/<identifier>.json``. Production connectors can
    implement the same ``investigate`` method while enforcing delegated identity,
    allowlists, pagination, and source-specific rate limits.
    """

    def __init__(self, fixture_dir: Path):
        self.fixture_dir = fixture_dir

    @staticmethod
    def _safe_identifier(value: str) -> str:
        return "".join(character if character.isalnum() or character in "-_." else "_" for character in value)

    def _load(self, source: str, identifier: str) -> dict[str, Any] | None:
        path = self.fixture_dir / source / f"{self._safe_identifier(identifier)}.json"
        if not path.is_file():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def investigate(self, references: SourceReferences) -> tuple[list[Evidence], dict[str, Any]]:
        evidence: list[Evidence] = []
        findings: dict[str, Any] = {}
        groups = {
            "jira": references.jira_keys,
            "confluence": references.confluence_pages,
            "github": references.repositories,
            "database": references.database_connections,
        }
        for source, identifiers in groups.items():
            findings[source] = []
            for identifier in identifiers:
                payload = self._load(source, identifier)
                if payload:
                    title = str(payload.get("title", identifier))
                    excerpt = str(payload.get("excerpt", payload.get("description", "")))[:4000]
                    uri = str(payload.get("uri", f"fixture://{source}/{identifier}"))
                    status = "confirmed"
                    confidence = 1.0
                else:
                    title = f"Unavailable {source} source: {identifier}"
                    excerpt = (
                        "No local fixture or configured production connector returned this source. "
                        "Treat downstream conclusions as unverified."
                    )
                    uri = f"unavailable://{source}/{identifier}"
                    status = "unknown"
                    confidence = 0.0
                    payload = {"identifier": identifier, "available": False}
                item = Evidence(
                    source_type=source,  # type: ignore[arg-type]
                    source_uri=uri,
                    title=title,
                    excerpt=excerpt,
                    status=status,  # type: ignore[arg-type]
                    confidence=confidence,
                    metadata={"identifier": identifier},
                )
                evidence.append(item)
                findings[source].append({"evidence_id": item.evidence_id, **payload})
        return evidence, findings

