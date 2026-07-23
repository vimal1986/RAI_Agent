from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from sse_starlette.sse import EventSourceResponse

from .backends import build_backend
from .config import get_settings
from .connectors import FixtureConnectors
from .llm import LLMGateway
from .models import AnalysisCreate, AnalysisRecord, AnalysisSummary, ResumeRequest
from .service import AnalysisService
from .tools import CentralToolRegistry
from .workflow import AnalysisWorkflow


def build_service() -> AnalysisService:
    settings = get_settings()
    backend = build_backend(settings)
    llm = LLMGateway(settings)
    connectors = FixtureConnectors(settings.fixture_dir)
    tools = CentralToolRegistry(settings.sandbox_root, connectors)
    return AnalysisService(
        backend.store,
        AnalysisWorkflow(llm, connectors, tools, backend),
        backend,
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.analysis_service = build_service()
    yield


app = FastAPI(
    title="Engineering Discovery Agent API",
    version="0.1.0",
    description="Evidence-driven story refinement and technical impact analysis.",
    lifespan=lifespan,
)


def service(request: Request) -> AnalysisService:
    return request.app.state.analysis_service


@app.get("/health")
async def health(request: Request) -> dict:
    gateway = service(request).workflow.llm
    return {
        "status": "ok",
        "providers": gateway.available_providers(),
        "profile": gateway.settings.agent_profile,
        "backend": service(request).backend.describe(),
    }


@app.post("/api/v1/analysis", response_model=AnalysisSummary, status_code=status.HTTP_202_ACCEPTED)
async def create_analysis(payload: AnalysisCreate, request: Request) -> AnalysisSummary:
    gateway = service(request).workflow.llm
    if not gateway.settings.provider_available(payload.provider):
        raise HTTPException(
            status_code=422,
            detail=f"Provider '{payload.provider}' is not configured; add its API key or use demo.",
        )
    record = service(request).create(payload)
    service(request).start(record.thread_id)
    return AnalysisSummary.model_validate(record.model_dump())


@app.get("/api/v1/analysis/{thread_id}", response_model=AnalysisRecord)
async def get_analysis(thread_id: str, request: Request) -> AnalysisRecord:
    try:
        return service(request).require(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Analysis thread not found") from exc


@app.get("/api/v1/analysis/{thread_id}/events")
async def analysis_events(
    thread_id: str, request: Request, after: int = Query(default=0, ge=0)
) -> EventSourceResponse:
    try:
        service(request).require(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Analysis thread not found") from exc

    async def generator():
        async for item in service(request).stream(thread_id, after):
            yield {
                "id": str(item.sequence),
                "event": item.event,
                "data": item.model_dump_json(),
            }

    return EventSourceResponse(generator())


@app.post("/api/v1/analysis/{thread_id}/resume", response_model=AnalysisSummary)
async def resume_analysis(
    thread_id: str, payload: ResumeRequest, request: Request
) -> AnalysisSummary:
    try:
        record = service(request).resume(thread_id, payload)
        return AnalysisSummary.model_validate(record.model_dump())
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Analysis thread not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/v1/analysis/{thread_id}/report", response_class=PlainTextResponse)
async def get_report(thread_id: str, request: Request) -> str:
    try:
        record = service(request).require(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Analysis thread not found") from exc
    if not record.report:
        raise HTTPException(status_code=409, detail="Report is not ready")
    return record.report


@app.get("/api/v1/analysis/{thread_id}/evidence")
async def get_evidence(thread_id: str, request: Request) -> dict:
    try:
        record = service(request).require(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Analysis thread not found") from exc
    return {"thread_id": thread_id, "evidence": [item.model_dump(mode="json") for item in record.evidence]}
