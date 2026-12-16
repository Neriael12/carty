-- ==============================================================================
-- CARTY Database Schema (Supabase / PostgreSQL)
-- שלב ג1 (infra_checks) + שלב ד' Sprint 1 (users, events, rides, ride_requests)
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- 1. טבלת בדיקות תשתית (שלב ג1)
-- ------------------------------------------------------------------------------
create table if not exists public.infra_checks (
  id bigint generated always as identity primary key,
  member_name text not null,
  action_note text not null,
  created_at timestamptz not null default now()
);

insert into public.infra_checks (member_name, action_note)
select 'System Init', 'טבלת בדיקת תשתית שלב ג1 הוקמה בהצלחה'
where not exists (select 1 from public.infra_checks);

alter table public.infra_checks disable row level security;
grant usage on schema public to anon, authenticated;
grant select, insert, update, delete on table public.infra_checks to anon, authenticated;
grant usage, select on all sequences in schema public to anon, authenticated;

-- ------------------------------------------------------------------------------
-- 2. טבלת משתמשים (users) - AB#71 (נריה אלבז)
-- ------------------------------------------------------------------------------
create table if not exists public.users (
  id uuid primary key default gen_random_uuid(),
  full_name text not null,
  email text not null unique,
  phone text not null unique,
  password_hash text not null,
  is_phone_verified boolean not null default false,
  created_at timestamptz not null default now()
);

-- ------------------------------------------------------------------------------
-- 3. טבלת אירועים (events) - AB#71 (לשימוש מודול אירועים - אייל מרסיאנו)
-- ------------------------------------------------------------------------------
create table if not exists public.events (
  id uuid primary key default gen_random_uuid(),
  organizer_id uuid not null references public.users(id) on delete cascade,
  title text not null,
  location text not null,
  event_date date not null,
  start_time text not null,
  end_time text,
  access_code text not null,
  share_slug text not null unique,
  organizer_contact text,
  status text not null default 'active' check (status in ('active', 'cancelled')),
  created_at timestamptz not null default now()
);

-- ------------------------------------------------------------------------------
-- 4. טבלת הצעות נסיעה (rides) - AB#71 (לשימוש מודול נהגים - מאיר פיינטוך)
-- ------------------------------------------------------------------------------
create table if not exists public.rides (
  id uuid primary key default gen_random_uuid(),
  event_id uuid not null references public.events(id) on delete cascade,
  driver_id uuid not null references public.users(id) on delete cascade,
  origin text not null,
  direction text not null check (direction in ('outbound', 'return', 'both')),
  departure_time text not null,
  return_time text,
  pickup_notes text,
  seats_outbound int not null default 1 check (seats_outbound >= 0),
  seats_return int not null default 0 check (seats_return >= 0),
  has_fee boolean not null default false,
  fee_amount numeric(8,2) default 0,
  gender_preference text not null default 'any' check (gender_preference in ('any', 'male', 'female')),
  status text not null default 'active' check (status in ('active', 'cancelled')),
  created_at timestamptz not null default now()
);

-- ------------------------------------------------------------------------------
-- 5. טבלת בקשות הצטרפות (ride_requests) - AB#71 (לשימוש טרמפיסטים - נועם אלון)
-- ------------------------------------------------------------------------------
create table if not exists public.ride_requests (
  id uuid primary key default gen_random_uuid(),
  ride_id uuid not null references public.rides(id) on delete cascade,
  event_id uuid not null references public.events(id) on delete cascade,
  passenger_id uuid not null references public.users(id) on delete cascade,
  direction text not null default 'outbound' check (direction in ('outbound', 'return', 'both')),
  seats_requested int not null default 1 check (seats_requested >= 1),
  note text,
  status text not null default 'pending' check (status in ('pending', 'approved', 'rejected', 'cancelled')),
  created_at timestamptz not null default now(),
  unique (ride_id, passenger_id)
);

-- ------------------------------------------------------------------------------
-- הרשאות גישה לטבלאות הליבה (לשלב הפיתוח מול Supabase)
-- ------------------------------------------------------------------------------
alter table public.users disable row level security;
alter table public.events disable row level security;
alter table public.rides disable row level security;
alter table public.ride_requests disable row level security;

grant select, insert, update, delete on table public.users to anon, authenticated;
grant select, insert, update, delete on table public.events to anon, authenticated;
grant select, insert, update, delete on table public.rides to anon, authenticated;
grant select, insert, update, delete on table public.ride_requests to anon, authenticated;
