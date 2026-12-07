
// Mirrors backend Pydantic models (app/models/*). Contract is checked by scripts/check_contract.py.

export type Tier = "hot" | "warm" | "cold" | "disqualified";
export type Channel = "email" | "follow_up_email" | "linkedin_dm";
export type ApprovalStatus = "pending_approval" | "approved" | "rejected";
export type JobStatus = "queued" | "running" | "completed" | "failed";

export interface NewsItem {
  title: string;
  url?: string | null;
  summary: string;
  date?: string | null;
  signal_type: string;
}

export interface ContactPerson {
  name: string;
  title?: string | null;
  linkedin_url?: string | null;
  source_url?: string | null;
  relevance: string;
}

export interface CompanyResearch {
  company_name: string;
  website?: string | null;
  description: string;
  industry?: string | null;
  sub_industry?: string | null;
  headquarters?: string | null;
  founded_year?: number | null;
  employee_count_estimate?: string | null;
  funding_stage?: string | null;
  total_funding?: string | null;
  business_model?: string | null;
  target_customers?: string | null;
  products_services: string[];
  technologies: string[];
  recent_news: NewsItem[];
  hiring_signals: string[];
  buying_signals: string[];
  likely_pain_points: string[];
  key_contacts: ContactPerson[];
  sources: string[];
  research_confidence: number;
  research_gaps: string[];
}

export interface CriterionScore {
  criterion: string;
  score: number;
  rationale: string;
  evidence: string[];
}

export interface ICPScore {
  overall_score: number;
  tier: Tier;
  qualified: boolean;
  criterion_scores: CriterionScore[];
  disqualifiers_triggered: string[];
  summary: string;
  recommended_persona?: string | null;
  recommended_angle?: string | null;
}

export interface ICPCriteria {
  name: string;
  description: string;
  industries: string[];
  company_size_min?: number | null;
  company_size_max?: number | null;
  geographies: string[];
  target_titles: string[];
  required_technologies: string[];
  pain_points: string[];
  disqualifiers: string[];
  weights?: Record<string, number>;
  is_default?: boolean;
}

export interface ICPProfile extends ICPCriteria {
  id?: string | null;
  created_at?: string | null;
}

export interface SenderProfile {
  name: string;
  company: string;
  email?: string | null;
  value_proposition: string;
  offer?: string | null;
}

export interface OutreachMessage {
  id?: string | null;
  status: ApprovalStatus;
  rejection_reason?: string | null;
  channel: Channel;
  subject?: string | null;
  body: string;
  call_to_action: string;
  personalization_hooks: string[];
}

export interface OutreachPackage {
  target_role: string;
  target_contact_name?: string | null;
  primary_email: OutreachMessage;
  linkedin_message: OutreachMessage;
  follow_up_email: OutreachMessage;
  personalization_notes: string;
}

export interface DraftMessage {
  subject?: string | null;
  body: string;
}

export interface ToolCallRecord {
  name: string;
  args: Record<string, unknown>;
  ok: boolean;
  duration_ms: number;
  result_preview: string;
}

export interface AnalyzeRequest {
  company_name: string;
  website?: string | null;
  icp_id?: string | null;
  icp?: ICPCriteria | null;
  generate_outreach: boolean;
  sender?: SenderProfile | null;
}

export interface LeadAnalysis {
  lead_id?: string | null;
  run_id?: string | null;
  company_name: string;
  website?: string | null;
  research: CompanyResearch;
  icp_score: ICPScore;
  outreach?: OutreachPackage | null;
  tool_trace: ToolCallRecord[];
  iterations: number;
  duration_seconds: number;
  persisted: boolean;
  warnings: string[];
}

export interface JobAccepted {
  job_id: string;
  status: JobStatus;
  company_name: string;
}

export interface BatchAccepted {
  jobs: JobAccepted[];
}

export interface JobEvent {
  seq: number;
  ts: string;
  type: string;
  stage?: string;
  message?: string;
  iteration?: number;
  call_id?: string;
  name?: string;
  args?: Record<string, unknown>;
  ok?: boolean;
  duration_ms?: number;
  preview?: string;
}

export interface JobSnapshot {
  job_id: string;
  status: JobStatus;
  company_name: string;
  created_at: string;
  updated_at: string;
  events: JobEvent[];
  result?: LeadAnalysis | null;
  error?: string | null;
}

export interface RegenerateRequest {
  research: CompanyResearch;
  icp_score: ICPScore;
  channel: Channel;
  instruction: string;
  current_message?: DraftMessage | null;
  icp?: ICPCriteria | null;
  icp_id?: string | null;
  sender?: SenderProfile | null;
  lead_id?: string | null;
  run_id?: string | null;
  message_id?: string | null;
}

export interface HealthInfo {
  status: string;
  version: string;
  env: string;
  model: string;
  gemini_configured: boolean;
  supabase_configured: boolean;
  search_provider: string;
}

// ----- frontend-only state -----

export interface EditableMessage extends OutreachMessage {
  dirty?: boolean;
  busy?: boolean;
  error?: string;
}

export interface LeadRecord {
  key: string;
  jobId: string;
  request: AnalyzeRequest;
  companyName: string;
  website?: string | null;
  createdAt: string;
  status: JobStatus;
  events: JobEvent[];
  analysis?: LeadAnalysis;
  error?: string;
  messages: Partial<Record<Channel, EditableMessage>>;
}
