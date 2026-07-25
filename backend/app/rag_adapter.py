from __future__ import annotations

import os
from typing import Any

import httpx

from .schemas import OnboardingCase, Plan


class RagAdapter:
    def __init__(self) -> None:
        self.flow_id = os.getenv("RAG_WORKFLOW_ID", "f2c9bb1f-e36a-4a03-bab8-ecdab99b39f3").strip()
        self.base_url = os.getenv("LANGFLOW_BASE_URL", os.getenv("WORKFLOW_BASE_URL", "")).rstrip("/")
        self.url = os.getenv("RAG_WORKFLOW_URL", "").strip() or self.default_langflow_url()
        self.api_key = os.getenv("RAG_WORKFLOW_API_KEY", "").strip()
        self.header_name = os.getenv("RAG_WORKFLOW_API_KEY_HEADER", "Authorization").strip()
        self.timeout_seconds = float(os.getenv("RAG_WORKFLOW_TIMEOUT_SECONDS", "30"))

    def default_langflow_url(self) -> str:
        if not self.base_url or not self.flow_id:
            return ""
        return f"{self.base_url}/api/v1/run/{self.flow_id}"

    @property
    def configured(self) -> bool:
        return bool(self.url)

    @property
    def uses_webhook_callback(self) -> bool:
        return "/webhook/" in self.url

    async def answer_question(
        self,
        case: OnboardingCase,
        plan: Plan | None,
        run_id: str,
        request_id: str,
        question: str,
        callback_url: str,
    ) -> dict[str, Any]:
        if not self.configured:
            raise RuntimeError("RAG_WORKFLOW_NOT_CONFIGURED")
        headers: dict[str, str] = {"Content-Type": "application/json"}
        if self.api_key:
            headers[self.header_name] = self.api_key if self.header_name.lower() != "authorization" else f"Bearer {self.api_key}"
        workflow_input = {
            "run_id": run_id,
            "request_id": request_id,
            "case_id": case.id,
            "operation": "ANSWER_QUESTION",
            "question": question,
            "callback_url": callback_url,
            "context": {
                "case": {
                    "id": case.id,
                    "employee_name": case.employee_name,
                    "employee_email": case.employee_email,
                    "job_title": case.job_title,
                    "department": case.department,
                    "location": case.location,
                    "preferred_language": case.preferred_language,
                    "start_date": case.start_date.isoformat(),
                    "status": case.status,
                    "progress": case.progress,
                },
                "documents": [
                    {
                        "id": doc.id,
                        "type": doc.document_type,
                        "name": doc.original_name,
                        "status": doc.processing_status,
                        "text_preview": doc.extracted_text_preview,
                    }
                    for doc in case.documents
                ],
                "employee_profile": case.employee_profile.model_dump(mode="json") if case.employee_profile else None,
                "current_plan": plan.model_dump(mode="json") if plan else None,
                "recent_questions": [
                    {"question": item.question, "answer": item.answer}
                    for item in case.questions[:5]
                    if item.answer
                ],
            },
            "guardrails": {
                "case_scoped_only": True,
                "no_plan_mutation": True,
                "no_secret_disclosure": True,
                "no_hidden_reasoning": True,
            },
        }
        payload = workflow_input if self.uses_webhook_callback else {
            "input_value": json_dumps(workflow_input),
            "input_type": "chat",
            "output_type": "chat",
            "tweaks": {},
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(self.url, headers=headers, json=payload)
        response.raise_for_status()
        if self.uses_webhook_callback:
            raw = response.json() if response.content else {}
            if is_webhook_ack(raw):
                return {"dispatched": True, "raw": raw}
            try:
                return normalize_rag_response(raw)
            except ValueError:
                return {"dispatched": True, "raw": raw}
        return normalize_rag_response(response.json())


def normalize_rag_response(raw: dict[str, Any]) -> dict[str, Any]:
    answer = raw.get("answer") or raw.get("output") or raw.get("response") or raw.get("text") or extract_langflow_text(raw)
    if isinstance(answer, dict):
        answer = answer.get("answer") or answer.get("text") or str(answer)
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("RAG_RESPONSE_MISSING_ANSWER")

    citations_raw = raw.get("citations") or raw.get("sources") or raw.get("references") or []
    citations: list[str] = []
    if isinstance(citations_raw, list):
        for item in citations_raw:
            if isinstance(item, str):
                citations.append(item)
            elif isinstance(item, dict):
                label = item.get("title") or item.get("name") or item.get("source") or item.get("id")
                if label:
                    citations.append(str(label))
    return {"answer": answer.strip(), "citations": citations[:8], "raw": raw}


def is_webhook_ack(raw: dict[str, Any]) -> bool:
    message = str(raw.get("message", "")).lower()
    status = str(raw.get("status", "")).lower()
    return (
        status in {"in progress", "running", "pending", "accepted"}
        or "task started" in message
        or "background" in message
    )


def extract_langflow_text(value: Any) -> str | None:
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, list):
        for item in value:
            found = extract_langflow_text(item)
            if found:
                return found
    if isinstance(value, dict):
        for key in ("text", "message", "content", "result", "output", "answer"):
            if key in value:
                found = extract_langflow_text(value[key])
                if found:
                    return found
        for key in ("outputs", "results", "data"):
            if key in value:
                found = extract_langflow_text(value[key])
                if found:
                    return found
    return None


def json_dumps(value: dict[str, Any]) -> str:
    import json

    return json.dumps(value, ensure_ascii=False, default=str)
