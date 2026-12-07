import type {
  AnalyzeRequest, BatchAccepted, DraftMessage, HealthInfo, ICPCriteria, ICPProfile, JobAccepted, JobSnapshot,
  OutreachMessage, RegenerateRequest,
} from "./types";

const BASE = "/api/proxy"; // Next.js route handler -> FastAPI (adds X-API-Key server-side)

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function errorMessage(e: unknown): string {
  return e instanceof Error ? e.message : String(e);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    cache: "no-store",
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
  });
  if (!res.ok) {
    let detail = res.statusText || `HTTP ${res.status}`;
    try {
      const j = await res.json();
      const d = (j as { detail?: unknown }).detail;
      detail = typeof d === "string" ? d : d !== undefined ? JSON.stringify(d) : JSON.stringify(j);
    } catch {
      /* non-JSON error body */
    }
    throw new ApiError(res.status, detail);
  }
  return (await res.json()) as T;
}

export const api = {
  health: () => request<HealthInfo>("/health"),
  listIcps: () => request<ICPProfile[]>("/api/v1/icps"),
  createIcp: (icp: ICPCriteria) =>
    request<ICPProfile>("/api/v1/icps", { method: "POST", body: JSON.stringify(icp) }),
  submitJob: (req: AnalyzeRequest) =>
    request<JobAccepted>("/api/v1/jobs", { method: "POST", body: JSON.stringify(req) }),
  submitBatch: (items: AnalyzeRequest[]) =>
    request<BatchAccepted>("/api/v1/jobs/batch", { method: "POST", body: JSON.stringify({ items }) }),
  getJob: (id: string) => request<JobSnapshot>(`/api/v1/jobs/${encodeURIComponent(id)}`),
  regenerate: (req: RegenerateRequest) =>
    request<OutreachMessage>("/api/v1/outreach/regenerate", { method: "POST", body: JSON.stringify(req) }),
  editOutreach: (id: string, draft: DraftMessage) =>
    request<unknown>(`/api/v1/outreach/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body: JSON.stringify({ subject: draft.subject ?? null, body: draft.body }),
    }),
  approveOutreach: (id: string) =>
    request<unknown>(`/api/v1/outreach/${encodeURIComponent(id)}/approve`, { method: "POST" }),
  rejectOutreach: (id: string, reason?: string) =>
    request<unknown>(`/api/v1/outreach/${encodeURIComponent(id)}/reject`, {
      method: "POST",
      body: JSON.stringify({ reason: reason ?? null }),
    }),
};

export function exportUrl(format: "csv" | "json", approvalStatus?: string): string {
  const q = new URLSearchParams({ format });
  if (approvalStatus) q.set("approval_status", approvalStatus);
  return `${BASE}/api/v1/export?${q.toString()}`;
}
