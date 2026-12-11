-- State Guide Phase 2 (11 Dec 2026): versions list, realtime, autosave, per-state "last updated".
-- Run after state-guide-tables.sql. Safe to run twice.
--
-- What it adds:
--   changes       what each version changed: {"states":{"QLD":["regions","faqs"]},"other":["glossary"]}
--   note          short note on a version, e.g. "Restored version 12"
--   edit_session  id of one Admin edit session; autosaves in the same session by the same
--                 person within 30 minutes fold into one version, so history keeps one entry
--                 per editing session instead of one per autosave
--   data.stamps   per state {"at":..., "by":...}, set by the database when that state changes
--   sg_guide_ping tiny row (version, saved_at, saved_by) that realtime sends to open pages.
--                 The guide itself is about 500 KB, too big to push through realtime, so pages
--                 get the ping and then fetch the new copy.

alter table public.sg_guide add column if not exists changes jsonb;
alter table public.sg_guide add column if not exists note text;
alter table public.sg_guide add column if not exists edit_session text;
alter table public.sg_guide_history add column if not exists changes jsonb;
alter table public.sg_guide_history add column if not exists note text;
alter table public.sg_guide_history add column if not exists edit_session text;

-- What changed between two copies of the guide.
create or replace function public.sg_diff(a jsonb, b jsonb) returns jsonb
language sql immutable set search_path = public as $$
  select jsonb_build_object(
    'states', coalesce((
      select jsonb_object_agg(k, (
        select coalesce(jsonb_agg(s order by s), '[]'::jsonb)
        from jsonb_object_keys(
          (case when jsonb_typeof(a->'states'->k) = 'object' then a->'states'->k else '{}'::jsonb end) ||
          (case when jsonb_typeof(b->'states'->k) = 'object' then b->'states'->k else '{}'::jsonb end)) s
        where (a->'states'->k->s) is distinct from (b->'states'->k->s)))
      from jsonb_object_keys(
        (case when jsonb_typeof(a->'states') = 'object' then a->'states' else '{}'::jsonb end) ||
        (case when jsonb_typeof(b->'states') = 'object' then b->'states' else '{}'::jsonb end)) k
      where (a->'states'->k) is distinct from (b->'states'->k)), '{}'::jsonb),
    'other', coalesce((
      select jsonb_agg(k order by k)
      from jsonb_object_keys(coalesce(a, '{}'::jsonb) || coalesce(b, '{}'::jsonb)) k
      where k not in ('states', 'savedAt', 'stamps') and (a->k) is distinct from (b->k)), '[]'::jsonb));
$$;

create or replace function public.sg_guide_before_update() returns trigger
language plpgsql security definer set search_path = public as $$
declare
  em text := coalesce(auth.jwt()->>'email', new.saved_by);
  squash boolean;
  base jsonb;
  st jsonb := case when jsonb_typeof(old.data->'stamps') = 'object' then old.data->'stamps' else '{}'::jsonb end;
  k text;
begin
  -- a PATCH that leaves note out keeps the old one; only a new note counts
  if new.note is not distinct from old.note then new.note := null; end if;
  squash := new.edit_session is not null and new.edit_session = old.edit_session
            and old.saved_by is not distinct from em and old.saved_at > now() - interval '30 minutes';
  if squash then
    select h.data into base from public.sg_guide_history h where h.guide_id = old.id order by h.version desc limit 1;
    base := coalesce(base, old.data);
  else
    insert into public.sg_guide_history(guide_id, data, version, saved_at, saved_by, replaced_by, changes, note, edit_session)
    values (old.id, old.data, old.version, old.saved_at, old.saved_by, em, old.changes, old.note, old.edit_session);
    base := old.data;
  end if;
  if jsonb_typeof(new.data->'states') = 'object' then
    for k in select jsonb_object_keys(new.data->'states') loop
      if (old.data->'states'->k) is distinct from (new.data->'states'->k) then
        st := st || jsonb_build_object(k, jsonb_build_object('at', now(), 'by', em));
      end if;
    end loop;
  end if;
  new.data := jsonb_set(new.data, '{stamps}', st);
  new.changes := public.sg_diff(base, new.data);
  new.version := old.version + 1;
  new.saved_at := now();
  new.saved_by := em;
  return new;
end $$;

create or replace function public.sg_guide_before_insert() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  new.version := 1; new.saved_at := now();
  new.saved_by := coalesce(auth.jwt()->>'email', new.saved_by);
  new.data := jsonb_set(new.data, '{stamps}', '{}'::jsonb);
  new.changes := null;
  return new;
end $$;

-- Realtime ping
create table if not exists public.sg_guide_ping (
  id text primary key,
  version integer not null,
  saved_at timestamptz not null,
  saved_by text
);
alter table public.sg_guide_ping enable row level security;
drop policy if exists sg_ping_read on public.sg_guide_ping;
create policy sg_ping_read on public.sg_guide_ping for select to anon, authenticated using (true);

create or replace function public.sg_guide_after_write() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.sg_guide_ping(id, version, saved_at, saved_by)
  values (new.id, new.version, new.saved_at, new.saved_by)
  on conflict (id) do update set version = excluded.version, saved_at = excluded.saved_at, saved_by = excluded.saved_by;
  return null;
end $$;
drop trigger if exists sg_guide_after_write on public.sg_guide;
create trigger sg_guide_after_write after insert or update on public.sg_guide
  for each row execute function public.sg_guide_after_write();

revoke execute on function public.sg_guide_before_update() from public, anon, authenticated;
revoke execute on function public.sg_guide_before_insert() from public, anon, authenticated;
revoke execute on function public.sg_guide_after_write() from public, anon, authenticated;

do $$ begin
  if not exists (select 1 from pg_publication_tables where pubname = 'supabase_realtime' and tablename = 'sg_guide_ping') then
    alter publication supabase_realtime add table public.sg_guide_ping;
  end if;
end $$;
