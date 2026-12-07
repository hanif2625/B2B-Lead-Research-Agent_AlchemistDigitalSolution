import type { JobEvent, JobStatus } from "./types";

export interface TimelineItem {
  id: string;
  kind: "stage" | "tool" | "info" | "error";
  title: string;
  detail?: string;
  state: "running" | "ok" | "error" | "done";
  ms?: number;
  preview?: string;
}

const TOOL_TITLE: Record<string, string> = {
  web_search: "Web search",
  scrape_webpage: "Scrape page",
  find_company_signals: "Company signals",
};

export function toolDetail(name: string | undefined, args: Record<string, unknown> | undefined): string {
  if (!args) return "";
  const pick = (k: string) => (typeof args[k] === "string" ? (args[k] as string) : "");
  if (name === "web_search") return pick("query");
  if (name === "scrape_webpage") return pick("url");
  if (name === "find_company_signals") {
    const types = Array.isArray(args["signal_types"]) ? (args["signal_types"] as unknown[]).join(", ") : "default signals";
    return `${pick("company_name")} · ${types}`;
  }
  return JSON.stringify(args).slice(0, 120);
}

export function buildItems(events: JobEvent[], status: JobStatus): TimelineItem[] {
  const items: TimelineItem[] = [];
  const toolIndex = new Map<string, number>();
  for (const ev of events) {
    if (ev.type === "stage") {
      items.push({ id: `s-${ev.seq}`, kind: "stage", title: ev.message ?? ev.stage ?? "Stage", state: "done" });
    } else if (ev.type === "queued" || ev.type === "started") {
      items.push({ id: `i-${ev.seq}`, kind: "info", title: ev.message ?? ev.type, state: "done" });
    } else if (ev.type === "tool_call") {
      toolIndex.set(ev.call_id ?? String(ev.seq), items.length);
      items.push({
        id: `t-${ev.call_id ?? ev.seq}`, kind: "tool", title: TOOL_TITLE[ev.name ?? ""] ?? ev.name ?? "Tool",
        detail: toolDetail(ev.name, ev.args), state: "running",
      });
    } else if (ev.type === "tool_result") {
      const idx = toolIndex.get(ev.call_id ?? "");
      if (idx !== undefined) {
        items[idx] = { ...items[idx], state: ev.ok ? "ok" : "error", ms: ev.duration_ms, preview: ev.preview };
      }
    } else if (ev.type === "error") {
      items.push({ id: `e-${ev.seq}`, kind: "error", title: ev.message ?? "Error", state: "error" });
    }
  }
  const active = status === "queued" || status === "running";
  if (active && !items.some((i) => i.state === "running")) {
    items.push({ id: "pending", kind: "info", title: "Reasoning…", state: "running" });
  }
  return items;
}

