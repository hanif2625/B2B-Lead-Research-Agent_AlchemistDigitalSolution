import type { ReactNode } from "react";
import type { ApprovalStatus, Tier } from "@/lib/types";

export function cx(...c: (string | false | null | undefined)[]): string {
  return c.filter(Boolean).join(" ");
}

export function Card(props: { title?: string; right?: ReactNode; children: ReactNode; className?: string }) {
  return (
    <section className={cx("card p-4 sm:p-5", props.className)}>
      {(props.title || props.right) && (
        <header className="mb-3 flex items-center justify-between gap-3">
          {props.title && <h3 className="text-sm font-semibold tracking-wide text-zinc-100">{props.title}</h3>}
          {props.right}
        </header>
      )}
      {props.children}
    </section>
  );
}

export function Spinner({ className }: { className?: string }) {
  return (
    <span
      className={cx("inline-block h-4 w-4 animate-spin rounded-full border-2 border-white/20 border-t-accent-soft", className)}
      aria-label="loading"
    />
  );
}

const TIER_STYLE: Record<Tier, string> = {
  hot: "border-rose-400/40 bg-rose-500/15 text-rose-300",
  warm: "border-amber-400/40 bg-amber-500/15 text-amber-300",
  cold: "border-sky-400/40 bg-sky-500/15 text-sky-300",
  disqualified: "border-zinc-500/40 bg-zinc-500/15 text-zinc-400",
};

export function TierBadge({ tier }: { tier: Tier }) {
  return (
    <span className={cx("inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide", TIER_STYLE[tier])}>
      {tier}
    </span>
  );
}

const STATUS_STYLE: Record<ApprovalStatus, string> = {
  pending_approval: "border-amber-400/40 bg-amber-500/15 text-amber-300",
  approved: "border-emerald-400/40 bg-emerald-500/15 text-emerald-300",
  rejected: "border-rose-400/40 bg-rose-500/15 text-rose-300",
};
const STATUS_LABEL: Record<ApprovalStatus, string> = {
  pending_approval: "Pending approval",
  approved: "Approved",
  rejected: "Rejected",
};

export function StatusBadge({ status }: { status: ApprovalStatus }) {
  return (
    <span className={cx("inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium", STATUS_STYLE[status])}>
      {STATUS_LABEL[status]}
    </span>
  );
}

export function Chips({ items, empty = "—" }: { items: string[]; empty?: string }) {
  if (items.length === 0) return <span className="text-sm text-zinc-500">{empty}</span>;
  return (
    <div className="flex flex-wrap gap-1.5">
      {items.map((t, i) => (
        <span key={`${t}-${i}`} className="chip">{t}</span>
      ))}
    </div>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <span className="label">{label}</span>
      {children}
    </div>
  );
}
