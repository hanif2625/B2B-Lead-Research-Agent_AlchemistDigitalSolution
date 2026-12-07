-- B2B Lead Agent schema. Run in Supabase Dashboard > SQL Editor.
create extension if not exists "pgcrypto";

create or replace function set_updated_at() returns trigger as $$
begin new.updated_at = now(); return new; end; $$ language plpgsql;

-- ICP definitions
create table if not exists icp_profiles (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  description text not null default '',
  industries text[] not null default '{}',
  company_size_min int,
  company_size_max int,
  geographies text[] not null default '{}',
  target_titles text[] not null default '{}',
  required_technologies text[] not null default '{}',
  pain_points text[] not null default '{}',
  disqualifiers text[] not null default '{}',
  weights jsonb not null default '{}'::jsonb,
  is_default boolean not null default false,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create unique index if not exists icp_single_default on icp_profiles (is_default) where is_default;
drop trigger if exists trg_icp_updated on icp_profiles;
create trigger trg_icp_updated before update on icp_profiles for each row execute function set_updated_at();

-- Companies / leads
create table if not exists leads (
  id uuid primary key default gen_random_uuid(),
  company_name text not null,
  website text,
  domain text,
  status text not null default 'new'
    check (status in ('new','researching','researched','qualified','disqualified','outreach_ready','failed')),
  latest_score numeric,
  latest_tier text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create unique index if not exists leads_domain_key on leads (domain) where domain is not null;
create index if not exists leads_status_idx on leads (status);
drop trigger if exists trg_leads_updated on leads;
create trigger trg_leads_updated before update on leads for each row execute function set_updated_at();

-- One agent execution per row
create table if not exists research_runs (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid not null references leads(id) on delete cascade,
  icp_id uuid references icp_profiles(id) on delete set null,
  status text not null default 'queued'
    check (status in ('queued','running','completed','failed')),
  model text,
  iterations int not null default 0,
  research jsonb,
  tool_trace jsonb not null default '[]'::jsonb,
  error text,
  started_at timestamptz,
  completed_at timestamptz,
  created_at timestamptz not null default now()
);
create index if not exists runs_lead_idx on research_runs (lead_id, created_at desc);

create table if not exists icp_scores (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid not null references leads(id) on delete cascade,
  run_id uuid references research_runs(id) on delete cascade,
  icp_id uuid references icp_profiles(id) on delete set null,
  overall_score numeric not null,
  tier text not null check (tier in ('hot','warm','cold','disqualified')),
  qualified boolean not null default false,
  score jsonb not null,
  created_at timestamptz not null default now()
);
create index if not exists scores_lead_idx on icp_scores (lead_id, created_at desc);

create table if not exists outreach_messages (
  id uuid primary key default gen_random_uuid(),
  lead_id uuid not null references leads(id) on delete cascade,
  run_id uuid references research_runs(id) on delete cascade,
  channel text not null check (channel in ('email','linkedin_dm','follow_up_email')),
  subject text,
  body text not null,
  status text not null default 'pending_approval'
    check (status in ('pending_approval','approved','rejected','sent')),
  rejection_reason text,
  reviewed_at timestamptz,
  payload jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists outreach_lead_idx on outreach_messages (lead_id);
drop trigger if exists trg_outreach_updated on outreach_messages;
create trigger trg_outreach_updated before update on outreach_messages for each row execute function set_updated_at();

-- Backend uses the service-role key (bypasses RLS). Enable RLS so the anon key can never read these tables.
alter table icp_profiles enable row level security;
alter table leads enable row level security;
alter table research_runs enable row level security;
alter table icp_scores enable row level security;
alter table outreach_messages enable row level security;

-- Seed a default ICP (edit freely)
insert into icp_profiles (name, description, industries, company_size_min, company_size_max, geographies,
  target_titles, required_technologies, pain_points, disqualifiers, weights, is_default)
select 'Default B2B SaaS ICP',
  'Mid-market B2B software companies with a growing sales team.',
  array['SaaS','Software','FinTech'], 50, 1000, array['United States','United Kingdom','Canada'],
  array['VP Sales','Head of Growth','CRO','Director of Marketing'],
  array['Salesforce','HubSpot'],
  array['Low outbound reply rates','Manual lead research','Slow pipeline growth'],
  array['Government agency','Competitor of ours'],
  '{"industry_fit":0.25,"company_size_fit":0.15,"geography_fit":0.10,"technology_fit":0.15,"pain_point_fit":0.20,"buying_signals":0.15}'::jsonb,
  true
where not exists (select 1 from icp_profiles where is_default);
