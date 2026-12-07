import asyncio

from app.agent.scoring import finalize_score
from app.models import CriterionScore, ICPCriteria, ICPScore, LeadTier
from app.tools import TOOL_DECLARATIONS, execute_tool
from app.utils import extract_json, normalize_domain


def test_normalize_domain():
    assert normalize_domain("https://www.Acme.com/about") == "acme.com"
    assert normalize_domain("acme.io") == "acme.io"
    assert normalize_domain("") is None


def test_extract_json_fenced():
    assert extract_json('```json\n{"a": 1}\n```') == '{"a": 1}'


def test_scoring_weights_and_tiers():
    icp = ICPCriteria(name="t", weights={"industry_fit": 0.5, "technology_fit": 0.5})
    s = ICPScore(criterion_scores=[
        CriterionScore(criterion="industry_fit", score=10, rationale="x"),
        CriterionScore(criterion="technology_fit", score=6, rationale="y")])
    out = finalize_score(s, icp, 60)
    assert out.overall_score == 80.0 and out.tier == LeadTier.hot and out.qualified


def test_disqualifier_overrides():
    icp = ICPCriteria(name="t")
    s = ICPScore(criterion_scores=[CriterionScore(criterion="industry_fit", score=10, rationale="x")],
                 disqualifiers_triggered=["Government agency"])
    assert finalize_score(s, icp, 60).tier == LeadTier.disqualified


def test_three_tools_declared():
    assert [d["name"] for d in TOOL_DECLARATIONS] == ["web_search", "scrape_webpage", "find_company_signals"]


def test_scraper_blocks_private_hosts():
    result, ok, _ = asyncio.run(execute_tool("scrape_webpage", {"url": "http://127.0.0.1:8000"}))
    assert not ok and "error" in result


def test_unknown_tool():
    _, ok, _ = asyncio.run(execute_tool("nope", {}))
    assert not ok
