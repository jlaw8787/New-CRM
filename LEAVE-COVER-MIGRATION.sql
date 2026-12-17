-- Leave Cover (Dec 2026). A shared placeholder account candidates can be
-- parked with while their consultant is away. Nobody logs in as it.
-- cover_from remembers who a parked candidate belongs to, so they can go back.
alter table public.candidates add column if not exists cover_from bigint references public.users(id) on delete set null;
alter table public.users drop constraint if exists users_role_check;
alter table public.users add constraint users_role_check check (role = any (array['ops','consultant','admin','cover']));
insert into public.users (name, role, initials, color, is_active)
select 'Leave Cover','cover','LC','#8a8f98',true
where not exists (select 1 from public.users where role='cover');
