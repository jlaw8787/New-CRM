-- State Guide live copy (Phase 1, 11 Dec 2026)
-- Standalone: no links to any Captain Contract table, so it can move to
-- another Supabase project by running this file there and copying the rows.
--
-- Move to a new project:
--   1. Run this file in the new project's SQL editor.
--   2. In the old project: select data from sg_guide where id = 'main';
--      paste the JSON into the new one with
--      insert into sg_guide(id, data) values ('main', '<json>'::jsonb);
--      (or open the guide, Admin edit, Done editing, while pointed at the new project)
--   3. Change SG_URL and SG_KEY near the bottom of state-guide.html.

create table if not exists public.sg_guide (
  id text primary key default 'main',
  data jsonb not null,
  version integer not null default 1,
  saved_at timestamptz not null default now(),
  saved_by text
);
create table if not exists public.sg_guide_history (
  id bigint generated always as identity primary key,
  guide_id text not null,
  data jsonb not null,
  version integer not null,
  saved_at timestamptz not null,
  saved_by text,
  replaced_at timestamptz not null default now(),
  replaced_by text
);
create index if not exists sg_guide_history_guide_idx on public.sg_guide_history(guide_id, version desc);

create or replace function public.sg_guide_before_update() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.sg_guide_history(guide_id, data, version, saved_at, saved_by, replaced_by)
  values (old.id, old.data, old.version, old.saved_at, old.saved_by, coalesce(auth.jwt()->>'email', new.saved_by));
  new.version := old.version + 1;
  new.saved_at := now();
  new.saved_by := coalesce(auth.jwt()->>'email', new.saved_by);
  return new;
end $$;
drop trigger if exists sg_guide_before_update on public.sg_guide;
create trigger sg_guide_before_update before update on public.sg_guide
  for each row execute function public.sg_guide_before_update();

create or replace function public.sg_guide_before_insert() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  new.version := 1; new.saved_at := now();
  new.saved_by := coalesce(auth.jwt()->>'email', new.saved_by);
  return new;
end $$;
drop trigger if exists sg_guide_before_insert on public.sg_guide;
create trigger sg_guide_before_insert before insert on public.sg_guide
  for each row execute function public.sg_guide_before_insert();

alter table public.sg_guide enable row level security;
alter table public.sg_guide_history enable row level security;
create policy sg_guide_read on public.sg_guide for select to anon, authenticated using (true);
create policy sg_guide_insert on public.sg_guide for insert to authenticated with check (true);
create policy sg_guide_update on public.sg_guide for update to authenticated using (true) with check (true);
create policy sg_history_read on public.sg_guide_history for select to authenticated using (true);
revoke execute on function public.sg_guide_before_update() from public, anon, authenticated;
revoke execute on function public.sg_guide_before_insert() from public, anon, authenticated;

-- Roll back to an earlier version (signed in, or in the SQL editor):
--   update sg_guide set data = (select data from sg_guide_history where guide_id='main' and version = N) where id = 'main';
