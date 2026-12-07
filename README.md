# Autonomous B2B Lead Research, ICP Qualification & Personalized Outreach Agent

Enter a company URL. A Gemini 2.5 Flash agent researches the company with live web tools, scores it against your
Ideal Customer Profile (ICP), drafts personalized outreach, and holds every message in an **approval queue** until a
human approves it. Backend: FastAPI + Supabase. Frontend: Next.js + TypeScript + Tailwind ("Agent Studio").

> **Verification status:** see [Verification & known limitations](#verification--known-limitations). Nothing in this
> repo has been exercised against live Gemini, Supabase or the open web yet â€” do the checklist there first.

## Architecture

```mermaid
flowchart LR
    U[User / Browser] --> FE[Next.js Agent Studio<br/>Vercel]
    FE -- "/api/proxy/* (adds X-API-Key)" --> API[FastAPI backend<br/>Render]
    API --> JOBS[Job manager<br/>in-memory progress events]
    JOBS --> PIPE[Pipeline]
    PIPE --> AGENT[LeadAgent<br/>Gemini 2.5 Flash]
    AGENT -- function calling --> T1[web_search]
    AGENT -- function calling --> T2[scrape_webpage]
    AGENT -- function calling --> T3[find_company_signals]
    T1 --> WEB[(Tavily or DuckDuckGo)]
    T2 --> SITE[(Company websites<br/>SSRF-guarded)]
    T3 --> T1
    PIPE --> DB[(Supabase PostgreSQL<br/>leads, runs, scores, outreach)]
    API --> DB
```

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Next.js proxy
    participant A as FastAPI
    participant G as Gemini
    participant S as Supabase
    B->>P: POST /api/proxy/api/v1/jobs
    P->>A: POST /api/v1/jobs (X-API-Key)
    A-->>B: 202 {job_id}
    loop every 1.5s
        B->>A: GET /api/v1/jobs/{id}
        A-->>B: status + live events
    end
    A->>G: research loop (tools)
    G-->>A: function calls / notes
    A->>G: structure research, score, draft outreach (JSON mode)
    A->>S: save run, score, messages (pending_approval)
    B->>A: PATCH / approve / reject / regenerate
    A->>S: update message status
```

**Design choices**
- Manual tool loop: every tool call is logged, time-boxed and capped (`AGENT_MAX_ITERATIONS`).
- Structured outputs are separate JSON-mode calls validated by Pydantic (tools + JSON mode are not combined).
- The overall ICP score is computed **in code** from weighted criterion scores, not by the LLM.
- Outreach is only drafted for qualified leads (`MIN_ICP_SCORE_FOR_OUTREACH`), and nothing is ever sent: messages are
  drafts that move `pending_approval â†’ approved | rejected`; any edit returns a message to `pending_approval`.
- The scraper refuses private/loopback addresses (SSRF guard) and re-checks every redirect hop.
- The browser never sees the backend key: Next.js proxies `/api/proxy/*` and adds `X-API-Key` server-side.

## Repository layout

```
app/                     FastAPI backend
  main.py config.py db.py deps.py events.py exceptions.py utils.py
  models/    company.py icp.py outreach.py api.py
  llm/       gemini_client.py
  tools/     web_search.py web_scraper.py company_signals.py registry.py
  agent/     engine.py prompts.py scoring.py
  services/  pipeline.py jobs.py repository.py exporter.py
  routers/   health.py icps.py leads.py jobs.py outreach.py export.py
frontend/                Next.js 14 + TypeScript + Tailwind dashboard
  app/ (page, layout, api/proxy)  components/  lib/  tests/
supabase/schema.sql      Full schema (fresh installs) + migration_002_approval.sql (upgrade from Phase 1)
docs/samples/            Illustrative JSON samples (fictional company)
scripts/                 analyze.py (CLI) Â· check_contract.py (frontend<->backend contract check)
tests/                   Backend tests
render.yaml              Render blueprint (backend)      frontend/vercel.json   Vercel config (frontend)
PROGRESS.md              Phase tracker
```

## Setup

### Backend (Python 3.11+)

```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                      # fill in keys
```

| Need | Where | Env var |
|---|---|---|
| Gemini key | https://aistudio.google.com/apikey | `GEMINI_API_KEY` |
| Supabase project | run `supabase/schema.sql` in the SQL editor; copy URL + **service role** key | `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` |
| Better search (optional) | https://tavily.com | `TAVILY_API_KEY` (else DuckDuckGo fallback) |

Already ran the Phase 1 schema? Run `supabase/migration_002_approval.sql` once instead of re-running everything.
Gemini alone is enough to try the agent; without Supabase results are returned but not saved (and approvals live only in the browser).

```bash
uvicorn app.main:app --reload            # http://localhost:8000/docs
python -m scripts.analyze "HubSpot" --website hubspot.com   # CLI, no server/DB needed
```

### Frontend (Node 18.17+ / 20+)

```bash
cd frontend
cp .env.example .env.local        # BACKEND_URL=http://127.0.0.1:8000 (and BACKEND_API_KEY if you set API_KEY)
npm install
npm run dev                       # http://localhost:3000
```

## Using Agent Studio

1. **Studio** â†’ enter a company URL (name optional) â†’ choose an ICP (server default, a saved one, or custom) â†’ *Run research agent*.
2. Watch the **research timeline** (stages, each tool call with duration, result previews) update live.
3. Review the **ICP score**, per-criterion breakdown, company intelligence, news/signals, contacts and sources.
4. Edit **Email / Follow-up / LinkedIn** drafts, *Regenerate with instruction*, then **Approve** or **Reject**.
5. **CSV batch**: upload a CSV with `company_name,website` (max 5 rows) â€” jobs run with limited concurrency.
6. **Approval queue** lists every draft by status. **Export** buttons produce CSV/JSON (all, or approved-only).

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Config status |
| POST | `/api/v1/jobs` | Start analysis â†’ `{job_id}` (202) |
| POST | `/api/v1/jobs/batch` | Start up to `MAX_BATCH_SIZE` analyses |
| GET | `/api/v1/jobs/{job_id}` | Live events + final result |
| POST | `/api/v1/outreach/regenerate` | Rewrite one message (stateless) |
| PATCH | `/api/v1/outreach/{id}` | Edit text (resets to pending) |
| POST | `/api/v1/outreach/{id}/approve` Â· `/reject` | Approval workflow |
| GET | `/api/v1/export?format=csv\|json&approval_status=` | Export persisted leads |
| POST/GET | `/api/v1/icps` Â· `/api/v1/icps/{id}` | Manage ICPs |
| POST | `/api/v1/leads/analyze` Â· `/analyze/async` | Phase 2 synchronous / queued runs (kept) |
| GET | `/api/v1/leads` Â· `/leads/{id}` Â· `/runs/{id}` | Browse persisted data |

Auth: set `API_KEY` on the backend; clients send `X-API-Key`. Empty = open (local dev only).

## Sample data

`docs/samples/*.sample.json` show the exact shapes returned by the API. They describe a **fictional company
(example.com)** and are documentation only; tests validate them against the Pydantic models. Real output depends on
live research. Shortened excerpt of an outreach message (always created as `pending_approval`):

```json
{
  "id": null,
  "status": "pending_approval",
  "channel": "email",
  "subject": "Ramping ExampleCo's new SDR team",
  "body": "Hi Jane, ...",
  "personalization_hooks": ["Series C announcement", "Hiring 6 SDRs"]
}
```

## Deployment

**Backend â†’ Render** (`render.yaml`): New â†’ Blueprint â†’ select the repo. Set secrets in the dashboard:
`GEMINI_API_KEY`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `API_KEY`, `CORS_ORIGINS`, optional `TAVILY_API_KEY`,
`SENDER_*`. Health check is `/health`. Keep **one instance / one worker**.

**Frontend â†’ Vercel**: Import the repo, set **Root Directory = `frontend`**, framework Next.js, and add env vars
`BACKEND_URL=https://<your-render-service>.onrender.com` and `BACKEND_API_KEY=<same as API_KEY>`.
Redeploy after changing env vars. The proxy route sets `maxDuration = 60`; analyses run as background jobs polled by
the browser, so long runs don't hold a single request open.

## Testing

```bash
pytest -q                                   # backend (some tests skip if optional packages are missing)
python -m scripts.check_contract            # frontend<->backend contract (stdlib only)
cd frontend && npm test && npm run typecheck
```

## Verification & known limitations
Latest verification performed on the local Windows development environment:
- Backend: Python compilation passed; `python -m pytest -q` — **30 tests passed**.
- Frontend: **7 unit tests passed**.
- TypeScript type-check: passed.
- Next.js production build: passed.
- Contract checker: passed, including its deliberate-break detection test.
- Browser UI: manually checked; responsive layout and main Agent Studio workflow reviewed.
- Supabase: project connected; lead, ICP, score, outreach and research-run records verified.
- CSV, JSON, Approved CSV and Approved JSON exports manually tested.
- GitHub repository published successfully.
- Render/Vercel deployment: **not completed**. Render requires card verification, and no payment card was available.
- Gemini: live requests were attempted, but some failed with `503 UNAVAILABLE` due to service availability. Live AI research is therefore not consistently verified.
### Known limitations
- In-memory jobs are lost on restart and are not shared between workers/instances (results are safe in Supabase once saved).
- Without Supabase, approvals/edits exist only in the browser's localStorage.
- The dashboard itself has **no user login**: anyone who can open the Vercel URL can spend your Gemini quota. Enable Vercel Deployment Protection / a password, or add auth, before sharing the link.
- Scraping does not yet respect `robots.txt`; review site terms and email-compliance rules (CAN-SPAM/GDPR) before sending anything.
- Contact names come only from public pages found by search; verify before use. The agent never sends messages.
