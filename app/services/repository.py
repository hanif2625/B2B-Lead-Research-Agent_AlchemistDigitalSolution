"""Supabase persistence. All functions are sync; call via asyncio.to_thread from async code."""
from datetime import datetime, timezone

from app.db import get_supabase
from app.models import ICPCriteria, ICPScore, CompanyResearch, OutreachPackage, ToolCallRecord, OutreachMessage
from app.utils import normalize_domain


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ----- ICP -----
def create_icp(icp: ICPCriteria) -> dict:
    db = get_supabase()
    data = icp.model_dump(mode="json")
    if data.get("is_default"):
        db.table("icp_profiles").update({"is_default": False}).eq("is_default", True).execute()
    return db.table("icp_profiles").insert(data).execute().data[0]


def list_icps() -> list[dict]:
    return get_supabase().table("icp_profiles").select("*").order("created_at", desc=True).execute().data


def get_icp(icp_id: str) -> dict | None:
    rows = get_supabase().table("icp_profiles").select("*").eq("id", icp_id).limit(1).execute().data
    return rows[0] if rows else None


def get_default_icp() -> dict | None:
    rows = get_supabase().table("icp_profiles").select("*").eq("is_default", True).limit(1).execute().data
    return rows[0] if rows else None


# ----- Leads & runs -----
def upsert_lead(company_name: str, website: str | None) -> dict:
    db = get_supabase()
    domain = normalize_domain(website)
    if domain:
        rows = db.table("leads").select("*").eq("domain", domain).limit(1).execute().data
        if rows:
            return rows[0]
    return db.table("leads").insert({"company_name": company_name, "website": website, "domain": domain}).execute().data[0]


def create_run(lead_id: str, icp_id: str | None, model: str) -> dict:
    return get_supabase().table("research_runs").insert(
        {"lead_id": lead_id, "icp_id": icp_id, "status": "queued", "model": model}).execute().data[0]


def mark_running(run_id: str, lead_id: str) -> None:
    db = get_supabase()
    db.table("research_runs").update({"status": "running", "started_at": _now()}).eq("id", run_id).execute()
    db.table("leads").update({"status": "researching"}).eq("id", lead_id).execute()


def mark_failed(run_id: str, lead_id: str, error: str) -> None:
    db = get_supabase()
    db.table("research_runs").update({"status": "failed", "error": error[:1000], "completed_at": _now()}).eq("id", run_id).execute()
    db.table("leads").update({"status": "failed"}).eq("id", lead_id).execute()


def save_results(lead_id: str, run_id: str, icp_id: str | None, research: CompanyResearch, score: ICPScore,
                 outreach: OutreachPackage | None, trace: list[ToolCallRecord], iterations: int) -> dict[str, str]:
    """Persist a finished run. Returns {channel: outreach_message_id}."""
    db = get_supabase()
    db.table("research_runs").update({
        "status": "completed", "research": research.model_dump(mode="json"),
        "tool_trace": [t.model_dump(mode="json") for t in trace], "iterations": iterations,
        "completed_at": _now(),
    }).eq("id", run_id).execute()
    db.table("icp_scores").insert({
        "lead_id": lead_id, "run_id": run_id, "icp_id": icp_id, "overall_score": score.overall_score,
        "tier": score.tier.value, "qualified": score.qualified, "score": score.model_dump(mode="json"),
    }).execute()
    ids: dict[str, str] = {}
    if outreach:
        rows = [
            {"lead_id": lead_id, "run_id": run_id, "channel": m.channel, "subject": m.subject, "body": m.body,
             "status": "pending_approval", "payload": m.model_dump(mode="json")}
            for m in (outreach.primary_email, outreach.linkedin_message, outreach.follow_up_email)
        ]
        inserted = db.table("outreach_messages").insert(rows).execute().data
        ids = {r["channel"]: r["id"] for r in inserted}
    status = "disqualified" if score.tier.value == "disqualified" else ("outreach_ready" if outreach else
              ("qualified" if score.qualified else "researched"))
    update = {"status": status, "latest_score": score.overall_score, "latest_tier": score.tier.value}
    if research.company_name:
        update["company_name"] = research.company_name
    db.table("leads").update(update).eq("id", lead_id).execute()
    return ids


def list_leads(limit: int = 50, offset: int = 0, tier: str | None = None) -> list[dict]:
    q = get_supabase().table("leads").select("*").order("created_at", desc=True).range(offset, offset + limit - 1)
    if tier:
        q = q.eq("latest_tier", tier)
    return q.execute().data


def get_lead_detail(lead_id: str) -> dict | None:
    db = get_supabase()
    leads = db.table("leads").select("*").eq("id", lead_id).limit(1).execute().data
    if not leads:
        return None
    runs = db.table("research_runs").select("*").eq("lead_id", lead_id).order("created_at", desc=True).limit(1).execute().data
    scores = db.table("icp_scores").select("*").eq("lead_id", lead_id).order("created_at", desc=True).limit(1).execute().data
    run_id = runs[0]["id"] if runs else None
    outreach = (db.table("outreach_messages").select("*").eq("run_id", run_id).execute().data if run_id else [])
    return {"lead": leads[0], "latest_run": runs[0] if runs else None,
            "latest_score": scores[0] if scores else None, "outreach": outreach}


def get_run(run_id: str) -> dict | None:
    rows = get_supabase().table("research_runs").select("*").eq("id", run_id).limit(1).execute().data
    return rows[0] if rows else None


# ----- Outreach approval workflow -----
def get_outreach(message_id: str) -> dict | None:
    rows = get_supabase().table("outreach_messages").select("*").eq("id", message_id).limit(1).execute().data
    return rows[0] if rows else None


def update_outreach(message_id: str, subject: str | None, body: str | None) -> dict | None:
    """Edit text. Any edit sends the message back to pending_approval."""
    data: dict = {}
    if subject is not None:
        data["subject"] = subject
    if body is not None:
        data["body"] = body
    if not data:
        return get_outreach(message_id)
    data.update({"status": "pending_approval", "rejection_reason": None, "reviewed_at": None})
    rows = get_supabase().table("outreach_messages").update(data).eq("id", message_id).execute().data
    return rows[0] if rows else None


def set_outreach_status(message_id: str, status: str, reason: str | None = None) -> dict | None:
    data = {"status": status, "reviewed_at": _now(), "rejection_reason": reason if status == "rejected" else None}
    rows = get_supabase().table("outreach_messages").update(data).eq("id", message_id).execute().data
    return rows[0] if rows else None


# ----- Export -----
def _chunks(seq: list, n: int):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def export_data(limit: int = 200) -> tuple[list[dict], list[dict], list[dict], list[dict]]:
    """Raw rows for the exporter: (leads, scores, runs, messages), each newest-first."""
    db = get_supabase()
    leads = db.table("leads").select("*").order("created_at", desc=True).limit(limit).execute().data
    ids = [x["id"] for x in leads]
    scores, runs, msgs = [], [], []
    for chunk in _chunks(ids, 100):
        scores += db.table("icp_scores").select("*").in_("lead_id", chunk).order("created_at", desc=True).execute().data
        runs += db.table("research_runs").select("id,lead_id,research,status,created_at").in_("lead_id", chunk) \
            .order("created_at", desc=True).execute().data
        msgs += db.table("outreach_messages").select("*").in_("lead_id", chunk).execute().data
    return leads, scores, runs, msgs
def save_regenerated_outreach(
    lead_id: str,
    run_id: str,
    message_id: str | None,
    message: OutreachMessage,
) -> dict | None:
    """Save a regenerated outreach message or update its existing record."""
    db = get_supabase()
    run = get_run(run_id)
    if not run or run.get("lead_id") != lead_id:
        raise ValueError("Research run does not belong to this lead")
    data = {
        "lead_id": lead_id,
        "run_id": run_id,
        "channel": message.channel,
        "subject": message.subject,
        "body": message.body,
        "status": "pending_approval",
        "payload": message.model_dump(mode="json"),
        "rejection_reason": None,
        "reviewed_at": None,
    }
    if message_id:
        existing = get_outreach(message_id)
        if existing and existing.get("lead_id") == lead_id:
            rows = (
                db.table("outreach_messages")
                .update(data)
                .eq("id", message_id)
                .execute()
                .data
            )
            if rows:
                return rows[0]
    rows = db.table("outreach_messages").insert(data).execute().data
    return rows[0] if rows else None
