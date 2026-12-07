from pydantic import BaseModel, Field


class NewsItem(BaseModel):
    title: str
    url: str | None = None
    summary: str = ""
    date: str | None = None
    signal_type: str = "news"  # news | funding | hiring | leadership | product | partnership


class ContactPerson(BaseModel):
    name: str
    title: str | None = None
    linkedin_url: str | None = None
    source_url: str | None = None
    relevance: str = ""


class CompanyResearch(BaseModel):
    """Structured output of the research phase. Only include facts supported by tool results."""

    company_name: str
    website: str | None = None
    description: str = ""
    industry: str | None = None
    sub_industry: str | None = None
    headquarters: str | None = None
    founded_year: int | None = None
    employee_count_estimate: str | None = None  # e.g. "200-500"
    funding_stage: str | None = None
    total_funding: str | None = None
    business_model: str | None = None
    target_customers: str | None = None
    products_services: list[str] = Field(default_factory=list)
    technologies: list[str] = Field(default_factory=list)
    recent_news: list[NewsItem] = Field(default_factory=list)
    hiring_signals: list[str] = Field(default_factory=list)
    buying_signals: list[str] = Field(default_factory=list)
    likely_pain_points: list[str] = Field(default_factory=list)
    key_contacts: list[ContactPerson] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)
    research_confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    research_gaps: list[str] = Field(default_factory=list)
