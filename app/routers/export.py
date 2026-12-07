import asyncio
import json
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from app.deps import require_api_key
from app.services import exporter
from app.services import repository as repo

router = APIRouter(prefix="/api/v1", tags=["export"], dependencies=[Depends(require_api_key)])


@router.get("/export")
async def export_leads(
    format: Literal["csv", "json"] = "csv",
    approval_status: Literal["pending_approval", "approved", "rejected"] | None = None,
    limit: int = Query(200, ge=1, le=500),
):
    """Export persisted leads (latest run each) with scores and outreach. Requires Supabase."""
    leads, scores, runs, msgs = await asyncio.to_thread(repo.export_data, limit)
    records = exporter.build_records(leads, scores, runs, msgs, approval_status)
    if format == "json":
        return Response(json.dumps(records, indent=2, default=str), media_type="application/json",
                        headers={"Content-Disposition": 'attachment; filename="leads_export.json"'})
    return Response(exporter.records_to_csv(records), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="leads_export.csv"'})
