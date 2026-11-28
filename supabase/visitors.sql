-- Live visitor counter for the Rentilla dashboard. Run once in Supabase > SQL Editor.

-- ============ Live visitor counter: anonymous visits, readable only by the Rentilla team ============
create table if not exists public.site_sessions (
  id uuid primary key,
  first_seen timestamptz not null default now(),
  last_seen timestamptz not null default now(),
  page text, source text, device text,
  views integer not null default 1
);
create index if not exists site_sessions_seen_idx on public.site_sessions (last_seen desc);
alter table public.site_sessions enable row level security;
do $$ begin
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'site_sessions' and policyname = 'admins read visits') then
    create policy "admins read visits" on public.site_sessions for select to authenticated using (public.is_admin());
  end if;
end $$;

-- the website calls this once per page and every 30 seconds while the page is open
create or replace function public.track_visit(sid uuid, path text, src text default null, dev text default null, is_view boolean default true)
returns void language sql security definer set search_path = public as $$
  insert into public.site_sessions (id, page, source, device)
  values (sid, left(coalesce(path, '/'), 200), left(src, 60), left(dev, 10))
  on conflict (id) do update set last_seen = now(), page = excluded.page,
    views = public.site_sessions.views + case when is_view then 1 else 0 end;
$$;
grant execute on function public.track_visit(uuid, text, text, text, boolean) to anon, authenticated;

-- numbers for the dashboard (admins only)
create or replace function public.visitor_stats() returns json language plpgsql stable security definer set search_path = public as $$
declare day0 timestamptz := date_trunc('day', now() at time zone 'Asia/Kolkata') at time zone 'Asia/Kolkata';
begin
  if not public.is_admin() then raise exception 'Only the Rentilla team can see visitor numbers'; end if;
  return json_build_object(
    'now', (select count(*) from public.site_sessions where last_seen > now() - interval '75 seconds'),
    'today', (select count(*) from public.site_sessions where last_seen >= day0),
    'views', (select coalesce(sum(views), 0) from public.site_sessions where first_seen >= day0),
    'week', (select count(*) from public.site_sessions where last_seen >= day0 - interval '6 days'),
    'pages', (select coalesce(json_agg(x), '[]'::json) from (select page, count(*) as n from public.site_sessions
              where last_seen > now() - interval '75 seconds' group by page order by n desc limit 6) x),
    'sources', (select coalesce(json_agg(y), '[]'::json) from (select coalesce(source, 'direct') as source, count(*) as n
              from public.site_sessions where last_seen >= day0 group by 1 order by n desc limit 6) y));
end $$;
grant execute on function public.visitor_stats() to authenticated;
