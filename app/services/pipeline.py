
"""End-to-end pipeline: resolve ICP -> research -> score -> outreach -> persist."""

import asyncio
import logging
import time

from app.agent.engine import LeadAgent
from app.config import get_settings
from app.events import EventCallback, emit
from app.models import AnalyzeRequest, ICPCriteria, LeadAnalysis, SenderProfile
from app.services import repository as repo

logger = logging.getLogger(__name__)


BUILTIN_ICP = ICPCriteria(
    name="Built-in default ICP",
    description="Mid-market B2B software companies with a growing sales team.",
    industries=["SaaS", "Software", "FinTech"],
    company_size_min=50,
    company_size_max=1000,
    geographies=["United States", "United Kingdom", "Canada"],
    target_titles=["VP Sales", "Head of Growth", "CRO", "Director of Marketing"],
    required_technologies=["Salesforce", "HubSpot"],
    pain_points=["Low outbound reply rates", "Manual lead research"],
    disqualifiers=["Government agency"],
)


async def resolve_icp_ref(
    icp: ICPCriteria | None,
    icp_id: str | None,
    db_ok: bool,
) -> tuple[ICPCriteria, str | None]:
    """Inline ICP > stored ICP by id > stored default > built-in default."""

    if icp:
        return icp, None

    if db_ok:
        row = (
            await asyncio.to_thread(repo.get_icp, icp_id)
            if icp_id
            else await asyncio.to_thread(repo.get_default_icp)
        )

        if icp_id and not row:
            raise ValueError(f"ICP {icp_id} not found")

        if row:
            return (
                ICPCriteria.model_validate(
                    {
                        k: v
                        for k, v in row.items()
                        if k in ICPCriteria.model_fields
                    }
                ),
                row["id"],
            )

    return BUILTIN_ICP, None


async def resolve_icp(
    req: AnalyzeRequest,
    db_ok: bool,
) -> tuple[ICPCriteria, str | None]:
    return await resolve_icp_ref(req.icp, req.icp_id, db_ok)


def default_sender() -> SenderProfile:
    """Return the configured default sender identity."""

    settings = get_settings()

    return SenderProfile(
        name=settings.sender_name,
        company=settings.sender_company,
        email=settings.sender_email,
        value_proposition=settings.sender_value_proposition,
        offer=settings.sender_offer,
    )


def resolve_sender(req: AnalyzeRequest) -> SenderProfile:
    """Use the request sender profile or configured default identity."""

    return req.sender or default_sender()


async def run_analysis(
    req: AnalyzeRequest,
    lead_id: str | None = None,
    run_id: str | None = None,
    on_event: EventCallback | None = None,
) -> LeadAnalysis:

    settings = get_settings()
    db_ok = settings.supabase_configured
    warnings: list[str] = []
    t0 = time.perf_counter()

    emit(
        on_event,
        type="stage",
        stage="icp",
        message="Resolving ideal customer profile",
    )

    icp, icp_id = await resolve_icp(req, db_ok)

    emit(
        on_event,
        type="stage",
        stage="icp",
        message=f"Using ICP: {icp.name}",
    )

    if not db_ok:
        warnings.append(
            "Supabase not configured: results were not saved."
        )

    if db_ok and not (lead_id and run_id):
        lead = await asyncio.to_thread(
            repo.upsert_lead,
            req.company_name,
            req.website,
        )

        run = await asyncio.to_thread(
            repo.create_run,
            lead["id"],
            icp_id,
            settings.gemini_model,
        )

        lead_id = lead["id"]
        run_id = run["id"]

    agent = LeadAgent()

    try:
        if db_ok:
            await asyncio.to_thread(
                repo.mark_running,
                run_id,
                lead_id,
            )

        emit(
            on_event,
            type="stage",
            stage="research",
            message=f"Researching {req.company_name}",
        )

        outcome = await agent.research(
            req.company_name,
            req.website,
            icp,
            on_event=on_event,
        )

        emit(
            on_event,
            type="stage",
            stage="scoring",
            message="Scoring against ICP",
        )

        score = await agent.score(outcome.research, icp)

        emit(
            on_event,
            type="stage",
            stage="scoring",
            message=f"Score {score.overall_score} ({score.tier.value})",
        )

        outreach = None

        if req.generate_outreach and score.qualified:
            emit(
                on_event,
                type="stage",
                stage="outreach",
                message="Drafting personalized outreach",
            )

            sender = resolve_sender(req)

            outreach = await agent.outreach(
                outcome.research,
                score,
                icp,
                sender,
            )

        elif req.generate_outreach:
            warnings.append(
                f"Outreach skipped: score {score.overall_score} "
                "below threshold or disqualified."
            )

            emit(
                on_event,
                type="stage",
                stage="outreach",
                message="Outreach skipped (not qualified)",
            )

        if db_ok:
            emit(
                on_event,
                type="stage",
                stage="saving",
                message="Saving to database",
            )

            ids = await asyncio.to_thread(
                repo.save_results,
                lead_id,
                run_id,
                icp_id,
                outcome.research,
                score,
                outreach,
                outcome.trace,
                outcome.iterations,
            )

            if outreach:
                for message in (
                    outreach.primary_email,
                    outreach.follow_up_email,
                    outreach.linkedin_message,
                ):
                    message.id = ids.get(message.channel)

        result = LeadAnalysis(
            lead_id=lead_id,
            run_id=run_id,
            company_name=outcome.research.company_name,
            website=outcome.research.website,
            research=outcome.research,
            icp_score=score,
            outreach=outreach,
            tool_trace=outcome.trace,
            iterations=outcome.iterations,
            duration_seconds=round(
                time.perf_counter() - t0,
                2,
            ),
            persisted=db_ok,
            warnings=warnings,
        )

        emit(
            on_event,
            type="stage",
            stage="complete",
            message=f"Done in {result.duration_seconds}s",
        )

        return result

    except Exception as e:
        logger.exception(
            "Analysis failed for %s",
            req.company_name,
        )

        emit(
            on_event,
            type="error",
            message=str(e)[:500],
        )

        if db_ok and lead_id and run_id:
            await asyncio.to_thread(
                repo.mark_failed,
                run_id,
                lead_id,
                str(e),
            )

        raise
