# NexTalent

NexTalent is a dashboard-safe React + FastAPI command center for AI-powered HR onboarding. It is implemented in this workspace and treats `HR-Onboarding-A2A` as a read-only integration reference.

## Reference Findings

The reference system is a FastAPI A2A 1.0 facade around Profile, Knowledge, and Planning Langflow executors. It exposes public Agent Cards at `/agents/{agent}/.well-known/agent-card.json`, protected A2A message/task/cancel routes, protected `/orchestrator/agents`, protected `/orchestrator/dispatch`, public `/healthz` and `/readyz`, and a separately authenticated `/mcp` Streamable HTTP endpoint. A2A uses `X-A2A-API-Key`; MCP uses `Authorization: Bearer <MCP_BEARER_TOKEN>`.

Requests move from an application backend into WF-01 orchestration, then through the MCP gateway or dispatcher to A2A agent calls. Profile and Knowledge can run in parallel; Planning starts after required artifacts. Task states include submitted, working, input required, completed, failed, canceled, rejected, and auth required. Final application callbacks remain outside A2A and must be authenticated by the owning application backend.

The inspected workflow exports contain: WF-01 orchestrator nodes for backend call, agent, parser, curl command, and MCP tools; WF-02 profile analysis with webhook/type conversion and a send-to-planning step; WF-03 knowledge RAG with validation router, MCP search/metadata tools, retrieval planner, evidence router, query reformulation, and answer generation; WF-04 planning flows for generate/revise/adapt routing; WF-05 security guard parsing ALLOW/REVIEW/BLOCK style decisions; W-06 knowledge ingestion with document splitting, embeddings, vector base, verification query, and diagnostic output.

## Current Workspace

The NexTalent workspace was empty. Brand assets were found in the sibling `logos` folder, and workflow JSON exports were found in the sibling `workflows` folder. The implemented app now contains:

- `backend`: dashboard-safe FastAPI API, typed schemas, deterministic demo data, A2A adapter.
- `frontend`: React, TypeScript, Vite, TanStack Query, React Router, Zod, Lucide, Framer Motion.
- `docker-compose.yml`: runs the two NexTalent services.

## Design Direction

Selected direction: Command Center + Journey Map. It uses the NexTalent logo language: navy authority, teal growth/agent motion, circuit-like rails, dense operational rows, and clear human-vs-agent context. The UI avoids generic KPI dashboards by foregrounding cases, execution rails, plan tasks, approvals, and security decisions.

## Run

```bash
cp .env.example .env
docker compose up --build
```

Open:

- Frontend: `http://localhost:8088`
- Backend health: `http://localhost:8000/api/health`

For local frontend development:

```bash
cd frontend
npm install
npm run dev
```

For backend development:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

## Modes

`NEXTALENT_MODE=demo` enables deterministic demo data. Demo mode is explicit in the UI and does not silently replace failed real requests.

`NEXTALENT_MODE=real` requires:

- `A2A_BASE_URL`
- `A2A_API_KEY`
- `A2A_API_KEY_HEADER`

The browser never calls the A2A service, MCP gateway, Langflow, or any secret-bearing endpoint directly.

## Dashboard API

- `GET /api/health`
- `GET /api/cases?q=&state=&sort=`
- `GET /api/cases/{case_id}`
- `POST /api/operations/generate-plan`

`POST /api/operations/generate-plan` accepts a dashboard-safe request with `employee_id`, `onboarding_id`, optional `tenant_id`, `locale`, `notes`, and `idempotency_key`. In real mode, the backend constructs the full A2A dispatcher payload and calls `/orchestrator/dispatch`.

## Security Notes

Do not put `A2A_API_KEY`, MCP bearer tokens, Langflow keys, flow IDs, or database credentials in frontend environment variables. Production authentication is not implemented in this Phase 1 slice; the backend marks requests as a development identity and should be connected to real auth before production use.

