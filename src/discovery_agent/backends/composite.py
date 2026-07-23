from dataclasses import dataclass
from pathlib import Path
from typing import Any

from deepagents.backends import FilesystemBackend

from discovery_agent.config import Settings
from discovery_agent.context_engineering import LONG_TERM_MEMORY_FILES
from discovery_agent.models import AnalysisRecord
from discovery_agent.storage import AnalysisStore


class FilesystemContextStore:
    """Filesystem persistence for Deep Agents context and generated run artifacts."""

    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def thread_dir(self, thread_id: str) -> Path:
        path = self.root / thread_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def write_snapshot(self, record: AnalysisRecord) -> Path:
        path = self.thread_dir(record.thread_id) / "record.json"
        path.write_text(record.model_dump_json(indent=2), encoding="utf-8")
        return path

    def write_report(self, record: AnalysisRecord) -> Path | None:
        if not record.report:
            return None
        path = self.thread_dir(record.thread_id) / "report.md"
        path.write_text(record.report, encoding="utf-8")
        return path


@dataclass(frozen=True)
class CompositeBackend:
    """Runtime bundle for the selected backend strategy."""

    mode: str
    checkpointer: Any | None
    checkpoint_manager: Any | None
    context: FilesystemContextStore | None
    deep_agent_backend: FilesystemBackend | None
    store: AnalysisStore
    sandbox_root: Path
    shell_access: str
    long_term_memory_path: Path

    def snapshot(self, record: AnalysisRecord) -> None:
        if self.context is None:
            return
        self.context.write_snapshot(record)
        self.context.write_report(record)

    def describe(self) -> dict[str, str]:
        return {
            "mode": self.mode,
            "checkpoint_backend": "langgraph_sqlite"
            if self.checkpointer is not None
            else "langgraph_memory",
            "context_backend": "filesystem" if self.context is not None else "disabled",
            "durable_store": "sqlite",
            "sandbox_backend": "local",
            "shell_access": self.shell_access,
            "long_term_memory": str(self.long_term_memory_path),
        }


def _ensure_approved_memory(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    defaults = {
        "repository-map.json": "{\n  \"repositories\": []\n}\n",
        "architecture-conventions.md": (
            "# Architecture Conventions\n\n"
            "No approved architecture conventions have been added yet.\n"
        ),
        "testing-checklist.md": (
            "# Testing Checklist\n\n"
            "- Unit tests for changed behavior.\n"
            "- Integration tests for connector or API contracts.\n"
            "- Sandbox or static validation for generated implementation plans.\n"
        ),
        "risk-taxonomy.md": (
            "# Risk Taxonomy\n\n"
            "- Security\n"
            "- Data migration\n"
            "- Backward compatibility\n"
            "- Operational rollout\n"
            "- Evidence gap\n"
        ),
        "glossary.md": "# Glossary\n\nNo approved glossary terms have been added yet.\n",
    }
    for filename in LONG_TERM_MEMORY_FILES:
        target = path / filename
        if not target.exists():
            target.write_text(defaults[filename], encoding="utf-8")


def _sqlite_checkpointer(path: Path) -> tuple[Any | None, Any | None]:
    try:
        from langgraph.checkpoint.sqlite import SqliteSaver
    except ImportError:
        return (None, None)
    checkpoint_path = path.with_name(f"{path.stem}_checkpoints{path.suffix}")
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    manager = SqliteSaver.from_conn_string(str(checkpoint_path))
    return (manager.__enter__(), manager)


def build_backend(settings: Settings) -> CompositeBackend:
    """Build the configured backend bundle.

    The default production-minded choice is composite: LangGraph checkpoints when available,
    SQLite durable records/events, filesystem Deep Agents context, and sandbox-only shell access.
    """
    store = AnalysisStore(settings.database_path)
    mode = settings.agent_backend
    use_context = mode in {"filesystem", "composite"}
    use_checkpoint = mode in {"default", "durable", "composite"}

    context = FilesystemContextStore(settings.context_path) if use_context else None
    long_term_memory_path = settings.long_term_memory_path
    if not long_term_memory_path.is_absolute():
        long_term_memory_path = settings.sandbox_root / long_term_memory_path
    if settings.memory_review_required:
        _ensure_approved_memory(long_term_memory_path)
    checkpointer, checkpoint_manager = (
        _sqlite_checkpointer(settings.database_path)
        if use_checkpoint and settings.checkpoint_backend == "langgraph_sqlite"
        else (None, None)
    )
    deep_agent_backend = (
        FilesystemBackend(root_dir=settings.sandbox_root, virtual_mode=True)
        if use_context
        else None
    )
    shell_access = "sandbox_only" if mode in {"sandbox", "local_shell", "composite"} else "disabled"
    if settings.shell_access == "disabled":
        shell_access = "disabled"

    return CompositeBackend(
        mode=mode,
        checkpointer=checkpointer,
        checkpoint_manager=checkpoint_manager,
        context=context,
        deep_agent_backend=deep_agent_backend,
        store=store,
        sandbox_root=settings.sandbox_root,
        shell_access=shell_access,
        long_term_memory_path=long_term_memory_path,
    )
