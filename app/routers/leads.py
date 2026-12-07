import asyncio
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query

from app.config import get_settings
from app.deps import require_api_key
from app.models import AnalyzeRequest, AsyncRunAccepted, LeadAnalysis
from app.services import pipeline
from app.services import repository as repo

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["leads"], dependencies=[Depends(require_api_key)])


@router.post("/leads/analyze", response_model=LeadAnalysis)
async def analyze(req: AnalyzeRequest):
    """Synchronous full pipeline (research -> ICP score -> outreach). Takes ~20-90s."""
    return await pipeline.run_analysis(req)


async def _bg(req: AnalyzeRequest, lead_id: str, run_id: str):
    try:
        await pipeline.run_analysis(req, lead_id, run_id)
    except Exception:  # already logged + run marked failed in pipeline
        logger.error("Background run %s failed", run_id)


@router.post("/leads/analyze/async", response_model=AsyncRunAccepted, status_code=202)
async def analyze_async(req: AnalyzeRequest, background: BackgroundTasks):
    """Queue a run (requires Supabase). Poll GET /api/v1/runs/{run_id}."""
    s = get_settings()
    if not s.supabase_configured:
        raise HTTPException(503, "Async runs need Supabase configured.")
    icp, icp_id = await pipeline.resolve_icp(req, True)
    lead = await asyncio.to_thread(repo.upsert_lead, req.company_name, req.website)
    run = await asyncio.to_thread(repo.create_run, lead["id"], icp_id, s.gemini_model)
    background.add_task(_bg, req.model_copy(update={"icp": icp}), lead["id"], run["id"])
    return AsyncRunAccepted(lead_id=lead["id"], run_id=run["id"])


@router.get("/leads")
async def list_leads(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0), tier: str | None = None):
    return await asyncio.to_thread(repo.list_leads, limit, offset, tier)


@router.get("/leads/{lead_id}")
async def lead_detail(lead_id: str):
    row = await asyncio.to_thread(repo.get_lead_detail, lead_id)
    if not row:
        raise HTTPException(404, "Lead not found")
    return row


@router.get("/runs/{run_id}")
async def run_status(run_id: str):
    row = await asyncio.to_thread(repo.get_run, run_id)
    if not row:
        raise HTTPException(404, "Run not found")
    return row
