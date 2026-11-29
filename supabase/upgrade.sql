-- Rentilla upgrade: live visitor counter, founder discounts, rent payments, complaints, live van tracking and payment reminder emails.
-- Run once in Supabase > SQL Editor (paste everything, then Run). Running it again does no harm.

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

-- ============ Operations upgrade: founder discounts, rent payments, complaints, live delivery tracking ============

-- Only this login can sign off discounts and change prices on an order
create or replace function public.is_founder() returns boolean language sql stable security definer set search_path = public as $$
  select lower(coalesce(auth.jwt() ->> 'email', '')) = 'founder@rentilla.in' and public.is_admin();
$$;
create or replace function public.ist_today() returns date language sql stable as $$
  select (now() at time zone 'Asia/Kolkata')::date;
$$;

-- ---------- New order details: exact location, tracking link, rent dates, delivery run ----------
alter table public.orders add column if not exists lat double precision;
alter table public.orders add column if not exists lng double precision;
alter table public.orders add column if not exists loc_source text;      -- 'customer' (pinned on the order page) or 'team'
alter table public.orders add column if not exists track_id uuid;        -- secret in the customer's tracking link
alter table public.orders add column if not exists rent_start date;      -- installation day: rent counts from here
alter table public.orders add column if not exists paid_until date;      -- rent is paid up to this day
alter table public.orders add column if not exists run_id uuid;          -- delivery run (van) carrying this order
create unique index if not exists orders_track_idx on public.orders (track_id);
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'orders_location_check') then
    alter table public.orders add constraint orders_location_check
      check ((lat is null and lng is null) or (lat between 6 and 38 and lng between 68 and 98));
  end if;
  if not exists (select 1 from pg_constraint where conname = 'orders_loc_source_check') then
    alter table public.orders add constraint orders_loc_source_check check (loc_source is null or loc_source in ('customer', 'team'));
  end if;
end $$;

-- customers may pin their location and carry a tracking id, but cannot set rent dates or a van
drop policy if exists "anyone can place an order" on public.orders;
create policy "anyone can place an order" on public.orders for insert to anon, authenticated
  with check (status = 'New' and admin_note is null and consent = true and rent_start is null and paid_until is null
              and run_id is null and (loc_source is null or loc_source = 'customer'));

-- prices on an order can only be changed by the founder (the team can still change status, notes, dates, location)
create or replace function public.orders_price_guard() returns trigger language plpgsql set search_path = public as $$
begin
  -- website and dashboard logins only (the Supabase SQL editor is not limited)
  if current_user in ('anon', 'authenticated') and not public.is_founder()
     and (new.monthly_rent, new.deposit, new.due_on_delivery, new.items) is distinct from (old.monthly_rent, old.deposit, old.due_on_delivery, old.items) then
    raise exception 'Only the founder can change the items or prices on an order';
  end if;
  return new;
end $$;
drop trigger if exists orders_price_guard on public.orders;
create trigger orders_price_guard before update on public.orders for each row execute function public.orders_price_guard();

-- ---------- Founder discounts: a signed-off final rent per order ----------
create table if not exists public.order_discounts (
  order_id uuid primary key references public.orders(id) on delete cascade,
  original_rent integer not null,
  final_rent integer not null check (final_rent > 0),
  final_deposit integer not null check (final_deposit >= 0),
  note text check (note is null or char_length(note) <= 300),
  approved_by text not null,
  approved_at timestamptz not null default now(),
  check (final_rent <= original_rent)
);
alter table public.order_discounts enable row level security;
drop policy if exists "team sees discounts" on public.order_discounts;
create policy "team sees discounts" on public.order_discounts for select to authenticated using (public.is_admin());
drop policy if exists "founder adds discounts" on public.order_discounts;
create policy "founder adds discounts" on public.order_discounts for insert to authenticated with check (public.is_founder());
drop policy if exists "founder changes discounts" on public.order_discounts;
create policy "founder changes discounts" on public.order_discounts for update to authenticated using (public.is_founder()) with check (public.is_founder());
drop policy if exists "founder removes discounts" on public.order_discounts;
create policy "founder removes discounts" on public.order_discounts for delete to authenticated using (public.is_founder());
-- the original rent, who signed off and when are always filled in by the database, never by the browser
create or replace function public.discount_stamp() returns trigger language plpgsql security definer set search_path = public as $$
begin
  select monthly_rent into new.original_rent from public.orders where id = new.order_id;
  if new.original_rent is null then raise exception 'Order not found'; end if;
  if new.final_rent > new.original_rent then raise exception 'A discount cannot raise the rent'; end if;
  new.approved_by := lower(coalesce(auth.jwt() ->> 'email', 'unknown'));
  new.approved_at := now();
  return new;
end $$;
drop trigger if exists discount_stamp on public.order_discounts;
create trigger discount_stamp before insert or update on public.order_discounts for each row execute function public.discount_stamp();

-- ---------- Rent payments ----------
create table if not exists public.order_payments (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.orders(id) on delete cascade,
  created_at timestamptz not null default now(),
  paid_on date not null,
  amount integer not null check (amount > 0 and amount <= 1000000),
  months integer not null default 1 check (months between 0 and 24),
  kind text not null default 'rent' check (kind in ('rent', 'deposit', 'rent+deposit', 'other')),
  method text not null default 'UPI' check (method in ('UPI', 'Cash', 'Bank transfer', 'Card', 'Cheque', 'Other')),
  note text check (note is null or char_length(note) <= 300),
  recorded_by text
);
create index if not exists order_payments_order_idx on public.order_payments (order_id, paid_on desc);
alter table public.order_payments enable row level security;
drop policy if exists "team sees payments" on public.order_payments;
create policy "team sees payments" on public.order_payments for select to authenticated using (public.is_admin());
-- payments are added through record_payment() only; only the founder can delete one (delete_payment)

create or replace function public.record_payment(p_code text, p_amount integer, p_months integer default 1, p_kind text default 'rent',
  p_method text default 'UPI', p_note text default null, p_paid_on date default null)
returns json language plpgsql security definer set search_path = public as $$
declare o public.orders; d date := coalesce(p_paid_on, public.ist_today()); pu date;
begin
  if not public.is_admin() then raise exception 'Only the Rentilla team can record payments'; end if;
  select * into o from public.orders where code = p_code for update;
  if not found then raise exception 'Order not found'; end if;
  insert into public.order_payments (order_id, paid_on, amount, months, kind, method, note, recorded_by)
  values (o.id, d, p_amount, coalesce(p_months, 0), coalesce(p_kind, 'rent'), coalesce(p_method, 'UPI'),
          nullif(trim(p_note), ''), lower(auth.jwt() ->> 'email'));
  pu := o.paid_until;
  if coalesce(p_months, 0) > 0 then
    pu := (coalesce(o.paid_until, o.rent_start, d) + make_interval(months => p_months))::date;
    update public.orders set paid_until = pu, rent_start = coalesce(rent_start, d), updated_at = now() where id = o.id;
  end if;
  return json_build_object('ok', true, 'paid_until', pu);
end $$;
grant execute on function public.record_payment(text, integer, integer, text, text, text, date) to authenticated;

create or replace function public.delete_payment(p_id uuid) returns json language plpgsql security definer set search_path = public as $$
declare p public.order_payments;
begin
  if not public.is_founder() then raise exception 'Only the founder can delete a payment'; end if;
  delete from public.order_payments where id = p_id returning * into p;
  if not found then raise exception 'Payment not found'; end if;
  if p.months > 0 then
    update public.orders set paid_until = (paid_until - make_interval(months => p.months))::date, updated_at = now()
     where id = p.order_id and paid_until is not null;
  end if;
  return json_build_object('ok', true);
end $$;
grant execute on function public.delete_payment(uuid) to authenticated;

-- ---------- Complaints (with a 48-hour clock in the dashboard) ----------
create table if not exists public.order_complaints (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.orders(id) on delete cascade,
  opened_at timestamptz not null default now(),
  opened_by text,
  note text not null check (char_length(note) between 2 and 500),
  resolved_at timestamptz, resolved_by text,
  resolution text check (resolution is null or char_length(resolution) <= 500)
);
create index if not exists order_complaints_open_idx on public.order_complaints (order_id) where resolved_at is null;
alter table public.order_complaints enable row level security;
drop policy if exists "team manages complaints" on public.order_complaints;
create policy "team manages complaints" on public.order_complaints for all to authenticated using (public.is_admin()) with check (public.is_admin());
create or replace function public.complaint_stamp() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if tg_op = 'INSERT' then
    new.opened_by := lower(auth.jwt() ->> 'email'); new.opened_at := now(); new.resolved_at := null; new.resolved_by := null;
  elsif new.resolved_at is not null and old.resolved_at is null then
    new.resolved_by := lower(auth.jwt() ->> 'email'); new.resolved_at := now();
  end if;
  return new;
end $$;
drop trigger if exists complaint_stamp on public.order_complaints;
create trigger complaint_stamp before insert or update on public.order_complaints for each row execute function public.complaint_stamp();

-- ---------- Delivery runs: one van trip, its secret driver link and the van's last location ----------
create table if not exists public.delivery_runs (
  id uuid primary key default gen_random_uuid(),
  token uuid not null unique default gen_random_uuid(),  -- secret in the driver's link
  created_at timestamptz not null default now(),
  created_by text,
  van text not null check (char_length(van) between 1 and 60),
  driver text check (driver is null or char_length(driver) <= 60),
  driver_phone text check (driver_phone is null or driver_phone ~ '^[6-9][0-9]{9}$'),
  started_at timestamptz, ended_at timestamptz,
  lat double precision, lng double precision, accuracy real, heading real, speed real, seen_at timestamptz,
  trail jsonb not null default '[]'::jsonb
);
alter table public.delivery_runs enable row level security;
drop policy if exists "team manages runs" on public.delivery_runs;
create policy "team manages runs" on public.delivery_runs for all to authenticated using (public.is_admin()) with check (public.is_admin());
create or replace function public.run_stamp() returns trigger language plpgsql security definer set search_path = public as $$
begin new.created_by := lower(auth.jwt() ->> 'email'); return new; end $$;
drop trigger if exists run_stamp on public.delivery_runs;
create trigger run_stamp before insert on public.delivery_runs for each row execute function public.run_stamp();
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'orders_run_id_fkey') then
    alter table public.orders add constraint orders_run_id_fkey foreign key (run_id) references public.delivery_runs(id) on delete set null;
  end if;
end $$;

-- the driver's phone sends its location here every few seconds (the link's secret token is the only key)
create or replace function public.van_ping(p_token uuid, p_lat double precision, p_lng double precision,
  p_acc real default null, p_heading real default null, p_speed real default null)
returns json language plpgsql security definer set search_path = public as $$
declare r public.delivery_runs;
begin
  if p_lat is null or p_lng is null or p_lat not between 6 and 38 or p_lng not between 68 and 98 then
    return json_build_object('ok', false, 'error', 'Location is outside India');
  end if;
  select * into r from public.delivery_runs where token = p_token and ended_at is null for update;
  if not found then return json_build_object('ok', false, 'error', 'This delivery run has ended or the link is wrong'); end if;
  if r.seen_at is not null and r.seen_at > now() - interval '4 seconds' then return json_build_object('ok', true, 'skipped', true); end if;
  update public.delivery_runs set lat = p_lat, lng = p_lng, accuracy = p_acc, heading = p_heading, speed = p_speed, seen_at = now(),
    started_at = coalesce(started_at, now()),
    trail = (case when jsonb_array_length(trail) >= 60 then trail - 0 else trail end)
            || jsonb_build_array(jsonb_build_array(round(p_lat::numeric, 5), round(p_lng::numeric, 5)))
  where id = r.id;
  return json_build_object('ok', true);
end $$;
grant execute on function public.van_ping(uuid, double precision, double precision, real, real, real) to anon, authenticated;

-- the driver's page: the van's stops (only while the run is open)
create or replace function public.van_run(p_token uuid) returns json language plpgsql stable security definer set search_path = public as $$
declare r public.delivery_runs;
begin
  select * into r from public.delivery_runs where token = p_token;
  if not found then return null; end if;
  return json_build_object('van', r.van, 'driver', r.driver, 'ended', r.ended_at is not null, 'started', r.started_at, 'seen', r.seen_at,
    'stops', case when r.ended_at is not null then '[]'::json else coalesce((
      select json_agg(json_build_object('code', o.code, 'name', o.name, 'phone', o.phone, 'address', o.address, 'pincode', o.pincode,
        'city', o.city, 'lat', o.lat, 'lng', o.lng, 'status', o.status,
        'items', (select string_agg((i ->> 'qty') || ' × ' || (i ->> 'name'), ', ') from jsonb_array_elements(o.items) i),
        'due', coalesce((select d.final_rent * 3 from public.order_discounts d where d.order_id = o.id), o.due_on_delivery))
        order by o.status = 'Delivered', o.pincode, o.code)
      from public.orders o where o.run_id = r.id), '[]'::json) end);
end $$;
grant execute on function public.van_run(uuid) to anon, authenticated;

create or replace function public.van_delivered(p_token uuid, p_code text) returns json language plpgsql security definer set search_path = public as $$
declare r public.delivery_runs; n integer;
begin
  select * into r from public.delivery_runs where token = p_token and ended_at is null;
  if not found then return json_build_object('ok', false, 'error', 'This delivery run has ended'); end if;
  update public.orders set status = 'Delivered', rent_start = coalesce(rent_start, public.ist_today()), updated_at = now()
   where code = p_code and run_id = r.id and status = 'Out for delivery';
  get diagnostics n = row_count;
  return json_build_object('ok', n = 1);
end $$;
grant execute on function public.van_delivered(uuid, text) to anon, authenticated;

create or replace function public.van_end(p_token uuid) returns json language plpgsql security definer set search_path = public as $$
begin
  update public.delivery_runs set ended_at = now() where token = p_token and ended_at is null;
  return json_build_object('ok', found);
end $$;
grant execute on function public.van_end(uuid) to anon, authenticated;

-- the customer's tracking page: their own order only, and the van only while it is bringing their order
create or replace function public.track_order(p_track uuid) returns json language plpgsql stable security definer set search_path = public as $$
declare o public.orders; r public.delivery_runs; van json; rent integer; dep integer; paying boolean;
begin
  select * into o from public.orders where track_id = p_track;
  if not found then return null; end if;
  if o.run_id is not null and o.status = 'Out for delivery' then
    select * into r from public.delivery_runs where id = o.run_id and ended_at is null;
    if found and r.seen_at > now() - interval '20 minutes' then
      van := json_build_object('lat', r.lat, 'lng', r.lng, 'at', r.seen_at, 'speed', r.speed, 'heading', r.heading, 'van', r.van);
    end if;
  end if;
  select coalesce(d.final_rent, o.monthly_rent), coalesce(d.final_deposit, o.deposit) into rent, dep from (select 1) x left join public.order_discounts d on d.order_id = o.id;
  paying := o.status = 'Delivered';
  return json_build_object('code', o.code, 'status', o.status, 'placed', o.created_at, 'first_name', split_part(o.name, ' ', 1),
    'due_amount', case when paying then case when o.paid_until is null then rent + dep else rent end end,
    'upi', case when paying then (select value from public.site_settings where key = 'upi_id') end,
    'payee', case when paying then (select value from public.site_settings where key = 'upi_name') end,
    'pincode', o.pincode, 'city', o.city, 'delivery_date', o.delivery_date, 'rent', rent, 'rent_start', o.rent_start, 'paid_until', o.paid_until,
    'dest', case when o.lat is not null then json_build_array(o.lat, o.lng) end, 'van', van, 'van_assigned', o.run_id is not null,
    'items', (select json_agg(json_build_object('n', i ->> 'name', 'q', (i ->> 'qty')::int)) from jsonb_array_elements(o.items) i));
end $$;
grant execute on function public.track_order(uuid) to anon, authenticated;

-- lost the link? order number + the mobile number used on the order gives it back
create or replace function public.find_track(p_code text, p_phone text) returns uuid language plpgsql security definer set search_path = public as $$
declare o public.orders; t uuid;
begin
  select * into o from public.orders where code = upper(trim(p_code)) and phone = right(regexp_replace(coalesce(p_phone, ''), '\D', '', 'g'), 10);
  if not found then return null; end if;
  t := o.track_id;
  if t is null then update public.orders set track_id = gen_random_uuid() where id = o.id returning track_id into t; end if;
  return t;
end $$;
grant execute on function public.find_track(text, text) to anon, authenticated;

-- ============ Payment reminder emails: from sales@rentilla.in, 3 days before and on the due date ============

-- 'Returned': the rental has ended (no reminders, off the map)
alter table public.orders drop constraint if exists orders_status_check;
alter table public.orders add constraint orders_status_check
  check (status in ('New','KYC pending','KYC verified','Order in process','Out for delivery','Delivered','Returned','Cancelled'));

-- settings the founder changes in the dashboard (UPI ID, name shown in UPI apps, reminders on/off)
create table if not exists public.site_settings (
  key text primary key check (key ~ '^[a-z_]{2,40}$'),
  value text check (value is null or char_length(value) <= 500),
  updated_at timestamptz not null default now(),
  updated_by text
);
alter table public.site_settings enable row level security;
drop policy if exists "team reads settings" on public.site_settings;
create policy "team reads settings" on public.site_settings for select to authenticated using (public.is_admin());

-- one row per reminder email
create table if not exists public.reminder_log (
  id uuid primary key default gen_random_uuid(),
  order_id uuid references public.orders(id) on delete cascade,
  kind text not null check (kind in ('before3', 'due', 'test')),
  due_date date,
  email text not null,
  created_at timestamptz not null default now(),
  attempts integer not null default 1,
  request_id bigint,
  status text not null default 'queued' check (status in ('queued', 'sent', 'retry', 'failed')),
  http_status integer,
  error text,
  resend_id text,
  sent_by text
);
create unique index if not exists reminder_log_once on public.reminder_log (order_id, kind, due_date) where kind <> 'test';
create index if not exists reminder_log_recent on public.reminder_log (created_at desc);
alter table public.reminder_log enable row level security;
drop policy if exists "team reads reminders" on public.reminder_log;
create policy "team reads reminders" on public.reminder_log for select to authenticated using (public.is_admin());

create or replace function public.html_esc(t text) returns text language sql immutable as $$
  select replace(replace(replace(replace(replace(coalesce(t, ''), '&', '&amp;'), '<', '&lt;'), '>', '&gt;'), '"', '&quot;'), '''', '&#39;');
$$;
-- ₹2,34,567 (Indian grouping)
create or replace function public.inr(n bigint) returns text language plpgsql immutable as $$
declare s text := abs(coalesce(n, 0))::text;
begin
  if length(s) <= 3 then return '₹' || s; end if;
  return '₹' || regexp_replace(left(s, length(s) - 3), '(\d)(?=(\d\d)+$)', '\1,', 'g') || ',' || right(s, 3);
end $$;

-- the personalised email for one order
create or replace function public.reminder_email(p_order uuid, p_kind text, p_test boolean default false)
returns jsonb language plpgsql security definer set search_path = public as $$
declare o public.orders; rent integer; upi text; payee text; first text; due date; items text; link text; amount text;
        day_txt text; subj text; head text; pay text; html text; txt text; late boolean;
begin
  select * into o from public.orders where id = p_order;
  if o.track_id is null then update public.orders set track_id = gen_random_uuid() where id = o.id returning track_id into o.track_id; end if;
  select coalesce((select final_rent from public.order_discounts where order_id = o.id), o.monthly_rent) into rent;
  select value into upi from public.site_settings where key = 'upi_id';
  select nullif(value, '') into payee from public.site_settings where key = 'upi_name';
  payee := coalesce(payee, 'Rentilla');
  first := initcap(split_part(trim(o.name), ' ', 1));
  due := coalesce(o.paid_until, public.ist_today() + 3);
  late := due < public.ist_today();
  items := (select string_agg((i ->> 'qty') || ' × ' || (i ->> 'name'), ', ') from jsonb_array_elements(o.items) i);
  link := 'https://rentilla.in/track/?t=' || o.track_id || '#pay';
  amount := public.inr(rent);
  day_txt := to_char(due, 'FMDay, FMDD FMMonth');
  if p_kind = 'due' then
    subj := case when late then 'Reminder: your Rentilla rent of ' || amount || ' was due on ' || to_char(due, 'FMDD Mon')
                 else 'Your Rentilla rent of ' || amount || ' is due today' end;
    head := case when late then 'Your monthly rent was due on ' || day_txt || '.' else 'Your monthly rent is due today, ' || day_txt || '.' end;
  else
    subj := 'Rentilla rent reminder: ' || amount || ' due on ' || to_char(due, 'FMDy, FMDD Mon');
    head := 'This is a friendly reminder that your next month’s rent is due on ' || day_txt || '.';
  end if;
  if p_test then subj := '[Test] ' || subj; end if;
  pay := case when upi is not null then
    '<p style="margin:0 0 16px;font-size:14px;line-height:1.5;color:#33423a">Or pay from any UPI app to <b>' || html_esc(upi) || '</b> (' || html_esc(payee) ||
    ') and write <b>' || html_esc(o.code) || '</b> in the note.</p>' else '' end;
  html := '<!doctype html><html><body style="margin:0;padding:0;background:#f4f1ea">'
    || '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f1ea;padding:24px 12px;font-family:Arial,Helvetica,sans-serif;color:#13201a"><tr><td align="center">'
    || '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#ffffff;border-radius:14px;overflow:hidden">'
    || '<tr><td style="background:#0d2518;padding:18px 24px;color:#ffffff;font-size:20px;font-weight:bold;letter-spacing:3px">RENTILLA</td></tr>'
    || '<tr><td style="padding:24px">'
    || '<p style="margin:0 0 12px;font-size:16px">Hi ' || html_esc(first) || ',</p>'
    || '<p style="margin:0 0 16px;font-size:16px;line-height:1.5">' || html_esc(head) || '</p>'
    || '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;font-size:15px">'
    || '<tr><td style="padding:9px 0;color:#5b6b61;border-bottom:1px solid #e6ebe7">Amount</td><td align="right" style="padding:9px 0;border-bottom:1px solid #e6ebe7;font-size:19px;font-weight:bold;color:#1d7a45">' || html_esc(amount) || '</td></tr>'
    || '<tr><td style="padding:9px 0;color:#5b6b61;border-bottom:1px solid #e6ebe7">Due date</td><td align="right" style="padding:9px 0;border-bottom:1px solid #e6ebe7">' || html_esc(day_txt) || '</td></tr>'
    || '<tr><td style="padding:9px 0;color:#5b6b61;border-bottom:1px solid #e6ebe7">Order</td><td align="right" style="padding:9px 0;border-bottom:1px solid #e6ebe7">' || html_esc(o.code) || '</td></tr>'
    || '<tr><td style="padding:9px 0;color:#5b6b61;vertical-align:top">Items</td><td align="right" style="padding:9px 0 9px 16px">' || html_esc(items) || '</td></tr></table>'
    || '<p style="margin:22px 0"><a href="' || html_esc(link) || '" style="display:inline-block;background:#1d7a45;color:#ffffff;text-decoration:none;font-weight:bold;padding:14px 24px;border-radius:10px;font-size:16px">Pay ' || html_esc(amount) || ' by UPI</a></p>'
    || pay
    || '<p style="margin:0 0 8px;font-size:14px;line-height:1.5;color:#33423a">Already paid? Thank you, please ignore this email. You can reply with the payment screenshot if you like.</p>'
    || '<p style="margin:0;font-size:14px;line-height:1.5;color:#33423a">Questions? Reply to this email or WhatsApp us on 8510006470.</p>'
    || '</td></tr><tr><td style="padding:14px 24px;background:#f7f9f7;color:#6b7a70;font-size:12px;line-height:1.5">Rentilla · furniture and appliances on rent · <a href="https://rentilla.in" style="color:#1d7a45">rentilla.in</a><br>'
    || 'You are getting this because you rent from Rentilla (order ' || html_esc(o.code) || ').</td></tr></table></td></tr></table></body></html>';
  txt := 'Hi ' || first || ',' || chr(10) || chr(10) || head || chr(10) || chr(10)
    || 'Amount: ' || amount || chr(10) || 'Due date: ' || day_txt || chr(10) || 'Order: ' || o.code || chr(10) || 'Items: ' || coalesce(items, '') || chr(10) || chr(10)
    || 'Pay by UPI: ' || link || chr(10)
    || case when upi is not null then 'Or pay from any UPI app to ' || upi || ' (' || payee || ') with ' || o.code || ' in the note.' || chr(10) else '' end
    || chr(10) || 'Already paid? Thank you, please ignore this email.' || chr(10) || 'Questions? Reply to this email or WhatsApp us on 8510006470.'
    || chr(10) || chr(10) || 'Team Rentilla · rentilla.in';
  return jsonb_build_object('to', o.email, 'subject', subj, 'html', html, 'text', txt);
end $$;

-- hand one email to Resend (pg_net sends it in the background right after this transaction)
create or replace function public.resend_post(p_key text, p_mail jsonb, p_idem text) returns bigint
language plpgsql security definer set search_path = public as $$
begin
  return net.http_post(
    url := 'https://api.resend.com/emails',
    body := jsonb_build_object('from', 'Rentilla <sales@rentilla.in>', 'to', jsonb_build_array(p_mail ->> 'to'), 'reply_to', 'sales@rentilla.in',
                               'subject', p_mail ->> 'subject', 'html', p_mail ->> 'html', 'text', p_mail ->> 'text'),
    headers := jsonb_build_object('Authorization', 'Bearer ' || p_key, 'Content-Type', 'application/json',
                                  'User-Agent', 'rentilla-reminders/1.0', 'Idempotency-Key', left(p_idem, 256)),
    timeout_milliseconds := 10000);
end $$;

-- the scheduled job: up to 8 emails a run (Resend allows 10 a second, and 100 a day on its free plan)
create or replace function public.send_due_reminders(p_limit integer default 8) returns json
language plpgsql security definer set search_path = public as $$
declare k text; today date := public.ist_today(); r record; m jsonb; req bigint; n integer := 0;
begin
  if coalesce((select value from public.site_settings where key = 'reminders_on'), 'false') <> 'true' then
    return json_build_object('ok', false, 'reason', 'Reminders are switched off'); end if;
  select decrypted_secret into k from vault.decrypted_secrets where name = 'resend_api_key';
  if k is null then return json_build_object('ok', false, 'reason', 'No email key saved'); end if;
  for r in
    select o.id, o.email, o.paid_until, x.kind from public.orders o
      cross join lateral (select case when o.paid_until between today - 1 and today then 'due'
                                      when o.paid_until between today + 1 and today + 3 then 'before3' end as kind) x
     where o.status = 'Delivered' and x.kind is not null and o.email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'
       and not exists (select 1 from public.reminder_log l where l.order_id = o.id and l.kind = x.kind and l.due_date = o.paid_until
                       and l.status in ('queued', 'sent', 'failed'))
     order by (x.kind = 'due') desc, o.paid_until
     limit greatest(1, least(coalesce(p_limit, 8), 50))
  loop
    m := public.reminder_email(r.id, r.kind, false);
    req := public.resend_post(k, m, 'rentilla/' || r.kind || '/' || r.id || '/' || r.paid_until);
    insert into public.reminder_log (order_id, kind, due_date, email, request_id, sent_by) values (r.id, r.kind, r.paid_until, r.email, req, 'schedule')
      on conflict (order_id, kind, due_date) where kind <> 'test'
      do update set attempts = public.reminder_log.attempts + 1, request_id = excluded.request_id, status = 'queued', created_at = now(), http_status = null, error = null;
    n := n + 1;
  end loop;
  insert into public.site_settings (key, value, updated_at, updated_by) values ('reminders_last_run', json_build_object('at', now(), 'queued', n)::text, now(), 'schedule')
    on conflict (key) do update set value = excluded.value, updated_at = now(), updated_by = 'schedule';
  return json_build_object('ok', true, 'queued', n);
end $$;

-- record what Resend answered (pg_net keeps answers for a few hours); rate limits and outages are retried
create or replace function public.sync_reminder_status() returns integer language plpgsql security definer set search_path = public as $$
declare n integer;
begin
  update public.reminder_log l set http_status = r.status_code,
    status = case when r.status_code between 200 and 299 then 'sent'
                  when (coalesce(r.status_code, 0) = 429 or coalesce(r.status_code, 0) >= 500 or coalesce(r.timed_out, false) or r.error_msg is not null)
                       and l.attempts < 3 and l.kind <> 'test' then 'retry'
                  else 'failed' end,
    error = case when r.status_code between 200 and 299 then null else left(coalesce(r.error_msg, r.content, 'No answer'), 300) end,
    resend_id = case when r.status_code between 200 and 299 then substring(r.content from '"id"\s*:\s*"([^"]+)"') end
  from net._http_response r
  where r.id = l.request_id and l.status = 'queued';
  get diagnostics n = row_count;
  update public.reminder_log set status = 'failed', error = 'No answer from the email service'
   where status = 'queued' and created_at < now() - interval '5 hours';
  return n;
end $$;

-- founder: UPI details and the on/off switch
create or replace function public.save_settings(p_upi text, p_payee text, p_on boolean) returns json
language plpgsql security definer set search_path = public as $$
declare who text := lower(auth.jwt() ->> 'email'); u text := nullif(lower(trim(coalesce(p_upi, ''))), '');
begin
  if not public.is_founder() then raise exception 'Only the founder can change the payment settings'; end if;
  if u is not null and u !~ '^[a-z0-9._-]{2,200}@[a-z][a-z0-9.-]{1,63}$' then
    raise exception 'That doesn''t look like a UPI ID (like rentilla@okicici)'; end if;
  insert into public.site_settings (key, value, updated_at, updated_by) values
    ('upi_id', u, now(), who), ('upi_name', nullif(left(trim(coalesce(p_payee, '')), 60), ''), now(), who),
    ('reminders_on', coalesce(p_on, false)::text, now(), who)
  on conflict (key) do update set value = excluded.value, updated_at = now(), updated_by = who;
  return json_build_object('ok', true);
end $$;

-- founder: the Resend API key goes straight into Supabase Vault (encrypted; never readable from the website)
create or replace function public.save_resend_key(p_key text) returns json language plpgsql security definer set search_path = public as $$
declare sid uuid; k text := trim(coalesce(p_key, ''));
begin
  if not public.is_founder() then raise exception 'Only the founder can save the email key'; end if;
  if k !~ '^re_[A-Za-z0-9_]{8,200}$' then raise exception 'That doesn''t look like a Resend API key (it starts with re_)'; end if;
  select id into sid from vault.secrets where name = 'resend_api_key';
  if sid is null then perform vault.create_secret(k, 'resend_api_key', 'Rentilla: sends payment reminder emails');
  else perform vault.update_secret(sid, k); end if;
  insert into public.site_settings (key, value, updated_at, updated_by) values ('resend_key_saved', now()::text, now(), lower(auth.jwt() ->> 'email'))
    on conflict (key) do update set value = excluded.value, updated_at = now(), updated_by = excluded.updated_by;
  return json_build_object('ok', true);
end $$;

-- team: a sample reminder (built from a real order) sent to any address, to check that everything works
create or replace function public.send_test_reminder(p_to text) returns json language plpgsql security definer set search_path = public as $$
declare k text; ord uuid; m jsonb; req bigint; t text := lower(trim(coalesce(p_to, '')));
begin
  if not public.is_admin() then raise exception 'Only the Rentilla team can send test emails'; end if;
  if t !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' then raise exception 'Enter a valid email address'; end if;
  if (select count(*) from public.reminder_log where kind = 'test' and created_at > now() - interval '1 hour') >= 5 then
    raise exception 'That’s 5 test emails this hour: please try again later'; end if;
  select decrypted_secret into k from vault.decrypted_secrets where name = 'resend_api_key';
  if k is null then raise exception 'Save the email key from Resend first'; end if;
  select id into ord from public.orders where status = 'Delivered' order by paid_until nulls last, created_at desc limit 1;
  if ord is null then select id into ord from public.orders order by created_at desc limit 1; end if;
  if ord is null then raise exception 'There are no orders yet to build a sample from'; end if;
  m := public.reminder_email(ord, 'before3', true) || jsonb_build_object('to', t);
  req := public.resend_post(k, m, 'rentilla/test/' || gen_random_uuid());
  insert into public.reminder_log (order_id, kind, due_date, email, request_id, sent_by) values (ord, 'test', null, t, req, lower(auth.jwt() ->> 'email'));
  return json_build_object('ok', true);
end $$;

-- team: what is set up so far
create or replace function public.reminder_setup() returns json language plpgsql stable security definer set search_path = public as $$
declare sched boolean := false; keyed boolean := false;
begin
  if not public.is_admin() then raise exception 'Only the Rentilla team can see this'; end if;
  begin select exists (select 1 from cron.job where jobname = 'rentilla-rent-reminders') into sched; exception when others then sched := false; end;
  begin select exists (select 1 from vault.secrets where name = 'resend_api_key') into keyed; exception when others then keyed := false; end;
  return json_build_object('key_saved', keyed, 'scheduled', sched,
    'upi_id', (select value from public.site_settings where key = 'upi_id'), 'upi_name', (select value from public.site_settings where key = 'upi_name'),
    'on', coalesce((select value from public.site_settings where key = 'reminders_on'), 'false') = 'true',
    'last_run', (select value from public.site_settings where key = 'reminders_last_run'));
end $$;

-- only the team (and the scheduler) may run these
revoke execute on function public.reminder_email(uuid, text, boolean) from public, anon, authenticated;
revoke execute on function public.resend_post(text, jsonb, text) from public, anon, authenticated;
revoke execute on function public.send_due_reminders(integer) from public, anon, authenticated;
revoke execute on function public.sync_reminder_status() from public, anon, authenticated;
revoke execute on function public.save_settings(text, text, boolean) from public, anon;
revoke execute on function public.save_resend_key(text) from public, anon;
revoke execute on function public.send_test_reminder(text) from public, anon;
revoke execute on function public.reminder_setup() from public, anon;
grant execute on function public.save_settings(text, text, boolean) to authenticated;
grant execute on function public.save_resend_key(text) to authenticated;
grant execute on function public.send_test_reminder(text) to authenticated;
grant execute on function public.reminder_setup() to authenticated;

-- background sender and the daily schedule: 8:30 to 10:30 am India time, every 10 minutes; answers checked every 15 minutes
do $$ begin create extension if not exists pg_net with schema extensions;
exception when others then raise notice 'Turn on pg_net under Database > Extensions (%)', sqlerrm; end $$;
do $$ begin create extension if not exists pg_cron;
exception when others then raise notice 'Turn on pg_cron under Database > Extensions (%)', sqlerrm; end $$;
do $$ begin
  perform cron.schedule('rentilla-rent-reminders', '*/10 3-4 * * *', 'select public.send_due_reminders()');
  perform cron.schedule('rentilla-reminder-status', '*/15 * * * *', 'select public.sync_reminder_status()');
exception when others then raise notice 'Reminders not scheduled yet: turn on pg_cron, then run this file again (%)', sqlerrm; end $$;

-- team: check now what Resend answered (the dashboard's "Check delivery" button)
create or replace function public.check_reminders() returns integer language plpgsql security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'Only the Rentilla team can do this'; end if;
  return public.sync_reminder_status();
end $$;
revoke execute on function public.check_reminders() from public, anon;
grant execute on function public.check_reminders() to authenticated;
