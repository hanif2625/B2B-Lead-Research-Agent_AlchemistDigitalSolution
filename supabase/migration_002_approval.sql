-- Run ONCE if you already executed the Phase 1 schema.sql (older outreach_messages statuses).
-- Fresh installs: schema.sql already contains this; you do not need this file.
alter table outreach_messages drop constraint if exists outreach_messages_status_check;
update outreach_messages set status = 'pending_approval' where status = 'draft';
update outreach_messages set status = 'rejected' where status = 'discarded';
alter table outreach_messages alter column status set default 'pending_approval';
alter table outreach_messages add constraint outreach_messages_status_check
  check (status in ('pending_approval','approved','rejected','sent'));
alter table outreach_messages add column if not exists rejection_reason text;
alter table outreach_messages add column if not exists reviewed_at timestamptz;
