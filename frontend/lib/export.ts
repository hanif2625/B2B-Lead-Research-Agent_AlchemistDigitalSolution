import { toCsv, type CellValue } from "./csv";
import { CHANNELS } from "./format";
import type { ApprovalStatus, LeadRecord } from "./types";

// Same columns as backend app/services/exporter.py so both exports are interchangeable.
export const EXPORT_COLUMNS: string[] = [
  "lead_id", "company_name", "website", "lead_status", "tier", "overall_score", "qualified",
  "industry", "headquarters", "employee_count_estimate", "funding_stage",
  "summary", "recommended_persona", "recommended_angle", "sources",
  ...CHANNELS.flatMap((ch) => [`${ch}_status`, `${ch}_subject`, `${ch}_body`]),
];

export function exportableLeads(leads: LeadRecord[], approvedOnly: boolean): LeadRecord[] {
  return leads.filter((l) => {
    if (l.status !== "completed" || !l.analysis) return false;
    if (!approvedOnly) return true;
    return CHANNELS.some((ch) => l.messages[ch]?.status === "approved");
  });
}

function statusFilter(approvedOnly: boolean): ApprovalStatus | null {
  return approvedOnly ? "approved" : null;
}

export function leadToRow(l: LeadRecord, approvedOnly: boolean): Record<string, CellValue> {
  const a = l.analysis;
  const row: Record<string, CellValue> = {
    lead_id: a?.lead_id ?? l.jobId,
    company_name: a?.company_name ?? l.companyName,
    website: a?.website ?? l.website ?? "",
    lead_status: l.status,
    tier: a?.icp_score.tier,
    overall_score: a?.icp_score.overall_score,
    qualified: a?.icp_score.qualified,
    industry: a?.research.industry,
    headquarters: a?.research.headquarters,
    employee_count_estimate: a?.research.employee_count_estimate,
    funding_stage: a?.research.funding_stage,
    summary: a?.icp_score.summary,
    recommended_persona: a?.icp_score.recommended_persona,
    recommended_angle: a?.icp_score.recommended_angle,
    sources: (a?.research.sources ?? []).join(" | "),
  };
  const only = statusFilter(approvedOnly);
  for (const ch of CHANNELS) {
    const m = l.messages[ch];
    const include = m && (only === null || m.status === only);
    row[`${ch}_status`] = include ? m.status : "";
    row[`${ch}_subject`] = include ? m.subject ?? "" : "";
    row[`${ch}_body`] = include ? m.body : "";
  }
  return row;
}

export function leadsToCsv(leads: LeadRecord[], approvedOnly: boolean): string {
  return toCsv(exportableLeads(leads, approvedOnly).map((l) => leadToRow(l, approvedOnly)), EXPORT_COLUMNS);
}

export function leadsToJson(leads: LeadRecord[], approvedOnly: boolean): string {
  const only = statusFilter(approvedOnly);
  const out = exportableLeads(leads, approvedOnly).map((l) => ({
    lead_id: l.analysis?.lead_id ?? l.jobId,
    company_name: l.analysis?.company_name ?? l.companyName,
    website: l.analysis?.website ?? l.website ?? null,
    exported_from: "agent-studio",
    research: l.analysis?.research ?? null,
    icp_score: l.analysis?.icp_score ?? null,
    outreach: (Object.keys(l.messages) as (keyof typeof l.messages)[])
      .map((ch) => l.messages[ch])
      .filter((m): m is NonNullable<typeof m> => !!m && (only === null || m.status === only))
      .map((m) => ({
        id: m.id ?? null,
        channel: m.channel,
        status: m.status,
        subject: m.subject ?? null,
        body: m.body,
        call_to_action: m.call_to_action,
        personalization_hooks: m.personalization_hooks,
        rejection_reason: m.rejection_reason ?? null,
      })),
  }));
  return JSON.stringify(out, null, 2);
}

export function downloadText(filename: string, text: string, mime: string): void {
  const blob = new Blob([text], { type: `${mime};charset=utf-8` });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function stamp(): string {
  return new Date().toISOString().slice(0, 19).replace(/[:T]/g, "-");
}
