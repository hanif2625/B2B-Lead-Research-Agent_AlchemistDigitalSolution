import json
import time
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("pydantic_settings")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.models import CompanyResearch, DraftMessage, ICPScore, LeadAnalysis, OutreachMessage, OutreachPackage  # noqa: E402
from app.services import jobs as jobs_mod  # noqa: E402
from app.services import pipeline  # noqa: E402
from app.services import repository as repo  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent / "docs" / "samples"
ENV_KEYS = ("GEMINI_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "API_KEY", "TAVILY_API_KEY")


def sample(name: str) -> dict:
    return {k: v for k, v in json.loads((SAMPLES / name).read_text()).items() if not k.startswith("_")}


@pytest.fixture
def make_client(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # make sure a developer's real .env is not read

    def _make(**env):
        for k in ENV_KEYS:
            monkeypatch.delenv(k, raising=False)
        for k, v in env.items():
            monkeypatch.setenv(k, v)
        get_settings.cache_clear()
        jobs_mod._manager = None
        from app.main import app
        return TestClient(app)

    yield _make
    get_settings.cache_clear()
    jobs_mod._manager = None


def fake_analysis(company="ExampleCo") -> LeadAnalysis:
    return LeadAnalysis(company_name=company, research=CompanyResearch.model_validate(sample("company_research.sample.json")),
                        icp_score=ICPScore.model_validate(sample("icp_score.sample.json")),
                        outreach=OutreachPackage.model_validate(sample("outreach.sample.json")))


def wait_for(client, job_id, status="completed", timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        snap = client.get(f"/api/v1/jobs/{job_id}").json()
        if snap["status"] == status:
            return snap
        time.sleep(0.05)
    raise AssertionError(f"job never reached {status}: {snap}")


def test_health_reports_config(make_client):
    body = make_client().get("/health").json()
    assert body["status"] == "ok" and body["gemini_configured"] is False and body["supabase_configured"] is False


def test_job_rejected_without_gemini_key(make_client):
    r = make_client().post("/api/v1/jobs", json={"company_name": "X"})
    assert r.status_code == 503 and "GEMINI_API_KEY" in r.json()["detail"]


def test_job_lifecycle_with_live_events(make_client, monkeypatch):
    async def fake_run(req, lead_id=None, run_id=None, on_event=None):
        on_event({"type": "stage", "stage": "research", "message": "Researching"})
        on_event({"type": "tool_call", "call_id": "1-0", "name": "web_search", "args": {"query": "q"}})
        on_event({"type": "tool_result", "call_id": "1-0", "name": "web_search", "ok": True, "duration_ms": 3, "preview": "{}"})
        return fake_analysis(req.company_name)

    monkeypatch.setattr(pipeline, "run_analysis", fake_run)
    with make_client(GEMINI_API_KEY="k") as c:
        r = c.post("/api/v1/jobs", json={"company_name": "ExampleCo"})
        assert r.status_code == 202
        snap = wait_for(c, r.json()["job_id"])
        types = [e["type"] for e in snap["events"]]
        assert types[:2] == ["queued", "started"] and "tool_call" in types and "tool_result" in types
        assert [e["seq"] for e in snap["events"]] == list(range(1, len(types) + 1))
        assert snap["result"]["icp_score"]["tier"] == "hot"
        assert c.get("/api/v1/jobs/nope").status_code == 404


def test_failed_job_reports_error(make_client, monkeypatch):
    async def boom(req, lead_id=None, run_id=None, on_event=None):
        raise ValueError("bad icp")

    monkeypatch.setattr(pipeline, "run_analysis", boom)
    with make_client(GEMINI_API_KEY="k") as c:
        snap = wait_for(c, c.post("/api/v1/jobs", json={"company_name": "X"}).json()["job_id"], "failed")
        assert snap["error"] == "bad icp" and snap["events"][-1]["type"] == "error"


def test_batch_limit_and_acceptance(make_client, monkeypatch):
    async def fake_run(req, lead_id=None, run_id=None, on_event=None):
        return fake_analysis(req.company_name)

    monkeypatch.setattr(pipeline, "run_analysis", fake_run)
    with make_client(GEMINI_API_KEY="k") as c:
        too_many = {"items": [{"company_name": f"C{i}"} for i in range(6)]}
        assert c.post("/api/v1/jobs/batch", json=too_many).status_code == 400
        ok = c.post("/api/v1/jobs/batch", json={"items": [{"company_name": "A"}, {"company_name": "B"}]})
        assert ok.status_code == 202 and len(ok.json()["jobs"]) == 2
        assert c.post("/api/v1/jobs/batch", json={"items": []}).status_code == 422


def test_api_key_enforced(make_client):
    c = make_client(API_KEY="secret")
    assert c.get("/api/v1/jobs/x").status_code == 401
    assert c.get("/api/v1/jobs/x", headers={"X-API-Key": "wrong"}).status_code == 401
    assert c.get("/api/v1/jobs/x", headers={"X-API-Key": "secret"}).status_code == 404
    assert c.get("/health").status_code == 200  # health stays open


def test_outreach_edit_approve_reject(make_client, monkeypatch):
    calls: list[tuple] = []
    row = {"id": "m1", "status": "pending_approval"}
    monkeypatch.setattr(repo, "update_outreach", lambda i, s, b: calls.append(("edit", i, s, b)) or (row if i == "m1" else None))
    monkeypatch.setattr(repo, "set_outreach_status", lambda i, st, reason=None: calls.append((st, i, reason)) or (row if i == "m1" else None))
    c = make_client()
    assert c.patch("/api/v1/outreach/m1", json={"subject": "S", "body": "B"}).status_code == 200
    assert c.patch("/api/v1/outreach/m1", json={"body": ""}).status_code == 422
    assert c.post("/api/v1/outreach/m1/approve").status_code == 200
    assert c.post("/api/v1/outreach/m1/reject", json={"reason": "tone"}).status_code == 200
    assert c.post("/api/v1/outreach/m1/reject").status_code == 200  # reason optional
    assert c.post("/api/v1/outreach/zzz/approve").status_code == 404
    assert ("edit", "m1", "S", "B") in calls and ("approved", "m1", None) in calls and ("rejected", "m1", "tone") in calls


def test_outreach_requires_database_when_unconfigured(make_client):
    # real repository with no Supabase configured -> clear 503, not a crash
    assert make_client().post("/api/v1/outreach/m1/approve").status_code == 503


def test_regenerate_is_stateless(make_client, monkeypatch):
    class FakeAgent:
        async def regenerate_message(self, research, score, icp, sender, channel, instruction, current=None):
            assert instruction == "shorter" and isinstance(current, DraftMessage)
            return OutreachMessage(channel=channel, subject=None, body="new body", call_to_action="cta")

    from app.routers import outreach as outreach_router
    monkeypatch.setattr(outreach_router, "LeadAgent", FakeAgent)
    body = {"research": sample("company_research.sample.json"), "icp_score": sample("icp_score.sample.json"),
            "channel": "linkedin_dm", "instruction": "shorter", "current_message": {"subject": None, "body": "old"}}
    r = make_client().post("/api/v1/outreach/regenerate", json=body)
    assert r.status_code == 200 and r.json()["body"] == "new body" and r.json()["status"] == "pending_approval"
    assert make_client().post("/api/v1/outreach/regenerate", json={**body, "channel": "sms"}).status_code == 422


def test_export_csv_and_json(make_client, monkeypatch):
    leads = [{"id": "L1", "company_name": "AlphaCo", "website": "a.test", "status": "outreach_ready"}]
    runs = [{"id": "R1", "lead_id": "L1", "research": {"industry": "SaaS"}}]
    scores = [{"lead_id": "L1", "overall_score": 90, "tier": "hot", "qualified": True, "score": {"summary": "ok"}}]
    msgs = [{"id": "m1", "lead_id": "L1", "run_id": "R1", "channel": "email", "status": "approved", "subject": "S", "body": "B"}]
    monkeypatch.setattr(repo, "export_data", lambda limit=200: (leads, scores, runs, msgs))
    c = make_client()
    r = c.get("/api/v1/export?format=csv")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"] and "AlphaCo" in r.text
    j = c.get("/api/v1/export?format=json&approval_status=approved").json()
    assert j[0]["outreach"][0]["status"] == "approved"
    assert c.get("/api/v1/export?format=json&approval_status=rejected").json() == []
    assert c.get("/api/v1/export?format=xml").status_code == 422
