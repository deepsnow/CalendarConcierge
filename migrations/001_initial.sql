create table if not exists households (
  id text primary key,
  owner_sub text not null unique,
  name text not null,
  time_zone text not null default 'America/New_York',
  created_at timestamptz not null default now()
);

create table if not exists children (
  id text primary key,
  household_id text not null references households(id),
  name text not null,
  color text not null,
  created_at timestamptz not null default now()
);

create table if not exists sources (
  id text primary key,
  household_id text not null references households(id),
  child_id text not null references children(id),
  kind text not null default 'google_shared_calendar',
  label text not null,
  calendar_url text not null,
  keyword text not null default '',
  status text not null default 'pending',
  last_error text not null default '',
  last_synced_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists events (
  id text primary key,
  household_id text not null references households(id),
  source_id text not null references sources(id),
  child_id text not null references children(id),
  uid text not null,
  title text not null,
  location text not null default '',
  starts_at timestamptz not null,
  ends_at timestamptz not null,
  all_day boolean not null default false,
  unique (source_id, uid, starts_at)
);

create index if not exists events_household_start on events (household_id, starts_at);
create index if not exists sources_household on sources (household_id);
create index if not exists children_household on children (household_id);
