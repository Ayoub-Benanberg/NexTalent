from __future__ import annotations

import httpx

from .schemas import HealthResponse


class A2AAdapter:
    def __init__(self, base_url: str, api_key: str, header_name: str = "X-A2A-API-Key") -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.header_name = header_name

    @property
    def configured(self) -> bool:
        return bool(self.base_url and self.api_key)

    async def health(self, mode: str) -> HealthResponse:
        if not self.configured:
            return HealthResponse(mode="real" if mode == "real" else "demo", status="integration-not-configured", ready=False, reference={})
        headers = {self.header_name: self.api_key}
        async with httpx.AsyncClient(timeout=8) as client:
            health = await client.get(f"{self.base_url}/healthz")
            ready = await client.get(f"{self.base_url}/readyz")
            agents = await client.get(f"{self.base_url}/orchestrator/agents", headers=headers)
        return HealthResponse(
            mode="real" if mode == "real" else "demo",
            status="ok" if health.is_success else "degraded",
            ready=ready.is_success and ready.json().get("status") == "ready",
            reference={"health": health.json(), "ready": ready.json(), "agents": agents.json() if agents.is_success else {}},
        )
