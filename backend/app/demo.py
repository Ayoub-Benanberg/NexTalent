from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .schemas import AgentExecution, AuditEvent, CaseState, Employee, OnboardingCase, OperationState, PlanTask

NOW = datetime(2026, 7, 23, 21, 30, tzinfo=timezone.utc)


def _case(idx: int, name: str, state: CaseState, decision: str, progress: int) -> OnboardingCase:
    employee = Employee(
        id=f"emp-{100 + idx}",
        name=name,
        role=["Product Engineer", "Security Analyst", "People Ops Partner", "Data Engineer"][idx % 4],
        department=["Engineering", "Security", "People", "Data"][idx % 4],
        manager=["Maya Chen", "Noah Idris", "Sofia Grant", "Eli Novak"][idx % 4],
        location=["Paris", "Remote EU", "New York", "London"][idx % 4],
        work_mode=["Hybrid", "Remote", "Office", "Hybrid"][idx % 4],
        start_date=f"2026-0{8 + idx % 2}-{10 + idx}",
    )
    agents = [
        AgentExecution(agent="profile", skill_id="get_employee_onboarding_profile", state=OperationState.completed, task_id=f"tsk-p-{idx}", summary="Profile context normalized."),
        AgentExecution(agent="knowledge", skill_id="get_role_onboarding_requirements", state=OperationState.failed if state == CaseState.blocked else OperationState.completed, task_id=f"tsk-k-{idx}", summary="Policy evidence linked to role requirements."),
        AgentExecution(agent="planning", skill_id="generate_onboarding_plan", state=OperationState.working if state == CaseState.active else OperationState.completed, task_id=f"tsk-pl-{idx}", summary="30 day plan assembled from verified artifacts."),
        AgentExecution(agent="security", skill_id="security_review", state=OperationState.blocked if decision == "BLOCK" else OperationState.completed, summary=f"Security Guard decision: {decision}."),
    ]
    return OnboardingCase(
        id=f"onb-{2000 + idx}",
        employee=employee,
        state=state,
        progress=progress,
        security_decision=decision,  # type: ignore[arg-type]
        last_updated=NOW - timedelta(hours=idx * 3),
        plan_summary="Role-specific onboarding plan with profile checks, policy citations, approvals, and manager milestones.",
        tasks=[
            PlanTask(id=f"t-{idx}-1", title="Verify identity and access baseline", owner="IT", due="Day 1", status="done"),
            PlanTask(id=f"t-{idx}-2", title="Complete role policy brief with citations", owner="Knowledge Agent", due="Day 2", status="working" if state == CaseState.active else "done", risk="medium"),
            PlanTask(id=f"t-{idx}-3", title="Manager approval for first-week plan", owner="HR", due="Day 3", status="approval" if state == CaseState.approval else "todo"),
            PlanTask(id=f"t-{idx}-4", title="Schedule adaptation review", owner="Planning Agent", due="Day 10", status="blocked" if state == CaseState.blocked else "todo", risk="high" if state == CaseState.blocked else "low"),
        ],
        agents=agents,
        audit=[
            AuditEvent(at=NOW - timedelta(hours=idx * 3 + 2), actor="dashboard", event="Case projection refreshed."),
            AuditEvent(at=NOW - timedelta(hours=idx * 3 + 1), actor="security-guard", event=f"Decision recorded: {decision}.", severity="warning" if decision == "REVIEW" else "critical" if decision == "BLOCK" else "info"),
        ],
    )


CASES = [
    _case(0, "Amina Belkacem", CaseState.active, "ALLOW", 46),
    _case(1, "Jon Bell", CaseState.input_required, "REVIEW", 18),
    _case(2, "Lina Park", CaseState.approval, "ALLOW", 71),
    _case(3, "Mateo Silva", CaseState.blocked, "BLOCK", 12),
    _case(4, "Priya Raman", CaseState.completed, "ALLOW", 100),
    _case(5, "Owen Clark", CaseState.canceled, "REVIEW", 33),
]

