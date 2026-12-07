import json
from pathlib import Path

import pytest

pytest.importorskip("pydantic")

from app.agent.scoring import finalize_score  # noqa: E402
from app.models import CompanyResearch, ICPCriteria, ICPScore, LeadTier, OutreachPackage  # noqa: E402

SAMPLES = Path(__file__).resolve().parent.parent / "docs" / "samples"


def load(name: str) -> dict:
    return {k: v for k, v in json.loads((SAMPLES / name).read_text()).items() if not k.startswith("_")}


def test_research_sample_valid():
    assert CompanyResearch.model_validate(load("company_research.sample.json")).company_name == "ExampleCo"


def test_outreach_sample_valid():
    pkg = OutreachPackage.model_validate(load("outreach.sample.json"))
    assert pkg.primary_email.status == "pending_approval" and pkg.linkedin_message.subject is None


def test_score_sample_matches_deterministic_scoring():
    score = ICPScore.model_validate(load("icp_score.sample.json"))
    score.overall_score = 0
    out = finalize_score(score, ICPCriteria(name="default"), 60)
    assert out.overall_score == 80.0 and out.tier == LeadTier.hot and out.qualified
