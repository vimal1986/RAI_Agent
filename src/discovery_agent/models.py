from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

from .config import Provider


def utc_now() -> datetime:
    return datetime.now(UTC)


class AnalysisStatus(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    NEEDS_CLARIFICATION = "needs_clarification"
    NEEDS_APPROVAL = "needs_approval"
    COMPLETED = "completed"
    FAILED = "failed"


class SourceReferences(BaseModel):
    jira_keys: list[str] = Field(default_factory=list)
    confluence_pages: list[str] = Field(default_factory=list)
    repositories: list[str] = Field(default_factory=list)
    database_connections: list[str] = Field(default_factory=list)


class AnalysisCreate(BaseModel):
    request: str = Field(min_length=10, max_length=20_000)
    provider: Provider = "groq"
    sources: SourceReferences = Field(default_factory=SourceReferences)
    auto_approve_design: bool = False


class ResumeRequest(BaseModel):
    action: Literal["clarify", "approve", "reject"]
    response: str = Field(min_length=1, max_length=10_000)


class Evidence(BaseModel):
    evidence_id: str = Field(default_factory=lambda: f"ev_{uuid4().hex[:12]}")
    source_type: Literal["jira", "confluence", "github", "database", "user", "agent"]
    source_uri: str
    title: str
    excerpt: str
    status: Literal["confirmed", "supported", "inferred", "unknown"] = "confirmed"
    confidence: float = Field(default=1.0, ge=0, le=1)
    metadata: dict[str, Any] = Field(default_factory=dict)
    retrieved_at: datetime = Field(default_factory=utc_now)


class ProgressEvent(BaseModel):
    sequence: int = 0
    event: str
    message: str
    data: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)


class Story(BaseModel):
    title: str
    story: str
    business_goal: str
    acceptance_criteria: list[str]
    scope: list[str] = Field(default_factory=list)
    exclusions: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)


class PlannedTask(BaseModel):
    task_id: str
    title: str
    agent: Literal[
        "requirement-analyst",
        "jira-investigator",
        "confluence-researcher",
        "github-impact-analyst",
        "database-impact-analyst",
        "architecture-designer",
        "validator",
    ]
    objective: str
    status: Literal["pending", "running", "completed", "failed", "blocked"] = "pending"
    evidence_ids: list[str] = Field(default_factory=list)
    result: str | None = None
    attempts: int = 0


class ValidationResult(BaseModel):
    passed: bool = False
    score: float = Field(default=0, ge=0, le=1)
    checks: dict[str, bool] = Field(default_factory=dict)
    issues: list[str] = Field(default_factory=list)
    recommendations: list[str] = Field(default_factory=list)


class AnalysisRecord(BaseModel):
    thread_id: str = Field(default_factory=lambda: uuid4().hex)
    status: AnalysisStatus = AnalysisStatus.QUEUED
    request: str
    provider: Provider
    sources: SourceReferences = Field(default_factory=SourceReferences)
    auto_approve_design: bool = False
    story: Story | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    findings: dict[str, Any] = Field(default_factory=dict)
    plan: list[PlannedTask] = Field(default_factory=list)
    replan_count: int = 0
    validation: ValidationResult | None = None
    sandbox_audit: list[dict[str, Any]] = Field(default_factory=list)
    pending_prompt: str | None = None
    approval_response: str | None = None
    report: str | None = None
    error: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


class AnalysisSummary(BaseModel):
    thread_id: str
    status: AnalysisStatus
    provider: Provider
    pending_prompt: str | None = None
    created_at: datetime
    updated_at: datetime
