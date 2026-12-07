"""Pure (dependency-free) export helpers: DB rows -> nested records -> flat CSV."""
import csv
import io
from typing import Any

CHANNELS = ["email", "follow_up_email", "linkedin_dm"]
BASE_COLUMNS = [
    "lead_id", "company_name", "website", "lead_status", "tier", "overall_score", "qualified",
    "industry", "headquarters", "employee_count_estimate", "funding_stage",
    "summary", "recommended_persona", "recommended_angle", "sources",
]
COLUMNS = BASE_COLUMNS + [f"{ch}_{f}" for ch in CHANNELS for f in ("status", "subject", "body")]


def safe_cell(value: Any) -> Any:
    """Neutralise spreadsheet formula injection (=, +, -, @, tab, CR at start of a text cell)."""
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def _latest_by(rows: list[dict], key: str) -> dict[Any, dict]:
    out: dict[Any, dict] = {}
    for r in rows:  # rows are newest-first
        out.setdefault(r.get(key), r)
    return out


def build_records(leads: list[dict], scores: list[dict], runs: list[dict], messages: list[dict],
                  approval_status: str | None = None) -> list[dict]:
    score_by = _latest_by(scores, "lead_id")
    run_by = _latest_by(runs, "lead_id")
    msgs_by: dict[Any, list[dict]] = {}
    for m in messages:
        msgs_by.setdefault(m.get("lead_id"), []).append(m)

    records: list[dict] = []
    for lead in leads:
        run = run_by.get(lead["id"])
        run_id = run["id"] if run else None
        msgs = [m for m in msgs_by.get(lead["id"], []) if run_id is None or m.get("run_id") == run_id]
        if approval_status:
            msgs = [m for m in msgs if m.get("status") == approval_status]
            if not msgs:
                continue
        msgs.sort(key=lambda m: CHANNELS.index(m["channel"]) if m.get("channel") in CHANNELS else 99)
        sc = score_by.get(lead["id"])
        records.append({
            "lead": lead,
            "research": (run or {}).get("research"),
            "score": {**(sc.get("score") or {}), "overall_score": sc.get("overall_score"), "tier": sc.get("tier"),
                      "qualified": sc.get("qualified")} if sc else None,
            "outreach": [
                {"id": m.get("id"), "channel": m.get("channel"), "status": m.get("status"), "subject": m.get("subject"),
                 "body": m.get("body"), "rejection_reason": m.get("rejection_reason")}
                for m in msgs
            ],
        })
    return records


def flatten(record: dict) -> dict:
    lead, research, score = record["lead"], record.get("research") or {}, record.get("score") or {}
    row: dict[str, Any] = {
        "lead_id": lead.get("id"), "company_name": lead.get("company_name"), "website": lead.get("website"),
        "lead_status": lead.get("status"), "tier": score.get("tier"), "overall_score": score.get("overall_score"),
        "qualified": score.get("qualified"), "industry": research.get("industry"),
        "headquarters": research.get("headquarters"), "employee_count_estimate": research.get("employee_count_estimate"),
        "funding_stage": research.get("funding_stage"), "summary": score.get("summary"),
        "recommended_persona": score.get("recommended_persona"), "recommended_angle": score.get("recommended_angle"),
        "sources": " | ".join(research.get("sources") or []),
    }
    for ch in CHANNELS:
        m = next((x for x in record.get("outreach", []) if x.get("channel") == ch), None)
        row[f"{ch}_status"] = m.get("status") if m else None
        row[f"{ch}_subject"] = m.get("subject") if m else None
        row[f"{ch}_body"] = m.get("body") if m else None
    return row


def records_to_csv(records: list[dict]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, extrasaction="ignore", lineterminator="\r\n")
    w.writeheader()
    for rec in records:
        row = flatten(rec)
        w.writerow({k: ("" if v is None else safe_cell(v)) for k, v in row.items()})
    return buf.getvalue()
