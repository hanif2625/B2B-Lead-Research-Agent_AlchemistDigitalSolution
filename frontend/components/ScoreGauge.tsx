import type { Tier } from "@/lib/types";

const TIER_COLOR: Record<Tier, string> = { hot: "#fb7185", warm: "#fbbf24", cold: "#38bdf8", disqualified: "#71717a" };

export default function ScoreGauge({ score, tier }: { score: number; tier: Tier }) {
  const r = 52;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, score)) / 100;
  return (
    <svg width="140" height="140" viewBox="0 0 140 140" role="img" aria-label={`ICP score ${score} out of 100`}>
      <circle cx="70" cy="70" r={r} fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="10" />
      <circle
        cx="70" cy="70" r={r} fill="none" stroke={TIER_COLOR[tier]} strokeWidth="10" strokeLinecap="round"
        strokeDasharray={`${c * pct} ${c}`} transform="rotate(-90 70 70)"
      />
      <text x="70" y="68" textAnchor="middle" fontSize="30" fontWeight="700" fill="#f4f4f5">{Math.round(score)}</text>
      <text x="70" y="88" textAnchor="middle" fontSize="11" fill="#a1a1aa">of 100</text>
    </svg>
  );
}
