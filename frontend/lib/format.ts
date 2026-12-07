import type { Channel } from "./types";

export const CHANNELS: Channel[] = ["email", "follow_up_email", "linkedin_dm"];

export const CHANNEL_LABEL: Record<Channel, string> = {
  email: "Email",
  follow_up_email: "Follow-up",
  linkedin_dm: "LinkedIn",
};

export const WORD_LIMIT: Record<Channel, number> = { email: 120, follow_up_email: 70, linkedin_dm: 60 };

export const CRITERION_LABEL: Record<string, string> = {
  industry_fit: "Industry fit",
  company_size_fit: "Company size",
  geography_fit: "Geography",
  technology_fit: "Technology",
  pain_point_fit: "Pain points",
  buying_signals: "Buying signals",
};

export function hostFromUrl(value?: string | null): string | null {
  if (!value) return null;
  let v = value.trim();
  if (!v) return null;
  if (!/^[a-z][a-z0-9+.-]*:\/\//i.test(v)) v = "https://" + v;
  try {
    const host = new URL(v).hostname.toLowerCase();
    return host.replace(/^www\./, "") || null;
  } catch {
    return null;
  }
}

export function nameFromUrl(value?: string | null): string {
  const host = hostFromUrl(value);
  if (!host) return "";
  const label = host.split(".")[0] ?? host;
  return label.charAt(0).toUpperCase() + label.slice(1);
}

export function countWords(text: string): number {
  const t = text.trim();
  return t ? t.split(/\s+/).length : 0;
}

export function splitList(text: string): string[] {
  return text
    .split(/[,\n]/)
    .map((s) => s.trim())
    .filter(Boolean);
}

export function fmtDuration(ms?: number): string {
  if (ms === undefined) return "";
  return ms < 1000 ? `${ms}ms` : `${(ms / 1000).toFixed(1)}s`;
}

export function timeAgo(iso: string): string {
  const s = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 1000));
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}
