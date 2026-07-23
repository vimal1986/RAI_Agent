import sqlite3
from pathlib import Path
from threading import Lock

from .models import AnalysisRecord, ProgressEvent, utc_now


class AnalysisStore:
    """Small durable store for thread snapshots and append-only progress events."""

    def __init__(self, path: Path):
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS analyses (
                    thread_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS events (
                    thread_id TEXT NOT NULL,
                    sequence INTEGER NOT NULL,
                    payload TEXT NOT NULL,
                    PRIMARY KEY (thread_id, sequence)
                );
                """
            )

    def save(self, record: AnalysisRecord) -> AnalysisRecord:
        record.updated_at = utc_now()
        payload = record.model_dump_json()
        with self._lock, self._connect() as connection:
            connection.execute(
                """INSERT INTO analyses(thread_id, payload, updated_at) VALUES (?, ?, ?)
                ON CONFLICT(thread_id) DO UPDATE SET payload=excluded.payload,
                updated_at=excluded.updated_at""",
                (record.thread_id, payload, record.updated_at.isoformat()),
            )
        return record

    def get(self, thread_id: str) -> AnalysisRecord | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM analyses WHERE thread_id = ?", (thread_id,)
            ).fetchone()
        return AnalysisRecord.model_validate_json(row["payload"]) if row else None

    def append_event(self, thread_id: str, event: ProgressEvent) -> ProgressEvent:
        with self._lock, self._connect() as connection:
            row = connection.execute(
                "SELECT COALESCE(MAX(sequence), 0) AS sequence FROM events WHERE thread_id = ?",
                (thread_id,),
            ).fetchone()
            event.sequence = int(row["sequence"]) + 1
            connection.execute(
                "INSERT INTO events(thread_id, sequence, payload) VALUES (?, ?, ?)",
                (thread_id, event.sequence, event.model_dump_json()),
            )
        return event

    def events(self, thread_id: str, after: int = 0) -> list[ProgressEvent]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload FROM events WHERE thread_id = ? AND sequence > ? ORDER BY sequence",
                (thread_id, after),
            ).fetchall()
        return [ProgressEvent.model_validate_json(row["payload"]) for row in rows]
