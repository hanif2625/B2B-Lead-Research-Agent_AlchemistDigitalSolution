import type { JobEvent, JobStatus } from "@/lib/types";
import { fmtDuration } from "@/lib/format";
import { buildItems, type TimelineItem as Item } from "@/lib/timeline";
import { cx, Spinner } from "./ui";

function Dot({ state }: { state: Item["state"] }) {
  if (state === "running") return <Spinner className="h-3.5 w-3.5" />;
  const color = state === "error" ? "bg-rose-400" : state === "ok" ? "bg-emerald-400" : "bg-accent-soft";
  return <span className={cx("inline-block h-2.5 w-2.5 rounded-full", color)} />;
}

export default function Timeline({ events, status }: { events: JobEvent[]; status: JobStatus }) {
  const items = buildItems(events, status);
  if (items.length === 0) return <p className="text-sm text-zinc-500">Waiting for the first event…</p>;
  return (
    <ol className="relative space-y-3 border-l border-white/10 pl-5">
      {items.map((it) => (
        <li key={it.id} className="relative">
          <span className="absolute -left-[27px] top-1 flex h-4 w-4 items-center justify-center rounded-full bg-ink-800">
            <Dot state={it.state} />
          </span>
          <div className="flex flex-wrap items-baseline gap-x-2">
            <span className={cx("text-sm", it.kind === "stage" ? "font-semibold text-zinc-100" : "text-zinc-300", it.state === "error" && "text-rose-300")}>
              {it.kind === "tool" ? `🔧 ${it.title}` : it.title}
            </span>
            {it.ms !== undefined && <span className="text-xs text-zinc-500">{fmtDuration(it.ms)}</span>}
          </div>
          {it.detail && <p className="truncate text-xs text-zinc-500" title={it.detail}>{it.detail}</p>}
          {it.preview && it.state !== "running" && (
            <details className="mt-1">
              <summary className="cursor-pointer text-xs text-zinc-500 hover:text-zinc-300">result preview</summary>
              <pre className="mt-1 max-h-32 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-black/30 p-2 text-[11px] text-zinc-400">{it.preview}</pre>
            </details>
          )}
        </li>
      ))}
    </ol>
  );
}
