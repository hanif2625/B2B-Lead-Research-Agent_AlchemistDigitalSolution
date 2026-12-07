
import asyncio

from fastapi import APIRouter, Depends, HTTPException

from app.agent.engine import LeadAgent
from app.config import get_settings
from app.deps import require_api_key
from app.models import (
    OutreachEdit,
    OutreachMessage,
    RegenerateRequest,
    RejectRequest,
)
from app.services import pipeline
from app.services import repository as repo

router = APIRouter(
    prefix="/api/v1/outreach",
    tags=["outreach"],
    dependencies=[Depends(require_api_key)],
)


def _or_404(row: dict | None) -> dict:
    if row is None:
        raise HTTPException(404, "Outreach message not found")
    return row


@router.post("/regenerate", response_model=OutreachMessage)
async def regenerate(req: RegenerateRequest):
    icp, _ = await pipeline.resolve_icp_ref(
        req.icp,
        req.icp_id,
        get_settings().supabase_configured,
    )

    sender = req.sender or pipeline.default_sender()

    message = await LeadAgent().regenerate_message(
        req.research,
        req.icp_score,
        icp,
        sender,
        req.channel,
        req.instruction,
        req.current_message,
    )

    if (
        get_settings().supabase_configured
        and req.lead_id
        and req.run_id
    ):
        try:
            row = await asyncio.to_thread(
                repo.save_regenerated_outreach,
                req.lead_id,
                req.run_id,
                req.message_id,
                message,
            )

            if row:
                message.id = row["id"]
                message.status = row.get(
                    "status", "pending_approval"
                )
                message.rejection_reason = row.get(
                    "rejection_reason"
                )

        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc

    return message


@router.patch("/{message_id}")
async def edit_message(message_id: str, edit: OutreachEdit):
    return _or_404(
        await asyncio.to_thread(
            repo.update_outreach,
            message_id,
            edit.subject,
            edit.body,
        )
    )


@router.post("/{message_id}/approve")
async def approve_message(message_id: str):
    return _or_404(
        await asyncio.to_thread(
            repo.set_outreach_status,
            message_id,
            "approved",
        )
    )


@router.post("/{message_id}/reject")
async def reject_message(
    message_id: str,
    body: RejectRequest | None = None,
):
    reason = body.reason if body else None

    return _or_404(
        await asyncio.to_thread(
            repo.set_outreach_status,
            message_id,
            "rejected",
            reason,
        )
    )
