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
