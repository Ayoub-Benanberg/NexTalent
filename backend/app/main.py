from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path

from fastapi import BackgroundTasks, Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from .a2a_adapter import A2AAdapter
from .rag_adapter import RagAdapter
from .schemas import (
    AgentRun,
    AskQuestionRequest,
    BlockTaskRequest,
    CallbackPayload,
    CaseCreate,
    CaseStatus,
    CaseUpdate,
    Document,
    HealthResponse,
    LoginRequest,
    LoginResponse,
    OnboardingCase,
    OperationAccepted,
    Plan,
    PlanActionRequest,
    RejectionRequest,
    RevisionRequest,
    RunOperation,
    RunStatus,
    User,
)
from .store import DEMO_PASSWORD, MAX_UPLOAD_SIZE, store


def load_env_file() -> None:
    env_path = Path(__file__).resolve().parents[2] / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ[key.strip()] = value.strip().strip('"').strip("'")


load_env_file()
MODE = os.getenv("NEXTALENT_MODE", "demo").lower()
IS_DEMO = MODE == "demo"
CALLBACK_SECRET = os.getenv("WORKFLOW_CALLBACK_SECRET", "dev-callback-secret")
BACKEND_PUBLIC_URL = os.getenv("BACKEND_PUBLIC_URL", "http://localhost:8002").rstrip("/")
adapter = A2AAdapter(
    os.getenv("A2A_BASE_URL", ""),
    os.getenv("A2A_API_KEY", ""),
    os.getenv("A2A_API_KEY_HEADER", "X-A2A-API-Key"),
)
rag_adapter = RagAdapter()

app = FastAPI(title="NexTalent API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


def api_error(status: int, code: str, message: str, details: object | None = None) -> HTTPException:
    return HTTPException(status_code=status, detail={"success": False, "error": {"code": code, "message": message, "details": details}})


def current_user(authorization: str | None = Header(default=None)) -> User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise api_error(401, "UNAUTHORIZED", "Sign in to access NexTalent.")
    token = authorization.split(" ", 1)[1].strip()
    user = store.get_user_for_token(token)
    if not user:
        raise api_error(401, "UNAUTHORIZED", "Your session is invalid or expired.")
    return user


def get_case_or_404(case_id: str) -> OnboardingCase:
    try:
        return store.require_case(case_id)
    except KeyError:
        raise api_error(404, "CASE_NOT_FOUND", "No onboarding case matched that id.")


def get_run_or_404(run_id: str) -> AgentRun:
    try:
        return store.require_run(run_id)
    except KeyError:
        raise api_error(404, "RUN_NOT_FOUND", "No agent run matched that id.")


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    if IS_DEMO:
        return HealthResponse(
            mode="demo",
            status="ok",
            ready=True,
            reference={
                "note": "Local deterministic demo mode.",
                "external_workflow": bool(adapter.configured),
                "rag_workflow": bool(rag_adapter.configured),
                "rag_flow_id": rag_adapter.flow_id,
                "rag_webhook_callback": rag_adapter.uses_webhook_callback,
            },
        )
    return await adapter.health("real")


@app.post("/api/auth/login", response_model=LoginResponse)
async def login(payload: LoginRequest) -> LoginResponse:
    token = store.login(payload.email, payload.password)
    if not token:
        raise api_error(401, "INVALID_CREDENTIALS", "The email or password is incorrect.")
    return LoginResponse(access_token=token, user=store.user)


@app.get("/api/auth/me", response_model=User)
async def me(user: User = Depends(current_user)) -> User:
    return user


@app.get("/api/dashboard/summary")
async def dashboard_summary(user: User = Depends(current_user)) -> dict[str, object]:
    cases = list(store.cases.values())
    plans = [plan for case in cases for plan in case.plans]
    runs = sorted(store.runs.values(), key=lambda run: run.created_at, reverse=True)
    awaiting = len([plan for plan in plans if plan.status == "UNDER_REVIEW"])
    active = len([case for case in cases if case.status == CaseStatus.ACTIVE])
    avg = round(sum(case.progress for case in cases) / max(len(cases), 1))
    attention = []
    for case in cases:
        if case.status == CaseStatus.REVIEW:
            attention.append({"type": "REVIEW", "case_id": case.id, "message": f"{case.employee_first_name}'s plan is waiting for HR review."})
        if not any(doc.document_type == "CV" and doc.processing_status == "PROCESSED" for doc in case.documents):
            attention.append({"type": "MISSING_CV", "case_id": case.id, "message": f"{case.employee_first_name} needs a processed CV."})
        blocked = [task for plan in case.plans for task in plan.tasks if task.status == "BLOCKED"]
        if blocked:
            attention.append({"type": "BLOCKED_TASK", "case_id": case.id, "message": f"{case.employee_first_name} has {len(blocked)} blocked task(s)."})
    return {
        "kpis": {"total_cases": len(cases), "awaiting_review": awaiting, "active_onboardings": active, "average_progress": avg},
        "recent_cases": sorted(cases, key=lambda case: case.updated_at, reverse=True)[:6],
        "recent_activity": runs[:8],
        "attention": attention[:8],
        "user": user,
        "today": datetime.now(timezone.utc).date().isoformat(),
    }


@app.get("/api/cases", response_model=list[OnboardingCase])
async def list_cases(q: str = "", status: str = "all", department: str = "all", user: User = Depends(current_user)) -> list[OnboardingCase]:
    rows = list(store.cases.values())
    if status != "all":
        rows = [case for case in rows if case.status == status]
    if department != "all":
        rows = [case for case in rows if case.department == department]
    if q:
        needle = q.lower()
        rows = [
            case
            for case in rows
            if needle in case.employee_name.lower()
            or needle in case.employee_email.lower()
            or needle in case.job_title.lower()
            or needle in case.id.lower()
        ]
    return sorted(rows, key=lambda case: case.updated_at, reverse=True)


@app.post("/api/cases", response_model=OnboardingCase, status_code=201)
async def create_case(payload: CaseCreate, user: User = Depends(current_user)) -> OnboardingCase:
    return store.create_case(payload, user.id)


@app.get("/api/cases/{case_id}", response_model=OnboardingCase)
async def get_case(case_id: str, user: User = Depends(current_user)) -> OnboardingCase:
    return get_case_or_404(case_id)


@app.patch("/api/cases/{case_id}", response_model=OnboardingCase)
async def update_case(case_id: str, payload: CaseUpdate, user: User = Depends(current_user)) -> OnboardingCase:
    case = get_case_or_404(case_id)
    if case.status not in {CaseStatus.DRAFT, CaseStatus.READY, CaseStatus.FAILED}:
        raise api_error(409, "CASE_LOCKED", "Employee data can only be edited before plan approval.")
    data = payload.model_dump(exclude_unset=True)
    mapping = {"first_name": "employee_first_name", "last_name": "employee_last_name", "email": "employee_email"}
    for key, value in data.items():
        setattr(case, mapping.get(key, key), value)
    case.case_version += 1
    case.updated_at = datetime.now(timezone.utc)
    return case


@app.post("/api/cases/{case_id}/documents", response_model=Document, status_code=201)
async def upload_document(case_id: str, file: UploadFile = File(...), user: User = Depends(current_user)) -> Document:
    get_case_or_404(case_id)
    name = file.filename or "cv"
    extension = os.path.splitext(name)[1].lower()
    if extension not in {".pdf", ".docx"}:
        raise api_error(400, "INVALID_FILE_TYPE", "The CV must be a PDF or DOCX file.")
    content = await file.read()
    if len(content) > MAX_UPLOAD_SIZE:
        raise api_error(400, "FILE_TOO_LARGE", "The CV must be 8 MB or smaller.")
    mime = file.content_type or "application/octet-stream"
    if extension == ".pdf" and mime not in {"application/pdf", "application/octet-stream"}:
        raise api_error(400, "INVALID_MIME_TYPE", "The uploaded PDF has an invalid MIME type.")
    if extension == ".docx" and mime not in {"application/vnd.openxmlformats-officedocument.wordprocessingml.document", "application/octet-stream"}:
        raise api_error(400, "INVALID_MIME_TYPE", "The uploaded DOCX has an invalid MIME type.")
    extracted = content.decode("utf-8", errors="ignore").strip()
    if not extracted and extension == ".pdf":
        extracted = "PDF uploaded. Text extraction placeholder captured for local demo mode."
    if not extracted and extension == ".docx":
        extracted = "DOCX uploaded. Text extraction placeholder captured for local demo mode."
    return store.add_document(case_id, os.path.basename(name), mime, len(content), extracted)


@app.get("/api/cases/{case_id}/documents", response_model=list[Document])
async def list_documents(case_id: str, user: User = Depends(current_user)) -> list[Document]:
    return get_case_or_404(case_id).documents


@app.post("/api/cases/{case_id}/plans/generate", response_model=OperationAccepted, status_code=202)
async def generate_plan(case_id: str, background: BackgroundTasks, user: User = Depends(current_user)) -> OperationAccepted:
    case = get_case_or_404(case_id)
    if not any(doc.document_type == "CV" and doc.processing_status == "PROCESSED" for doc in case.documents):
        raise api_error(409, "CV_NOT_READY", "Upload a CV with extractable text before generating a plan.")
    semantic = f"GENERATE_PLAN:{case.id}:{case.case_version}"
    duplicate_id = store.semantic_keys.get(semantic)
    run = store.create_run(case.id, RunOperation.GENERATE_PLAN, semantic, {"case_version": case.case_version})
    duplicate = duplicate_id == run.id
    background.add_task(store.complete_plan_run, run.id)
    return OperationAccepted(duplicate=duplicate, run_id=run.id, status=run.status)


@app.post("/api/cases/{case_id}/plans/revise", response_model=OperationAccepted, status_code=202)
async def revise_plan(case_id: str, payload: RevisionRequest, background: BackgroundTasks, user: User = Depends(current_user)) -> OperationAccepted:
    case = get_case_or_404(case_id)
    plan = store.current_plan(case)
    store.require_version(plan, payload.expected_plan_version)
    semantic = f"REVISE_PLAN:{plan.id}:{plan.version}:{hashlib.sha256(payload.feedback.encode()).hexdigest()[:12]}"
    run = store.create_run(case.id, RunOperation.REVISE_PLAN, semantic, payload.model_dump())
    background.add_task(store.complete_plan_run, run.id, payload.feedback, RunOperation.REVISE_PLAN)
    return OperationAccepted(run_id=run.id, status=run.status)


@app.post("/api/cases/{case_id}/plans/approve", response_model=Plan)
async def approve_plan(case_id: str, payload: PlanActionRequest, user: User = Depends(current_user)) -> Plan:
    try:
        return store.approve_plan(case_id, payload.expected_plan_version, user.id)
    except ValueError as exc:
        raise api_error(409, str(exc), "The plan could not be approved with the supplied version.")


@app.post("/api/cases/{case_id}/plans/reject", response_model=Plan)
async def reject_plan(case_id: str, payload: RejectionRequest, user: User = Depends(current_user)) -> Plan:
    try:
        return store.reject_plan(case_id, payload.expected_plan_version, payload.reason)
    except ValueError as exc:
        raise api_error(409, str(exc), "The plan could not be rejected with the supplied version.")


@app.post("/api/cases/{case_id}/tasks/{task_id}/complete")
async def complete_task(case_id: str, task_id: str, payload: PlanActionRequest, user: User = Depends(current_user)) -> dict[str, object]:
    try:
        task = store.complete_task(case_id, task_id, payload.expected_plan_version)
        return {"success": True, "task": task, "case": store.require_case(case_id)}
    except (KeyError, ValueError) as exc:
        raise api_error(409, str(exc), "The task could not be completed.")


@app.post("/api/cases/{case_id}/tasks/{task_id}/block")
async def block_task(case_id: str, task_id: str, payload: BlockTaskRequest, user: User = Depends(current_user)) -> dict[str, object]:
    try:
        task = store.block_task(case_id, task_id, payload.expected_plan_version, payload.category, payload.description)
        return {"success": True, "task": task, "case": store.require_case(case_id)}
    except (KeyError, ValueError) as exc:
        raise api_error(409, str(exc), "The blocker could not be saved.")


@app.post("/api/cases/{case_id}/adaptations/generate", response_model=OperationAccepted, status_code=202)
async def generate_adaptation(case_id: str, payload: PlanActionRequest, background: BackgroundTasks, user: User = Depends(current_user)) -> OperationAccepted:
    case = get_case_or_404(case_id)
    plan = store.current_plan(case)
    store.require_version(plan, payload.expected_plan_version)
    semantic = f"ADAPT_PLAN:{plan.id}:{plan.version}:{len([task for task in plan.tasks if task.status == 'BLOCKED'])}"
    run = store.create_run(case.id, RunOperation.ADAPT_PLAN, semantic, payload.model_dump())
    background.add_task(store.complete_plan_run, run.id, "Adapt blocked tasks while preserving completed work.", RunOperation.ADAPT_PLAN)
    return OperationAccepted(run_id=run.id, status=run.status)


@app.post("/api/cases/{case_id}/questions", response_model=OperationAccepted, status_code=202)
async def ask_question(case_id: str, payload: AskQuestionRequest, background: BackgroundTasks, user: User = Depends(current_user)) -> OperationAccepted:
    case = get_case_or_404(case_id)
    question, run = store.ask_question(case_id, payload.question)
    background.add_task(answer_question_with_rag, question.id, case.id, run.id, payload.question)
    return OperationAccepted(run_id=run.id, status=run.status)


async def answer_question_with_rag(question_id: str, case_id: str, run_id: str, question: str) -> None:
    case = store.require_case(case_id)
    plan = case.plans[0] if case.plans else None
    run = store.require_run(run_id)
    run.workflow_name = f"RAG workflow {rag_adapter.flow_id}"
    run.workflow_version = "langflow-1.7.0"
    if not rag_adapter.configured:
        store.complete_question(question_id)
        return
    try:
        result = await rag_adapter.answer_question(
            case=case,
            plan=plan,
            run_id=run_id,
            request_id=run.request_id,
            question=question,
            callback_url=f"{BACKEND_PUBLIC_URL}/api/agent-runs/{run_id}/callback",
        )
        if result.get("dispatched"):
            run.result = {"dispatched": True, "callback_url": f"{BACKEND_PUBLIC_URL}/api/agent-runs/{run_id}/callback"}
            return
        store.complete_question(question_id, result["answer"], result["citations"])
        run.result = {"answer": result["answer"], "citations": result["citations"]}
        run.tool_calls_count = max(run.tool_calls_count or 0, 3)
    except Exception as exc:
        store.fail_question(question_id, "RAG_WORKFLOW_FAILED", "The knowledge workflow could not answer this question.")
        run.error_message = f"{type(exc).__name__}: {str(exc)[:240]}"


@app.get("/api/agent-runs", response_model=list[AgentRun])
async def list_runs(case_id: str | None = None, user: User = Depends(current_user)) -> list[AgentRun]:
    runs = list(store.runs.values())
    if case_id:
        runs = [run for run in runs if run.case_id == case_id]
    return sorted(runs, key=lambda run: run.created_at, reverse=True)


@app.get("/api/agent-runs/{run_id}", response_model=AgentRun)
async def get_run(run_id: str, user: User = Depends(current_user)) -> AgentRun:
    return get_run_or_404(run_id)


@app.post("/api/agent-runs/{run_id}/retry", response_model=OperationAccepted, status_code=202)
async def retry_run(run_id: str, background: BackgroundTasks, user: User = Depends(current_user)) -> OperationAccepted:
    old = get_run_or_404(run_id)
    run = store.create_run(old.case_id, old.operation, old.semantic_key, old.request_payload, retry_of=old.id)
    if run.operation == RunOperation.ANSWER_QUESTION:
        run.status = RunStatus.FAILED
        run.error_code = "QUESTION_RETRY_REQUIRES_NEW_PROMPT"
        run.error_message = "Ask the question again from the assistant tab."
    else:
        background.add_task(store.complete_plan_run, run.id)
    return OperationAccepted(run_id=run.id, status=run.status)


@app.post("/api/agent-runs/{run_id}/callback")
async def workflow_callback(run_id: str, payload: CallbackPayload, authorization: str | None = Header(default=None)) -> dict[str, bool]:
    expected = f"Bearer {CALLBACK_SECRET}"
    if not authorization or not secrets_compare(authorization, expected):
        raise api_error(401, "INVALID_CALLBACK_SECRET", "The workflow callback is not authorized.")
    run = get_run_or_404(run_id)
    if run.request_id != payload.request_id or run.case_id != payload.case_id or run.operation != payload.operation:
        run.status = RunStatus.FAILED
        run.error_code = "CALLBACK_IDENTIFIER_MISMATCH"
        run.error_message = "Callback identifiers did not match the stored agent run."
        raise api_error(409, "CALLBACK_IDENTIFIER_MISMATCH", "Callback identifiers did not match the stored agent run.")
    if payload.status == RunStatus.COMPLETED and run.operation in {RunOperation.GENERATE_PLAN, RunOperation.REVISE_PLAN, RunOperation.ADAPT_PLAN}:
        store.complete_plan_run(run.id)
    elif payload.status == RunStatus.COMPLETED and run.operation == RunOperation.ANSWER_QUESTION:
        question = next((item for item in store.require_case(run.case_id).questions if item.run_id == run.id), None)
        if not question:
            raise api_error(404, "QUESTION_NOT_FOUND", "No saved question matched this agent run.")
        answer = payload.answer or (payload.result or {}).get("answer")
        citations = payload.citations or (payload.result or {}).get("citations") or []
        if not isinstance(answer, str) or not answer.strip():
            store.fail_question(question.id, "CALLBACK_MISSING_ANSWER", "The workflow callback did not include an answer.")
            raise api_error(422, "CALLBACK_MISSING_ANSWER", "The workflow callback did not include an answer.")
        if not isinstance(citations, list):
            citations = []
        store.complete_question(question.id, answer, [str(item) for item in citations])
    else:
        run.status = payload.status
        run.result = payload.result
        run.error_code = payload.error_code
        run.error_message = payload.error_message
        run.completed_at = datetime.now(timezone.utc)
        run.updated_at = run.completed_at
    return {"success": True}


def secrets_compare(left: str, right: str) -> bool:
    import hmac

    return hmac.compare_digest(left.encode(), right.encode())


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.headers.get("X-Request-ID", f"req-{os.urandom(4).hex()}")
    return response
