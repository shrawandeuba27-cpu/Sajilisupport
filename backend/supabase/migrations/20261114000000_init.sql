-- SajiloSupport database schema for Supabase (PostgreSQL).
--
-- Apply it once:
--   Supabase dashboard > SQL Editor > New query > paste this file > Run
--   (or, with the Supabase CLI: `supabase db push`)
--
-- Who writes and who reads
--   * The FastAPI backend connects as the database owner (`postgres`). That role is not
--     held back by row level security, so the backend does every write. The backend
--     itself checks which company a caller belongs to (see app/core/deps.py).
--   * A browser using supabase-js (roles `anon` / `authenticated`) can only READ rows
--     of the companies it belongs to. This is what lets the Live Inbox listen for new
--     messages over Supabase Realtime without being able to see anyone else's data.


-- 1. Allowed values --------------------------------------------------------------------
-- Domains keep each list in one place. To add or rename a category later:
--   alter domain public.support_category drop constraint support_category_check;
--   alter domain public.support_category add constraint support_category_check check (...);

create domain public.support_category as text
  constraint support_category_check check (value in (
    'payment_failure', 'refund_request', 'delivery_delay', 'order_cancellation',
    'account_problem', 'password_reset', 'technical_issue', 'product_complaint',
    'fraud_alert', 'subscription_issue', 'pricing_question', 'wheres_my_order',
    'general_question'
  ));

create domain public.support_urgency as text
  constraint support_urgency_check check (value in ('low', 'medium', 'high', 'critical'));


-- 2. Tables ----------------------------------------------------------------------------

-- Each customer of SajiloSupport is a company (a tenant).
create table public.companies (
  id                  uuid primary key default gen_random_uuid(),
  name                text not null check (char_length(btrim(name)) between 1 and 120),
  slug                text not null check (slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  data_retention_days integer not null default 90 check (data_retention_days > 0),
  created_at          timestamptz not null default now(),
  constraint companies_slug_key unique (slug)
);

-- Which Supabase Auth users belong to which company. This table is how the backend
-- turns "who is logged in" into "which company's data may they touch".
create table public.company_members (
  company_id uuid not null references public.companies (id) on delete cascade,
  user_id    uuid not null references auth.users (id) on delete cascade,
  role       text not null default 'agent' check (role in ('owner', 'admin', 'agent')),
  created_at timestamptz not null default now(),
  primary key (company_id, user_id)
);
create index company_members_user_id_idx on public.company_members (user_id);

-- One row per customer message that was classified.
create table public.messages (
  id                        uuid primary key default gen_random_uuid(),
  company_id                uuid not null references public.companies (id) on delete cascade,
  raw_text                  text not null,   -- exactly what the customer wrote; never edited
  clean_text                text,            -- normalized copy used by the classifier
  predicted_category        public.support_category,
  predicted_urgency         public.support_urgency,
  confidence_score          double precision check (confidence_score between 0 and 1),
  routed_team               text,
  safety_override_triggered boolean not null default false,
  created_at                timestamptz not null default now(),
  -- lets corrections point at (message, company) together, see below
  constraint messages_id_company_key unique (id, company_id)
);
create index messages_company_created_idx on public.messages (company_id, created_at desc);

-- An agent's correction of a prediction. original_* is always the system's first guess
-- (later corrections of the same message repeat it), so a retraining job can compare
-- "what the system said" with "what was right". corrected_* is only filled for the
-- field the agent actually sent; NULL means the agent did not review that field.
create table public.corrections (
  id                 uuid primary key default gen_random_uuid(),
  message_id         uuid not null,
  company_id         uuid not null references public.companies (id) on delete cascade,
  original_category  public.support_category,
  corrected_category public.support_category,
  original_urgency   public.support_urgency,
  corrected_urgency  public.support_urgency,
  corrected_by       uuid references auth.users (id) on delete set null,
  created_at         timestamptz not null default now(),
  -- a correction can never point at a message of a different company
  constraint corrections_message_company_fkey
    foreign key (message_id, company_id)
    references public.messages (id, company_id) on delete cascade
);
create index corrections_message_idx on public.corrections (message_id);
create index corrections_company_created_idx on public.corrections (company_id, created_at desc);


-- 3. Keep the original text and the owner of a message fixed ---------------------------
create function public.messages_lock_identity() returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.raw_text is distinct from old.raw_text then
    raise exception 'messages.raw_text is never edited after insert'
      using errcode = 'restrict_violation';
  end if;
  if new.company_id is distinct from old.company_id then
    raise exception 'messages.company_id cannot change'
      using errcode = 'restrict_violation';
  end if;
  return new;
end;
$$;

revoke all on function public.messages_lock_identity() from public, anon, authenticated;

create trigger messages_lock_identity
  before update on public.messages
  for each row execute function public.messages_lock_identity();


-- 4. Row level security: members can read their own company, nobody can write ---------
alter table public.companies       enable row level security;
alter table public.company_members enable row level security;
alter table public.messages        enable row level security;
alter table public.corrections     enable row level security;

-- Supabase gives anon/authenticated broad default rights on new tables. Take them all
-- back, then hand out SELECT to logged-in users only. Policies below narrow it further.
revoke all on public.companies, public.company_members, public.messages, public.corrections
  from anon, authenticated;
grant select on public.companies, public.company_members, public.messages, public.corrections
  to authenticated;

-- `(select auth.uid())` is wrapped so Postgres evaluates it once per query.
create policy "users see their own memberships"
  on public.company_members for select to authenticated
  using (user_id = (select auth.uid()));

create policy "members see their companies"
  on public.companies for select to authenticated
  using (id in (select company_id from public.company_members where user_id = (select auth.uid())));

create policy "members see their messages"
  on public.messages for select to authenticated
  using (company_id in (select company_id from public.company_members where user_id = (select auth.uid())));

create policy "members see their corrections"
  on public.corrections for select to authenticated
  using (company_id in (select company_id from public.company_members where user_id = (select auth.uid())));

-- There are deliberately no insert/update/delete policies: only the backend writes.


-- 5. Realtime: let the Live Inbox hear about new and corrected messages ----------------
-- Supabase Realtime only sends a row to a user who passes the SELECT policy above.
do $$
begin
  if exists (select 1 from pg_publication where pubname = 'supabase_realtime')
     and not exists (
       select 1 from pg_publication_tables
       where pubname = 'supabase_realtime' and schemaname = 'public' and tablename = 'messages'
     ) then
    alter publication supabase_realtime add table public.messages;
  end if;
end;
$$;
