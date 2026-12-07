from typing import Literal

from pydantic import BaseModel, Field

from app.models.company import CompanyResearch
from app.models.icp import ICPCriteria, ICPScore
from app.models.outreach import DraftMessage, OutreachChannel, OutreachPackage, SenderProfile


class ToolCallRecord(BaseModel):
    name: str
    args: dict
    ok: bool
    duration_ms: int
    result_preview: str = ""


class AnalyzeRequest(BaseModel):
    company_name: str = Field(min_length=1)
    website: str | None = None
    icp_id: str | None = None
    icp: ICPCriteria | None = None  # inline ICP (takes priority over icp_id)
    generate_outreach: bool = True
    sender: SenderProfile | None = None  # falls back to SENDER_* env vars


class LeadAnalysis(BaseModel):
    lead_id: str | None = None
    run_id: str | None = None
    company_name: str
    website: str | None = None
    research: CompanyResearch
    icp_score: ICPScore
    outreach: OutreachPackage | None = None
    tool_trace: list[ToolCallRecord] = Field(default_factory=list)
    iterations: int = 0
    duration_seconds: float = 0
    persisted: bool = False
    warnings: list[str] = Field(default_factory=list)


class AsyncRunAccepted(BaseModel):
    lead_id: str
    run_id: str
    status: str = "queued"


# ----- live jobs (in-memory progress tracking; powers the dashboard timeline) -----
JobStatus = Literal["queued", "running", "completed", "failed"]


class JobAccepted(BaseModel):
    job_id: str
    status: JobStatus = "queued"
    company_name: str


class BatchRequest(BaseModel):
    items: list[AnalyzeRequest] = Field(min_length=1)


class BatchAccepted(BaseModel):
    jobs: list[JobAccepted]


class JobSnapshot(BaseModel):
    job_id: str
    status: JobStatus
    company_name: str
    created_at: str
    updated_at: str
    events: list[dict] = Field(default_factory=list)
    result: LeadAnalysis | None = None
    error: str | None = None


# ----- outreach regeneration -----
class RegenerateRequest(BaseModel):
    research: CompanyResearch
    icp_score: ICPScore
    channel: OutreachChannel
    instruction: str = Field(default="", max_length=1000)
    current_message: DraftMessage | None = None
    icp: ICPCriteria | None = None
    icp_id: str | None = None
    sender: SenderProfile | None = None
    lead_id: str | None = None
    run_id: str | None = None
    message_id: str | None = None
