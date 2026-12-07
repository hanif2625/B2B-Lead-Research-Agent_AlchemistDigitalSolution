"use client";

import { exportUrl } from "@/lib/api";
import { downloadText, exportableLeads, leadsToCsv, leadsToJson, stamp } from "@/lib/export";
import type { HealthInfo, LeadRecord } from "@/lib/types";

export default function ExportMenu({ leads, health }: { leads: LeadRecord[]; health: HealthInfo | null }) {
  const all = exportableLeads(leads, false).length;
  const approved = exportableLeads(leads, true).length;
  const dl = (kind: "csv" | "json", approvedOnly: boolean) => {
    const name = `leads_${approvedOnly ? "approved_" : ""}${stamp()}`;
    if (kind === "csv") downloadText(`${name}.csv`, leadsToCsv(leads, approvedOnly), "text/csv");
    else downloadText(`${name}.json`, leadsToJson(leads, approvedOnly), "application/json");
  };
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className="text-xs text-zinc-500">Export session ({all} completed · {approved} with approved messages)</span>
      <button className="btn-ghost" disabled={all === 0} onClick={() => dl("csv", false)}>CSV</button>
      <button className="btn-ghost" disabled={all === 0} onClick={() => dl("json", false)}>JSON</button>
      <button className="btn-good" disabled={approved === 0} onClick={() => dl("csv", true)}>Approved CSV</button>
      <button className="btn-good" disabled={approved === 0} onClick={() => dl("json", true)}>Approved JSON</button>
      {health?.supabase_configured && (
        <>
          <span className="ml-2 text-xs text-zinc-500">Database:</span>
          <a className="btn-ghost" href={exportUrl("csv")} download>CSV</a>
          <a className="btn-ghost" href={exportUrl("json")} download>JSON</a>
        </>
      )}
    </div>
  );
}
