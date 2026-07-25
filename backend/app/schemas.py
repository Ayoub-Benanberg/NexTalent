from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class CaseStatus(str, Enum):
    DRAFT = "DRAFT"
    READY = "READY"
    PROCESSING = "PROCESSING"
    REVIEW = "REVIEW"
    ACTIVE = "ACTIVE"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class DocumentType(str, Enum):
    CV = "CV"
    CONTRACT = "CONTRACT"
    ID_DOCUMENT = "ID_DOCUMENT"


class DocumentStatus(str, Enum):
    MISSING = "MISSING"
    UPLOADED = "UPLOADED"
    PROCESSING = "PROCESSING"
    PROCESSED = "PROCESSED"
    FAILED = "FAILED"


class RunOperation(str, Enum):
    GENERATE_PLAN = "GENERATE_PLAN"
    REVISE_PLAN = "REVISE_PLAN"
    ADAPT_PLAN = "ADAPT_PLAN"
    ANSWER_QUESTION = "ANSWER_QUESTION"
    PROFILE_ANALYSIS = "PROFILE_ANALYSIS"


class RunStatus(str, Enum):
    PENDING = "PENDING"
    DISPATCHING = "DISPATCHING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    STALE = "STALE"


class PlanStatus(str, Enum):
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    REJECTED = "REJECTED"


class TaskStatus(str, Enum):
    TODO = "TODO"
    COMPLETED = "COMPLETED"
    BLOCKED = "BLOCKED"


class BlockerCategory(str, Enum):
    ACCESS_NOT_AVAILABLE = "ACCESS_NOT_AVAILABLE"
    OWNER_UNAVAILABLE = "OWNER_UNAVAILABLE"
    SCHEDULE_CONFLICT = "SCHEDULE_CONFLICT"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
    OTHER = "OTHER"


class User(BaseModel):
    id: str
    name: str
    email: str
    created_at: datetime
    updated_at: datetime


class LoginRequest(BaseModel):
    email: str
    password: str = Field(min_length=1)


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    user: User


class EmployeeProfile(BaseModel):
    summary: str | None = None
    experience_level: str | None = None
    skills: list[str] = []
    soft_skills: list[str] = []
    gaps: list[str] = []
    focus_areas: list[str] = []
    warnings: list[str] = []
    confidence: float | None = None
    based_on_run_id: str | None = None
    updated_at: datetime | None = None


class Document(BaseModel):
    id: str
    case_id: str
    document_type: DocumentType
    original_name: str
    mime_type: str
    size_bytes: int
    processing_status: DocumentStatus
    extracted_text_preview: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class PlanTask(BaseModel):
    id: str
    plan_id: str
    template_code: str | None = None
    title: str
    description: str
    phase: str
    owner_label: str
    due_date: date
    mandatory: bool
    status: TaskStatus = TaskStatus.TODO
    selection_reason: str
    blocker_category: BlockerCategory | None = None
    blocker_comment: str | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class Plan(BaseModel):
    id: str
    case_id: str
    version: int
    status: PlanStatus
    source_operation: RunOperation
    summary: str
    objectives: list[str] = []
    based_on_case_version: int
    based_on_run_id: str
    approved_by: str | None = None
    approved_at: datetime | None = None
    rejection_reason: str | None = None
    created_at: datetime
    tasks: list[PlanTask] = []


class AgentRun(BaseModel):
    id: str
    request_id: str
    case_id: str
    operation: RunOperation
    status: RunStatus
    semantic_key: str
    retry_of_run_id: str | None = None
    workflow_name: str = "WF-01 Agent Orchestrator"
    workflow_version: str = "demo-1.0"
    request_payload: dict[str, Any] = {}
    result: dict[str, Any] | None = None
    error_code: str | None = None
    error_message: str | None = None
    agents: list[str] = []
    tool_calls_count: int | None = None
    token_usage: dict[str, int] | None = None
    security_status: str = "ALLOW"
    validation_status: str = "PENDING"
    started_at: datetime
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class Question(BaseModel):
    id: str
    case_id: str
    run_id: str
    question: str
    answer: str | None = None
    citations: list[str] = []
    status: RunStatus
    created_at: datetime
    answered_at: datetime | None = None


class OnboardingCase(BaseModel):
    id: str
    employee_first_name: str
    employee_last_name: str
    employee_email: str
    job_title: str
    department: str
    location: str | None = None
    preferred_language: Literal["French", "English", "Arabic"]
    start_date: date
    duration_days: int = 30
    status: CaseStatus
    case_version: int
    created_by: str
    created_at: datetime
    updated_at: datetime
    progress: int = Field(ge=0, le=100)
    documents: list[Document] = []
    employee_profile: EmployeeProfile | None = None
    plans: list[Plan] = []
    runs: list[AgentRun] = []
    questions: list[Question] = []

    @property
    def employee_name(self) -> str:
        return f"{self.employee_first_name} {self.employee_last_name}"


class CaseCreate(BaseModel):
    first_name: str = Field(min_length=1)
    last_name: str = Field(min_length=1)
    email: str
    job_title: str = Field(min_length=1)
    department: str = Field(min_length=1)
    start_date: date
    preferred_language: Literal["French", "English", "Arabic"]
    location: str | None = None


class CaseUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    job_title: str | None = None
    department: str | None = None
    start_date: date | None = None
    preferred_language: Literal["French", "English", "Arabic"] | None = None
    location: str | None = None


class OperationAccepted(BaseModel):
    accepted: bool = True
    duplicate: bool = False
    run_id: str
    status: RunStatus


class RevisionRequest(BaseModel):
    expected_plan_version: int
    feedback: str = Field(min_length=8)


class RejectionRequest(BaseModel):
    expected_plan_version: int
    reason: str = Field(min_length=3)


class PlanActionRequest(BaseModel):
    expected_plan_version: int


class BlockTaskRequest(BaseModel):
    expected_plan_version: int
    category: BlockerCategory
    description: str = Field(min_length=3)


class AskQuestionRequest(BaseModel):
    question: str = Field(min_length=3, max_length=600)


class CallbackPayload(BaseModel):
    request_id: str
    case_id: str
    operation: RunOperation
    status: RunStatus
    question_id: str | None = None
    answer: str | None = None
    citations: list[str] = []
    result: dict[str, Any] | None = None
    error_code: str | None = None
    error_message: str | None = None


class HealthResponse(BaseModel):
    mode: Literal["demo", "real"]
    status: str
    ready: bool
    reference: dict[str, Any]
