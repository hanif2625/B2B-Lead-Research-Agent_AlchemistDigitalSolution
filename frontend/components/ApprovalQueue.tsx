"use client";

import { useState } from "react";
import type { ApprovalStatus, Channel, LeadRecord } from "@/lib/types";
import type { StudioApi } from "@/lib/useStudio";
import { CHANNELS, CHANNEL_LABEL } from "@/lib/format";
import { cx, Spinner, StatusBadge } from "./ui";

type Filter = ApprovalStatus | "all";
const FILTERS: { id: Filter; label: string }[] = [
  { id: "pending_approval", label: "Pending" },
  { id: "approved", label: "Approved" },
  { id: "rejected", label: "Rejected" },
  { id: "all", label: "All" },
];

interface Row { lead: LeadRecord; channel: Channel }

export default function ApprovalQueue(props: { studio: StudioApi; onOpen: (key: string) => void }) {
  const { studio } = props;
  const [filter, setFilter] = useState<Filter>("pending_approval");

  const rows: Row[] = [];
  for (const lead of studio.leads) {
    for (const channel of CHANNELS) {
      const m = lead.messages[channel];
      if (m && m.body.trim()) rows.push({ lead, channel });
    }
  }
  const count = (f: Filter) => rows.filter((r) => f === "all" || r.lead.messages[r.channel]?.status === f).length;
  const shown = rows.filter((r) => filter === "all" || r.lead.messages[r.channel]?.status === filter);

  return (
    <div>
      <div className="mb-4 flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button key={f.id} onClick={() => setFilter(f.id)}
            className={cx("rounded-full border px-3 py-1 text-sm transition",
              filter === f.id ? "border-accent bg-accent/20 text-white" : "border-white/10 text-zinc-400 hover:text-zinc-200")}>
            {f.label} <span className="ml-1 text-xs opacity-70">{count(f.id)}</span>
          </button>
        ))}
      </div>

      {shown.length === 0 ? (
        <p className="rounded-xl border border-dashed border-white/15 p-8 text-center text-sm text-zinc-500">
          Nothing here. Messages appear when a qualified lead finishes researching.
        </p>
      ) : (
        <ul className="space-y-3">
          {shown.map(({ lead, channel }) => {
            const m = lead.messages[channel];
            if (!m) return null;
            return (
              <li key={`${lead.key}-${channel}`} className="card p-4">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <button className="text-sm font-semibold text-zinc-100 hover:underline" onClick={() => props.onOpen(lead.key)}>
                      {lead.companyName}
                    </button>
                    <span className="chip">{CHANNEL_LABEL[channel]}</span>
                  </div>
                  <StatusBadge status={m.status} />
                </div>
                {m.subject && <p className="text-sm font-medium text-zinc-200">{m.subject}</p>}
                <p className="mt-1 line-clamp-4 whitespace-pre-wrap text-sm text-zinc-400">{m.body}</p>
                {m.error && <p className="mt-2 text-sm text-rose-300">{m.error}</p>}
                <div className="mt-3 flex flex-wrap gap-2">
                  <button className="btn-good" disabled={!!m.busy || m.status === "approved"} onClick={() => void studio.approve(lead.key, channel)}>
                    {m.busy ? <Spinner /> : "✓"} Approve
                  </button>
                  <button className="btn-bad" disabled={!!m.busy || m.status === "rejected"} onClick={() => void studio.reject(lead.key, channel)}>✕ Reject</button>
                  <button className="btn-ghost" onClick={() => props.onOpen(lead.key)}>Edit / regenerate</button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
