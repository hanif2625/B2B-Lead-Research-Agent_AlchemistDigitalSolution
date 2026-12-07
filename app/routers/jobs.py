from fastapi import APIRouter, Depends, HTTPException

from app.config import get_settings
from app.deps import require_api_key
from app.exceptions import ConfigError
from app.models import AnalyzeRequest, BatchAccepted, BatchRequest, JobAccepted, JobSnapshot
from app.services.jobs import get_manager

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"], dependencies=[Depends(require_api_key)])


def _require_gemini() -> None:
    if not get_settings().gemini_configured:
        raise ConfigError("GEMINI_API_KEY is not set on the server. Add it to the backend environment.")


def _accepted(job) -> JobAccepted:
    return JobAccepted(job_id=job.id, status=job.status, company_name=job.request.company_name)


@router.post("", response_model=JobAccepted, status_code=202)
async def create_job(req: AnalyzeRequest):
    """Start an analysis in the background. Poll GET /api/v1/jobs/{job_id} for live events + result."""
    _require_gemini()
    return _accepted(get_manager().submit(req))


@router.post("/batch", response_model=BatchAccepted, status_code=202)
async def create_batch(req: BatchRequest):
    """Start up to MAX_BATCH_SIZE analyses. Jobs run with limited concurrency (MAX_CONCURRENT_JOBS)."""
    _require_gemini()
    limit = get_settings().max_batch_size
    if len(req.items) > limit:
        raise HTTPException(400, f"Batch too large: {len(req.items)} companies (max {limit}).")
    manager = get_manager()
    return BatchAccepted(jobs=[_accepted(manager.submit(item)) for item in req.items])


@router.get("/{job_id}", response_model=JobSnapshot)
async def get_job(job_id: str):
    job = get_manager().get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found (it may have expired or the server restarted)")
    return job.snapshot()
