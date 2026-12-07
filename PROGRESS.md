# Development Progress

Deadline: **2026-12-07**

## Completed
- [x] **Phase 1 – Foundation**: architecture, Supabase schema + default ICP seed, FastAPI foundation, Pydantic models, Gemini client, 3 research tools, `.env.example`, `requirements.txt`, README
- [x] **Phase 2 – Agent engine**: Gemini function-calling loop (parallel tools, iteration cap, trace), structured synthesis, deterministic ICP scoring, outreach generation, pipeline + persistence, sync/async endpoints, CLI
- [x] **Phase 3 – Dashboard** (`frontend/`): Next.js 14 + TS + Tailwind dark "Agent Studio"; URL + ICP forms (server default / saved / custom, sender identity); **live** research timeline (backend job events, polled); score gauge + criterion breakdown; company intelligence, news, contacts, sources; editable Email / Follow-up / LinkedIn tabs; server-side proxy (`/api/proxy`) so the API key never reaches the browser
- [x] **Phase 4 – Workflow**: CSV batch (max 5, `POST /api/v1/jobs/batch`); CSV + JSON export (browser session, approved-only variants, and DB export `GET /api/v1/export`); edit + regenerate-with-instruction; Pending Approval → Approve / Reject (persisted via `/api/v1/outreach/*`), Approval queue view
- [x] **Phase 5 – Docs & deploy config**: README (2 Mermaid diagrams, API table, setup, sample JSON), `docs/samples/`, `render.yaml`, `frontend/vercel.json`, `supabase/migration_002_approval.sql`
- [x] **Phase 6 – Review & tests**: contract checker, backend + frontend tests written, issues fixed (see log)

## Verification log
Environment of the build: no network, no pip/npm installs, no browser UI. Python 3.12, Node 22, TypeScript 6 (global), tsx.

| Item | Status | How |
|---|---|---|
| Python syntax of all modules/tests | ✅ verified | `python -m compileall` |
| Pure-Python tests (`tests/test_exporter.py`, `tests/test_contract.py`) | ✅ 5/5 pass | manual runner (pytest not installable) |
| Frontend↔backend contract (11 endpoint calls vs 17 routes, 17 shared model field-sets, status/channel/tier enums vs TS + `schema.sql`, CSV export columns) | ✅ pass; ✅ negative test (renamed route → caught) | `python -m scripts.check_contract` |
| Frontend unit tests (CSV parse/batch, CSV-injection safety, exports, timeline) | ✅ 7/7 pass | `tsx --test frontend/tests/lib.test.ts` |
| TypeScript type-check of all frontend source | ⚠️ passes only against **hand-written loose stubs** for React/Next | real `@types/react`/`next` not available; run `npm run typecheck` |
| Mermaid diagrams in README | ✅ both render | `mmdc` + headless Chromium |
| Sample JSON vs model fields; sample score recomputes to 80.0 | ✅ key/field check + arithmetic | ad-hoc script (pydantic unavailable) |
| Backend model/API/pipeline/engine tests (`test_samples`, `test_pipeline_engine`, `test_api`, `test_core`) | ❌ **written, never executed** | need `pip install -r requirements.txt` |
| Any live call: Gemini function calling + structured output, Supabase queries, Tavily/DuckDuckGo, real scraping | ❌ **unverified** | needs keys + network |
| `npm install`, `next build`, UI in a browser, Tailwind output | ❌ **unverified** | |
| Vercel / Render deployment, proxy timeout behaviour (`maxDuration = 60`) | ❌ **unverified** | |
| Supabase `schema.sql` / `migration_002_approval.sql` executed | ❌ **unverified** | |

## Do first on the laptop (in order)
1. `pip install -r requirements.txt && pytest -q` → fix anything red (backend tests were never run)
2. `.env` with `GEMINI_API_KEY`; `python -m scripts.analyze "<real company>" --website <site>` → confirm tool-calling + JSON parsing work (most likely drift: `google-genai` SDK details)
3. Supabase: run `schema.sql` (or `migration_002_approval.sql` if Phase 1 schema exists); add keys
4. `cd frontend && npm install && npm run typecheck && npm test && npm run dev` → click through: run, timeline, edit, approve, regenerate, batch, exports
5. Deploy backend (Render) then frontend (Vercel); set `API_KEY` / `BACKEND_API_KEY` / `CORS_ORIGINS`

## Pending / not built
- [ ] Live verification of everything marked ❌ above
- [ ] Persistent job store (jobs are in-memory; lost on restart; single instance only)
- [ ] Dashboard login / per-user data (currently single-tenant, no auth on the UI)
- [ ] Load a saved lead's history from the database into the UI (UI lists this browser's session; DB export exists)
- [ ] robots.txt handling, rate limiting, search-result caching
- [ ] Eval set of real companies + prompt tuning; sending integration (intentionally not built: drafts only)
