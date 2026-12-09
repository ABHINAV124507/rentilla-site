-- Rentilla orders: run once in Supabase > SQL Editor
create extension if not exists pgcrypto;

create table if not exists public.orders (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  code text unique not null check (code ~ '^RNT-[A-Z0-9]{6}$'),
  name text not null check (char_length(name) between 2 and 100),
  phone text not null check (phone ~ '^[6-9][0-9]{9}$'),
  email text check (email is null or char_length(email) <= 200),
  address text not null check (char_length(address) between 8 and 500),
  pincode text not null check (pincode ~ '^[1-9][0-9]{5}$'),
  city text check (city is null or char_length(city) <= 80),
  delivery_date date,
  items jsonb not null check (jsonb_typeof(items) = 'array' and jsonb_array_length(items) between 1 and 60),
  monthly_rent integer not null check (monthly_rent between 0 and 500000),
  deposit integer not null check (deposit >= 0),
  due_on_delivery integer not null check (due_on_delivery >= 0),
  kyc_id_path text, kyc_address_path text,
  notes text check (notes is null or char_length(notes) <= 1000),
  consent boolean not null default false,
  status text not null default 'New' check (status in ('New','KYC pending','KYC verified','Order in process','Out for delivery','Delivered','Cancelled')),
  admin_note text,
  utm_source text, utm_medium text, utm_campaign text, utm_content text, fbclid text, page text
);
create index if not exists orders_created_idx on public.orders (created_at desc);

-- Team members allowed into the dashboard
create table if not exists public.admins (email text primary key);
insert into public.admins (email) values ('founder@rentilla.in'), ('sales@rentilla.in') on conflict do nothing;
alter table public.admins enable row level security;  -- no policies: not readable from the browser

create or replace function public.is_admin() returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.admins where email = lower(auth.jwt() ->> 'email'));
$$;

alter table public.orders enable row level security;
drop policy if exists "anyone can place an order" on public.orders;
create policy "anyone can place an order" on public.orders for insert to anon, authenticated
  with check (status = 'New' and admin_note is null and consent = true);
drop policy if exists "admins read orders" on public.orders;
create policy "admins read orders" on public.orders for select to authenticated using (public.is_admin());
drop policy if exists "admins update orders" on public.orders;
create policy "admins update orders" on public.orders for update to authenticated using (public.is_admin()) with check (public.is_admin());

-- Private bucket for KYC documents
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('kyc', 'kyc', false, 8388608, array['image/jpeg','image/png','image/webp','image/heic','image/heif','application/pdf']) on conflict (id) do nothing;
drop policy if exists "anyone can upload kyc" on storage.objects;
create policy "anyone can upload kyc" on storage.objects for insert to anon, authenticated
  with check (bucket_id = 'kyc' and name ~ '^RNT-[A-Z0-9]{6}/(id|address)\.[a-z0-9]{1,5}$');
drop policy if exists "admins read kyc" on storage.objects;
create policy "admins read kyc" on storage.objects for select to authenticated using (bucket_id = 'kyc' and public.is_admin());

-- Live updates in the dashboard
do $$ begin
  alter publication supabase_realtime add table public.orders;
exception when duplicate_object then null; end $$;

-- ============ Products catalogue (edited from /admin/products/) ============
create table if not exists public.products (
  id uuid primary key default gen_random_uuid(),
  key text unique not null check (key ~ '^[a-z0-9_-]{1,40}$'),
  name text not null check (char_length(name) between 2 and 120),
  category text not null check (char_length(category) between 1 and 60),
  tag text check (tag is null or char_length(tag) <= 40),
  price integer not null check (price between 0 and 1000000),
  features text[] not null default '{}',
  images text[] not null default '{}',
  active boolean not null default true,
  sort integer not null default 0,
  updated_at timestamptz not null default now()
);
create index if not exists products_sort_idx on public.products (sort);
alter table public.products enable row level security;
drop policy if exists "anyone can see shown products" on public.products;
create policy "anyone can see shown products" on public.products for select to anon, authenticated using (active or public.is_admin());
drop policy if exists "admins add products" on public.products;
create policy "admins add products" on public.products for insert to authenticated with check (public.is_admin());
drop policy if exists "admins edit products" on public.products;
create policy "admins edit products" on public.products for update to authenticated using (public.is_admin()) with check (public.is_admin());
drop policy if exists "admins delete products" on public.products;
create policy "admins delete products" on public.products for delete to authenticated using (public.is_admin());

-- Public bucket for product photos (anyone can view, only admins can change)
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('products', 'products', true, 5242880, array['image/jpeg','image/png','image/webp']) on conflict (id) do nothing;
drop policy if exists "admins see product photos" on storage.objects;
create policy "admins see product photos" on storage.objects for select to authenticated using (bucket_id = 'products' and public.is_admin());
drop policy if exists "admins upload product photos" on storage.objects;
create policy "admins upload product photos" on storage.objects for insert to authenticated with check (bucket_id = 'products' and public.is_admin());
drop policy if exists "admins change product photos" on storage.objects;
create policy "admins change product photos" on storage.objects for update to authenticated using (bucket_id = 'products' and public.is_admin());
drop policy if exists "admins delete product photos" on storage.objects;
create policy "admins delete product photos" on storage.objects for delete to authenticated using (bucket_id = 'products' and public.is_admin());

-- Starting catalogue (only added if missing, so your later edits are never overwritten)
insert into public.products (key, name, category, tag, price, features, images, sort) values
  ('sb63', 'Single Bed without Storage — 6×3', 'beds', 'Single bed', 300, array['Premium seasoned solid wood','Strong hardware & joinery','Mattress size: 6×3 ft']::text[], array['img/p3.jpg']::text[], 10),
  ('sb64', 'Single Bed without Storage — 6×4', 'beds', 'Single bed', 400, array['Durable wood construction','Clean minimalist design','Mattress size: 6×4 ft']::text[], array['img/p4.jpg']::text[], 20),
  ('sbs63', 'Single Bed with Storage — 6×3', 'beds', 'Single bed + storage', 350, array['Space-saving storage design','Ideal for compact bedrooms','Mattress size: 6×3 ft']::text[], array['img/p5.jpg']::text[], 30),
  ('sbs64', 'Single Bed with Storage — 6×4', 'beds', 'Single bed + storage', 500, array['Built-in storage compartment','Strong frame, long-term use','Mattress size: 6×4 ft']::text[], array['img/p6.jpg']::text[], 40),
  ('db66', 'Double Bed without Storage — 6×6', 'beds', 'Double bed', 700, array['Spacious sleeping area','Mattress: 6×6 ft']::text[], array['img/p8.jpg']::text[], 50),
  ('db665', 'Double Bed without Storage — 6×6.5', 'beds', 'Double bed', 700, array['Practical modern design','Mattress: 6×6.5 ft']::text[], array['img/p9.jpg']::text[], 60),
  ('db67', 'Double Bed without Storage — 6×7', 'beds', 'Double bed', 800, array['Extra sleeping space','Mattress: 6×7 ft']::text[], array['img/p10.jpg']::text[], 70),
  ('dbs66', 'Double Bed with Storage — 6×6', 'beds', 'With storage', 800, array['Under-bed storage','Mattress: 6×6 ft']::text[], array['img/real/double-bed-with-storage-velvet-1.jpg','img/real/double-bed-with-storage-velvet-2.jpg','img/real/double-bed-with-storage-velvet-3.jpg','img/real/double-bed-with-storage-wood.jpg']::text[], 80),
  ('dbs665', 'Double Bed with Storage — 6×6.5', 'beds', 'With storage', 900, array['Smart storage design','Mattress: 6×6.5 ft']::text[], array['img/p12.jpg']::text[], 90),
  ('dbs67', 'Double Bed with Storage — 6×7', 'beds', 'With storage', 1000, array['King-size with storage','Mattress: 6×7 ft']::text[], array['img/p13.jpg']::text[], 100),
  ('m63', 'Mattress — Single 6×3', 'beds', 'Mattress', 200, array['Comfortable daily support','For 6×3 ft beds']::text[], array['img/p14.jpg']::text[], 110),
  ('m64', 'Mattress — Single 6×4', 'beds', 'Mattress', 300, array['Extra-width comfort','For 6×4 ft beds']::text[], array['img/p15.jpg']::text[], 120),
  ('s1', 'Single Seater Sofa', 'sofas', 'Sofa', 200, array['Comfortable single seating','Durable upholstery']::text[], array['img/real/red-velvet-sofa-single-seater.jpg','img/real/red-velvet-sofa-detail.jpg']::text[], 130),
  ('s2', 'Twin Seater Sofa', 'sofas', 'Sofa', 400, array['Comfortable for 2','For apartments & studios']::text[], array['img/p30.jpg']::text[], 140),
  ('s3', '3 Seater Sofa', 'sofas', 'Sofa', 600, array['Premium quality fabric','High-density foam cushioning']::text[], array['img/real/red-velvet-sofa-3-seater.jpg','img/real/red-velvet-sofa-detail.jpg']::text[], 150),
  ('s4', '4 Seater Sofa', 'sofas', 'Sofa', 800, array['Spacious seating for 4','For homes & shared flats']::text[], array['img/p32.jpg']::text[], 160),
  ('s5', '5 Seater Sofa', 'sofas', 'Sofa', 1000, array['Family-friendly design','For larger living rooms']::text[], array['img/p33.jpg']::text[], 170),
  ('s7', '7 Seater Sofa', 'sofas', 'Sofa', 1400, array['Large seating capacity','Table Rs. 200 (separate)']::text[], array['img/p34.jpg']::text[], 180),
  ('ct', 'Coffee Table', 'dining', 'Living', 200, array['Compact and functional','Suitable for living rooms']::text[], array['img/p24.jpg']::text[], 190),
  ('dt2', 'Dining Table — For 2', 'dining', 'Dining', 400, array['Space-saving dining solution','For compact homes']::text[], array['img/p25.jpg']::text[], 200),
  ('dt4', 'Dining Table — For 4', 'dining', 'Dining', 1000, array['Comfortable for 4','Durable & stable build']::text[], array['img/p26.jpg']::text[], 210),
  ('dt6', 'Dining Table — For 6', 'dining', 'Dining', 1500, array['Seating for 6','Ideal for family dining']::text[], array['img/p27.jpg']::text[], 220),
  ('st1', 'Basic Study Table', 'study', 'Study', 100, array['Compact functional design','Ideal for study corners']::text[], array['img/p17.jpg']::text[], 230),
  ('st2', 'Study Table with Drawers', 'study', 'Study', 200, array['Spacious work surface','Storage drawer for essentials']::text[], array['img/p18.jpg']::text[], 240),
  ('ch1', 'Economic Office Chair', 'study', 'Chair', 150, array['Comfortable seat design','Study & office use']::text[], array['img/p19.jpg']::text[], 250),
  ('ch2', 'Economic Revolving Chair', 'study', 'Chair', 300, array['Revolving base for mobility','Ideal for home office']::text[], array['img/real/revolving-office-chair-red.jpg','img/real/single-bed-study-table-room.jpg']::text[], 260),
  ('ch3', 'Wooden Chair', 'study', 'Chair', 50, array['Strong wooden build','Multipurpose use']::text[], array['img/p21.jpg']::text[], 270),
  ('ch4', 'Plastic Chairs (Set of 4)', 'study', 'Chair', 100, array['Lightweight & durable','Indoor & outdoor use']::text[], array['img/p22.jpg']::text[], 280),
  ('w1', 'Wardrobe Small — 6×2×5', 'storage', 'Wardrobe', 400, array['Compact storage','Strong engineered wood']::text[], array['img/p36.jpg']::text[], 290),
  ('w2', 'Wardrobe Medium — 4.5×2×6', 'storage', 'Wardrobe', 600, array['Balanced storage layout','Durable & easy to maintain']::text[], array['img/p37.jpg']::text[], 300),
  ('w3', 'Wardrobe Large — 8×2×8', 'storage', 'Wardrobe', 1000, array['Large storage capacity','Hanging & shelf utility']::text[], array['img/p38.jpg']::text[], 310),
  ('a1', 'Almirah Small', 'storage', 'Almirah', 500, array['Compact storage','Multipurpose usability']::text[], array['img/p39.jpg']::text[], 320),
  ('a2', 'Almirah Medium', 'storage', 'Almirah', 600, array['Organized storage','Durable functional design']::text[], array['img/p40.jpg']::text[], 330),
  ('d1', 'Dressing Table with Door', 'storage', 'Dressing table', 200, array['Mirror with enclosed storage','Practical organized design']::text[], array['img/p41.jpg']::text[], 340),
  ('d2', 'Dressing Table — Full Size Mirror', 'storage', 'Dressing table', 150, array['Full-length mirror','Compact & functional']::text[], array['img/p42.jpg']::text[], 350),
  ('d3', 'Dressing Table — Mirror & Shelves', 'storage', 'Dressing table', 100, array['Mirror with open shelves','Space-saving design']::text[], array['img/p43.jpg']::text[], 360),
  ('f1', 'Refrigerator — Single Door', 'laundry', 'Refrigerator', 500, array['Approx. 190 L capacity','Toughened glass shelves','Energy-efficient cooling']::text[], array['img/real/lg-single-door-fridge-wine.jpg','img/real/whirlpool-single-door-fridge.jpg','img/real/samsung-single-door-fridge.jpg','img/real/lg-single-door-fridge-grey.jpg','img/real/lg-single-door-fridge-inside-2.jpg','img/real/lg-single-door-fridge-inside-1.jpg']::text[], 370),
  ('f2', 'Refrigerator — Double Door', 'laundry', 'Refrigerator', 800, array['Separate freezer section','Spacious storage layout','For larger households']::text[], array['img/real/lg-double-door-fridge.jpg','img/real/double-door-fridge-graphite.jpg']::text[], 380),
  ('wm1', 'Washing Machine — Semi Auto', 'laundry', 'Washing machine', 500, array['6 kg capacity','Portable wheels','Multiple wash programs']::text[], array['img/p46.jpg']::text[], 390),
  ('wm2', 'Washing Machine — Fully Auto', 'laundry', 'Washing machine', 600, array['Fully automatic convenience','Efficient wash performance']::text[], array['img/p47.jpg']::text[], 400),
  ('ro', 'R/O Water Purifier', 'laundry', 'Water purifier', 500, array['Multi-stage RO purification','Storage tank included']::text[], array['img/real/ro-uv-water-purifier.jpg','img/real/ro-water-purifier-box.jpg']::text[], 410),
  ('gy', 'Geyser — Wall Mount', 'laundry', 'Geyser', 500, array['Fast water heating','Compact wall-mount design']::text[], array['img/p49.jpg']::text[], 420),
  ('ind', 'Induction Cooktop', 'kitchen', 'Cooktop', 250, array['Fast heating','Energy-efficient cooking','Compact and portable']::text[], array['img/p50.jpg']::text[], 430),
  ('g2', 'Gas Stove — 2 Burner', 'kitchen', 'Gas stove', 200, array['Two-burner convenience','Durable steel body']::text[], array['img/p51.jpg']::text[], 440),
  ('g3', 'Gas Stove — 3 Burner', 'kitchen', 'Gas stove', 300, array['Three-burner setup','For family cooking']::text[], array['img/p52.jpg']::text[], 450),
  ('mw', 'Microwave Oven', 'kitchen', 'Microwave', 500, array['Quick heating & reheating','Compact kitchen utility']::text[], array['img/p53.jpg']::text[], 460),
  ('ex', 'Kitchen Exhaust Fan', 'kitchen', 'Exhaust', 100, array['Better kitchen ventilation','Easy maintenance']::text[], array['img/p54.jpg']::text[], 470),
  ('co', 'Air Cooler — Portable', 'cooling', 'Cooler', 400, array['Efficient room cooling','Portable and practical']::text[], array['img/p58.jpg']::text[], 480),
  ('ht', 'Room Heater', 'cooling', 'Heater', 200, array['Fast heating','Bedrooms & small spaces']::text[], array['img/p59.jpg']::text[], 490),
  ('tv32', 'TV — 32 Inch', 'screens', 'Television', 500, array['Clear picture quality','For compact rooms']::text[], array['img/p60.jpg']::text[], 500),
  ('tv42', 'TV — 42 Inch', 'screens', 'Television', 800, array['Larger display size','For living rooms']::text[], array['img/p61.jpg']::text[], 510),
  ('fan', 'Ceiling Fans (Set of 2)', 'screens', 'Ceiling fans', 200, array['Reliable air circulation','Daily-use comfort']::text[], array['img/p62.jpg']::text[], 520),
  ('tl', 'Tube Light', 'screens', 'Lighting', 50, array['Essential room illumination','Easy installation']::text[], array['img/p63.jpg']::text[], 530),
  ('bl', 'Light Bulbs (Set of 4)', 'screens', 'Lighting', 100, array['Set of 4 bulbs','Economical lighting']::text[], array['img/p64.jpg']::text[], 540)
on conflict (key) do nothing;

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
declare o public.orders; r public.delivery_runs; van json; rent integer; dep integer; paying boolean; ap json;
begin
  select * into o from public.orders where track_id = p_track;
  if not found then return null; end if;
  -- rent autopay (src/autopay.sql): what the customer approved, and the approval link while it's waiting
  if to_regclass('public.autopay') is not null then
    select json_build_object('status', a.status, 'amount', a.amount, 'method', a.method, 'first', a.first_debit, 'last', a.last_debit,
             'next', (a.next_debit_at at time zone 'Asia/Kolkata')::date,
             'link', case when a.status = 'created' and a.link_expires_at > now() then a.link end,
             'link_until', case when a.status = 'created' then a.link_expires_at end)
      into ap from public.autopay a
     where a.order_id = o.id and a.status in ('created', 'authenticated', 'active', 'pending', 'halted', 'paused')
     order by a.created_at desc limit 1;
  end if;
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
    'dest', case when o.lat is not null then json_build_array(o.lat, o.lng) end, 'van', van, 'van_assigned', o.run_id is not null, 'autopay', ap,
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
  kind text not null check (kind in ('before3', 'due', 'test', 'ap_predebit', 'ap_invite', 'ap_nudge', 'ap_on', 'ap_receipt', 'ap_failed', 'ap_halted', 'ap_cancelled', 'ap_ended', 'ap_alert')),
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
-- autopay emails (src/autopay.sql) share this log: ref names the moment (sent once), meta keeps what's needed to send it again
alter table public.reminder_log add column if not exists ref text;
alter table public.reminder_log add column if not exists meta jsonb;
alter table public.reminder_log drop constraint if exists reminder_log_kind_check;
alter table public.reminder_log add constraint reminder_log_kind_check check (kind in ('before3', 'due', 'test', 'ap_predebit', 'ap_invite', 'ap_nudge', 'ap_on', 'ap_receipt', 'ap_failed', 'ap_halted', 'ap_cancelled', 'ap_ended', 'ap_alert'));
create unique index if not exists reminder_log_ref on public.reminder_log (kind, ref) where ref is not null;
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
        day_txt text; subj text; head text; pay text; html text; txt text; late boolean; offer boolean := false;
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
  -- once autopay is live (a real Razorpay mandate exists), every manual-payment reminder mentions it
  begin offer := exists (select 1 from public.autopay where mode = 'live'); exception when undefined_table then offer := false; end;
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
    || case when offer then '<p style="margin:0 0 8px;font-size:14px;line-height:1.5;color:#33423a">Tired of paying every month? Reply <b>autopay</b> and we’ll send you a secure link to pay automatically by UPI AutoPay, card or bank mandate. It’s free and you can cancel any time.</p>' else '' end
    || '<p style="margin:0;font-size:14px;line-height:1.5;color:#33423a">Questions? Reply to this email or WhatsApp us on 8510006470.</p>'
    || '</td></tr><tr><td style="padding:14px 24px;background:#f7f9f7;color:#6b7a70;font-size:12px;line-height:1.5">Rentilla · furniture and appliances on rent · <a href="https://rentilla.in" style="color:#1d7a45">rentilla.in</a><br>'
    || 'You are getting this because you rent from Rentilla (order ' || html_esc(o.code) || ').</td></tr></table></td></tr></table></body></html>';
  txt := 'Hi ' || first || ',' || chr(10) || chr(10) || head || chr(10) || chr(10)
    || 'Amount: ' || amount || chr(10) || 'Due date: ' || day_txt || chr(10) || 'Order: ' || o.code || chr(10) || 'Items: ' || coalesce(items, '') || chr(10) || chr(10)
    || 'Pay by UPI: ' || link || chr(10)
    || case when upi is not null then 'Or pay from any UPI app to ' || upi || ' (' || payee || ') with ' || o.code || ' in the note.' || chr(10) else '' end
    || chr(10) || 'Already paid? Thank you, please ignore this email.' || chr(10)
    || case when offer then 'Tired of paying every month? Reply "autopay" and we’ll send you a secure link to pay automatically. It’s free and you can cancel any time.' || chr(10) else '' end
    || 'Questions? Reply to this email or WhatsApp us on 8510006470.'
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
    select o.id, o.email, d.due, x.kind, ap.id as ap_id from public.orders o
      -- autopay customers (src/autopay.sql): the date that matters is Razorpay's next debit
      left join lateral (select a.id, a.status, (a.next_debit_at at time zone 'Asia/Kolkata')::date as next_on from public.autopay a
                          where a.order_id = o.id and a.status in ('authenticated', 'active', 'pending') order by a.created_at desc limit 1) ap on true
      cross join lateral (select case when ap.status is not null then coalesce(ap.next_on, o.paid_until) else o.paid_until end as due) d
      cross join lateral (select case
                                   when ap.status = 'pending' then null   -- a debit failed and Razorpay is retrying: no pay link, so nobody pays twice
                                   when ap.status is not null then case when d.due between today + 1 and today + 3 then 'ap_predebit' end
                                   when d.due between today - 1 and today then 'due'
                                   when d.due between today + 1 and today + 3 then 'before3' end as kind) x
     where o.status = 'Delivered' and x.kind is not null and o.email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'
       and not exists (select 1 from public.reminder_log l where l.order_id = o.id and l.kind = x.kind and l.due_date = d.due
                       and l.status in ('queued', 'sent', 'failed'))
     order by (x.kind = 'due') desc, d.due
     limit greatest(1, least(coalesce(p_limit, 8), 50))
  loop
    m := case when r.kind = 'ap_predebit' then public.autopay_email(r.id, 'ap_predebit', jsonb_build_object('ap', r.ap_id, 'due', r.due))
              else public.reminder_email(r.id, r.kind, false) end;
    req := public.resend_post(k, m, 'rentilla/' || r.kind || '/' || r.id || '/' || r.due);
    insert into public.reminder_log (order_id, kind, due_date, email, request_id, sent_by) values (r.id, r.kind, r.due, r.email, req, 'schedule')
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

-- ============ Rent autopay through Razorpay: UPI AutoPay, cards and bank mandates ============
-- How the pieces fit:
--  * The Razorpay keys live only in Supabase > Edge Functions > Secrets. They are never in this database or on the website.
--  * Edge Function razorpay-autopay: the team creates, refreshes or cancels a customer's autopay from the orders dashboard.
--    It checks the person is on the team, then calls Razorpay and the autopay_* functions below with the project's secret key.
--  * Edge Function razorpay-webhook: Razorpay reports every approval, debit, failure and cancellation. The function checks
--    Razorpay's signature, then autopay_webhook() handles each event once: it records the rent and emails the customer.
--  * One autopay = one Razorpay subscription for a fixed monthly amount, starting on the order's next due date (paid_until).
--    A rent change means cancelling and setting up again (UPI and bank mandates can't be edited).
-- What the customer is told (RBI e-mandate rules): the amount, monthly frequency, first and last debit and how to cancel;
-- their bank or UPI app notifies them at least 24 hours before every debit; they can skip or cancel any time; autopay is free.

-- rent collected by autopay: its own method, and Razorpay's payment id so one debit is never recorded twice
alter table public.order_payments drop constraint if exists order_payments_method_check;
alter table public.order_payments add constraint order_payments_method_check
  check (method in ('UPI', 'Cash', 'Bank transfer', 'Card', 'Cheque', 'Autopay', 'Other'));
alter table public.order_payments add column if not exists razorpay_payment_id text;
create unique index if not exists order_payments_razorpay on public.order_payments (razorpay_payment_id) where razorpay_payment_id is not null;

-- one row per mandate; an order gets a new one after a rent change or a cancellation
create table if not exists public.autopay (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.orders(id) on delete cascade,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  created_by text,
  mode text not null default 'live' check (mode in ('test', 'live')),          -- Razorpay test keys or live keys
  subscription_id text unique check (subscription_id ~ '^sub_[A-Za-z0-9]{6,40}$'),
  plan_id text,
  amount integer not null check (amount between 1 and 500000),                -- rupees debited every month
  total_count integer not null check (total_count between 1 and 120),         -- number of monthly debits approved
  first_debit date not null,
  last_debit date not null,
  link text check (link is null or link ~ '^https://'),                       -- Razorpay page where the customer approves it
  link_expires_at timestamptz,
  status text not null default 'created' check (status in ('created', 'authenticated', 'active', 'pending', 'halted', 'paused', 'cancelled', 'completed', 'expired')),
  status_at timestamptz,                                                      -- time of the Razorpay event (or check) behind the status
  method text,                                                                -- upi, card or emandate once approved
  next_debit_at timestamptz,
  paid_count integer not null default 0,
  last_paid_at timestamptz,
  last_failed_at timestamptz,
  ended_at timestamptz,
  end_reason text check (end_reason is null or char_length(end_reason) <= 300)
);
create index if not exists autopay_order_idx on public.autopay (order_id, created_at desc);
create unique index if not exists autopay_one_live on public.autopay (order_id)
  where status in ('created', 'authenticated', 'active', 'pending', 'halted', 'paused');
alter table public.autopay enable row level security;
drop policy if exists "team sees autopay" on public.autopay;
create policy "team sees autopay" on public.autopay for select to authenticated using (public.is_admin());
-- no insert/update policies: only the two Edge Functions change autopay, through the functions below

-- one Razorpay plan per monthly amount (and per mode), shared by every order with that rent
create table if not exists public.autopay_plans (
  mode text not null check (mode in ('test', 'live')),
  amount integer not null check (amount between 1 and 500000),
  plan_id text not null check (plan_id ~ '^plan_[A-Za-z0-9]{6,40}$'),
  created_at timestamptz not null default now(),
  primary key (mode, amount)
);
alter table public.autopay_plans enable row level security;

-- every webhook from Razorpay, so a repeated delivery is handled once (kept short: no card, UPI or bank details)
create table if not exists public.autopay_events (
  event_id text primary key,
  received_at timestamptz not null default now(),
  event text not null,
  subscription_id text,
  payment_id text,
  amount integer,
  status text,
  method text,
  error text,
  order_id uuid references public.orders(id) on delete set null,
  outcome text
);
create index if not exists autopay_events_recent on public.autopay_events (received_at desc);
alter table public.autopay_events enable row level security;
drop policy if exists "team sees autopay events" on public.autopay_events;
create policy "team sees autopay events" on public.autopay_events for select to authenticated using (public.is_admin());

-- ---------- emails: the same look as the rent reminders, from sales@rentilla.in ----------
create or replace function public.mail_wrap(p_body text, p_code text) returns text language plpgsql as $$
begin
  return '<!doctype html><html><body style="margin:0;padding:0;background:#f4f1ea">'
    || '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#f4f1ea;padding:24px 12px;font-family:Arial,Helvetica,sans-serif;color:#13201a"><tr><td align="center">'
    || '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px;background:#ffffff;border-radius:14px;overflow:hidden">'
    || '<tr><td style="background:#0d2518;padding:18px 24px;color:#ffffff;font-size:20px;font-weight:bold;letter-spacing:3px">RENTILLA</td></tr>'
    || '<tr><td style="padding:24px">' || p_body || '</td></tr>'
    || '<tr><td style="padding:14px 24px;background:#f7f9f7;color:#6b7a70;font-size:12px;line-height:1.5">Rentilla · furniture and appliances on rent · <a href="https://rentilla.in" style="color:#1d7a45">rentilla.in</a>'
    || ' · <a href="https://rentilla.in/autopay/" style="color:#1d7a45">How autopay works</a><br>'
    || 'You are getting this because you rent from Rentilla' || coalesce(' (order ' || public.html_esc(p_code) || ')', '') || '.</td></tr></table></td></tr></table></body></html>';
end $$;

-- blocks: [{"p": "...", "big": true}, {"rows": [["Amount", "₹2,300"], ...], "money": true}, {"btn": ["Set up autopay", "https://..."]}]
create or replace function public.mail_render(p_blocks jsonb, p_code text) returns jsonb language plpgsql as $$
declare b jsonb; r jsonb; rows_ jsonb; h text := ''; t text := ''; n integer; i integer; line text;
begin
  for b in select value from jsonb_array_elements(p_blocks) loop
    if b ? 'p' and b->>'p' is not null then
      h := h || '<p style="margin:0 0 14px;line-height:1.55;' || case when b ? 'big' then 'font-size:16px;color:#13201a' else 'font-size:14px;color:#33423a' end || '">'
            || public.html_esc(b->>'p') || '</p>';
      t := t || (b->>'p') || chr(10) || chr(10);
    elsif b ? 'rows' then
      select coalesce(jsonb_agg(x), '[]'::jsonb) into rows_ from jsonb_array_elements(b->'rows') x where x->>1 is not null and x->>1 <> '';
      n := jsonb_array_length(rows_); i := 0;
      if n > 0 then
        h := h || '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;font-size:15px;margin:2px 0 18px">';
        for r in select value from jsonb_array_elements(rows_) loop
          i := i + 1;
          line := case when i < n then ';border-bottom:1px solid #e6ebe7' else '' end;
          h := h || '<tr><td style="padding:9px 0;color:#5b6b61;vertical-align:top' || line || '">' || public.html_esc(r->>0) || '</td>'
                 || '<td align="right" style="padding:9px 0 9px 16px' || line
                 || case when i = 1 and b ? 'money' then ';font-size:19px;font-weight:bold;color:#1d7a45' else '' end || '">' || public.html_esc(r->>1) || '</td></tr>';
          t := t || (r->>0) || ': ' || (r->>1) || chr(10);
        end loop;
        h := h || '</table>'; t := t || chr(10);
      end if;
    elsif b ? 'btn' and b->'btn'->>1 is not null then
      h := h || '<p style="margin:4px 0 22px"><a href="' || public.html_esc(b->'btn'->>1) || '" style="display:inline-block;background:#1d7a45;color:#ffffff;text-decoration:none;font-weight:bold;padding:14px 24px;border-radius:10px;font-size:16px">'
             || public.html_esc(b->'btn'->>0) || '</a></p>';
      t := t || (b->'btn'->>0) || ': ' || (b->'btn'->>1) || chr(10) || chr(10);
    end if;
  end loop;
  return jsonb_build_object('html', public.mail_wrap(h, p_code), 'text', t || 'Team Rentilla · rentilla.in');
end $$;

create or replace function public.autopay_method_label(m text) returns text language sql immutable as $$
  select case lower(coalesce(m, ''))
    when 'upi' then 'UPI AutoPay' when 'card' then 'Card' when 'emandate' then 'Bank account (e-mandate)' when 'nach' then 'Bank account (NACH)'
    else 'UPI AutoPay, card or bank account' end;
$$;

-- what happened to an email, in words the team reads in the order's Autopay panel
create or replace function public.autopay_mailed(s text) returns text language sql immutable as $$
  select case s when 'queued' then 'customer emailed' when 'already sent' then 'email already sent' else 'not emailed: ' || coalesce(s, 'unknown') end;
$$;

-- the email for one autopay moment. p_data: {"ap": autopay id, plus what the moment needs (amount, payment, dates, error)}
create or replace function public.autopay_email(p_order uuid, p_kind text, p_data jsonb default '{}')
returns jsonb language plpgsql security definer set search_path = public as $$
declare o public.orders; a public.autopay; first text; amount text; d0 text; d1 text; via text; items text; track text; subj text; to_ text;
        blocks jsonb; m jsonb; rent integer; ended boolean; fmt text := 'FMDy, FMDD FMMon YYYY'; amt integer; due date;
begin
  select * into o from public.orders where id = p_order;
  if not found then raise exception 'Order not found'; end if;
  if p_data ? 'ap' then select * into a from public.autopay where id = (p_data->>'ap')::uuid; end if;
  if a.id is null then select * into a from public.autopay where order_id = o.id order by created_at desc limit 1; end if;
  if a.id is null then raise exception 'This order has no autopay'; end if;
  if o.track_id is null then update public.orders set track_id = gen_random_uuid() where id = o.id returning track_id into o.track_id; end if;
  select coalesce((select final_rent from public.order_discounts where order_id = o.id), o.monthly_rent) into rent;
  first := initcap(split_part(trim(o.name), ' ', 1));
  amt := coalesce((p_data->>'amount')::integer, a.amount);
  amount := public.inr(amt);
  d0 := to_char(a.first_debit, fmt);
  d1 := to_char(a.last_debit, 'FMDD FMMon YYYY');
  via := public.autopay_method_label(coalesce(p_data->>'method', a.method));
  items := (select string_agg((i ->> 'qty') || ' × ' || (i ->> 'name'), ', ') from jsonb_array_elements(o.items) i);
  track := 'https://rentilla.in/track/?t=' || o.track_id;
  ended := o.status in ('Returned', 'Cancelled');
  to_ := o.email;
  due := coalesce((p_data->>'due')::date, o.paid_until);

  if p_kind in ('ap_invite', 'ap_nudge') then
    subj := case when p_kind = 'ap_invite' then 'Set up autopay for your Rentilla rent (' || amount || ' a month)'
                 else 'Reminder: set up autopay for your Rentilla rent' end;
    blocks := jsonb_build_array(
      jsonb_build_object('p', 'Hi ' || first || ',', 'big', true),
      jsonb_build_object('p', case when p_kind = 'ap_invite'
        then 'You can now pay your Rentilla rent automatically every month. Approve it once and you won’t need to remember a due date again.'
        else 'A quick reminder to approve autopay for your monthly rent. It takes about a minute.' end, 'big', true),
      jsonb_build_object('money', true, 'rows', jsonb_build_array(
        jsonb_build_array('Amount', amount || ' a month (fixed)'),
        jsonb_build_array('Paid to', 'Rentilla'),
        jsonb_build_array('For', 'Monthly rent, order ' || o.code),
        jsonb_build_array('First debit', d0),
        jsonb_build_array('Then', 'Every month on about the same date'),
        jsonb_build_array('Last debit', d1 || ' (' || a.total_count || ' debits), unless you cancel earlier'),
        jsonb_build_array('Approve by', to_char(a.link_expires_at at time zone 'Asia/Kolkata', 'FMDD FMMon, FMHH12:MI am')))),
      jsonb_build_object('btn', jsonb_build_array('Set up autopay', a.link)),
      jsonb_build_object('p', 'The link opens Razorpay, our payment partner. Approve with your UPI app and PIN, a debit or credit card, or net banking. Razorpay may check your account with ₹5, which is refunded automatically.'),
      jsonb_build_object('p', 'Before every debit, your bank or UPI app tells you the amount and date at least 24 hours ahead. You can skip a debit or cancel autopay any time from your UPI app or bank, or by writing to us.'),
      jsonb_build_object('p', 'Autopay is free and optional: there is no extra charge, and you can keep paying by UPI each month instead.'),
      jsonb_build_object('p', 'Questions? Reply to this email or WhatsApp us on 8510006470.'));

  elsif p_kind = 'ap_on' then
    subj := 'Autopay is on for your Rentilla rent';
    blocks := jsonb_build_array(
      jsonb_build_object('p', 'Hi ' || first || ',', 'big', true),
      jsonb_build_object('p', 'Thank you! Your autopay is set up. Your rent will now be collected automatically every month.', 'big', true),
      jsonb_build_object('money', true, 'rows', jsonb_build_array(
        jsonb_build_array('Amount', amount || ' a month'),
        jsonb_build_array('First debit', d0),
        jsonb_build_array('Paid through', via),
        jsonb_build_array('Valid until', d1 || ' (' || a.total_count || ' debits)'),
        jsonb_build_array('Order', o.code))),
      jsonb_build_object('p', 'Please keep enough balance in your account before each debit. Your bank or UPI app will notify you at least 24 hours before every debit, and we’ll email you a receipt after it.'),
      jsonb_build_object('p', 'To skip a month or stop autopay, use the Autopay or Mandates section of your UPI app, or your bank. Or simply write to us and we’ll cancel it the same day. We also cancel it ourselves when your rental ends.'),
      jsonb_build_object('p', 'Questions? Reply to this email or WhatsApp us on 8510006470.'));

  elsif p_kind = 'ap_predebit' then
    subj := amount || ' will be auto-debited on ' || to_char(due, 'FMDy, FMDD FMMon') || ' for your Rentilla rent';
    blocks := jsonb_build_array(
      jsonb_build_object('p', 'Hi ' || first || ',', 'big', true),
      jsonb_build_object('p', 'This is an advance notice: your monthly rent will be collected automatically. You don’t need to do anything.', 'big', true),
      jsonb_build_object('money', true, 'rows', jsonb_build_array(
        jsonb_build_array('Amount', amount),
        jsonb_build_array('Debit date', to_char(due, fmt)),
        jsonb_build_array('Paid through', via),
        jsonb_build_array('Order', o.code),
        jsonb_build_array('Items', items))),
      jsonb_build_object('p', 'Please keep ' || amount || ' in your account. Your bank or UPI app will also send its own notice at least 24 hours before the debit.'),
      jsonb_build_object('p', 'Want to skip this month or stop autopay? Do it in your UPI app or bank, or reply to this email at least a day before the debit.'),
      jsonb_build_object('p', 'Questions? Reply to this email or WhatsApp us on 8510006470.'));

  elsif p_kind = 'ap_receipt' then
    subj := 'Payment received: ' || amount || ' rent for ' || o.code;
    blocks := jsonb_build_array(
      jsonb_build_object('p', 'Hi ' || first || ',', 'big', true),
      jsonb_build_object('p', 'We’ve received your rent by autopay. Thank you!', 'big', true),
      jsonb_build_object('money', true, 'rows', jsonb_build_array(
        jsonb_build_array('Amount paid', amount),
        jsonb_build_array('Paid on', to_char((p_data->>'paid_on')::date, fmt)),
        jsonb_build_array('Rent paid until', to_char((p_data->>'paid_until')::date, fmt)),
        jsonb_build_array('Paid through', via),
        jsonb_build_array('Payment reference', p_data->>'payment'),
        jsonb_build_array('Order', o.code))),
      jsonb_build_object('p', 'Keep this email as your payment receipt. Need an invoice for it? Just reply to this email.'),
      jsonb_build_object('p', 'Something wrong with this debit? Reply to this email or write to complaints@rentilla.in and we’ll sort it out. If you didn’t approve it, also tell your bank.'));

  elsif p_kind = 'ap_failed' then
    subj := 'Your Rentilla rent auto-debit didn’t go through';
    blocks := jsonb_build_array(
      jsonb_build_object('p', 'Hi ' || first || ',', 'big', true),
      jsonb_build_object('p', 'We tried to collect your rent of ' || amount || ' by autopay, but the payment didn’t go through.', 'big', true),
      jsonb_build_object('rows', jsonb_build_array(
        jsonb_build_array('Amount', amount),
        jsonb_build_array('Reason given by the bank', nullif(left(coalesce(p_data->>'error', ''), 120), '')),
        jsonb_build_array('Order', o.code))),
      jsonb_build_object('p', 'Nothing to worry about: Razorpay will try again automatically over the next 3 days. Please keep ' || amount || ' in your account.'),
      jsonb_build_object('p', 'To avoid paying twice, please don’t pay separately while we retry. If you’d rather pay another way, WhatsApp us on 8510006470 first so we can make sure you pay only once.'));

  elsif p_kind = 'ap_halted' then
    subj := 'Action needed: please pay your Rentilla rent of ' || amount;
    blocks := jsonb_build_array(
      jsonb_build_object('p', 'Hi ' || first || ',', 'big', true),
      jsonb_build_object('p', 'We couldn’t collect your rent automatically after several tries, so autopay has stopped for now.', 'big', true),
      jsonb_build_object('money', true, 'rows', jsonb_build_array(
        jsonb_build_array('Amount due', public.inr(rent)),
        jsonb_build_array('Was due on', to_char(due, fmt)),
        jsonb_build_array('Order', o.code))),
      jsonb_build_object('btn', jsonb_build_array('Pay ' || public.inr(rent) || ' by UPI', track || '#pay')),
      jsonb_build_object('p', 'Once you’ve paid, we’ll help you restart autopay. If your bank account or UPI ID has changed, reply to this email and we’ll send a new autopay link.'),
      jsonb_build_object('p', 'Questions? Reply to this email or WhatsApp us on 8510006470.'));

  elsif p_kind = 'ap_cancelled' then
    subj := 'Autopay for your Rentilla rent has been cancelled';
    blocks := jsonb_build_array(
      jsonb_build_object('p', 'Hi ' || first || ',', 'big', true),
      jsonb_build_object('p', 'Autopay for order ' || o.code || ' has been cancelled. No more automatic debits will be made for it.', 'big', true),
      jsonb_build_object('rows', jsonb_build_array(
        jsonb_build_array('Cancelled on', to_char(coalesce(a.ended_at, now()) at time zone 'Asia/Kolkata', fmt)),
        jsonb_build_array('Debits made', a.paid_count::text),
        jsonb_build_array('Order', o.code))),
      jsonb_build_object('p', case when ended then 'Thank you for renting with Rentilla.'
        else 'Your rent continues as usual: we’ll remind you before each due date and you can pay by UPI. Want autopay again? Reply and we’ll send a new link.' end),
      jsonb_build_object('p', 'Didn’t ask for this? Reply to this email or WhatsApp us on 8510006470.'));

  elsif p_kind = 'ap_ended' then
    subj := 'Your Rentilla autopay has finished';
    blocks := jsonb_build_array(
      jsonb_build_object('p', 'Hi ' || first || ',', 'big', true),
      jsonb_build_object('p', 'Your autopay has completed all ' || a.total_count || ' monthly debits you approved.', 'big', true),
      jsonb_build_object('p', case when ended then 'Thank you for renting with Rentilla.'
        else 'Still renting? We’ll send you a new autopay link, or you can pay by UPI each month. Reply to this email if you have any questions.' end));

  elsif p_kind = 'ap_alert' then   -- to the founder, not the customer
    to_ := 'founder@rentilla.in';
    subj := case when p_data->>'reason' = 'refund' then 'Refund needed: autopay took ' || amount || ' from ' || o.code || ' after the rental ended'
                 else 'Autopay still on for ' || o.code || ' (' || o.status || ')' end;
    blocks := jsonb_build_array(
      jsonb_build_object('p', case when p_data->>'reason' = 'refund'
        then 'Razorpay collected ' || amount || ' (payment ' || coalesce(p_data->>'payment', '') || ') from ' || o.name || ', but order ' || o.code || ' is marked ' || o.status || '.'
        else 'Order ' || o.code || ' (' || o.name || ') is marked ' || o.status || ', but its autopay is still ' || a.status || ' in Razorpay.' end, 'big', true),
      jsonb_build_object('p', case when p_data->>'reason' = 'refund'
        then 'Refund it in the Razorpay Dashboard (Transactions → Payments → open the payment → Refund), then cancel the autopay in the orders dashboard if it is still on.'
        else 'Open the order in the dashboard and press Autopay → Cancel autopay, so the customer isn’t charged again.' end));
  else
    raise exception 'Unknown autopay email: %', p_kind;
  end if;

  m := public.mail_render(blocks, o.code);
  return jsonb_build_object('to', to_, 'subject', subj, 'html', m->>'html', 'text', m->>'text');
end $$;

-- hand one autopay email to Resend, at most once per moment (p_ref), and log it with the reminders
create or replace function public.autopay_send(p_order uuid, p_kind text, p_data jsonb default '{}', p_ref text default null)
returns text language plpgsql security definer set search_path = public as $$
declare k text; m jsonb; req bigint;
begin
  if p_ref is not null and exists (select 1 from public.reminder_log where kind = p_kind and ref = p_ref) then return 'already sent'; end if;
  select decrypted_secret into k from vault.decrypted_secrets where name = 'resend_api_key';
  if k is null then return 'no email key saved'; end if;
  m := public.autopay_email(p_order, p_kind, p_data);
  if coalesce(m->>'to', '') !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' then return 'no email address on the order'; end if;
  req := public.resend_post(k, m, 'rentilla/' || p_kind || '/' || coalesce(p_ref, gen_random_uuid()::text));
  insert into public.reminder_log (order_id, kind, due_date, email, request_id, sent_by, ref, meta)
  values (p_order, p_kind, null, m->>'to', req, coalesce(p_data->>'by', 'autopay'), p_ref, p_data)
  on conflict (kind, ref) where ref is not null do nothing;
  return 'queued';
end $$;

-- ---------- recording a debit (used by the webhook and by "Refresh from Razorpay") ----------
create or replace function public.autopay_charge(p_ap uuid, p_payment text, p_amount integer, p_paid timestamptz, p_method text, p_by text)
returns jsonb language plpgsql security definer set search_path = public as $$
declare a public.autopay; o public.orders; d date; pid uuid; pu date; full_ boolean; ended boolean; note_ text;
begin
  if coalesce(p_payment, '') !~ '^pay_[A-Za-z0-9]{6,40}$' then raise exception 'Not a Razorpay payment id'; end if;
  if coalesce(p_amount, 0) < 1 then raise exception 'No amount'; end if;
  select * into a from public.autopay where id = p_ap;
  if not found then raise exception 'Autopay not found'; end if;
  select * into o from public.orders where id = a.order_id for update;
  d := (coalesce(p_paid, now()) at time zone 'Asia/Kolkata')::date;
  ended := o.status in ('Returned', 'Cancelled');
  full_ := p_amount >= a.amount and not ended;      -- one month of rent; anything else is kept but doesn't move the date
  note_ := 'Razorpay ' || p_payment || coalesce(' · ' || nullif(p_method, ''), '') || case when a.mode = 'test' then ' · TEST MODE' else '' end
        || case when ended then ' · taken after the rental ended: refund it' when not full_ then ' · less than the monthly rent' else '' end;
  insert into public.order_payments (order_id, paid_on, amount, months, kind, method, note, recorded_by, razorpay_payment_id)
  values (o.id, d, least(p_amount, 1000000), case when full_ then 1 else 0 end, case when full_ then 'rent' else 'other' end, 'Autopay',
          left(note_, 300), coalesce(p_by, 'razorpay'), p_payment)
  on conflict (razorpay_payment_id) where razorpay_payment_id is not null do nothing
  returning id into pid;
  if pid is null then return jsonb_build_object('new', false); end if;
  pu := o.paid_until;
  if full_ then
    pu := (coalesce(o.paid_until, o.rent_start, d) + make_interval(months => 1))::date;
    update public.orders set paid_until = pu, rent_start = coalesce(rent_start, d), updated_at = now() where id = o.id;
  end if;
  update public.autopay set last_paid_at = greatest(coalesce(last_paid_at, p_paid), p_paid), updated_at = now() where id = a.id;
  return jsonb_build_object('new', true, 'paid_on', d, 'paid_until', pu, 'ended', ended, 'full', full_);
end $$;

-- ---------- called by the razorpay-autopay Edge Function (after it has checked the person is on the team) ----------
-- what the function needs before asking Razorpay for a new autopay link. The amount is the order's rent, never typed in.
create or replace function public.autopay_prepare(p_code text, p_count integer, p_mode text)
returns json language plpgsql security definer set search_path = public as $$
declare o public.orders; a public.autopay; rent integer; first date; today date := public.ist_today();
begin
  if p_mode not in ('test', 'live') then raise exception 'Unknown Razorpay mode'; end if;
  select * into o from public.orders where code = upper(trim(coalesce(p_code, '')));
  if not found then raise exception 'Order not found'; end if;
  if o.status <> 'Delivered' then raise exception 'Autopay is set up after delivery, once the first payment is recorded'; end if;
  if o.paid_until is null then raise exception 'Record the first payment (first month’s rent + deposit) before setting up autopay'; end if;
  select * into a from public.autopay where order_id = o.id and status in ('created', 'authenticated', 'active', 'pending', 'halted', 'paused') limit 1;
  if found then raise exception 'This order already has autopay (%). Cancel it first to set up a new one.', a.status; end if;
  first := o.paid_until;
  if first < today + 2 then
    raise exception 'The next rent is due on %, too soon for autopay (the bank needs notice). Collect this month by UPI, record it, then set up autopay.', to_char(first, 'FMDD FMMon'); end if;
  if first > today + 366 then raise exception 'The next rent is more than a year away'; end if;
  if coalesce(p_count, 0) not between 1 and 60 then raise exception 'Choose 1 to 60 monthly debits'; end if;
  select coalesce((select final_rent from public.order_discounts where order_id = o.id), o.monthly_rent) into rent;
  if coalesce(rent, 0) < 1 then raise exception 'This order has no monthly rent'; end if;
  return json_build_object('order_id', o.id, 'code', o.code, 'amount', rent, 'first_debit', first,
    'last_debit', (first + make_interval(months => p_count - 1))::date, 'count', p_count,
    'plan_id', (select plan_id from public.autopay_plans where mode = p_mode and amount = rent));
end $$;

-- save the new autopay and email the customer the link
create or replace function public.autopay_created(p_order uuid, p_mode text, p_plan text, p_amount integer, p_count integer, p_first date, p_sub jsonb, p_by text)
returns json language plpgsql security definer set search_path = public as $$
declare a public.autopay; s text;
begin
  if coalesce(p_sub->>'short_url', '') !~ '^https://' then raise exception 'Razorpay sent no link'; end if;
  insert into public.autopay_plans (mode, amount, plan_id) values (p_mode, p_amount, p_plan) on conflict (mode, amount) do nothing;
  insert into public.autopay (order_id, created_by, mode, subscription_id, plan_id, amount, total_count, first_debit, last_debit, link, link_expires_at,
                              status, status_at, next_debit_at)
  values (p_order, lower(p_by), p_mode, p_sub->>'id', p_plan, p_amount, p_count, p_first, (p_first + make_interval(months => p_count - 1))::date,
          p_sub->>'short_url', to_timestamp(nullif(p_sub->>'expire_by', '')::bigint), 'created', null, to_timestamp(nullif(p_sub->>'charge_at', '')::bigint))
  returning * into a;
  s := public.autopay_send(p_order, 'ap_invite', jsonb_build_object('ap', a.id, 'by', lower(p_by)), null);
  return json_build_object('ok', true, 'autopay', row_to_json(a), 'email', s);
end $$;

-- the order's current autopay (for cancel and refresh)
create or replace function public.autopay_get(p_code text) returns json language plpgsql security definer set search_path = public as $$
declare a public.autopay;
begin
  select ap.* into a from public.autopay ap join public.orders o on o.id = ap.order_id
   where o.code = upper(trim(coalesce(p_code, ''))) and ap.status in ('created', 'authenticated', 'active', 'pending', 'halted', 'paused')
   order by ap.created_at desc limit 1;
  if not found then raise exception 'This order has no autopay to change'; end if;
  return row_to_json(a);
end $$;

-- bring an autopay up to date with what Razorpay says now; p_paid: debits Razorpay reports, recorded if they are missing
create or replace function public.autopay_sync(p_id uuid, p_sub jsonb, p_paid jsonb default '[]', p_reason text default null, p_by text default null)
returns json language plpgsql security definer set search_path = public as $$
declare a public.autopay; st text := p_sub->>'status'; x jsonb; r jsonb; added integer := 0; was text;
begin
  select * into a from public.autopay where id = p_id for update;
  if not found then raise exception 'Autopay not found'; end if;
  was := a.status;
  if st not in ('created', 'authenticated', 'active', 'pending', 'halted', 'paused', 'cancelled', 'completed', 'expired') then st := a.status; end if;
  update public.autopay set status = st, status_at = now(), updated_at = now(),
    method = coalesce(nullif(p_sub->>'payment_method', ''), method),
    next_debit_at = case when st in ('cancelled', 'completed', 'expired') then null else coalesce(to_timestamp(nullif(p_sub->>'charge_at', '')::bigint), next_debit_at) end,
    paid_count = greatest(paid_count, coalesce(nullif(p_sub->>'paid_count', '')::integer, 0)),
    ended_at = case when st in ('cancelled', 'completed', 'expired') then coalesce(ended_at, now()) end,
    end_reason = case when st in ('cancelled', 'completed', 'expired') then coalesce(end_reason, left(p_reason, 300), initcap(st)) end
  where id = a.id returning * into a;
  for x in select value from jsonb_array_elements(coalesce(p_paid, '[]'::jsonb)) loop
    if round(coalesce((x->>'amount')::numeric, 0) / 100) > 5 then
      r := public.autopay_charge(a.id, x->>'id', round((x->>'amount')::numeric / 100)::integer, to_timestamp(nullif(x->>'paid_at', '')::bigint), x->>'method', coalesce(lower(p_by), 'razorpay'));
      if (r->>'new')::boolean then added := added + 1; end if;
    end if;
  end loop;
  if st = 'cancelled' and was <> 'cancelled' then
    perform public.autopay_send(a.order_id, 'ap_cancelled', jsonb_build_object('ap', a.id), 'ap_cancelled:' || a.subscription_id);
  end if;
  return json_build_object('ok', true, 'autopay', row_to_json(a), 'recorded', added);
end $$;

-- ---------- called by the razorpay-webhook Edge Function, once its signature check has passed ----------
-- p: {"event_id", "event", "created_at", "sub": {id, status, payment_method, charge_at, paid_count}, "pay": {id, amount (paise), method, created_at, error_description}}
create or replace function public.autopay_webhook(p jsonb) returns json language plpgsql security definer set search_path = public as $$
declare ev text := p->>'event'; s jsonb := coalesce(p->'sub', '{}'::jsonb); y jsonb := p->'pay'; eid text := left(p->>'event_id', 120);
        a public.autopay; o public.orders; at_ timestamptz; r jsonb; outcome_ text := 'noted'; st text; amt integer; ref_due text;
begin
  if coalesce(eid, '') = '' or coalesce(ev, '') = '' then raise exception 'Event id and name are required'; end if;
  insert into public.autopay_events (event_id, event, subscription_id, payment_id, amount, status, method, error)
  values (eid, left(ev, 60), left(s->>'id', 60), left(y->>'id', 60), round(nullif(y->>'amount', '')::numeric / 100)::integer,
          left(coalesce(s->>'status', y->>'status'), 30), left(coalesce(y->>'method', s->>'payment_method'), 30), left(y->>'error_description', 300))
  on conflict (event_id) do nothing;
  if not found then return json_build_object('ok', true, 'outcome', 'already handled'); end if;
  select * into a from public.autopay where subscription_id = s->>'id' for update;
  if not found then
    update public.autopay_events set outcome = 'not a Rentilla autopay' where event_id = eid;
    return json_build_object('ok', true, 'outcome', 'not a Rentilla autopay');
  end if;
  select * into o from public.orders where id = a.order_id;
  update public.autopay_events set order_id = a.order_id where event_id = eid;
  at_ := to_timestamp(coalesce(nullif(p->>'created_at', '')::bigint, extract(epoch from now())::bigint));
  st := s->>'status';
  -- take Razorpay's status unless the mandate has already ended here or this event is older than the last one
  if a.status not in ('cancelled', 'completed', 'expired') and (a.status_at is null or at_ >= a.status_at)
     and st in ('created', 'authenticated', 'active', 'pending', 'halted', 'paused', 'cancelled', 'completed', 'expired') then
    update public.autopay set status = st, status_at = at_, updated_at = now(),
      next_debit_at = case when st in ('cancelled', 'completed', 'expired') then null else coalesce(to_timestamp(nullif(s->>'charge_at', '')::bigint), next_debit_at) end,
      ended_at = case when st in ('cancelled', 'completed', 'expired') then coalesce(ended_at, at_) end,
      end_reason = case when st = 'cancelled' then coalesce(end_reason, 'Cancelled') when st = 'completed' then 'All debits done' when st = 'expired' then coalesce(end_reason, 'Link not used in time') end
    where id = a.id;
  end if;
  update public.autopay set method = coalesce(nullif(s->>'payment_method', ''), method),
    paid_count = greatest(paid_count, coalesce(nullif(s->>'paid_count', '')::integer, 0)), updated_at = now()
  where id = a.id returning * into a;
  ref_due := coalesce(o.paid_until::text, '');

  if ev = 'subscription.authenticated' then
    outcome_ := public.autopay_mailed(public.autopay_send(a.order_id, 'ap_on', jsonb_build_object('ap', a.id), 'ap_on:' || a.subscription_id));
  elsif ev = 'subscription.charged' then
    amt := round(coalesce(nullif(y->>'amount', '')::numeric, 0) / 100)::integer;
    if y is null or coalesce(y->>'id', '') = '' then outcome_ := 'no payment in the event';
    elsif amt <= 5 then outcome_ := 'approval check (refunded by Razorpay)';
    else
      r := public.autopay_charge(a.id, y->>'id', amt, to_timestamp(coalesce(nullif(y->>'created_at', '')::bigint, extract(epoch from now())::bigint)), y->>'method', 'razorpay');
      if not (r->>'new')::boolean then outcome_ := 'payment already recorded';
      else
        outcome_ := case when (r->>'ended')::boolean then 'taken after the rental ended: refund needed' when (r->>'full')::boolean then 'rent recorded' else 'less than the rent: recorded without moving the date' end
          || ' · ' || public.autopay_mailed(public.autopay_send(a.order_id, 'ap_receipt', jsonb_build_object('ap', a.id, 'amount', amt, 'payment', y->>'id', 'method', y->>'method',
          'paid_on', r->>'paid_on', 'paid_until', r->>'paid_until'), 'ap_receipt:' || (y->>'id')));
        if (r->>'ended')::boolean then
          perform public.autopay_send(a.order_id, 'ap_alert', jsonb_build_object('ap', a.id, 'amount', amt, 'payment', y->>'id', 'reason', 'refund'), 'ap_alert:' || (y->>'id'));
        end if;
      end if;
    end if;
  elsif ev = 'subscription.pending' then
    update public.autopay set last_failed_at = now() where id = a.id;
    outcome_ := 'Razorpay will retry · ' || public.autopay_mailed(public.autopay_send(a.order_id, 'ap_failed', jsonb_build_object('ap', a.id, 'error', y->>'error_description'),
      'ap_failed:' || a.subscription_id || ':' || ref_due));
  elsif ev = 'subscription.halted' then
    update public.autopay set last_failed_at = now() where id = a.id;
    outcome_ := 'collect by UPI · ' || public.autopay_mailed(public.autopay_send(a.order_id, 'ap_halted', jsonb_build_object('ap', a.id), 'ap_halted:' || a.subscription_id || ':' || ref_due));
  elsif ev = 'subscription.cancelled' then
    outcome_ := public.autopay_mailed(public.autopay_send(a.order_id, 'ap_cancelled', jsonb_build_object('ap', a.id), 'ap_cancelled:' || a.subscription_id));
  elsif ev = 'subscription.completed' then
    outcome_ := public.autopay_mailed(public.autopay_send(a.order_id, 'ap_ended', jsonb_build_object('ap', a.id), 'ap_ended:' || a.subscription_id));
  elsif ev in ('subscription.activated', 'subscription.paused', 'subscription.resumed', 'subscription.updated') then
    outcome_ := 'now ' || a.status;
  end if;
  update public.autopay_events set outcome = left(outcome_, 200) where event_id = eid;
  return json_build_object('ok', true, 'outcome', outcome_);
end $$;

-- ---------- every 30 minutes, 8:30 am to 9 pm India time ----------
-- unused links expire, one reminder 2 days after the link, emails Resend couldn't take are tried again,
-- and the founder hears about any autopay still on for a returned or cancelled order
create or replace function public.autopay_tick() returns json language plpgsql security definer set search_path = public as $$
declare r record; n integer := 0; k text; m jsonb; req bigint;
begin
  update public.autopay set status = 'expired', status_at = now(), updated_at = now(), ended_at = now(), end_reason = 'Link not used in time', next_debit_at = null
   where status = 'created' and link_expires_at < now();
  for r in select a.id, a.order_id from public.autopay a
            where a.status = 'created' and a.created_at < now() - interval '2 days' and a.link_expires_at > now() + interval '12 hours'
              and not exists (select 1 from public.reminder_log l where l.kind = 'ap_nudge' and l.ref = 'ap_nudge:' || a.id) loop
    if public.autopay_send(r.order_id, 'ap_nudge', jsonb_build_object('ap', r.id), 'ap_nudge:' || r.id) = 'queued' then n := n + 1; end if;
  end loop;
  for r in select a.id, a.order_id from public.autopay a join public.orders o on o.id = a.order_id
            where o.status in ('Returned', 'Cancelled') and a.status in ('authenticated', 'active', 'pending', 'halted', 'paused')
              and a.updated_at < now() - interval '1 hour'
              and not exists (select 1 from public.reminder_log l where l.kind = 'ap_alert' and l.ref = 'ap_alert:still_on:' || a.id) loop
    if public.autopay_send(r.order_id, 'ap_alert', jsonb_build_object('ap', r.id, 'reason', 'still_on'), 'ap_alert:still_on:' || r.id) = 'queued' then n := n + 1; end if;
  end loop;
  select decrypted_secret into k from vault.decrypted_secrets where name = 'resend_api_key';
  if k is not null then
    for r in select * from public.reminder_log where status = 'retry' and kind like 'ap\_%' and kind <> 'ap_predebit' and attempts < 3 order by created_at limit 8 loop
      m := public.autopay_email(r.order_id, r.kind, coalesce(r.meta, '{}'::jsonb));
      req := public.resend_post(k, m, 'rentilla/' || r.kind || '/' || coalesce(r.ref, r.id::text) || '/' || (r.attempts + 1));
      update public.reminder_log set request_id = req, attempts = attempts + 1, status = 'queued', created_at = now(), http_status = null, error = null where id = r.id;
      n := n + 1;
    end loop;
  end if;
  return json_build_object('ok', true, 'emails', n);
end $$;

-- team: email the autopay link to the customer again (from the order's Autopay panel)
create or replace function public.autopay_resend_invite(p_id uuid) returns json language plpgsql security definer set search_path = public as $$
declare a public.autopay; s text;
begin
  if not public.is_admin() then raise exception 'Only the Rentilla team can do this'; end if;
  select * into a from public.autopay where id = p_id;
  if not found then raise exception 'Autopay not found'; end if;
  if a.status <> 'created' or a.link_expires_at < now() then raise exception 'This link can’t be used any more: create a new one'; end if;
  if (select count(*) from public.reminder_log where order_id = a.order_id and kind = 'ap_invite' and created_at > now() - interval '1 hour') >= 3 then
    raise exception 'The link was emailed 3 times in the last hour: please try later'; end if;
  s := public.autopay_send(a.order_id, 'ap_invite', jsonb_build_object('ap', a.id, 'by', lower(auth.jwt() ->> 'email')), null);
  if s <> 'queued' then raise exception 'Not sent: %', s; end if;
  return json_build_object('ok', true);
end $$;

-- who may run what: the website never can; the Edge Functions use the secret key (service_role); the team only resends links
revoke execute on function public.mail_wrap(text, text) from public, anon, authenticated;
revoke execute on function public.mail_render(jsonb, text) from public, anon, authenticated;
revoke execute on function public.autopay_email(uuid, text, jsonb) from public, anon, authenticated;
revoke execute on function public.autopay_send(uuid, text, jsonb, text) from public, anon, authenticated;
revoke execute on function public.autopay_charge(uuid, text, integer, timestamptz, text, text) from public, anon, authenticated;
revoke execute on function public.autopay_prepare(text, integer, text) from public, anon, authenticated;
revoke execute on function public.autopay_created(uuid, text, text, integer, integer, date, jsonb, text) from public, anon, authenticated;
revoke execute on function public.autopay_get(text) from public, anon, authenticated;
revoke execute on function public.autopay_sync(uuid, jsonb, jsonb, text, text) from public, anon, authenticated;
revoke execute on function public.autopay_webhook(jsonb) from public, anon, authenticated;
revoke execute on function public.autopay_tick() from public, anon, authenticated;
grant execute on function public.autopay_prepare(text, integer, text) to service_role;
grant execute on function public.autopay_created(uuid, text, text, integer, integer, date, jsonb, text) to service_role;
grant execute on function public.autopay_get(text) to service_role;
grant execute on function public.autopay_sync(uuid, jsonb, jsonb, text, text) to service_role;
grant execute on function public.autopay_webhook(jsonb) to service_role;
revoke execute on function public.autopay_resend_invite(uuid) from public, anon;
grant execute on function public.autopay_resend_invite(uuid) to authenticated;

do $$ begin
  perform cron.schedule('rentilla-autopay', '*/30 3-15 * * *', 'select public.autopay_tick()');
exception when others then raise notice 'Autopay upkeep not scheduled yet: turn on pg_cron, then run this file again (%)', sqlerrm; end $$;
-- ======================================================================================================
-- Customer profile page (rentilla.in/profile/)
-- Customers log in with their mobile number and a 6-digit code sent on WhatsApp, then fill in their details,
-- upload their documents, pin their home on the map, ask for a lower deposit or a discount (the founder
-- approves it in the dashboard) and start rent autopay. A customer login reads and changes only that
-- customer's own records, and only through the my_* functions below: no table is readable by a customer.
-- Login codes: Supabase phone login + two auth hooks (Supabase > Authentication > Hooks):
--   "Send SMS"            -> public.hook_send_sms: sends the code on WhatsApp through Meta's Cloud API
--   "Before User Created" -> public.hook_before_user_created: new logins only for Indian mobile numbers
-- The WhatsApp token is kept in Supabase Vault, saved from the dashboard by the founder.
-- ======================================================================================================

-- ---------- the logged-in customer's mobile number (10 digits), or null for the team and visitors ----------
create or replace function public.my_phone() returns text language sql stable security definer set search_path = '' as $$
  select right(u.phone, 10) from auth.users u
  where u.id = auth.uid() and u.phone ~ '^91[6-9][0-9]{9}$' and u.phone_confirmed_at is not null
$$;
revoke execute on function public.my_phone() from public, anon;
grant execute on function public.my_phone() to authenticated;

-- 10-digit Indian mobile from whatever was typed (+91, spaces, a leading 0); null if empty, 'bad' if not a mobile
create or replace function public.mobile10(t text) returns text language sql immutable set search_path = '' as $$
  select case when d = '' then null when d ~ '^(91|0)?[6-9][0-9]{9}$' then right(d, 10) else 'bad' end
  from (select regexp_replace(coalesce(t, ''), '[^0-9]', '', 'g') as d) x
$$;

-- ---------- the customer's details (one row per mobile number) ----------
create table if not exists public.customer_profiles (
  phone text primary key check (phone ~ '^[6-9][0-9]{9}$'),
  name text check (name is null or char_length(name) between 2 and 100),
  email text check (email is null or char_length(email) <= 200),
  alt_phone text check (alt_phone is null or alt_phone ~ '^[6-9][0-9]{9}$'),
  work text check (work is null or work in ('Salaried', 'Business', 'Student', 'Other')),
  org_name text check (org_name is null or char_length(org_name) <= 150),               -- company, business or college
  designation text check (designation is null or char_length(designation) <= 100),
  office_address text check (office_address is null or char_length(office_address) <= 400),
  business_details text check (business_details is null or char_length(business_details) <= 500),   -- what the business does, GSTIN
  home_address text check (home_address is null or char_length(home_address) <= 400),   -- permanent address
  emergency_name text check (emergency_name is null or char_length(emergency_name) <= 100),
  emergency_relation text check (emergency_relation is null or char_length(emergency_relation) <= 50),
  emergency_phone text check (emergency_phone is null or emergency_phone ~ '^[6-9][0-9]{9}$'),
  owns_home boolean not null default false,                                              -- no landlord
  landlord_name text check (landlord_name is null or char_length(landlord_name) <= 100),
  landlord_phone text check (landlord_phone is null or landlord_phone ~ '^[6-9][0-9]{9}$'),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
alter table public.customer_profiles enable row level security;
drop policy if exists "team reads profiles" on public.customer_profiles;
create policy "team reads profiles" on public.customer_profiles for select to authenticated using (public.is_admin());

-- ---------- documents: the files are in the private kyc bucket under p/<mobile>/ ----------
create table if not exists public.customer_docs (
  phone text not null check (phone ~ '^[6-9][0-9]{9}$'),
  kind text not null check (kind in ('aadhaar_front', 'aadhaar_back', 'pan', 'selfie', 'address_proof', 'office_id')),
  path text not null check (path ~ '^p/[6-9][0-9]{9}/[a-z_]+-[0-9]{10,14}\.[a-z0-9]{1,5}$'),
  uploaded_at timestamptz not null default now(),
  checked text check (checked is null or checked in ('ok', 'redo')),                     -- the team: looks right / ask again
  checked_by text,
  checked_at timestamptz,
  note text check (note is null or char_length(note) <= 300),
  primary key (phone, kind)
);
alter table public.customer_docs enable row level security;
drop policy if exists "team reads documents" on public.customer_docs;
create policy "team reads documents" on public.customer_docs for select to authenticated using (public.is_admin());

drop policy if exists "customers upload own documents" on storage.objects;
create policy "customers upload own documents" on storage.objects for insert to authenticated
  with check (bucket_id = 'kyc' and name ~ ('^p/' || public.my_phone() || '/(aadhaar_front|aadhaar_back|pan|selfie|address_proof|office_id)-[0-9]{10,14}\.[a-z0-9]{1,5}$'));
drop policy if exists "customers read own documents" on storage.objects;
create policy "customers read own documents" on storage.objects for select to authenticated
  using (bucket_id = 'kyc' and name like ('p/' || public.my_phone() || '/%'));
drop policy if exists "customers remove own documents" on storage.objects;
create policy "customers remove own documents" on storage.objects for delete to authenticated
  using (bucket_id = 'kyc' and name like ('p/' || public.my_phone() || '/%'));

-- ---------- what the customer asked for on an order: deposit months and a discount, for the founder to decide ----------
create table if not exists public.order_requests (
  order_id uuid primary key references public.orders(id) on delete cascade,
  deposit_months integer not null default 2 check (deposit_months in (0, 1, 2)),
  discount_pct numeric(4,1) not null default 0 check (discount_pct >= 0 and discount_pct <= 50),
  reason text check (reason is null or char_length(reason) <= 300),
  status text not null default 'none' check (status in ('none', 'pending', 'approved', 'changed', 'refused')),
  asked_at timestamptz not null default now(),
  decided_by text,
  decided_at timestamptz,
  decision_note text check (decision_note is null or char_length(decision_note) <= 300)
);
alter table public.order_requests enable row level security;
drop policy if exists "team reads requests" on public.order_requests;
create policy "team reads requests" on public.order_requests for select to authenticated using (public.is_admin());

-- the dashboard refreshes by itself when a customer saves something
do $$ begin alter publication supabase_realtime add table public.order_requests; exception when others then null; end $$;
do $$ begin alter publication supabase_realtime add table public.customer_docs; exception when others then null; end $$;
do $$ begin alter publication supabase_realtime add table public.customer_profiles; exception when others then null; end $$;

-- ======================================================================================================
-- Customer functions: each one works only for the logged-in customer's own mobile number
-- ======================================================================================================

-- everything the profile page shows
create or replace function public.my_account() returns json language plpgsql stable security definer set search_path = public as $$
declare ph text := public.my_phone();
begin
  if ph is null then raise exception 'Please log in with your mobile number'; end if;
  return json_build_object(
    'phone', ph,
    'profile', (select to_jsonb(p) - 'created_at' from public.customer_profiles p where p.phone = ph),
    'docs', coalesce((select json_agg(json_build_object('kind', d.kind, 'path', d.path, 'at', d.uploaded_at, 'checked', d.checked, 'note', d.note))
                      from public.customer_docs d where d.phone = ph), '[]'::json),
    'orders', coalesce((select json_agg(t order by t.created_at desc) from (
      select o.id, o.code, o.created_at, o.status, o.name, o.email, o.items, o.monthly_rent, o.deposit, o.due_on_delivery,
             o.address, o.pincode, o.city, o.delivery_date, o.lat, o.lng, o.loc_source, o.track_id, o.rent_start, o.paid_until,
             (select json_build_object('rent', d.final_rent, 'deposit', d.final_deposit) from public.order_discounts d where d.order_id = o.id) as final,
             (select json_build_object('deposit_months', r.deposit_months, 'discount_pct', r.discount_pct, 'reason', r.reason, 'status', r.status,
                                       'asked_at', r.asked_at, 'decided_at', r.decided_at, 'note', r.decision_note)
                from public.order_requests r where r.order_id = o.id) as request,
             (select json_build_object('status', a.status, 'amount', a.amount, 'first_debit', a.first_debit, 'next_debit_at', a.next_debit_at,
                                       'method', a.method, 'link', case when a.status = 'created' and coalesce(a.link_expires_at, now() + interval '1 day') > now() then a.link end)
                from public.autopay a where a.order_id = o.id order by a.created_at desc limit 1) as autopay
      from public.orders o where o.phone = ph and o.status <> 'Cancelled') t), '[]'::json));
end $$;

-- a new order from the catalogue: prices come from the live products, never from the browser
create or replace function public.my_place_order(p jsonb) returns json language plpgsql security definer set search_path = public as $$
declare ph text := public.my_phone(); it jsonb; pr public.products; items jsonb := '[]'::jsonb; rent integer := 0; q integer; c text;
  tid uuid := gen_random_uuid(); oid uuid; prof public.customer_profiles;
  nm text := nullif(btrim(p ->> 'name'), ''); em text := lower(nullif(btrim(p ->> 'email'), ''));
  addr text := nullif(btrim(p ->> 'address'), ''); pin text := btrim(coalesce(p ->> 'pincode', ''));
  cty text := nullif(btrim(p ->> 'city'), ''); nt text := nullif(btrim(p ->> 'notes'), ''); dd date;
  la double precision; ln double precision;
begin
  if ph is null then raise exception 'Please log in with your mobile number'; end if;
  if (select count(*) from public.orders where phone = ph and created_at > now() - interval '1 day') >= 5 then
    raise exception 'That’s a lot of orders today. Please WhatsApp us on 8510006470 and we’ll help.'; end if;
  if jsonb_typeof(p -> 'items') is distinct from 'array' or jsonb_array_length(p -> 'items') not between 1 and 60 then
    raise exception 'Please choose at least one item'; end if;
  for it in select * from jsonb_array_elements(p -> 'items') loop
    q := least(greatest(coalesce((it ->> 'qty')::integer, 1), 1), 20);
    select * into pr from public.products where key = it ->> 'key' and active;
    if not found then raise exception 'One of the items isn’t available any more. Please refresh the page and choose again.'; end if;
    items := items || jsonb_build_array(jsonb_build_object('key', pr.key, 'name', pr.name, 'price', pr.price, 'qty', q));
    rent := rent + pr.price * q;
  end loop;
  select * into prof from public.customer_profiles where phone = ph;
  nm := coalesce(nm, prof.name); em := coalesce(em, prof.email);
  if nm is null or char_length(nm) not between 2 and 100 then raise exception 'Please enter your full name'; end if;
  if em is not null and (char_length(em) > 200 or em !~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$') then raise exception 'Please check your email address'; end if;
  if addr is null or char_length(addr) not between 8 and 500 then raise exception 'Please enter your full delivery address'; end if;
  if pin !~ '^[1-9][0-9]{5}$' then raise exception 'Please enter a valid 6-digit pincode'; end if;
  if cty is not null and char_length(cty) > 80 then raise exception 'Please shorten the city name'; end if;
  if nt is not null then nt := left(nt, 1000); end if;
  if nullif(p ->> 'date', '') is not null then
    dd := (p ->> 'date')::date;
    if dd < public.ist_today() + 1 or dd > public.ist_today() + 120 then raise exception 'Please choose a delivery date from tomorrow onwards'; end if;
  end if;
  if (p ->> 'lat') ~ '^-?[0-9]+(\.[0-9]+)?$' and (p ->> 'lng') ~ '^-?[0-9]+(\.[0-9]+)?$' then
    la := (p ->> 'lat')::double precision; ln := (p ->> 'lng')::double precision;
    if la not between 6 and 37.5 or ln not between 68 and 97.5 then la := null; ln := null; end if;
  end if;
  loop                                   -- order numbers look like the order page's: RNT- and 6 letters or digits
    c := 'RNT-' || (select string_agg(substr('ABCDEFGHJKLMNPQRSTUVWXYZ23456789', 1 + floor(random() * 32)::integer, 1), '') from generate_series(1, 6));
    exit when not exists (select 1 from public.orders where code = c);
  end loop;
  insert into public.orders (code, name, phone, email, address, pincode, city, delivery_date, items, monthly_rent, deposit, due_on_delivery,
                             notes, consent, page, track_id, lat, lng, loc_source, utm_source, utm_medium, utm_campaign, utm_content)
  values (c, nm, ph, em, addr, pin, cty, dd, items, rent, rent * 2, rent * 3, nt, true, '/profile/', tid, la, ln,
          case when la is not null then 'customer' end,
          left(nullif(p ->> 'utm_source', ''), 200), left(nullif(p ->> 'utm_medium', ''), 200), left(nullif(p ->> 'utm_campaign', ''), 200), left(nullif(p ->> 'utm_content', ''), 200))
  returning id into oid;
  insert into public.customer_profiles (phone, name, email) values (ph, nm, em)
    on conflict (phone) do update set name = coalesce(customer_profiles.name, excluded.name), email = coalesce(customer_profiles.email, excluded.email), updated_at = now();
  return json_build_object('ok', true, 'code', c, 'track_id', tid, 'monthly_rent', rent);
end $$;

-- save the details form (only the fields sent are changed)
create or replace function public.my_profile_save(p jsonb) returns json language plpgsql security definer set search_path = public as $$
declare ph text := public.my_phone(); v text; alt text := public.mobile10(p ->> 'alt_phone');
  emg text := public.mobile10(p ->> 'emergency_phone'); lld text := public.mobile10(p ->> 'landlord_phone');
  em text := lower(nullif(btrim(p ->> 'email'), ''));
begin
  if ph is null then raise exception 'Please log in with your mobile number'; end if;
  if p ? 'name' and coalesce(char_length(btrim(p ->> 'name')), 0) not between 2 and 100 then raise exception 'Please enter your full name'; end if;
  if em is not null and (char_length(em) > 200 or em !~ '^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$') then raise exception 'Please check your email address'; end if;
  if alt = 'bad' then raise exception 'Please check the other mobile number (10 digits)'; end if;
  if emg = 'bad' then raise exception 'Please check the emergency contact’s mobile number (10 digits)'; end if;
  if lld = 'bad' then raise exception 'Please check the landlord’s mobile number (10 digits)'; end if;
  if alt = ph then raise exception 'The other mobile number should be different from yours'; end if;
  if p ? 'work' and nullif(p ->> 'work', '') is not null and p ->> 'work' not in ('Salaried', 'Business', 'Student', 'Other') then raise exception 'Choose what you do'; end if;
  foreach v in array array['org_name', 'designation', 'office_address', 'business_details', 'home_address', 'emergency_name', 'emergency_relation', 'landlord_name'] loop
    if char_length(coalesce(p ->> v, '')) > (case v when 'business_details' then 500 when 'office_address' then 400 when 'home_address' then 400
                                                       when 'org_name' then 150 when 'emergency_relation' then 50 else 100 end) then
      raise exception 'One of the answers is too long: please shorten it'; end if;
  end loop;
  insert into public.customer_profiles as c (phone) values (ph) on conflict (phone) do nothing;
  update public.customer_profiles c set
    name = case when p ? 'name' then btrim(p ->> 'name') else c.name end,
    email = case when p ? 'email' then em else c.email end,
    alt_phone = case when p ? 'alt_phone' then alt else c.alt_phone end,
    work = case when p ? 'work' then nullif(p ->> 'work', '') else c.work end,
    org_name = case when p ? 'org_name' then nullif(btrim(p ->> 'org_name'), '') else c.org_name end,
    designation = case when p ? 'designation' then nullif(btrim(p ->> 'designation'), '') else c.designation end,
    office_address = case when p ? 'office_address' then nullif(btrim(p ->> 'office_address'), '') else c.office_address end,
    business_details = case when p ? 'business_details' then nullif(btrim(p ->> 'business_details'), '') else c.business_details end,
    home_address = case when p ? 'home_address' then nullif(btrim(p ->> 'home_address'), '') else c.home_address end,
    emergency_name = case when p ? 'emergency_name' then nullif(btrim(p ->> 'emergency_name'), '') else c.emergency_name end,
    emergency_relation = case when p ? 'emergency_relation' then nullif(btrim(p ->> 'emergency_relation'), '') else c.emergency_relation end,
    emergency_phone = case when p ? 'emergency_phone' then emg else c.emergency_phone end,
    owns_home = case when p ? 'owns_home' then coalesce((p ->> 'owns_home')::boolean, false) else c.owns_home end,
    landlord_name = case when p ? 'landlord_name' then nullif(btrim(p ->> 'landlord_name'), '') else c.landlord_name end,
    landlord_phone = case when p ? 'landlord_phone' then lld else c.landlord_phone end,
    updated_at = now()
  where c.phone = ph;
  -- an email added here also reaches the customer's orders, so rent reminders and autopay receipts can be sent
  if em is not null then
    update public.orders set email = em, updated_at = now() where phone = ph and email is null and status not in ('Cancelled', 'Returned');
  end if;
  return json_build_object('ok', true);
end $$;

-- a document was uploaded to the kyc bucket: remember it (and hand back the file it replaces, for the page to delete)
create or replace function public.my_doc_saved(p_kind text, p_path text) returns json language plpgsql security definer set search_path = public as $$
declare ph text := public.my_phone(); old text;
begin
  if ph is null then raise exception 'Please log in with your mobile number'; end if;
  if coalesce(p_kind, '') not in ('aadhaar_front', 'aadhaar_back', 'pan', 'selfie', 'address_proof', 'office_id') then raise exception 'Unknown document'; end if;
  if coalesce(p_path, '') !~ ('^p/' || ph || '/' || p_kind || '-[0-9]{10,14}\.[a-z0-9]{1,5}$') then raise exception 'Please upload the file again'; end if;
  if not exists (select 1 from storage.objects where bucket_id = 'kyc' and name = p_path) then raise exception 'The upload didn’t finish. Please try again.'; end if;
  select path into old from public.customer_docs where phone = ph and kind = p_kind;
  insert into public.customer_docs (phone, kind, path) values (ph, p_kind, p_path)
    on conflict (phone, kind) do update set path = excluded.path, uploaded_at = now(), checked = null, checked_by = null, checked_at = null, note = null;
  return json_build_object('ok', true, 'old', case when old is distinct from p_path then old end);
end $$;

-- deposit months and discount asked for on one order: anything other than 2 months and no discount waits for the founder
create or replace function public.my_request(p_code text, p_months integer, p_pct numeric, p_reason text) returns json
language plpgsql security definer set search_path = public as $$
declare ph text := public.my_phone(); o public.orders; r public.order_requests; st text;
  pct numeric := round(coalesce(p_pct, 0) * 2) / 2; why text := nullif(btrim(p_reason), '');
begin
  if ph is null then raise exception 'Please log in with your mobile number'; end if;
  select * into o from public.orders where code = upper(btrim(coalesce(p_code, ''))) and phone = ph;
  if not found then raise exception 'Order not found'; end if;
  if o.status in ('Cancelled', 'Returned') then raise exception 'This order is closed'; end if;
  if exists (select 1 from public.autopay where order_id = o.id and status in ('created', 'authenticated', 'active', 'pending', 'halted', 'paused')) then
    raise exception 'Autopay is already set up for this order. Please WhatsApp us to change the rent or deposit.'; end if;
  if coalesce(p_months, -1) not in (0, 1, 2) then raise exception 'Choose a deposit of 2, 1 or 0 months'; end if;
  if pct < 0 or pct > 50 then raise exception 'Ask for a discount between 0 and 50%%'; end if;
  if pct > 0 and coalesce(char_length(why), 0) < 3 then raise exception 'Please tell us why you’re asking for a discount'; end if;
  if char_length(coalesce(why, '')) > 300 then raise exception 'Please keep the reason under 300 characters'; end if;
  if pct = 0 and p_months = 2 then why := null; end if;
  st := case when p_months = 2 and pct = 0 then 'none' else 'pending' end;
  select * into r from public.order_requests where order_id = o.id;
  if found and r.deposit_months = p_months and r.discount_pct = pct and coalesce(r.reason, '') = coalesce(why, '') then
    return json_build_object('ok', true, 'status', r.status);           -- nothing changed: keep the founder's decision
  end if;
  insert into public.order_requests (order_id, deposit_months, discount_pct, reason, status, asked_at)
  values (o.id, p_months, pct, why, st, now())
  on conflict (order_id) do update set deposit_months = excluded.deposit_months, discount_pct = excluded.discount_pct, reason = excluded.reason,
    status = excluded.status, asked_at = now(), decided_by = null, decided_at = null, decision_note = null;
  return json_build_object('ok', true, 'status', st);
end $$;

-- delivery address (until the order is on its way) and the exact location (any time, e.g. pinned at the door on delivery day)
create or replace function public.my_location(p_code text, p jsonb) returns json language plpgsql security definer set search_path = public as $$
declare ph text := public.my_phone(); o public.orders; addr text := nullif(btrim(p ->> 'address'), ''); pin text := btrim(coalesce(p ->> 'pincode', ''));
  cty text := nullif(btrim(p ->> 'city'), ''); la double precision; ln double precision;
begin
  if ph is null then raise exception 'Please log in with your mobile number'; end if;
  select * into o from public.orders where code = upper(btrim(coalesce(p_code, ''))) and phone = ph;
  if not found then raise exception 'Order not found'; end if;
  if o.status in ('Cancelled', 'Returned') then raise exception 'This order is closed'; end if;
  if p ? 'address' then
    if addr is null or char_length(addr) not between 8 and 500 then raise exception 'Please enter your full delivery address'; end if;
    if pin !~ '^[1-9][0-9]{5}$' then raise exception 'Please enter a valid 6-digit pincode'; end if;
    if cty is not null and char_length(cty) > 80 then raise exception 'Please shorten the city name'; end if;
    if (addr, pin, coalesce(cty, '')) is distinct from (o.address, o.pincode, coalesce(o.city, '')) then
      if o.status not in ('New', 'KYC pending', 'KYC verified', 'Order in process') then
        raise exception 'The address can’t be changed once the order is on its way. Please WhatsApp us on 8510006470.'; end if;
      update public.orders set address = addr, pincode = pin, city = cty, updated_at = now() where id = o.id;
    end if;
  end if;
  if p ? 'lat' then
    if (p ->> 'lat') !~ '^-?[0-9]+(\.[0-9]+)?$' or (p ->> 'lng') !~ '^-?[0-9]+(\.[0-9]+)?$' then raise exception 'Please pin your location again'; end if;
    la := round((p ->> 'lat')::numeric, 6); ln := round((p ->> 'lng')::numeric, 6);
    if la not between 6 and 37.5 or ln not between 68 and 97.5 then raise exception 'That location is outside India. Please pin it again.'; end if;
    update public.orders set lat = la, lng = ln, loc_source = 'customer', updated_at = now() where id = o.id;
  end if;
  return json_build_object('ok', true);
end $$;

-- the razorpay-autopay function asks this (with the customer's own login) before a customer starts autopay
create or replace function public.my_autopay_check(p_code text) returns json language plpgsql stable security definer set search_path = public as $$
declare ph text := public.my_phone(); o public.orders;
begin
  if ph is null then raise exception 'Please log in again with your mobile number'; end if;
  select * into o from public.orders where code = upper(btrim(coalesce(p_code, ''))) and phone = ph;
  if not found then raise exception 'Order not found'; end if;
  if exists (select 1 from public.order_requests where order_id = o.id and status = 'pending') then
    raise exception 'Your deposit or discount request is waiting for our team. Autopay can start once it’s decided.'; end if;
  if o.status <> 'Delivered' then raise exception 'Autopay starts once your items are delivered and installed.'; end if;
  if o.paid_until is null then
    raise exception 'Our team records your first payment (first month’s rent + deposit) at delivery. Autopay can start right after that.'; end if;
  return json_build_object('ok', true, 'phone', ph);
end $$;

-- ======================================================================================================
-- Team functions (dashboard)
-- ======================================================================================================

-- the founder approves, changes or refuses what the customer asked for; approving signs off the final rent and deposit
create or replace function public.decide_request(p_code text, p_decision text, p_rent integer default null, p_deposit integer default null, p_note text default null)
returns json language plpgsql security definer set search_path = public as $$
declare o public.orders; r public.order_requests; rent integer; dep integer; ask_rent integer; ask_dep integer; st text;
  nt text := nullif(btrim(coalesce(p_note, '')), '');
begin
  if not public.is_founder() then raise exception 'Only the founder can approve deposits and discounts'; end if;
  select * into o from public.orders where code = upper(btrim(coalesce(p_code, '')));
  if not found then raise exception 'Order not found'; end if;
  select * into r from public.order_requests where order_id = o.id;
  if not found then raise exception 'The customer hasn’t asked for anything on this order'; end if;
  if char_length(coalesce(nt, '')) > 300 then raise exception 'Please keep the note under 300 characters'; end if;
  if p_decision = 'refuse' then
    update public.order_requests set status = 'refused', decided_by = lower(auth.jwt() ->> 'email'), decided_at = now(), decision_note = nt where order_id = o.id;
    return json_build_object('ok', true, 'status', 'refused');
  end if;
  if p_decision is distinct from 'approve' then raise exception 'Unknown decision'; end if;
  ask_rent := greatest(1, round(o.monthly_rent * (1 - r.discount_pct / 100.0))::integer);
  ask_dep := ask_rent * r.deposit_months;
  rent := coalesce(p_rent, ask_rent); dep := coalesce(p_deposit, ask_dep);
  if rent < 1 or rent > o.monthly_rent then raise exception 'The rent must be between ₹1 and the list rent (₹%)', o.monthly_rent; end if;
  if dep < 0 or dep > rent * 6 then raise exception 'Please check the deposit'; end if;
  insert into public.order_discounts (order_id, original_rent, final_rent, final_deposit, note, approved_by)
  values (o.id, o.monthly_rent, rent, dep,
          left(coalesce(nt, 'Customer asked: ' || r.deposit_months || '-month deposit' || case when r.discount_pct > 0 then ', ' || r.discount_pct || '% off' else '' end), 300), 'founder')
  on conflict (order_id) do update set final_rent = excluded.final_rent, final_deposit = excluded.final_deposit, note = excluded.note;
  st := case when rent = ask_rent and dep = ask_dep then 'approved' else 'changed' end;
  update public.order_requests set status = st, decided_by = lower(auth.jwt() ->> 'email'), decided_at = now(), decision_note = nt where order_id = o.id;
  return json_build_object('ok', true, 'status', st, 'rent', rent, 'deposit', dep);
end $$;

-- the team marks a document as fine, or asks the customer to upload it again
create or replace function public.check_doc(p_phone text, p_kind text, p_ok boolean, p_note text default null) returns json
language plpgsql security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'Only the Rentilla team can check documents'; end if;
  update public.customer_docs set checked = case when p_ok then 'ok' else 'redo' end, checked_by = lower(auth.jwt() ->> 'email'), checked_at = now(),
    note = left(nullif(btrim(coalesce(p_note, '')), ''), 300)
  where phone = p_phone and kind = p_kind;
  if not found then raise exception 'Document not found'; end if;
  return json_build_object('ok', true);
end $$;

-- ======================================================================================================
-- Login codes on WhatsApp (Meta WhatsApp Cloud API, an approved "authentication" template with a copy-code button)
-- ======================================================================================================
create table if not exists public.otp_log (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  phone text not null,                                         -- 91 + 10 digits (the code itself is never stored)
  kind text not null default 'login' check (kind in ('login', 'test')),
  request_id bigint,                                           -- pg_net request, to read WhatsApp's answer
  status text not null default 'queued' check (status in ('queued', 'sent', 'failed', 'blocked')),
  error text
);
create index if not exists otp_log_phone_idx on public.otp_log (phone, created_at desc);
alter table public.otp_log enable row level security;
drop policy if exists "team reads code log" on public.otp_log;
create policy "team reads code log" on public.otp_log for select to authenticated using (public.is_admin());

-- send one code; returns null when it's on its way, else a message for the customer
create or replace function public.wa_send_code(p_to text, p_code text, p_kind text default 'login') returns text
language plpgsql security definer set search_path = public as $$
declare tok text; pid text; tpl text; lang text; ver text; rid bigint;
begin
  if coalesce(p_to, '') !~ '^91[6-9][0-9]{9}$' then return 'Please use an Indian mobile number (10 digits).'; end if;
  if coalesce(p_code, '') !~ '^[0-9]{4,10}$' then return 'Something went wrong. Please try again.'; end if;
  -- limits that protect the WhatsApp bill: 5 codes an hour for one number, 60 an hour in all
  if p_kind = 'login' and (select count(*) from public.otp_log where phone = p_to and created_at > now() - interval '1 hour' and status in ('queued', 'sent')) >= 5 then
    insert into public.otp_log (phone, kind, status, error) values (p_to, p_kind, 'blocked', 'More than 5 codes in an hour for this number');
    return 'Too many codes for this number. Please try again in an hour, or WhatsApp us on 8510006470.';
  end if;
  if (select count(*) from public.otp_log where created_at > now() - interval '1 hour' and status in ('queued', 'sent')) >= 60 then
    insert into public.otp_log (phone, kind, status, error) values (p_to, p_kind, 'blocked', 'More than 60 codes in an hour in all');
    return 'We’re sending a lot of codes right now. Please try again in a few minutes.';
  end if;
  select decrypted_secret into tok from vault.decrypted_secrets where name = 'whatsapp_token' limit 1;
  select value into pid from public.site_settings where key = 'wa_phone_id';
  tpl := coalesce((select value from public.site_settings where key = 'wa_template'), 'rentilla_login');
  lang := coalesce((select value from public.site_settings where key = 'wa_lang'), 'en');
  ver := coalesce((select value from public.site_settings where key = 'wa_api_version'), 'v23.0');
  if tok is null or pid is null then
    insert into public.otp_log (phone, kind, status, error) values (p_to, p_kind, 'failed', 'WhatsApp isn’t set up yet: save the phone number ID and token in the dashboard');
    return 'Login codes on WhatsApp aren’t switched on yet. Please WhatsApp us on 8510006470.';
  end if;
  rid := net.http_post(
    url := 'https://graph.facebook.com/' || ver || '/' || pid || '/messages',
    body := jsonb_build_object('messaging_product', 'whatsapp', 'recipient_type', 'individual', 'to', p_to, 'type', 'template',
      'template', jsonb_build_object('name', tpl, 'language', jsonb_build_object('code', lang), 'components', jsonb_build_array(
        jsonb_build_object('type', 'body', 'parameters', jsonb_build_array(jsonb_build_object('type', 'text', 'text', p_code))),
        jsonb_build_object('type', 'button', 'sub_type', 'url', 'index', '0', 'parameters', jsonb_build_array(jsonb_build_object('type', 'text', 'text', p_code)))))),
    headers := jsonb_build_object('Authorization', 'Bearer ' || tok, 'Content-Type', 'application/json'),
    timeout_milliseconds := 8000);
  insert into public.otp_log (phone, kind, request_id) values (p_to, p_kind, rid);
  return null;
end $$;
revoke execute on function public.wa_send_code(text, text, text) from public, anon, authenticated;

-- Auth hook "Send SMS": Supabase calls this with the code for every phone login
create or replace function public.hook_send_sms(event jsonb) returns jsonb language plpgsql as $$
declare e text;
begin
  e := public.wa_send_code(regexp_replace(coalesce(event -> 'user' ->> 'phone', ''), '^\+', ''), event -> 'sms' ->> 'otp', 'login');
  if e is not null then return jsonb_build_object('error', jsonb_build_object('http_code', 400, 'message', e)); end if;
  return '{}'::jsonb;
end $$;

-- Auth hook "Before User Created": new logins only for Indian mobile numbers (team emails listed in public.admins still work)
create or replace function public.signup_allowed(p_email text, p_phone text) returns boolean language sql stable security definer set search_path = public as $$
  select coalesce(p_phone, '') ~ '^\+?91[6-9][0-9]{9}$' or exists (select 1 from public.admins where email = lower(coalesce(p_email, '')))
$$;
create or replace function public.hook_before_user_created(event jsonb) returns jsonb language plpgsql as $$
begin
  if public.signup_allowed(event -> 'user' ->> 'email', event -> 'user' ->> 'phone') then return '{}'::jsonb; end if;
  return jsonb_build_object('error', jsonb_build_object('http_code', 403, 'message', 'Please log in with your Indian mobile number on rentilla.in/profile/'));
end $$;

revoke execute on function public.signup_allowed(text, text) from public, anon, authenticated;
revoke execute on function public.hook_send_sms(jsonb) from public, anon, authenticated;
revoke execute on function public.hook_before_user_created(jsonb) from public, anon, authenticated;
do $$ begin
  grant usage on schema public to supabase_auth_admin;
  grant execute on function public.hook_send_sms(jsonb) to supabase_auth_admin;
  grant execute on function public.hook_before_user_created(jsonb) to supabase_auth_admin;
  grant execute on function public.wa_send_code(text, text, text) to supabase_auth_admin;
  grant execute on function public.signup_allowed(text, text) to supabase_auth_admin;
exception when undefined_object then null; end $$;

-- founder: the WhatsApp settings (the token goes into Supabase Vault and can't be read back from the website)
create or replace function public.save_whatsapp(p_phone_id text, p_template text, p_lang text, p_token text default null) returns json
language plpgsql security definer set search_path = public as $$
declare pid text := btrim(coalesce(p_phone_id, '')); tpl text := lower(btrim(coalesce(p_template, ''))); lang text := btrim(coalesce(p_lang, ''));
  tok text := btrim(coalesce(p_token, '')); sid uuid; who text := lower(auth.jwt() ->> 'email'); k text; v text;
begin
  if not public.is_founder() then raise exception 'Only the founder can change the WhatsApp settings'; end if;
  if pid !~ '^[0-9]{8,30}$' then raise exception 'The phone number ID is the long number shown under your WhatsApp number in Meta (digits only)'; end if;
  if tpl !~ '^[a-z0-9_]{1,100}$' then raise exception 'The template name has only small letters, digits and _'; end if;
  if lang !~ '^[a-z]{2,3}(_[A-Z]{2})?$' then raise exception 'The language code looks like en or en_US'; end if;
  for k, v in select * from (values ('wa_phone_id', pid), ('wa_template', tpl), ('wa_lang', lang)) x(a, b) loop
    insert into public.site_settings (key, value, updated_at, updated_by) values (k, v, now(), who)
      on conflict (key) do update set value = excluded.value, updated_at = now(), updated_by = excluded.updated_by;
  end loop;
  if tok <> '' then
    if tok !~ '^EA[A-Za-z0-9]{30,}$' or char_length(tok) > 1000 then raise exception 'That doesn’t look like a WhatsApp access token (it starts with EA)'; end if;
    select id into sid from vault.secrets where name = 'whatsapp_token';
    if sid is null then perform vault.create_secret(tok, 'whatsapp_token', 'Rentilla: sends login codes on WhatsApp');
    else perform vault.update_secret(sid, tok); end if;
    insert into public.site_settings (key, value, updated_at, updated_by) values ('wa_token_saved', now()::text, now(), who)
      on conflict (key) do update set value = excluded.value, updated_at = now(), updated_by = excluded.updated_by;
  end if;
  return json_build_object('ok', true);
end $$;

-- founder: send a sample code to any mobile, to check that WhatsApp works
create or replace function public.wa_test(p_to text) returns json language plpgsql security definer set search_path = public as $$
declare n text := public.mobile10(p_to); e text;
begin
  if not public.is_founder() then raise exception 'Only the founder can send a test code'; end if;
  if n is null or n = 'bad' then raise exception 'Enter a 10-digit mobile number'; end if;
  e := public.wa_send_code('91' || n, lpad(floor(random() * 1000000)::integer::text, 6, '0'), 'test');
  if e is not null then raise exception '%', e; end if;
  return json_build_object('ok', true);
end $$;

-- team: the settings and the latest codes, with WhatsApp's answer to each
create or replace function public.wa_setup() returns json language plpgsql security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'Only the Rentilla team can see this'; end if;
  update public.otp_log l set
    status = case when r.status_code between 200 and 299 then 'sent' else 'failed' end,
    error = case when r.status_code between 200 and 299 then null
                 else left(coalesce(substring(r.content from '"message"\s*:\s*"([^"]+)"'), r.error_msg, case when r.timed_out then 'No answer from WhatsApp' end,
                                    'WhatsApp answered ' || r.status_code), 300) end
  from net._http_response r where r.id = l.request_id and l.status = 'queued';
  update public.otp_log set status = 'failed', error = 'No answer from WhatsApp' where status = 'queued' and created_at < now() - interval '5 hours';
  return json_build_object(
    'phone_id', (select value from public.site_settings where key = 'wa_phone_id'),
    'template', coalesce((select value from public.site_settings where key = 'wa_template'), 'rentilla_login'),
    'lang', coalesce((select value from public.site_settings where key = 'wa_lang'), 'en'),
    'token_saved', (select updated_at from public.site_settings where key = 'wa_token_saved'),
    'sent_24h', (select count(*) from public.otp_log where created_at > now() - interval '24 hours' and status in ('queued', 'sent')),
    'recent', coalesce((select json_agg(x) from (select l.created_at as at, 'xxxxxx' || right(l.phone, 4) as phone, l.kind, l.status, l.error
                                                 from public.otp_log l order by l.id desc limit 15) x), '[]'::json));
end $$;

revoke execute on function public.my_account() from public, anon;
revoke execute on function public.my_place_order(jsonb) from public, anon;
revoke execute on function public.my_profile_save(jsonb) from public, anon;
revoke execute on function public.my_doc_saved(text, text) from public, anon;
revoke execute on function public.my_request(text, integer, numeric, text) from public, anon;
revoke execute on function public.my_location(text, jsonb) from public, anon;
revoke execute on function public.my_autopay_check(text) from public, anon;
revoke execute on function public.decide_request(text, text, integer, integer, text) from public, anon;
revoke execute on function public.check_doc(text, text, boolean, text) from public, anon;
revoke execute on function public.save_whatsapp(text, text, text, text) from public, anon;
revoke execute on function public.wa_test(text) from public, anon;
revoke execute on function public.wa_setup() from public, anon;
grant execute on function public.my_account() to authenticated;
grant execute on function public.my_place_order(jsonb) to authenticated;
grant execute on function public.my_profile_save(jsonb) to authenticated;
grant execute on function public.my_doc_saved(text, text) to authenticated;
grant execute on function public.my_request(text, integer, numeric, text) to authenticated;
grant execute on function public.my_location(text, jsonb) to authenticated;
grant execute on function public.my_autopay_check(text) to authenticated;
grant execute on function public.decide_request(text, text, integer, integer, text) to authenticated;
grant execute on function public.check_doc(text, text, boolean, text) to authenticated;
grant execute on function public.save_whatsapp(text, text, text, text) to authenticated;
grant execute on function public.wa_test(text) to authenticated;
grant execute on function public.wa_setup() to authenticated;
