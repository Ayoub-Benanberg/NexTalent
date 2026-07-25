from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any

from .schemas import (
    AgentRun,
    BlockerCategory,
    CaseCreate,
    CaseStatus,
    Document,
    DocumentStatus,
    DocumentType,
    EmployeeProfile,
    OnboardingCase,
    Plan,
    PlanStatus,
    PlanTask,
    Question,
    RunOperation,
    RunStatus,
    TaskStatus,
    User,
)

DEMO_EMAIL = "hr@nextalent.local"
DEMO_PASSWORD = "Password123!"
JWT_SECRET_FALLBACK = "dev-only-change-me"
TOKEN_TTL_SECONDS = 60 * 60 * 8
MAX_UPLOAD_SIZE = 8 * 1024 * 1024


def now() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def hash_password(password: str, salt: str | None = None) -> str:
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 180_000).hex()
    return f"pbkdf2_sha256${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, salt, digest = stored.split("$", 2)
    except ValueError:
        return False
    candidate = hash_password(password, salt).split("$", 2)[2]
    return hmac.compare_digest(candidate, digest)


class DemoStore:
    def __init__(self) -> None:
        timestamp = now()
        self.user = User(id="usr_hr_demo", name="Sarah Kim", email=DEMO_EMAIL, created_at=timestamp, updated_at=timestamp)
        self.password_hash = hash_password(DEMO_PASSWORD, "nextalent-demo-salt")
        self.sessions: dict[str, str] = {}
        self.cases: dict[str, OnboardingCase] = {}
        self.runs: dict[str, AgentRun] = {}
        self.semantic_keys: dict[str, str] = {}
        self.questions: dict[str, Question] = {}
        self.seed()

    def seed(self) -> None:
        samples = [
            ("Fatima Zahra", "El Amrani", "fatima.elamrani@example.com", "Frontend Developer", "Engineering", "Rabat", "French", date(2026, 8, 10)),
            ("Yassine", "Bennani", "yassine.bennani@example.com", "Backend Developer", "Engineering", "Casablanca", "French", date(2026, 8, 17)),
            ("Maya", "Grant", "maya.grant@example.com", "HR Specialist", "Human Resources", "Paris", "English", date(2026, 8, 3)),
        ]
        for index, sample in enumerate(samples):
            created = self.create_case(
                CaseCreate(
                    first_name=sample[0],
                    last_name=sample[1],
                    email=sample[2],
                    job_title=sample[3],
                    department=sample[4],
                    location=sample[5],
                    preferred_language=sample[6],  # type: ignore[arg-type]
                    start_date=sample[7],
                ),
                self.user.id,
            )
            cv_text = (
                "React TypeScript REST APIs Git. 2 years of experience. Basic Docker knowledge. "
                "No experience with internal company architecture."
            )
            self.add_document(created.id, "fatima-cv.pdf" if index == 0 else "sample-cv.pdf", "application/pdf", len(cv_text), cv_text)
            if index == 0:
                run = self.create_run(created.id, RunOperation.GENERATE_PLAN, f"GENERATE_PLAN:{created.id}:1", {})
                self.complete_plan_run(run.id)
                self.approve_plan(created.id, 1, self.user.id)
            elif index == 1:
                run = self.create_run(created.id, RunOperation.GENERATE_PLAN, f"GENERATE_PLAN:{created.id}:1", {})
                self.complete_plan_run(run.id)
            else:
                created.status = CaseStatus.READY

    def login(self, email: str, password: str) -> str | None:
        if email.lower() != self.user.email.lower() or not verify_password(password, self.password_hash):
            return None
        token = secrets.token_urlsafe(32)
        self.sessions[token] = self.user.id
        return token

    def get_user_for_token(self, token: str) -> User | None:
        user_id = self.sessions.get(token)
        return self.user if user_id == self.user.id else None

    def create_case(self, payload: CaseCreate, user_id: str) -> OnboardingCase:
        timestamp = now()
        case = OnboardingCase(
            id=new_id("case"),
            employee_first_name=payload.first_name.strip(),
            employee_last_name=payload.last_name.strip(),
            employee_email=payload.email,
            job_title=payload.job_title.strip(),
            department=payload.department.strip(),
            location=(payload.location or "").strip() or None,
            preferred_language=payload.preferred_language,
            start_date=payload.start_date,
            status=CaseStatus.DRAFT,
            case_version=1,
            created_by=user_id,
            created_at=timestamp,
            updated_at=timestamp,
            progress=0,
        )
        self.cases[case.id] = case
        return case

    def add_document(self, case_id: str, original_name: str, mime_type: str, size_bytes: int, extracted_text: str) -> Document:
        case = self.require_case(case_id)
        timestamp = now()
        status = DocumentStatus.PROCESSED if extracted_text.strip() else DocumentStatus.FAILED
        document = Document(
            id=new_id("doc"),
            case_id=case_id,
            document_type=DocumentType.CV,
            original_name=original_name,
            mime_type=mime_type,
            size_bytes=size_bytes,
            processing_status=status,
            extracted_text_preview=extracted_text[:240] if extracted_text else None,
            error_code=None if extracted_text.strip() else "CV_TEXT_NOT_EXTRACTABLE",
            error_message=None if extracted_text.strip() else "The uploaded CV does not contain extractable text.",
            created_at=timestamp,
            updated_at=timestamp,
        )
        case.documents = [doc for doc in case.documents if doc.document_type != DocumentType.CV] + [document]
        case.status = CaseStatus.READY if status == DocumentStatus.PROCESSED else CaseStatus.DRAFT
        case.case_version += 1
        case.updated_at = timestamp
        return document

    def create_run(self, case_id: str, operation: RunOperation, semantic_key: str, payload: dict[str, Any], retry_of: str | None = None) -> AgentRun:
        duplicate = self.semantic_keys.get(semantic_key)
        if duplicate and not retry_of:
            return self.runs[duplicate]
        timestamp = now()
        run = AgentRun(
            id=new_id("run"),
            request_id=new_id("req"),
            case_id=case_id,
            operation=operation,
            status=RunStatus.RUNNING,
            semantic_key=semantic_key if not retry_of else f"{semantic_key}:retry:{uuid.uuid4().hex[:8]}",
            retry_of_run_id=retry_of,
            request_payload=payload,
            agents=self.agents_for(operation),
            started_at=timestamp,
            created_at=timestamp,
            updated_at=timestamp,
        )
        self.runs[run.id] = run
        self.semantic_keys[run.semantic_key] = run.id
        case = self.require_case(case_id)
        case.runs.insert(0, run)
        case.status = CaseStatus.PROCESSING if operation != RunOperation.ANSWER_QUESTION else case.status
        case.updated_at = timestamp
        return run

    def complete_plan_run(self, run_id: str, revision_feedback: str | None = None, source: RunOperation | None = None) -> AgentRun:
        run = self.require_run(run_id)
        case = self.require_case(run.case_id)
        timestamp = now()
        current_versions = [plan.version for plan in case.plans]
        version = max(current_versions, default=0) + 1
        for plan in case.plans:
            if plan.status == PlanStatus.UNDER_REVIEW:
                plan.status = PlanStatus.SUPERSEDED
        profile = EmployeeProfile(
            summary=f"{case.employee_first_name} has a practical foundation for {case.job_title} work and needs a structured ramp into internal tools, security practices, and team rituals.",
            experience_level="Junior to mid-level",
            skills=["React", "TypeScript", "REST APIs", "Git", "Basic Docker"],
            soft_skills=["Collaboration", "Learning mindset", "Clear written communication"],
            gaps=["Internal architecture", "Production access workflow", "Company security procedures"],
            focus_areas=["Development environment", "Repository access", "Architecture overview", "First small assignment"],
            warnings=[],
            confidence=0.86,
            based_on_run_id=run.id,
            updated_at=timestamp,
        )
        plan = Plan(
            id=new_id("plan"),
            case_id=case.id,
            version=version,
            status=PlanStatus.UNDER_REVIEW,
            source_operation=source or run.operation,
            summary="A focused 30-day onboarding path balancing HR foundations, secure access, technical ramp-up, and manager checkpoints.",
            objectives=[
                "Help the employee become productive in the team workflow.",
                "Close CV-derived gaps without overloading the first week.",
                "Keep mandatory HR and security tasks visible.",
            ],
            based_on_case_version=case.case_version,
            based_on_run_id=run.id,
            created_at=timestamp,
        )
        plan.tasks = self.plan_tasks(plan.id, case.start_date, revision_feedback)
        case.employee_profile = profile
        case.plans.insert(0, plan)
        case.status = CaseStatus.REVIEW
        case.progress = self.compute_progress(plan)
        run.status = RunStatus.COMPLETED
        run.completed_at = timestamp
        run.updated_at = timestamp
        run.result = {"plan_id": plan.id, "plan_version": plan.version, "profile_confidence": profile.confidence}
        run.validation_status = "PASSED"
        run.tool_calls_count = 7
        run.token_usage = {"input": 4100, "output": 1900}
        case.updated_at = timestamp
        return run

    def plan_tasks(self, plan_id: str, start: date, feedback: str | None = None) -> list[PlanTask]:
        timestamp = now()
        rows = [
            ("WELCOME", "Welcome meeting", "Meet HR and receive the onboarding map.", "Day 1", "HR", 0, True, "Mandatory HR orientation."),
            ("SECURITY", "Security awareness training", "Complete security practices and credential hygiene review.", "Day 1", "Security", 1, True, "Required before production access."),
            ("DEV_SETUP", "Development environment setup", "Install tooling, verify accounts, and run the local app.", "Week 1", "IT", 2, True, "CV shows basic Docker knowledge; setup reinforces the workflow."),
            ("REPO_ACCESS", "Repository access", "Request and validate source control permissions.", "Week 1", "IT", 3, True, "Required for engineering productivity."),
            ("ARCH", "Architecture overview", "Walk through services, deployment flow, ownership, and core decisions.", "Week 2" if feedback else "Week 1", "Engineering Lead", 8 if feedback else 4, True, "CV notes no internal architecture experience."),
            ("TEAM_PROCESS", "Team process introduction", "Review sprint rhythm, PR standards, reviews, and support channels.", "Week 2", "Team Buddy", 9, True, "Supports safe contribution habits."),
            ("PAYROLL", "Payroll introduction", "Review payroll contacts, benefits documents, and admin support.", "Week 2", "HR", 10, False, "Added from HR revision feedback." if feedback else "Useful administrative context."),
            ("FIRST_TASK", "First small assignment", "Ship a low-risk improvement with code review.", "Weeks 3-4", "Team Buddy", 16, True, "Turns onboarding into measurable practice."),
            ("WEEK4", "Week 4 onboarding review", "Review progress, blockers, confidence, and next goals.", "Weeks 3-4", "HR + Manager", 27, True, "Closes the 30-day onboarding cycle."),
        ]
        return [
            PlanTask(
                id=new_id("task"),
                plan_id=plan_id,
                template_code=code,
                title=title,
                description=description,
                phase=phase,
                owner_label=owner,
                due_date=start + timedelta(days=days),
                mandatory=mandatory,
                selection_reason=reason,
                created_at=timestamp,
                updated_at=timestamp,
            )
            for code, title, description, phase, owner, days, mandatory, reason in rows
        ]

    def approve_plan(self, case_id: str, expected_version: int, user_id: str) -> Plan:
        case = self.require_case(case_id)
        plan = self.current_plan(case)
        self.require_version(plan, expected_version)
        timestamp = now()
        plan.status = PlanStatus.ACTIVE
        plan.approved_by = user_id
        plan.approved_at = timestamp
        case.status = CaseStatus.ACTIVE
        case.progress = self.compute_progress(plan)
        case.updated_at = timestamp
        return plan

    def reject_plan(self, case_id: str, expected_version: int, reason: str) -> Plan:
        case = self.require_case(case_id)
        plan = self.current_plan(case)
        self.require_version(plan, expected_version)
        plan.status = PlanStatus.REJECTED
        plan.rejection_reason = reason
        case.status = CaseStatus.READY
        case.updated_at = now()
        return plan

    def complete_task(self, case_id: str, task_id: str, expected_version: int) -> PlanTask:
        case = self.require_case(case_id)
        plan = self.current_plan(case)
        self.require_version(plan, expected_version)
        if plan.status != PlanStatus.ACTIVE:
            raise ValueError("PLAN_NOT_ACTIVE")
        task = self.require_task(plan, task_id)
        if task.status == TaskStatus.COMPLETED:
            raise ValueError("TASK_ALREADY_COMPLETED")
        timestamp = now()
        task.status = TaskStatus.COMPLETED
        task.completed_at = timestamp
        task.updated_at = timestamp
        case.progress = self.compute_progress(plan)
        case.status = CaseStatus.COMPLETED if case.progress == 100 else CaseStatus.ACTIVE
        case.updated_at = timestamp
        return task

    def block_task(self, case_id: str, task_id: str, expected_version: int, category: BlockerCategory, comment: str) -> PlanTask:
        case = self.require_case(case_id)
        plan = self.current_plan(case)
        self.require_version(plan, expected_version)
        if plan.status != PlanStatus.ACTIVE:
            raise ValueError("PLAN_NOT_ACTIVE")
        task = self.require_task(plan, task_id)
        timestamp = now()
        task.status = TaskStatus.BLOCKED
        task.blocker_category = category
        task.blocker_comment = comment
        task.updated_at = timestamp
        case.progress = self.compute_progress(plan)
        case.updated_at = timestamp
        return task

    def ask_question(self, case_id: str, question: str) -> tuple[Question, AgentRun]:
        question_hash = hashlib.sha256(question.lower().encode()).hexdigest()[:16]
        semantic = f"ANSWER_QUESTION:{case_id}:{question_hash}:{uuid.uuid4().hex[:8]}"
        run = self.create_run(case_id, RunOperation.ANSWER_QUESTION, semantic, {"question": question})
        timestamp = now()
        q = Question(id=new_id("q"), case_id=case_id, run_id=run.id, question=question, status=RunStatus.RUNNING, created_at=timestamp)
        self.questions[q.id] = q
        case = self.require_case(case_id)
        case.questions.insert(0, q)
        return q, run

    def complete_question(self, question_id: str, answer: str | None = None, citations: list[str] | None = None) -> Question:
        question = self.questions[question_id]
        case = self.require_case(question.case_id)
        plan = case.plans[0] if case.plans else None
        due = ", ".join(task.title for task in (plan.tasks[:3] if plan else []))
        question.answer = answer or (
            f"For {case.employee_first_name}, the answer is based on the current case record, CV profile, and plan version "
            f"{plan.version if plan else 'not generated yet'}. Key related items: {due or 'no plan tasks yet'}."
        )
        question.citations = citations or ["Employee profile", "Current onboarding plan", "Document inventory"]
        question.status = RunStatus.COMPLETED
        question.answered_at = now()
        run = self.runs[question.run_id]
        run.status = RunStatus.COMPLETED
        run.completed_at = now()
        run.updated_at = now()
        run.result = {"question_id": question.id, "answer": question.answer}
        run.validation_status = "PASSED"
        return question

    def fail_question(self, question_id: str, code: str, message: str) -> Question:
        question = self.questions[question_id]
        question.status = RunStatus.FAILED
        question.answered_at = now()
        run = self.runs[question.run_id]
        run.status = RunStatus.FAILED
        run.error_code = code
        run.error_message = message
        run.completed_at = now()
        run.updated_at = run.completed_at
        run.validation_status = "FAILED"
        return question

    def compute_progress(self, plan: Plan) -> int:
        if not plan.tasks:
            return 0
        completed = len([task for task in plan.tasks if task.status == TaskStatus.COMPLETED])
        return round((completed / len(plan.tasks)) * 100)

    def agents_for(self, operation: RunOperation) -> list[str]:
        if operation == RunOperation.ANSWER_QUESTION:
            return ["Security Guard", "Case Context Agent", "Question Answering Agent"]
        if operation == RunOperation.ADAPT_PLAN:
            return ["Security Guard", "Planning and Adaptation Agent", "Validation Agent"]
        return ["Profile Analysis Agent", "Knowledge and Policy Agent", "Planning and Adaptation Agent", "Security Guard"]

    def require_case(self, case_id: str) -> OnboardingCase:
        case = self.cases.get(case_id)
        if not case:
            raise KeyError("CASE_NOT_FOUND")
        return case

    def require_run(self, run_id: str) -> AgentRun:
        run = self.runs.get(run_id)
        if not run:
            raise KeyError("RUN_NOT_FOUND")
        return run

    def current_plan(self, case: OnboardingCase) -> Plan:
        for plan in case.plans:
            if plan.status in {PlanStatus.UNDER_REVIEW, PlanStatus.ACTIVE, PlanStatus.APPROVED}:
                return plan
        if case.plans:
            return case.plans[0]
        raise ValueError("PLAN_NOT_FOUND")

    def require_task(self, plan: Plan, task_id: str) -> PlanTask:
        for task in plan.tasks:
            if task.id == task_id:
                return task
        raise KeyError("TASK_NOT_FOUND")

    def require_version(self, plan: Plan, expected_version: int) -> None:
        if plan.version != expected_version:
            raise ValueError("VERSION_CONFLICT")


store = DemoStore()
