import asyncio
from collections.abc import AsyncIterator

from .backends import CompositeBackend
from .models import (
    AnalysisCreate,
    AnalysisRecord,
    AnalysisStatus,
    ProgressEvent,
    ResumeRequest,
)
from .storage import AnalysisStore
from .workflow import AnalysisWorkflow


class AnalysisService:
    def __init__(
        self,
        store: AnalysisStore,
        workflow: AnalysisWorkflow,
        backend: CompositeBackend | None = None,
    ):
        self.store = store
        self.workflow = workflow
        self.backend = backend
        self._tasks: set[asyncio.Task[None]] = set()

    def create(self, request: AnalysisCreate) -> AnalysisRecord:
        record = AnalysisRecord(**request.model_dump())
        self._save(record)
        self._event(record.thread_id, "analysis.queued", "Analysis was queued")
        return record

    def start(self, thread_id: str) -> None:
        task = asyncio.create_task(self._execute(thread_id))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _execute(self, thread_id: str) -> None:
        record = self.require(thread_id)
        record.status = AnalysisStatus.RUNNING
        record.error = None
        self._save(record)
        self._event(thread_id, "analysis.started", "Analysis started")
        try:
            result = await self.workflow.run(record)
            self._save(result)
            if result.status == AnalysisStatus.NEEDS_CLARIFICATION:
                self._event(
                    thread_id,
                    "clarification.required",
                    result.pending_prompt or "Clarification required",
                )
            elif result.status == AnalysisStatus.NEEDS_APPROVAL:
                self._event(
                    thread_id,
                    "approval.required",
                    result.pending_prompt or "Approval required",
                    {
                        "plan": [task.model_dump(mode="json") for task in result.plan],
                        "validation": result.validation.model_dump(mode="json")
                        if result.validation
                        else None,
                        "design": result.findings.get("design", {}),
                    },
                )
            elif result.status == AnalysisStatus.COMPLETED:
                self._event(thread_id, "analysis.completed", "Final report is ready")
        except Exception as exc:  # boundary: persist a user-safe error and allow diagnosis
            record = self.require(thread_id)
            record.status = AnalysisStatus.FAILED
            record.error = str(exc)
            self._save(record)
            self._event(thread_id, "analysis.failed", "Analysis failed", {"error": str(exc)})

    def resume(self, thread_id: str, request: ResumeRequest) -> AnalysisRecord:
        record = self.require(thread_id)
        if record.status not in {
            AnalysisStatus.NEEDS_CLARIFICATION,
            AnalysisStatus.NEEDS_APPROVAL,
            AnalysisStatus.FAILED,
        }:
            raise ValueError(f"Thread cannot be resumed from status '{record.status}'")
        if request.action == "approve":
            record.approval_response = f"APPROVED: {request.response}"
        elif request.action == "reject":
            record.approval_response = f"REJECTED: {request.response}"
        else:
            record.findings["human_clarification"] = request.response
            if record.approval_response and record.approval_response.startswith("REJECTED:"):
                record.approval_response = None
        record.status = AnalysisStatus.QUEUED
        record.pending_prompt = None
        self._save(record)
        self._event(thread_id, "analysis.resumed", f"Workflow resumed with {request.action}")
        self.start(thread_id)
        return record

    def require(self, thread_id: str) -> AnalysisRecord:
        record = self.store.get(thread_id)
        if record is None:
            raise KeyError(thread_id)
        return record

    async def stream(self, thread_id: str, after: int = 0) -> AsyncIterator[ProgressEvent]:
        self.require(thread_id)
        cursor = after
        while True:
            events = self.store.events(thread_id, cursor)
            for event in events:
                cursor = event.sequence
                yield event
            record = self.require(thread_id)
            if record.status in {
                AnalysisStatus.NEEDS_CLARIFICATION,
                AnalysisStatus.NEEDS_APPROVAL,
                AnalysisStatus.COMPLETED,
                AnalysisStatus.FAILED,
            } and not events:
                return
            await asyncio.sleep(0.5)

    def _event(
        self, thread_id: str, event: str, message: str, data: dict | None = None
    ) -> ProgressEvent:
        return self.store.append_event(
            thread_id,
            ProgressEvent(event=event, message=message, data=data or {}),
        )

    def _save(self, record: AnalysisRecord) -> AnalysisRecord:
        saved = self.store.save(record)
        if self.backend is not None:
            self.backend.snapshot(saved)
        return saved
