"""Pure-Python tests (no third-party packages needed)."""
import csv
import io

from app.services import exporter

LEADS = [{"id": "L1", "company_name": "AlphaCo", "website": "alpha.test", "status": "outreach_ready"},
         {"id": "L2", "company_name": "BetaCo", "website": None, "status": "researched"}]
RUNS = [{"id": "R2", "lead_id": "L2", "research": {"industry": "Retail"}},
        {"id": "R1new", "lead_id": "L1", "research": {"industry": "SaaS", "sources": ["https://a", "https://b"],
                                                      "headquarters": "Austin"}},
        {"id": "R1old", "lead_id": "L1", "research": {"industry": "OLD"}}]  # newest-first order
SCORES = [{"lead_id": "L1", "run_id": "R1new", "overall_score": 81.5, "tier": "hot", "qualified": True,
           "score": {"summary": "=evil()", "recommended_persona": "VP Sales"}},
          {"lead_id": "L1", "run_id": "R1old", "overall_score": 10, "tier": "cold", "qualified": False, "score": {}}]
MSGS = [
    {"id": "m1", "lead_id": "L1", "run_id": "R1new", "channel": "linkedin_dm", "status": "pending_approval", "subject": None, "body": "dm"},
    {"id": "m2", "lead_id": "L1", "run_id": "R1new", "channel": "email", "status": "approved", "subject": "Hi", "body": "line1\nline2, with comma"},
    {"id": "m3", "lead_id": "L1", "run_id": "R1old", "channel": "email", "status": "approved", "subject": "OLD", "body": "stale"},
]


def test_build_records_uses_latest_run_and_score():
    recs = exporter.build_records(LEADS, SCORES, RUNS, MSGS)
    assert [r["lead"]["id"] for r in recs] == ["L1", "L2"]
    l1 = recs[0]
    assert l1["research"]["industry"] == "SaaS"
    assert l1["score"]["overall_score"] == 81.5
    assert [m["id"] for m in l1["outreach"]] == ["m2", "m1"]  # email before linkedin, stale run excluded


def test_approval_filter_drops_leads_without_matching_messages():
    recs = exporter.build_records(LEADS, SCORES, RUNS, MSGS, approval_status="approved")
    assert [r["lead"]["id"] for r in recs] == ["L1"]
    assert [m["id"] for m in recs[0]["outreach"]] == ["m2"]


def test_csv_roundtrip_and_formula_injection():
    recs = exporter.build_records(LEADS, SCORES, RUNS, MSGS)
    text = exporter.records_to_csv(recs)
    rows = list(csv.DictReader(io.StringIO(text)))
    assert list(rows[0].keys()) == exporter.COLUMNS
    assert rows[0]["summary"] == "'=evil()"
    assert rows[0]["email_body"] == "line1\nline2, with comma"
    assert rows[0]["email_status"] == "approved" and rows[0]["linkedin_dm_status"] == "pending_approval"
    assert rows[0]["sources"] == "https://a | https://b"
    assert rows[1]["company_name"] == "BetaCo" and rows[1]["email_body"] == ""


def test_safe_cell():
    assert exporter.safe_cell("@x") == "'@x"
    assert exporter.safe_cell("plain") == "plain"
    assert exporter.safe_cell(5) == 5
