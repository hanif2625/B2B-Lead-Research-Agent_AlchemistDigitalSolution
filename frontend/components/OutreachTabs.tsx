"use client";

import { useState } from "react";
import type { Channel, LeadRecord } from "@/lib/types";
import type { StudioApi } from "@/lib/useStudio";
import { CHANNELS, CHANNEL_LABEL, WORD_LIMIT, countWords } from "@/lib/format";
import { cx, Spinner, StatusBadge } from "./ui";

export default function OutreachTabs({ lead, studio }: { lead: LeadRecord; studio: StudioApi }) {
  const [active, setActive] = useState<Channel>("email");
  const [instruction, setInstruction] = useState("");
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const [copied, setCopied] = useState(false);

  const m = lead.messages[active];
  const hasSubject = active !== "linkedin_dm";
  const words = m ? countWords(m.body) : 0;
  const over = words > WORD_LIMIT[active];
  const busy = !!m?.busy;
  const notQualified = lead.analysis && !lead.analysis.icp_score.qualified;

  const copy = async () => {
    if (!m) return;
    const text = hasSubject && m.subject ? `Subject: ${m.subject}\n\n${m.body}` : m.body;
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch { /* clipboard unavailable */ }
  };

  return (
    <div>
      <div className="mb-4 flex gap-1 rounded-xl bg-black/30 p-1">
        {CHANNELS.map((ch) => {
          const msg = lead.messages[ch];
          return (
            <button key={ch} onClick={() => { setActive(ch); setRejecting(false); }}
              className={cx("flex flex-1 items-center justify-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium transition",
                active === ch ? "bg-accent text-white" : "text-zinc-400 hover:text-zinc-200")}>
              {CHANNEL_LABEL[ch]}
              {msg?.body && (
                <span className={cx("h-2 w-2 rounded-full", msg.status === "approved" ? "bg-emerald-400" : msg.status === "rejected" ? "bg-rose-400" : "bg-amber-400")} />
              )}
            </button>
          );
        })}
      </div>

      {!m || !m.body ? (
        <div className="rounded-xl border border-dashed border-white/15 p-6 text-center">
          <p className="mb-3 text-sm text-zinc-400">
            {notQualified
              ? "Outreach was skipped because this lead did not qualify. You can still generate a draft."
              : "No draft for this channel yet."}
          </p>
          <button className="btn-primary" disabled={busy} onClick={() => void studio.regenerate(lead.key, active, "")}>
            {busy ? <Spinner /> : "✨"} Generate {CHANNEL_LABEL[active]} draft
          </button>
          {m?.error && <p className="mt-3 text-sm text-rose-300">{m.error}</p>}
        </div>
      ) : (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <StatusBadge status={m.status} />
            <span className="text-xs text-zinc-500">
              {m.id ? "Saved to database" : "Local only (not persisted)"}{m.dirty ? " · unsaved edits" : ""}
            </span>
          </div>

          {hasSubject && (
            <div>
              <span className="label">Subject</span>
              <input className="input" value={m.subject ?? ""} disabled={busy}
                onChange={(e) => studio.editMessage(lead.key, active, { subject: e.target.value })}
                onBlur={() => void studio.saveMessage(lead.key, active)} />
            </div>
          )}
          <div>
            <div className="flex items-center justify-between">
              <span className="label">Message</span>
              <span className={cx("mb-1 text-xs", over ? "text-amber-300" : "text-zinc-500")}>{words} / {WORD_LIMIT[active]} words</span>
            </div>
            <textarea className="input min-h-[220px] leading-relaxed" value={m.body} disabled={busy}
              onChange={(e) => studio.editMessage(lead.key, active, { body: e.target.value })}
              onBlur={() => void studio.saveMessage(lead.key, active)} />
          </div>

          {m.personalization_hooks.length > 0 && (
            <div>
              <span className="label">Personalization hooks</span>
              <div className="flex flex-wrap gap-1.5">
                {m.personalization_hooks.map((h, i) => <span key={`${h}-${i}`} className="chip">{h}</span>)}
              </div>
            </div>
          )}
          {m.call_to_action && <p className="text-xs text-zinc-500">CTA: {m.call_to_action}</p>}
          {m.status === "rejected" && m.rejection_reason && <p className="text-sm text-rose-300">Rejected: {m.rejection_reason}</p>}
          {m.error && <p className="rounded-lg border border-rose-400/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-300">{m.error}</p>}

          <div className="flex flex-wrap gap-2">
            <button className="btn-good" disabled={busy || m.status === "approved" && !m.dirty} onClick={() => void studio.approve(lead.key, active)}>
              {busy ? <Spinner /> : "✓"} Approve
            </button>
            <button className="btn-bad" disabled={busy} onClick={() => setRejecting((r) => !r)}>✕ Reject</button>
            <button className="btn-ghost" disabled={busy || !m.dirty} onClick={() => void studio.saveMessage(lead.key, active)}>Save edits</button>
            <button className="btn-ghost" onClick={() => void copy()}>{copied ? "Copied" : "Copy"}</button>
          </div>

          {rejecting && (
            <div className="flex gap-2">
              <input className="input" placeholder="Reason (optional)" value={reason} onChange={(e) => setReason(e.target.value)} />
              <button className="btn-bad" disabled={busy}
                onClick={() => { void studio.reject(lead.key, active, reason.trim() || undefined); setRejecting(false); setReason(""); }}>
                Confirm
              </button>
            </div>
          )}

          <div className="rounded-xl border border-white/10 bg-black/20 p-3">
            <span className="label">Regenerate with instruction</span>
            <div className="flex flex-col gap-2 sm:flex-row">
              <input className="input" value={instruction} disabled={busy} onChange={(e) => setInstruction(e.target.value)}
                placeholder="Shorter, mention their recent funding, friendlier tone…" />
              <button className="btn-primary shrink-0" disabled={busy}
                onClick={() => void studio.regenerate(lead.key, active, instruction.trim()).then(() => setInstruction(""))}>
                {busy ? <Spinner /> : "↻"} Regenerate
              </button>
            </div>
            <p className="mt-2 text-xs text-zinc-500">Regenerating replaces the current text and resets approval to pending.</p>
          </div>
        </div>
      )}
    </div>
  );
}
