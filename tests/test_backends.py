from discovery_agent.backends import build_backend
from discovery_agent.config import Settings
from discovery_agent.models import AnalysisRecord


def test_composite_backend_persists_context_snapshot(tmp_path):
    settings = Settings(
        agent_backend="composite",
        database_path=tmp_path / "agent.db",
        context_path=tmp_path / "context",
        sandbox_root=tmp_path,
    )
    backend = build_backend(settings)
    record = AnalysisRecord(
        request="Add configurable webhook retry policy with audit visibility",
        provider="demo",
        report="# Report",
    )

    backend.store.save(record)
    backend.snapshot(record)

    assert backend.store.get(record.thread_id) is not None
    assert (tmp_path / "context" / record.thread_id / "record.json").is_file()
    assert (tmp_path / "context" / record.thread_id / "report.md").read_text(
        encoding="utf-8"
    ) == "# Report"
    assert backend.describe()["mode"] == "composite"
    assert backend.describe()["context_backend"] == "filesystem"


def test_default_backend_can_disable_shell_and_context(tmp_path):
    settings = Settings(
        agent_backend="default",
        shell_access="disabled",
        database_path=tmp_path / "agent.db",
        context_path=tmp_path / "context",
        sandbox_root=tmp_path,
    )
    backend = build_backend(settings)

    assert backend.context is None
    assert backend.deep_agent_backend is None
    assert backend.describe()["shell_access"] == "disabled"
