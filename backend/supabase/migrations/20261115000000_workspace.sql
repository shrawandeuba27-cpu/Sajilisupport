-- SajiloSupport workspace schema, part 2. Run it AFTER 20261114000000_init.sql.
--
-- Adds everything the app needs besides classification itself:
--   * the product's own 13 categories (ui_category) next to the support labels
--   * the message workflow (status, owner, replies, notes, activity, fraud review)
--   * customer / order / product context on each message
--   * company settings, team roles, invites, audit log
--   * issue clusters, ops numbers (the denominators for rates), alerts, investigations
--   * connected channels (WhatsApp, Messenger, Instagram, TikTok) and partner API connections
--
-- Same rule as part 1: the FastAPI backend (database owner) does every write. Browsers
-- using supabase-js may only READ messages, replies, notes and activity of their own company.
-- Secrets (channel tokens, signing secrets, API key hashes) live in channel_connections,
-- which no browser role can read at all.


-- 1. The product's categories ----------------------------------------------------------
-- The model predicts support_category (13 values from part 1). The product screens use
-- these 13 names. Both are kept: see app/services/ui.py for the default mapping between them.
create domain public.ui_category as text
  constraint ui_category_check check (value in (
    'Fraud-Safety', 'Delivery', 'Payment', 'Account', 'Refund', 'Cancellation', 'Return',
    'Product', 'Seller', 'Technical-Platform', 'Order', 'Pricing-Promotion', 'Other'
  ));


-- 2. Counters (MSG-1001, INV-101 ...) -------------------------------------------------
create table public.company_counters (
  company_id uuid not null references public.companies (id) on delete cascade,
  name       text not null,
  value      bigint not null default 0,
  primary key (company_id, name)
);

-- Atomic: two requests at once never get the same number.
create function public.next_counter(p_company uuid, p_name text, p_start bigint default 0)
returns bigint
language sql
set search_path = ''
as $$
  insert into public.company_counters (company_id, name, value)
  values (p_company, p_name, p_start + 1)
  on conflict (company_id, name) do update set value = public.company_counters.value + 1
  returning value
$$;
revoke all on function public.next_counter(uuid, text, bigint) from public, anon, authenticated;


-- 3. Team ------------------------------------------------------------------------------
alter table public.company_members drop constraint company_members_role_check;
alter table public.company_members
  add constraint company_members_role_check check (role in ('owner', 'admin', 'manager', 'agent', 'viewer')),
  add column display_name text,
  add column email text;

update public.company_members m
   set email = u.email,
       display_name = coalesce(nullif(split_part(u.email, '@', 1), ''), 'Member ' || left(m.user_id::text, 6))
  from auth.users u
 where u.id = m.user_id and m.display_name is null;
update public.company_members
   set display_name = 'Member ' || left(user_id::text, 6)
 where display_name is null;
alter table public.company_members alter column display_name set not null;

-- Adding a member by hand (SQL editor, tests) must not need a display name: fill one in.
-- It comes from the person's email, with a number added if that name is already taken in the company.
create function public.company_members_fill_identity() returns trigger
language plpgsql
set search_path = ''
as $$
declare
  base text;
  candidate text;
  n int := 1;
begin
  if new.email is null then
    select u.email into new.email from auth.users u where u.id = new.user_id;
  end if;
  if new.display_name is null or btrim(new.display_name) = '' then
    base := coalesce(nullif(initcap(replace(replace(split_part(coalesce(new.email, ''), '@', 1), '.', ' '), '_', ' ')), ''),
                     'Member ' || left(new.user_id::text, 6));
    candidate := base;
    while exists (select 1 from public.company_members m
                   where m.company_id = new.company_id and lower(m.display_name) = lower(candidate)) loop
      n := n + 1;
      candidate := base || ' ' || n;
    end loop;
    new.display_name := candidate;
  end if;
  return new;
end;
$$;
revoke all on function public.company_members_fill_identity() from public, anon, authenticated;
create trigger company_members_fill_identity before insert on public.company_members
  for each row execute function public.company_members_fill_identity();

-- The frontend picks owners by name, so a name must identify one person in a company.
create unique index company_members_name_key on public.company_members (company_id, lower(display_name));

create table public.company_invites (
  id         uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies (id) on delete cascade,
  email      text not null check (email = lower(email) and email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  role       text not null default 'agent' check (role in ('admin', 'manager', 'agent', 'viewer')),
  invited_by uuid references auth.users (id) on delete set null,
  created_at timestamptz not null default now(),
  unique (company_id, email)
);


-- 4. Connected channels and partner connections --------------------------------------------
-- id doubles as the public webhook id for partner (api) connections.
create table public.channel_connections (
  id             text primary key,
  company_id     uuid not null references public.companies (id) on delete cascade,
  channel        text not null check (channel in ('whatsapp', 'facebook_page', 'instagram', 'tiktok', 'api')),
  account_id     text not null,   -- WhatsApp phone number id, Page id, Instagram account id; the id itself for api
  name           text not null check (char_length(btrim(name)) between 1 and 120),
  status         text not null default 'active' check (status in ('active', 'paused', 'needs_attention')),
  status_detail  text,
  auth_mode      text not null default 'bearer' check (auth_mode in ('bearer', 'signed')),
  api_key_hash   text,            -- sha256 of the key; the key itself is shown once and never stored
  api_key_hint   text,            -- last 4 characters, so people can tell keys apart
  secrets_enc    text,            -- encrypted JSON list of signing secrets (see app/services/secretbox.py)
  callback_url   text check (callback_url is null or callback_url ~ '^https://'),
  token_enc      text,            -- encrypted platform access token
  env            text not null default 'sandbox' check (env in ('sandbox', 'live')),
  last_event_at  timestamptz,
  created_by     uuid references auth.users (id) on delete set null,
  created_at     timestamptz not null default now()
);
create index channel_connections_company_idx on public.channel_connections (company_id);
-- One Page / phone number / Instagram account can belong to one company only.
create unique index channel_connections_account_key
  on public.channel_connections (channel, account_id) where channel <> 'api';


-- 5. Messages: workflow, context, source -----------------------------------------------
alter table public.messages
  add column number               bigint,
  add column ui_category          public.ui_category,
  add column original_ui_category public.ui_category,   -- first system label, set when an agent changes it
  add column original_urgency     public.support_urgency,
  add column status               text not null default 'new' check (status in ('new', 'open', 'pending', 'resolved')),
  add column owner_user_id        uuid references auth.users (id) on delete set null,
  add column team                 text,   -- the product team this message is routed to (Operations, Payments ...)
  add column owner_team           text,   -- set when the conversation is escalated to a whole team
  add column escalated            boolean not null default false,
  add column fraud_status         text check (fraud_status in ('flagged', 'confirmed', 'safe')),
  add column fraud_reasons        text[] not null default '{}',
  add column label_confirmed      boolean not null default false,
  add column corrected            boolean not null default false,
  add column channel              text not null default 'Marketplace API',
  add column kind                 text not null default 'dm' check (kind in ('dm', 'comment')),
  add column lang                 text,
  add column issue_id             text,
  add column context              jsonb not null default '{}',   -- customer, order, product, return reason
  add column suggested_reply      text,
  add column first_reply_at       timestamptz,
  add column resolved_at          timestamptz,
  add column handled_by           uuid references auth.users (id) on delete set null,
  add column handled_at           timestamptz,
  add column model_version        text,
  add column source_connection_id text references public.channel_connections (id) on delete set null,
  add column external_id          text,    -- the platform's own id, used to drop repeats
  add column sender_id            text,    -- the customer's id on that platform (for the 24 hour reply window)
  add column updated_at           timestamptz not null default now();

-- Give messages that existed before this migration a number and a product category.
with n as (
  select id, row_number() over (partition by company_id order by created_at, id) as rn from public.messages
)
update public.messages m set number = 1000 + n.rn from n where n.id = m.id;

insert into public.company_counters (company_id, name, value)
select company_id, 'message', 1000 + count(*) from public.messages group by company_id
on conflict (company_id, name) do update set value = excluded.value;

update public.messages set ui_category = case predicted_category
  when 'payment_failure'     then 'Payment'
  when 'subscription_issue'  then 'Payment'
  when 'refund_request'      then 'Refund'
  when 'delivery_delay'      then 'Delivery'
  when 'order_cancellation'  then 'Cancellation'
  when 'account_problem'     then 'Account'
  when 'password_reset'      then 'Account'
  when 'technical_issue'     then 'Technical-Platform'
  when 'product_complaint'   then 'Product'
  when 'fraud_alert'         then 'Fraud-Safety'
  when 'pricing_question'    then 'Pricing-Promotion'
  when 'wheres_my_order'     then 'Order'
  else 'Other' end
where ui_category is null;

alter table public.messages alter column number set not null;
create unique index messages_company_number_key on public.messages (company_id, number);
create unique index messages_source_external_key
  on public.messages (source_connection_id, external_id)
  where source_connection_id is not null and external_id is not null;
create index messages_company_status_idx  on public.messages (company_id, status, created_at desc);
create index messages_company_updated_idx on public.messages (company_id, updated_at);
create index messages_sender_idx on public.messages (source_connection_id, sender_id, created_at desc)
  where sender_id is not null;

create function public.messages_assign_number() returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.number is null then
    new.number := public.next_counter(new.company_id, 'message', 1000);
  end if;
  return new;
end;
$$;
revoke all on function public.messages_assign_number() from public, anon, authenticated;
create trigger messages_assign_number before insert on public.messages
  for each row execute function public.messages_assign_number();

-- number never changes, and updated_at always moves (the app polls "what changed since ...").
create or replace function public.messages_lock_identity() returns trigger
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
  if new.number is distinct from old.number then
    raise exception 'messages.number cannot change'
      using errcode = 'restrict_violation';
  end if;
  return new;
end;
$$;

create function public.messages_touch() returns trigger
language plpgsql
set search_path = ''
as $$
begin
  -- clock_timestamp(), not now(): now() is the START of the transaction, which could be older than a poll that already ran
  new.updated_at := clock_timestamp();
  return new;
end;
$$;
revoke all on function public.messages_touch() from public, anon, authenticated;
create trigger messages_touch before update on public.messages
  for each row execute function public.messages_touch();

-- Corrections now also record the product category.
alter table public.corrections
  add column original_ui_category  public.ui_category,
  add column corrected_ui_category public.ui_category;

-- Corrections made in the first version were stored on the side and never changed the conversation.
-- Apply them now, so the screens show what the agent decided; the system's first answer stays in original_*.
create temp table _ui_map (support text primary key, ui text not null);
insert into _ui_map values
  ('payment_failure', 'Payment'), ('subscription_issue', 'Payment'), ('refund_request', 'Refund'),
  ('delivery_delay', 'Delivery'), ('order_cancellation', 'Cancellation'), ('account_problem', 'Account'),
  ('password_reset', 'Account'), ('technical_issue', 'Technical-Platform'), ('product_complaint', 'Product'),
  ('fraud_alert', 'Fraud-Safety'), ('pricing_question', 'Pricing-Promotion'), ('wheres_my_order', 'Order'),
  ('general_question', 'Other');

update public.corrections c set
  original_ui_category  = (select ui from _ui_map where support = c.original_category::text),
  corrected_ui_category = (select ui from _ui_map where support = c.corrected_category::text);

with newest as (
  select message_id,
         (array_agg(corrected_category order by created_at desc, id desc) filter (where corrected_category is not null))[1]    as category,
         (array_agg(corrected_urgency  order by created_at desc, id desc) filter (where corrected_urgency  is not null))[1]    as urgency,
         (array_agg(corrected_ui_category order by created_at desc, id desc) filter (where corrected_ui_category is not null))[1] as ui_category
  from public.corrections
  group by message_id
)
update public.messages m set
  corrected            = true,
  original_ui_category = case when n.ui_category is not null and n.ui_category <> m.ui_category then m.ui_category end,
  original_urgency     = case when n.urgency is not null and n.urgency::text <> m.predicted_urgency::text then m.predicted_urgency end,
  ui_category          = coalesce(n.ui_category, m.ui_category),
  predicted_category   = coalesce(n.category, m.predicted_category),
  predicted_urgency    = coalesce(n.urgency, m.predicted_urgency)
from newest n
where n.message_id = m.id;

drop table _ui_map;


-- 6. Replies, notes, activity ------------------------------------------------------------
create table public.message_replies (
  id             uuid primary key default gen_random_uuid(),
  company_id     uuid not null references public.companies (id) on delete cascade,
  message_id     uuid not null,
  body           text not null check (char_length(body) between 1 and 4000),
  by_user        uuid references auth.users (id) on delete set null,
  by_name        text not null,
  kind           text not null default 'reply' check (kind in ('reply', 'group_reply')),
  -- internal: recorded only (the customer's platform is not connected for replies)
  delivery       text not null default 'internal' check (delivery in ('internal', 'sent', 'failed', 'window_closed')),
  delivery_error text,
  created_at     timestamptz not null default now(),
  constraint message_replies_message_fkey foreign key (message_id, company_id)
    references public.messages (id, company_id) on delete cascade
);
create index message_replies_message_idx on public.message_replies (message_id, created_at);

create table public.message_notes (
  id         uuid primary key default gen_random_uuid(),
  company_id uuid not null references public.companies (id) on delete cascade,
  message_id uuid not null,
  body       text not null check (char_length(body) between 1 and 4000),
  by_user    uuid references auth.users (id) on delete set null,
  by_name    text not null,
  created_at timestamptz not null default now(),
  constraint message_notes_message_fkey foreign key (message_id, company_id)
    references public.messages (id, company_id) on delete cascade
);
create index message_notes_message_idx on public.message_notes (message_id, created_at);

create table public.message_activity (
  id         bigint generated always as identity primary key,
  company_id uuid not null references public.companies (id) on delete cascade,
  message_id uuid not null,
  text       text not null,
  by_name    text,
  created_at timestamptz not null default now(),
  constraint message_activity_message_fkey foreign key (message_id, company_id)
    references public.messages (id, company_id) on delete cascade
);
create index message_activity_message_idx on public.message_activity (message_id, id);

-- Results sent out of the system: replies through a platform, results posted to a partner.
create table public.outbound_events (
  id            uuid primary key default gen_random_uuid(),
  company_id    uuid not null references public.companies (id) on delete cascade,
  connection_id text references public.channel_connections (id) on delete set null,
  message_id    uuid,
  kind          text not null check (kind in ('reply', 'callback')),
  status        text not null default 'pending' check (status in ('pending', 'delivered', 'failed')),
  attempts      integer not null default 0,
  error         text,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  constraint outbound_events_message_fkey foreign key (message_id, company_id)
    references public.messages (id, company_id) on delete cascade
);
create index outbound_events_company_idx on public.outbound_events (company_id, created_at desc);


-- 7. Settings, clusters, ops numbers -------------------------------------------------------
create table public.company_settings (
  company_id       uuid primary key references public.companies (id) on delete cascade,
  workspace        jsonb not null,
  taxonomy         jsonb not null,   -- per product category: urgency and team
  keywords         jsonb not null,   -- words that raise urgency
  min_confidence   integer not null default 70 check (min_confidence between 50 and 95),
  sla              jsonb not null,
  privacy          jsonb not null,
  alert_rules      jsonb not null,
  ui_category_map  jsonb not null default '{}',   -- this company's own support label -> product category choices
  updated_at       timestamptz not null default now(),
  updated_by       uuid references auth.users (id) on delete set null
);

-- Issue clusters group conversations into the problems the Issue Explorer tracks.
create table public.issue_clusters (
  company_id    uuid not null references public.companies (id) on delete cascade,
  id            text not null check (id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  position      integer not null default 0,
  name          text not null check (char_length(btrim(name)) between 1 and 120),
  ui_category   public.ui_category not null,
  unit          text not null default 'orders' check (unit in ('orders', 'events', 'units', 'sessions')),
  headline      text check (headline in ('sku')),
  hypothesis    text not null default '',
  reply_template text not null default '',
  keywords      text[] not null default '{}',
  primary key (company_id, id)
);

-- The numbers a rate needs underneath it: delivered orders per hub and courier, payments per
-- provider, units per product, orders per seller. Your order system pushes these (PUT /ops).
create table public.ops_snapshots (
  company_id uuid primary key references public.companies (id) on delete cascade,
  data       jsonb not null default '{}',
  updated_at timestamptz not null default now(),
  updated_by uuid references auth.users (id) on delete set null
);


-- 8. Alerts, signals, investigations ----------------------------------------------------
create table public.alert_states (
  company_id uuid not null references public.companies (id) on delete cascade,
  key        text not null check (char_length(key) between 1 and 120),
  status     text not null check (status in ('acknowledged', 'snoozed', 'resolved')),
  count      integer not null default 0,
  until      timestamptz,
  updated_by uuid references auth.users (id) on delete set null,
  updated_at timestamptz not null default now(),
  primary key (company_id, key)
);

create table public.signal_states (
  company_id    uuid not null references public.companies (id) on delete cascade,
  cluster_id    text not null,
  owner_user_id uuid references auth.users (id) on delete set null,
  status        text not null default 'open' check (status in ('open', 'acknowledged', 'investigating', 'resolved')),
  updated_at    timestamptz not null default now(),
  primary key (company_id, cluster_id)
);

create table public.signal_notes (
  id         bigint generated always as identity primary key,
  company_id uuid not null references public.companies (id) on delete cascade,
  cluster_id text not null,
  body       text not null check (char_length(body) between 1 and 4000),
  by_name    text not null,
  created_at timestamptz not null default now()
);
create index signal_notes_idx on public.signal_notes (company_id, cluster_id, id);

create table public.investigations (
  id            uuid primary key default gen_random_uuid(),
  company_id    uuid not null references public.companies (id) on delete cascade,
  number        bigint not null,
  cluster_id    text not null,
  title         text not null,
  owner_user_id uuid references auth.users (id) on delete set null,
  status        text not null default 'open' check (status in ('open', 'closed')),
  created_by    uuid references auth.users (id) on delete set null,
  created_at    timestamptz not null default now(),
  unique (company_id, number)
);

create table public.outcomes (
  id          uuid primary key default gen_random_uuid(),
  company_id  uuid not null references public.companies (id) on delete cascade,
  occurred_on date not null default current_date,
  alert_name  text not null,
  cluster_id  text,
  action      text not null check (char_length(btrim(action)) > 0),
  before_rate text not null default '',
  after_rate  text not null default 'Measuring (7 days)',
  result      text not null default 'Measuring' check (result in ('Measuring', 'Improved', 'No clear change', 'Worse')),
  created_by  uuid references auth.users (id) on delete set null,
  created_at  timestamptz not null default now()
);
create index outcomes_company_idx on public.outcomes (company_id, created_at desc);


-- 9. Audit log -----------------------------------------------------------------------------
create table public.audit_log (
  id         bigint generated always as identity primary key,
  company_id uuid not null references public.companies (id) on delete cascade,
  actor_user uuid references auth.users (id) on delete set null,
  actor_name text not null,
  type       text not null check (type in ('message', 'alert', 'settings', 'team', 'security', 'export')),
  action     text not null,
  detail     text not null default '',
  created_at timestamptz not null default now()
);
create index audit_log_company_idx on public.audit_log (company_id, created_at desc);

-- Entries are written once and never edited. (They are removed only together with the company.)
create function public.audit_log_no_update() returns trigger
language plpgsql
set search_path = ''
as $$
begin
  raise exception 'audit_log entries cannot be edited' using errcode = 'restrict_violation';
end;
$$;
revoke all on function public.audit_log_no_update() from public, anon, authenticated;
create trigger audit_log_no_update before update on public.audit_log
  for each row execute function public.audit_log_no_update();


-- 10. Row level security ------------------------------------------------------------------
alter table public.company_counters     enable row level security;
alter table public.company_invites      enable row level security;
alter table public.channel_connections  enable row level security;
alter table public.message_replies      enable row level security;
alter table public.message_notes        enable row level security;
alter table public.message_activity     enable row level security;
alter table public.outbound_events      enable row level security;
alter table public.company_settings     enable row level security;
alter table public.issue_clusters       enable row level security;
alter table public.ops_snapshots        enable row level security;
alter table public.alert_states         enable row level security;
alter table public.signal_states        enable row level security;
alter table public.signal_notes         enable row level security;
alter table public.investigations       enable row level security;
alter table public.outcomes             enable row level security;
alter table public.audit_log            enable row level security;

revoke all on
  public.company_counters, public.company_invites, public.channel_connections,
  public.message_replies, public.message_notes, public.message_activity, public.outbound_events,
  public.company_settings, public.issue_clusters, public.ops_snapshots, public.alert_states,
  public.signal_states, public.signal_notes, public.investigations, public.outcomes, public.audit_log
from anon, authenticated;

-- Browsers may read the conversation itself (so the Live Inbox can show replies and notes).
-- Everything else, above all channel_connections (tokens and secrets), is backend-only.
grant select on public.message_replies, public.message_notes, public.message_activity to authenticated;

create policy "members see their replies"
  on public.message_replies for select to authenticated
  using (company_id in (select company_id from public.company_members where user_id = (select auth.uid())));

create policy "members see their notes"
  on public.message_notes for select to authenticated
  using (company_id in (select company_id from public.company_members where user_id = (select auth.uid())));

create policy "members see their activity"
  on public.message_activity for select to authenticated
  using (company_id in (select company_id from public.company_members where user_id = (select auth.uid())));

-- Part 1 let members see company_members rows only for themselves. The team list is served by the backend.
