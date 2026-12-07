// Run: npm test   (uses node:test via tsx). Fixtures below are synthetic TEST data only.
import assert from "node:assert/strict";
import { test } from "node:test";
import { csvToBatch, parseCsv, safeCell, toCsv } from "../lib/csv";
import { EXPORT_COLUMNS, leadsToCsv, leadsToJson, exportableLeads } from "../lib/export";
import { hostFromUrl, nameFromUrl, countWords, splitList } from "../lib/format";
import { buildItems } from "../lib/timeline";
import type { JobEvent, LeadRecord } from "../lib/types";

test("parseCsv handles quotes, escaped quotes, CRLF and BOM", () => {
  const rows = parseCsv('\uFEFFa,b\r\n"x, y","he said ""hi"""\r\n');
  assert.deepEqual(rows, [["a", "b"], ["x, y", 'he said "hi"']]);
});

test("csvToBatch detects headers, derives names, caps at max", () => {
  const r = csvToBatch("website\nhttps://www.acme.io/about\nfoo.com", 5);
  assert.deepEqual(r.items.map((i) => i.company_name), ["Acme", "Foo"]);
  const many = csvToBatch("company_name\n" + ["a", "b", "c", "d", "e", "f", "g"].join("\n"), 5);
  assert.equal(many.items.length, 5);
  assert.equal(many.truncated, true);
});

test("csvToBatch rejects missing header columns", () => {
  assert.equal(csvToBatch("foo,bar\n1,2", 5).items.length, 0);
  assert.equal(csvToBatch("company_name", 5).items.length, 0);
});

test("toCsv escapes and neutralises formula injection", () => {
  assert.equal(safeCell("=SUM(A1)"), "'=SUM(A1)");
  assert.equal(safeCell("normal"), "normal");
  const csv = toCsv([{ a: 'x,"y"', b: "=cmd", c: 3, d: null }], ["a", "b", "c", "d"]);
  assert.equal(csv, 'a,b,c,d\r\n"x,""y""",\'=cmd,3,\r\n');
});

test("url helpers", () => {
  assert.equal(hostFromUrl("https://www.Stripe.com/x"), "stripe.com");
  assert.equal(hostFromUrl("stripe.com"), "stripe.com");
  assert.equal(hostFromUrl(""), null);
  assert.equal(nameFromUrl("stripe.com"), "Stripe");
  assert.equal(countWords("  one two  three "), 3);
  assert.deepEqual(splitList("a, b\n c,,"), ["a", "b", "c"]);
});

function fixture(): LeadRecord {
  return {
    key: "k1", jobId: "j1", companyName: "TestCo", website: "testco.example",
    request: { company_name: "TestCo", generate_outreach: true },
    createdAt: "2026-01-01T00:00:00Z", status: "completed", events: [],
    analysis: {
      company_name: "TestCo", website: "testco.example", iterations: 2, duration_seconds: 5, persisted: false,
      warnings: [], tool_trace: [],
      research: {
        company_name: "TestCo", description: "d", products_services: [], technologies: [], recent_news: [],
        hiring_signals: [], buying_signals: [], likely_pain_points: [], key_contacts: [], sources: ["https://a", "https://b"],
        research_confidence: 0.5, research_gaps: [], industry: "Software",
      },
      icp_score: { overall_score: 82, tier: "hot", qualified: true, criterion_scores: [], disqualifiers_triggered: [], summary: "=bad" },
    },
    messages: {
      email: { status: "approved", channel: "email", subject: "Hi", body: "Body, with comma", call_to_action: "", personalization_hooks: [] },
      linkedin_dm: { status: "pending_approval", channel: "linkedin_dm", body: "DM", call_to_action: "", personalization_hooks: [] },
    },
  };
}

test("exports: columns, approved-only filter, injection safety, JSON shape", () => {
  const leads = [fixture(), { ...fixture(), key: "k2", status: "failed" as const }];
  assert.equal(exportableLeads(leads, false).length, 1);
  const csv = leadsToCsv(leads, false);
  const [header, row] = csv.split("\r\n");
  assert.equal(header, EXPORT_COLUMNS.join(","));
  assert.ok(row.includes('"Body, with comma"'));
  assert.ok(row.includes("'=bad"));
  assert.ok(row.includes("https://a | https://b"));

  const approvedCsv = leadsToCsv(leads, true).split("\r\n")[1];
  assert.ok(approvedCsv.includes("Body, with comma"));
  assert.ok(!approvedCsv.includes(",DM"), "pending LinkedIn message must be excluded from approved export");

  const json = JSON.parse(leadsToJson(leads, true)) as { outreach: { channel: string }[] }[];
  assert.equal(json.length, 1);
  assert.deepEqual(json[0].outreach.map((m) => m.channel), ["email"]);
});

test("timeline pairs tool calls with results and shows a reasoning placeholder while running", () => {
  const ev = (o: Partial<JobEvent>): JobEvent => ({ seq: 1, ts: "", type: "stage", ...o });
  const events: JobEvent[] = [
    ev({ seq: 1, type: "stage", message: "Researching X" }),
    ev({ seq: 2, type: "tool_call", call_id: "1-0", name: "web_search", args: { query: "x hq" } }),
    ev({ seq: 3, type: "tool_result", call_id: "1-0", name: "web_search", ok: true, duration_ms: 900, preview: "{}" }),
  ];
  const items = buildItems(events, "running");
  assert.equal(items[1].state, "ok");
  assert.equal(items[1].detail, "x hq");
  assert.equal(items[items.length - 1].title, "Reasoning…");
  assert.equal(buildItems(events, "completed").some((i) => i.title === "Reasoning…"), false);
});
