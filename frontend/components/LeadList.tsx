import type { LeadRecord } from "@/lib/types";
import { CHANNELS, timeAgo } from "@/lib/format";
import { cx, Spinner, TierBadge } from "./ui";

export default function LeadList(props: {
  leads: LeadRecord[];
  selected: string | null;
  onSelect: (key: string) => void;
}) {
  if (props.leads.length === 0) {
    return <p className="px-1 text-sm text-zinc-500">No runs yet. Start one above — results stay in this browser.</p>;
  }
  return (
    <ul className="space-y-2">
      {props.leads.map((l) => {
        const pending = CHANNELS.filter((c) => l.messages[c]?.status === "pending_approval" && l.messages[c]?.body).length;
        return (
          <li key={l.key}>
            <button
              onClick={() => props.onSelect(l.key)}
              className={cx(
                "w-full rounded-xl border px-3 py-2.5 text-left transition",
                props.selected === l.key ? "border-accent bg-accent/10" : "border-white/10 bg-white/[0.03] hover:bg-white/[0.06]",
              )}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="truncate text-sm font-medium text-zinc-100">{l.companyName}</span>
                {(l.status === "queued" || l.status === "running") && <Spinner className="h-3.5 w-3.5" />}
                {l.status === "failed" && <span className="text-xs text-rose-300">failed</span>}
                {l.status === "completed" && l.analysis && <TierBadge tier={l.analysis.icp_score.tier} />}
              </div>
              <div className="mt-1 flex items-center justify-between text-xs text-zinc-500">
                <span>
                  {l.status === "completed" && l.analysis ? `Score ${l.analysis.icp_score.overall_score}` : l.status}
                  {pending > 0 && <span className="ml-2 text-amber-300">· {pending} pending</span>}
                </span>
                <span>{timeAgo(l.createdAt)}</span>
              </div>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
