from enum import Enum

from pydantic import BaseModel, Field

DEFAULT_WEIGHTS: dict[str, float] = {
    "industry_fit": 0.25,
    "company_size_fit": 0.15,
    "geography_fit": 0.10,
    "technology_fit": 0.15,
    "pain_point_fit": 0.20,
    "buying_signals": 0.15,
}


class ICPCriteria(BaseModel):
    """Ideal Customer Profile definition (input)."""

    name: str
    description: str = ""
    industries: list[str] = Field(default_factory=list)
    company_size_min: int | None = None
    company_size_max: int | None = None
    geographies: list[str] = Field(default_factory=list)
    target_titles: list[str] = Field(default_factory=list)
    required_technologies: list[str] = Field(default_factory=list)
    pain_points: list[str] = Field(default_factory=list)
    disqualifiers: list[str] = Field(default_factory=list)
    weights: dict[str, float] = Field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    is_default: bool = False


class ICPProfile(ICPCriteria):
    id: str | None = None
    created_at: str | None = None


class LeadTier(str, Enum):
    hot = "hot"
    warm = "warm"
    cold = "cold"
    disqualified = "disqualified"


class CriterionScore(BaseModel):
    criterion: str  # must be one of DEFAULT_WEIGHTS keys
    score: float = Field(ge=0, le=10)
    rationale: str
    evidence: list[str] = Field(default_factory=list)


class ICPScore(BaseModel):
    """LLM fills criterion_scores etc.; overall_score/tier/qualified are recomputed in code."""

    overall_score: float = Field(default=0, ge=0, le=100)
    tier: LeadTier = LeadTier.cold
    qualified: bool = False
    criterion_scores: list[CriterionScore] = Field(default_factory=list)
    disqualifiers_triggered: list[str] = Field(default_factory=list)
    summary: str = ""
    recommended_persona: str | None = None
    recommended_angle: str | None = None
