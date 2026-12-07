import asyncio
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

pytest.importorskip("pydantic_settings")
pytest.importorskip("httpx")
pytest.importorskip("google.genai")

from app.agent import engine as engine_mod  # noqa: E402
from app.agent.engine import LeadAgent, ResearchOutcome  # noqa: E402
from app.config import Settings, get_settings  # noqa: E402
from app.models import AnalyzeRequest, CompanyResearch, ICPScore, OutreachPackage  # noqa: E402
from app.services import pipeline  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent / "docs" / "samples"


def sample(name: str) -> dict:
    return {k: v for k, v in json.loads((SAMPLES / name).read_text()).items() if not k.startswith("_")}


@pytest.fixture(autouse=True)
def isolated_env(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)  # no .env picked up
    for k in ("GEMINI_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "TAVILY_API_KEY", "API_KEY"):
        monkeypatch.delenv(k, raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


class FakeAgent:
    qualified = True

    def __init__(self, *a, **k): ...

    async def research(self, company, website, icp, on_event=None):
        return ResearchOutcome(CompanyResearch.model_validate(sample("company_research.sample.json")), [], 2, 1.0)

    async def score(self, research, icp):
        s = ICPScore.model_validate(sample("icp_score.sample.json"))
        s.qualified = FakeAgent.qualified
        return s

    async def outreach(self, research, score, icp, sender):
        return OutreachPackage.model_validate(sample("outreach.sample.json"))


def run(req, events):
    return asyncio.run(pipeline.run_analysis(req, on_event=events.append))


def test_pipeline_qualified_produces_outreach_and_events(monkeypatch):
    monkeypatch.setattr(pipeline, "LeadAgent", FakeAgent)
    FakeAgent.qualified = True
    events: list[dict] = []
    res = run(AnalyzeRequest(company_name="ExampleCo"), events)
    assert res.outreach is not None and res.persisted is False
    assert any("not configured" in w for w in res.warnings)
    stages = [e["stage"] for e in events if e["type"] == "stage"]
    assert stages[0] == "icp" and "research" in stages and "scoring" in stages and "outreach" in stages and stages[-1] == "complete"


def test_pipeline_unqualified_skips_outreach(monkeypatch):
    monkeypatch.setattr(pipeline, "LeadAgent", FakeAgent)
    FakeAgent.qualified = False
    res = run(AnalyzeRequest(company_name="ExampleCo"), [])
    assert res.outreach is None and any("Outreach skipped" in w for w in res.warnings)


def test_pipeline_failure_emits_error_event(monkeypatch):
    class Boom(FakeAgent):
        async def research(self, *a, **k):
            raise RuntimeError("boom")

    monkeypatch.setattr(pipeline, "LeadAgent", Boom)
    events: list[dict] = []
    with pytest.raises(RuntimeError):
        run(AnalyzeRequest(company_name="X"), events)
    assert events[-1]["type"] == "error"


# ---- engine tool loop with a fake Gemini ----
def call_response():
    part = NS(function_call=NS(name="web_search", args={"query": "exampleco hq"}), text=None)
    return NS(candidates=[NS(content=NS(parts=[part]))], text=None)


def text_response(t="Findings: ExampleCo is SaaS."):
    return NS(candidates=[NS(content=NS(parts=[NS(function_call=None, text=t)]))], text=t)


class FakeGemini:
    def __init__(self, always_call=False):
        self.always_call, self.n = always_call, 0

    async def generate(self, contents, system, tools=None, **k):
        self.n += 1
        if tools is None:
            return text_response("Wrap-up notes")
        return call_response() if (self.always_call or self.n == 1) else text_response()

    async def generate_structured(self, prompt, schema, system=None, temperature=0.2):
        assert "ANALYST NOTES" in prompt
        return CompanyResearch.model_validate(sample("company_research.sample.json"))


async def fake_execute(name, args):
    return {"results": [{"title": "t", "url": "https://example.com", "snippet": "s"}]}, True, 7


@pytest.mark.parametrize("always_call,expected_iterations", [(False, 2), (True, 2)])
def test_engine_loop(monkeypatch, always_call, expected_iterations):
    monkeypatch.setattr(engine_mod, "execute_tool", fake_execute)
    agent = LeadAgent(gemini=FakeGemini(always_call), settings=Settings(agent_max_iterations=2, gemini_api_key="x"))
    events: list[dict] = []
    out = asyncio.run(agent.research("ExampleCo", None, pipeline.BUILTIN_ICP, on_event=events.append))
    assert out.iterations == expected_iterations
    assert out.trace and out.trace[0].name == "web_search" and out.trace[0].ok
    types = [e["type"] for e in events]
    assert "tool_call" in types and "tool_result" in types
    assert any(e["type"] == "stage" and e["stage"] == "synthesis" for e in events)
    call = next(e for e in events if e["type"] == "tool_call")
    result = next(e for e in events if e["type"] == "tool_result")
    assert call["call_id"] == result["call_id"]
