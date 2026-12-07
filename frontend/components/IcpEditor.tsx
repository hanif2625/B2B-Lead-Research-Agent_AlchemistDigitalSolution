import type { ICPCriteria } from "@/lib/types";
import { splitList } from "@/lib/format";
import { Field } from "./ui";

export const EMPTY_ICP: ICPCriteria = {
  name: "Custom ICP",
  description: "",
  industries: [],
  company_size_min: null,
  company_size_max: null,
  geographies: [],
  target_titles: [],
  required_technologies: [],
  pain_points: [],
  disqualifiers: [],
};

function ListField(props: { label: string; value: string[]; onChange: (v: string[]) => void; placeholder: string }) {
  return (
    <Field label={props.label}>
      <input
        className="input"
        defaultValue={props.value.join(", ")}
        placeholder={props.placeholder}
        onBlur={(e) => props.onChange(splitList(e.target.value))}
      />
    </Field>
  );
}

function numOrNull(v: string): number | null {
  const n = parseInt(v, 10);
  return Number.isFinite(n) && n >= 0 ? n : null;
}

export default function IcpEditor({ icp, onChange }: { icp: ICPCriteria; onChange: (i: ICPCriteria) => void }) {
  const set = (patch: Partial<ICPCriteria>) => onChange({ ...icp, ...patch });
  return (
    <div className="space-y-3 rounded-xl border border-white/10 bg-black/20 p-3">
      <Field label="ICP name">
        <input className="input" value={icp.name} onChange={(e) => set({ name: e.target.value })} />
      </Field>
      <Field label="Who do you sell to?">
        <textarea className="input min-h-[60px]" value={icp.description} onChange={(e) => set({ description: e.target.value })}
          placeholder="Mid-market B2B SaaS companies with a growing outbound sales team" />
      </Field>
      <ListField label="Industries" value={icp.industries} onChange={(v) => set({ industries: v })} placeholder="SaaS, FinTech" />
      <div className="grid grid-cols-2 gap-3">
        <Field label="Min employees">
          <input className="input" inputMode="numeric" defaultValue={icp.company_size_min ?? ""} onBlur={(e) => set({ company_size_min: numOrNull(e.target.value) })} placeholder="50" />
        </Field>
        <Field label="Max employees">
          <input className="input" inputMode="numeric" defaultValue={icp.company_size_max ?? ""} onBlur={(e) => set({ company_size_max: numOrNull(e.target.value) })} placeholder="1000" />
        </Field>
      </div>
      <ListField label="Geographies" value={icp.geographies} onChange={(v) => set({ geographies: v })} placeholder="United States, United Kingdom" />
      <ListField label="Target titles" value={icp.target_titles} onChange={(v) => set({ target_titles: v })} placeholder="VP Sales, Head of Growth" />
      <ListField label="Required technologies" value={icp.required_technologies} onChange={(v) => set({ required_technologies: v })} placeholder="Salesforce, HubSpot" />
      <ListField label="Pain points" value={icp.pain_points} onChange={(v) => set({ pain_points: v })} placeholder="Low reply rates, manual research" />
      <ListField label="Disqualifiers" value={icp.disqualifiers} onChange={(v) => set({ disqualifiers: v })} placeholder="Government agency" />
    </div>
  );
}
