"use client";

import { useEffect, useState } from "react";
import ApprovalQueue from "@/components/ApprovalQueue";
import ExportMenu from "@/components/ExportMenu";
import LeadDetail from "@/components/LeadDetail";
import LeadList from "@/components/LeadList";
import StudioForm from "@/components/StudioForm";
import { cx } from "@/components/ui";
import { api, errorMessage } from "@/lib/api";
import { CHANNELS } from "@/lib/format";
import type { HealthInfo } from "@/lib/types";
import { useStudio } from "@/lib/useStudio";

type View = "studio" | "queue";

function useHealth(): { health: HealthInfo | null; error: string } {
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let alive = true;
    const load = () =>
      api.health()
        .then((h) => { if (alive) { setHealth(h); setError(""); } })
        .catch((e) => { if (alive) { setHealth(null); setError(errorMessage(e)); } });
    void load();
    const id = window.setInterval(load, 30000);
    return () => { alive = false; window.clearInterval(id); };
  }, []);
  return { health, error };
}

function Pill({ ok, label }: { ok: boolean; label: string }) {
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/5 px-2.5 py-1 text-xs text-zinc-300">
      <span className={cx("h-2 w-2 rounded-full", ok ? "bg-emerald-400" : "bg-zinc-600")} />
      {label}
    </span>
  );
}

export default function Page() {
  const studio = useStudio();
  const { health, error: healthError } = useHealth();
  const [view, setView] = useState<View>("studio");
  const [selected, setSelected] = useState<string | null>(null);

  const current = studio.leads.find((l) => l.key === selected) ?? studio.leads[0] ?? null;
  const pendingCount = studio.leads.reduce(
    (n, l) => n + CHANNELS.filter((c) => l.messages[c]?.status === "pending_approval" && l.messages[c]?.body).length, 0);

  const handleSubmit = async (reqs: Parameters<typeof studio.submit>[0]) => {
    const keys = await studio.submit(reqs);
    if (keys[0]) setSelected(keys[0]);
    setView("studio");
  };

  return (
    <main className="mx-auto max-w-[1400px] px-4 pb-16 pt-5 sm:px-6">
      <header className="mb-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-accent-cyan text-lg shadow-glow">⚡</div>
          <div>
            <h1 className="text-lg font-semibold leading-tight text-zinc-50">Agent Studio</h1>
            <p className="text-xs text-zinc-500">B2B lead research · ICP qualification · outreach</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Pill ok={!!health} label={health ? `API v${health.version}` : "API offline"} />
          <Pill ok={!!health?.gemini_configured} label={health ? health.model : "Gemini"} />
          <Pill ok={!!health?.supabase_configured} label={health?.supabase_configured ? "Supabase" : "No database"} />
          <Pill ok={!!health} label={health ? `search: ${health.search_provider}` : "search"} />
        </div>
      </header>

      {healthError && (
        <div className="mb-4 rounded-xl border border-rose-400/30 bg-rose-500/10 p-3 text-sm text-rose-200">
          Cannot reach the backend: {healthError}. Start FastAPI and check <code>BACKEND_URL</code> in <code>frontend/.env.local</code>.
        </div>
      )}
      {health && !health.gemini_configured && (
        <div className="mb-4 rounded-xl border border-amber-400/30 bg-amber-500/10 p-3 text-sm text-amber-200">
          The backend has no <code>GEMINI_API_KEY</code>; runs will be rejected until you set it.
        </div>
      )}

      <nav className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1 rounded-xl bg-black/30 p-1">
          <button onClick={() => setView("studio")} className={cx("rounded-lg px-4 py-1.5 text-sm font-medium transition", view === "studio" ? "bg-accent text-white" : "text-zinc-400 hover:text-zinc-200")}>Studio</button>
          <button onClick={() => setView("queue")} className={cx("rounded-lg px-4 py-1.5 text-sm font-medium transition", view === "queue" ? "bg-accent text-white" : "text-zinc-400 hover:text-zinc-200")}>
            Approval queue{pendingCount > 0 && <span className="ml-2 rounded-full bg-amber-400 px-1.5 text-xs font-semibold text-ink-950">{pendingCount}</span>}
          </button>
        </div>
        <ExportMenu leads={studio.leads} health={health} />
      </nav>

      {view === "queue" ? (
        <ApprovalQueue studio={studio} onOpen={(k) => { setSelected(k); setView("studio"); }} />
      ) : (
        <div className="grid gap-6 lg:grid-cols-[380px,1fr]">
          <aside className="space-y-5">
            <StudioForm health={health} onSubmit={handleSubmit} />
            <div>
              <div className="mb-2 flex items-center justify-between">
                <h2 className="text-sm font-semibold text-zinc-200">Runs</h2>
                {studio.leads.length > 0 && (
                  <button className="text-xs text-zinc-500 hover:text-rose-300"
                    onClick={() => { if (window.confirm("Remove all runs from this browser? Saved database records are not deleted.")) studio.clearAll(); }}>
                    Clear all
                  </button>
                )}
              </div>
              <LeadList leads={studio.leads} selected={current?.key ?? null} onSelect={setSelected} />
            </div>
          </aside>
          <section>
            {current ? (
              <LeadDetail key={current.key} lead={current} studio={studio} />
            ) : (
              <div className="card flex min-h-[360px] flex-col items-center justify-center p-10 text-center">
                <div className="mb-3 text-4xl">🛰️</div>
                <h2 className="text-lg font-semibold text-zinc-100">Ready when you are</h2>
                <p className="mt-1 max-w-md text-sm text-zinc-500">
                  Enter a company URL and your ICP. The agent researches the company with live web tools, scores it, and drafts outreach for your approval.
                </p>
              </div>
            )}
          </section>
        </div>
      )}
    </main>
  );
}
