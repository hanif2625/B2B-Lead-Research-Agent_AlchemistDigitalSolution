"use client";

import type { ReactNode } from "react";
import type { LeadRecord } from "@/lib/types";
import type { StudioApi } from "@/lib/useStudio";
import { CRITERION_LABEL, fmtDuration } from "@/lib/format";
import OutreachTabs from "./OutreachTabs";
import ScoreGauge from "./ScoreGauge";
import Timeline from "./Timeline";
import { Card, Chips, Spinner, TierBadge } from "./ui";

function Fact({ label, value }: { label: string; value?: ReactNode }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-zinc-500">{label}</dt>
      <dd className="text-sm text-zinc-200">{value || <span className="text-zinc-600">Unknown</span>}</dd>
    </div>
  );
}

export default function LeadDetail({ lead, studio }: { lead: LeadRecord; studio: StudioApi }) {
  const a = lead.analysis;
  const active = lead.status === "queued" || lead.status === "running";

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-xl font-semibold text-zinc-50">{a?.company_name ?? lead.companyName}</h2>
          <div className="mt-1 flex flex-wrap items-center gap-2 text-sm text-zinc-400">
            {(a?.website ?? lead.website) && (
              <a className="text-accent-soft hover:underline" target="_blank" rel="noreferrer"
                href={/^https?:\/\//.test(a?.website ?? lead.website ?? "") ? (a?.website ?? lead.website ?? "") : `https://${a?.website ?? lead.website}`}>
                {a?.website ?? lead.website}
              </a>
            )}
            {a && <TierBadge tier={a.icp_score.tier} />}
            {a && <span>{fmtDuration(a.duration_seconds * 1000)} · {a.iterations} agent steps · {a.tool_trace.length} tool calls</span>}
            {active && <span className="flex items-center gap-2"><Spinner /> {lead.status}</span>}
          </div>
        </div>
        <div className="flex gap-2">
          {lead.status === "failed" && <button className="btn-primary" onClick={() => void studio.retry(lead.key)}>Retry</button>}
          <button className="btn-ghost" onClick={() => studio.remove(lead.key)}>Remove</button>
        </div>
      </div>

      {lead.status === "failed" && (
        <div className="rounded-xl border border-rose-400/30 bg-rose-500/10 p-4 text-sm text-rose-200">
          <p className="font-semibold">Run failed</p>
          <p className="mt-1 break-words">{lead.error}</p>
        </div>
      )}

      <Card title="Research timeline" right={active ? <span className="text-xs text-zinc-500">live</span> : undefined}>
        <Timeline events={lead.events} status={lead.status} />
      </Card>

      {a && (
        <>
          {a.warnings.length > 0 && (
            <div className="rounded-xl border border-amber-400/30 bg-amber-500/10 p-3 text-sm text-amber-200">
              {a.warnings.map((w) => <p key={w}>{w}</p>)}
            </div>
          )}

          <div className="grid gap-4 lg:grid-cols-[auto,1fr]">
            <Card title="ICP score" className="flex flex-col items-center">
              <ScoreGauge score={a.icp_score.overall_score} tier={a.icp_score.tier} />
              <p className="mt-2 text-xs text-zinc-500">{a.icp_score.qualified ? "Qualified" : "Not qualified"}</p>
            </Card>
            <Card title="Assessment">
              <p className="text-sm leading-relaxed text-zinc-300">{a.icp_score.summary || "No summary returned."}</p>
              <dl className="mt-3 grid gap-3 sm:grid-cols-2">
                <Fact label="Recommended persona" value={a.icp_score.recommended_persona} />
                <Fact label="Recommended angle" value={a.icp_score.recommended_angle} />
              </dl>
              {a.icp_score.disqualifiers_triggered.length > 0 && (
                <div className="mt-3">
                  <span className="label">Disqualifiers triggered</span>
                  <Chips items={a.icp_score.disqualifiers_triggered} />
                </div>
              )}
            </Card>
          </div>

          <Card title="Score breakdown">
            <ul className="space-y-3">
              {a.icp_score.criterion_scores.map((c) => (
                <li key={c.criterion}>
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-zinc-200">{CRITERION_LABEL[c.criterion] ?? c.criterion}</span>
                    <span className="text-zinc-400">{c.score}/10</span>
                  </div>
                  <div className="mt-1 h-2 overflow-hidden rounded-full bg-white/10">
                    <div className="h-full rounded-full bg-gradient-to-r from-accent to-accent-cyan" style={{ width: `${Math.max(0, Math.min(10, c.score)) * 10}%` }} />
                  </div>
                  <p className="mt-1 text-xs text-zinc-500">{c.rationale}</p>
                </li>
              ))}
            </ul>
          </Card>

          <Card title="Company intelligence">
            <p className="mb-4 text-sm leading-relaxed text-zinc-300">{a.research.description || "No description found."}</p>
            <dl className="grid gap-3 sm:grid-cols-3">
              <Fact label="Industry" value={[a.research.industry, a.research.sub_industry].filter(Boolean).join(" · ")} />
              <Fact label="Headquarters" value={a.research.headquarters} />
              <Fact label="Employees" value={a.research.employee_count_estimate} />
              <Fact label="Founded" value={a.research.founded_year} />
              <Fact label="Funding" value={[a.research.funding_stage, a.research.total_funding].filter(Boolean).join(" · ")} />
              <Fact label="Business model" value={a.research.business_model} />
            </dl>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div><span className="label">Products & services</span><Chips items={a.research.products_services} /></div>
              <div><span className="label">Technologies</span><Chips items={a.research.technologies} /></div>
              <div><span className="label">Buying signals</span><Chips items={a.research.buying_signals} /></div>
              <div><span className="label">Hiring signals</span><Chips items={a.research.hiring_signals} /></div>
              <div className="sm:col-span-2"><span className="label">Likely pain points</span><Chips items={a.research.likely_pain_points} /></div>
            </div>
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card title="Recent news & signals">
              {a.research.recent_news.length === 0 ? <p className="text-sm text-zinc-500">None found.</p> : (
                <ul className="space-y-3">
                  {a.research.recent_news.map((n, i) => (
                    <li key={`${n.title}-${i}`}>
                      <div className="flex items-center gap-2">
                        <span className="chip">{n.signal_type}</span>
                        {n.date && <span className="text-xs text-zinc-500">{n.date}</span>}
                      </div>
                      {n.url ? <a className="text-sm text-accent-soft hover:underline" href={n.url} target="_blank" rel="noreferrer">{n.title}</a>
                        : <p className="text-sm text-zinc-200">{n.title}</p>}
                      {n.summary && <p className="text-xs text-zinc-500">{n.summary}</p>}
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <Card title="Key contacts">
              {a.research.key_contacts.length === 0 ? <p className="text-sm text-zinc-500">No contacts found in sources.</p> : (
                <ul className="space-y-3">
                  {a.research.key_contacts.map((c, i) => (
                    <li key={`${c.name}-${i}`}>
                      <p className="text-sm text-zinc-200">{c.name}{c.title ? <span className="text-zinc-500"> · {c.title}</span> : null}</p>
                      {c.relevance && <p className="text-xs text-zinc-500">{c.relevance}</p>}
                      <div className="flex gap-3 text-xs">
                        {c.linkedin_url && <a className="text-accent-soft hover:underline" href={c.linkedin_url} target="_blank" rel="noreferrer">LinkedIn</a>}
                        {c.source_url && <a className="text-accent-soft hover:underline" href={c.source_url} target="_blank" rel="noreferrer">Source</a>}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          <Card title="Research quality">
            <div className="flex items-center gap-3">
              <div className="h-2 flex-1 overflow-hidden rounded-full bg-white/10">
                <div className="h-full rounded-full bg-emerald-400" style={{ width: `${Math.round(a.research.research_confidence * 100)}%` }} />
              </div>
              <span className="text-sm text-zinc-300">{Math.round(a.research.research_confidence * 100)}% confidence</span>
            </div>
            {a.research.research_gaps.length > 0 && <div className="mt-3"><span className="label">Gaps</span><Chips items={a.research.research_gaps} /></div>}
            {a.research.sources.length > 0 && (
              <div className="mt-3">
                <span className="label">Sources</span>
                <ul className="space-y-1">
                  {a.research.sources.map((s) => (
                    <li key={s} className="truncate text-xs">
                      <a className="text-accent-soft hover:underline" href={s} target="_blank" rel="noreferrer">{s}</a>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </Card>

          <Card title="Outreach">
            <OutreachTabs lead={lead} studio={studio} />
          </Card>
        </>
      )}
    </div>
  );
}
