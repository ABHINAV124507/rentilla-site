-- ======================================================================================================
-- Customer profile page (rentilla.in/profile/)
-- Customers log in with their mobile number and a 6-digit code sent on WhatsApp, then fill in their details,
-- upload their documents, pin their home on the map, give their landlord's contact and start rent autopay.
-- Rent and deposit are only ever set by the founder (order_discounts: a discount offered, or a deposit other than
-- 2 months' rent); the customer sees them. A customer login reads and changes only that customer's own records,
-- and only through the my_* functions below: no table is readable by a customer.
-- Login codes: Supabase phone login + two auth hooks (Supabase > Authentication > Hooks):
--   "Send SMS"            -> public.hook_send_sms: shows the code to the founder, and sends it on WhatsApp (MSG91 or Meta) once switched on
--   "Before User Created" -> public.hook_before_user_created: new logins only for Indian mobile numbers
-- The MSG91 authkey or Meta token is kept in Supabase Vault, saved from the dashboard by the founder.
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

-- the dashboard refreshes by itself when a customer saves something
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
    raise exception 'That’s a lot of orders today. Please WhatsApp us on __PHONE__ and we’ll help.'; end if;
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
        raise exception 'The address can’t be changed once the order is on its way. Please WhatsApp us on __PHONE__.'; end if;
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
  if o.status <> 'Delivered' then raise exception 'Autopay starts once your items are delivered and installed.'; end if;
  if o.paid_until is null then
    raise exception 'Our team records your first payment (first month’s rent + deposit) at delivery. Autopay can start right after that.'; end if;
  return json_build_object('ok', true, 'phone', ph);
end $$;

-- ======================================================================================================
-- Team functions (dashboard)
-- ======================================================================================================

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
-- Login codes. Customers get their 6-digit code on WhatsApp once the founder switches that on (through MSG91, which
-- keeps the number on the WhatsApp Business app, or Meta's Cloud API; an approved "authentication" template with a
-- copy-code button). Until then, and as a fallback at delivery, the founder sees each code in the dashboard for
-- 5 minutes and tells the customer in person.
-- ======================================================================================================
create table if not exists public.otp_log (
  id bigint generated always as identity primary key,
  created_at timestamptz not null default now(),
  phone text not null,                                         -- 91 + 10 digits (the code itself is never stored here)
  kind text not null default 'login' check (kind in ('login', 'test')),
  request_id bigint,                                           -- pg_net request, to read WhatsApp's answer
  status text not null default 'queued',                       -- queued / sent / failed / blocked, or team: waiting in the dashboard
  error text
);
alter table public.otp_log drop constraint if exists otp_log_status_check;
alter table public.otp_log add constraint otp_log_status_check check (status in ('queued', 'sent', 'failed', 'blocked', 'team'));
create index if not exists otp_log_phone_idx on public.otp_log (phone, created_at desc);
alter table public.otp_log enable row level security;
drop policy if exists "team reads code log" on public.otp_log;
create policy "team reads code log" on public.otp_log for select to authenticated using (public.is_admin());

-- the latest code for each number, for the founder to read out at delivery (shown for 5 minutes, deleted after 10).
-- No policies: only the functions below can read it.
create table if not exists public.login_codes (
  phone text primary key,                                      -- 10 digits
  code text not null,
  created_at timestamptz not null default now()
);
alter table public.login_codes enable row level security;
revoke all on public.login_codes from anon, authenticated;

-- the WhatsApp settings are complete for the chosen provider, with a key saved for that same provider
create or replace function public.wa_ready() returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from vault.secrets where name = 'whatsapp_token')
     and coalesce((select value from public.site_settings where key = 'wa_token_provider'), 'meta')
         = coalesce((select value from public.site_settings where key = 'wa_provider'), 'meta')
     and case coalesce((select value from public.site_settings where key = 'wa_provider'), 'meta')
           when 'msg91' then coalesce((select value from public.site_settings where key = 'wa_number'), '') ~ '^91[6-9][0-9]{9}$'
           else coalesce((select value from public.site_settings where key = 'wa_phone_id'), '') ~ '^[0-9]{8,30}$' end
$$;

-- how customers get their code right now: 'whatsapp' once the founder has switched it on, else 'team' (the profile page asks)
create or replace function public.login_channel() returns text language sql stable security definer set search_path = public as $$
  select case when coalesce((select value from public.site_settings where key = 'wa_on'), 'off') = 'on' and public.wa_ready()
              then 'whatsapp' else 'team' end
$$;

-- one code: a login code is kept for the founder, then sent on WhatsApp if that's switched on (a test code always tries WhatsApp).
-- Returns null when the code is on its way or waiting in the dashboard, else a message for the customer.
create or replace function public.wa_send_code(p_to text, p_code text, p_kind text default 'login') returns text
language plpgsql security definer set search_path = public as $$
declare tok text; prov text; pid text; num text; ns text; tpl text; lang text; ver text; rid bigint;
begin
  if coalesce(p_to, '') !~ '^91[6-9][0-9]{9}$' then return 'Please use an Indian mobile number (10 digits).'; end if;
  if coalesce(p_code, '') !~ '^[0-9]{4,10}$' then return 'Something went wrong. Please try again.'; end if;
  -- limits that protect the WhatsApp bill and stop code-spamming: 5 codes an hour for one number, 60 an hour in all
  if p_kind = 'login' and (select count(*) from public.otp_log where phone = p_to and created_at > now() - interval '1 hour' and status in ('queued', 'sent', 'team')) >= 5 then
    insert into public.otp_log (phone, kind, status, error) values (p_to, p_kind, 'blocked', 'More than 5 codes in an hour for this number');
    return 'Too many codes for this number. Please try again in an hour, or WhatsApp us on __PHONE__.';
  end if;
  if (select count(*) from public.otp_log where created_at > now() - interval '1 hour' and status in ('queued', 'sent', 'team')) >= 60 then
    insert into public.otp_log (phone, kind, status, error) values (p_to, p_kind, 'blocked', 'More than 60 codes in an hour in all');
    return 'We’re sending a lot of codes right now. Please try again in a few minutes.';
  end if;
  if p_kind = 'login' then
    delete from public.login_codes where created_at < now() - interval '10 minutes';
    insert into public.login_codes (phone, code, created_at) values (right(p_to, 10), p_code, now())
      on conflict (phone) do update set code = excluded.code, created_at = excluded.created_at;
    if public.login_channel() <> 'whatsapp' then
      insert into public.otp_log (phone, kind, status) values (p_to, p_kind, 'team');
      return null;
    end if;
  end if;
  if not public.wa_ready() then
    insert into public.otp_log (phone, kind, status, error) values (p_to, p_kind, 'failed', 'WhatsApp isn’t set up yet: save the settings in the dashboard');
    return 'Login codes on WhatsApp aren’t switched on yet. Please WhatsApp us on __PHONE__.';
  end if;
  select decrypted_secret into tok from vault.decrypted_secrets where name = 'whatsapp_token' limit 1;
  prov := coalesce((select value from public.site_settings where key = 'wa_provider'), 'meta');
  tpl := coalesce((select value from public.site_settings where key = 'wa_template'), 'rentilla_login');
  lang := coalesce((select value from public.site_settings where key = 'wa_lang'), 'en');
  if prov = 'msg91' then
    num := (select value from public.site_settings where key = 'wa_number');
    ns := nullif((select value from public.site_settings where key = 'wa_namespace'), '');
    rid := net.http_post(
      url := 'https://control.msg91.com/api/v5/whatsapp/whatsapp-outbound-message/bulk/',
      body := jsonb_build_object('integrated_number', num, 'content_type', 'template', 'payload', jsonb_build_object(
        'messaging_product', 'whatsapp', 'type', 'template', 'template', jsonb_strip_nulls(jsonb_build_object(
          'name', tpl, 'language', jsonb_build_object('code', lang, 'policy', 'deterministic'), 'namespace', ns,
          'to_and_components', jsonb_build_array(jsonb_build_object('to', jsonb_build_array(p_to), 'components', jsonb_build_object(
            'body_1', jsonb_build_object('type', 'text', 'value', p_code),
            'button_1', jsonb_build_object('subtype', 'url', 'type', 'text', 'value', p_code)))))))),
      headers := jsonb_build_object('authkey', tok, 'Content-Type', 'application/json', 'Accept', 'application/json'),
      timeout_milliseconds := 8000);
  else
    pid := (select value from public.site_settings where key = 'wa_phone_id');
    ver := coalesce((select value from public.site_settings where key = 'wa_api_version'), 'v23.0');
    rid := net.http_post(
      url := 'https://graph.facebook.com/' || ver || '/' || pid || '/messages',
      body := jsonb_build_object('messaging_product', 'whatsapp', 'recipient_type', 'individual', 'to', p_to, 'type', 'template',
        'template', jsonb_build_object('name', tpl, 'language', jsonb_build_object('code', lang), 'components', jsonb_build_array(
          jsonb_build_object('type', 'body', 'parameters', jsonb_build_array(jsonb_build_object('type', 'text', 'text', p_code))),
          jsonb_build_object('type', 'button', 'sub_type', 'url', 'index', '0', 'parameters', jsonb_build_array(jsonb_build_object('type', 'text', 'text', p_code)))))),
      headers := jsonb_build_object('Authorization', 'Bearer ' || tok, 'Content-Type', 'application/json'),
      timeout_milliseconds := 8000);
  end if;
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
revoke execute on function public.wa_ready() from public, anon, authenticated;
do $$ begin
  grant usage on schema public to supabase_auth_admin;
  grant execute on function public.hook_send_sms(jsonb) to supabase_auth_admin;
  grant execute on function public.hook_before_user_created(jsonb) to supabase_auth_admin;
  grant execute on function public.wa_send_code(text, text, text) to supabase_auth_admin;
  grant execute on function public.signup_allowed(text, text) to supabase_auth_admin;
exception when undefined_object then null; end $$;

-- founder: login codes asked for in the last 5 minutes (one number, or all), to tell a customer in person
create or replace function public.login_codes_now(p_phone text default null) returns json
language plpgsql security definer set search_path = public as $$
declare n text := public.mobile10(p_phone);
begin
  if not public.is_founder() then raise exception 'Only the founder can see login codes'; end if;
  if n = 'bad' then raise exception 'Enter a 10-digit mobile number'; end if;
  delete from public.login_codes where created_at < now() - interval '10 minutes';
  return coalesce((select json_agg(x order by x.at desc) from (
    select c.phone, c.code, c.created_at as at, greatest(0, 300 - extract(epoch from now() - c.created_at))::int as left_s,
           coalesce((select p.name from public.customer_profiles p where p.phone = c.phone),
                    (select o.name from public.orders o where o.phone = c.phone order by o.created_at desc limit 1)) as name
    from public.login_codes c
    where c.created_at > now() - interval '5 minutes' and (n is null or c.phone = n)) x), '[]'::json);
end $$;

-- founder: the WhatsApp settings. The MSG91 authkey or Meta token goes into Supabase Vault and can't be read back from the website.
drop function if exists public.save_whatsapp(text, text, text, text);
create or replace function public.save_whatsapp(p jsonb) returns json language plpgsql security definer set search_path = public as $$
declare prov text := lower(btrim(coalesce(p ->> 'provider', ''))); tpl text := lower(btrim(coalesce(p ->> 'template', '')));
  lang text := btrim(coalesce(p ->> 'lang', '')); tok text := btrim(coalesce(p ->> 'token', '')); pid text := btrim(coalesce(p ->> 'phone_id', ''));
  num text := public.mobile10(p ->> 'number'); ns text := btrim(coalesce(p ->> 'namespace', ''));
  want_on boolean := coalesce(p ->> 'on', 'false') = 'true'; sid uuid; who text := lower(auth.jwt() ->> 'email'); k text; v text; ready boolean;
begin
  if not public.is_founder() then raise exception 'Only the founder can change the WhatsApp settings'; end if;
  if prov not in ('msg91', 'meta') then raise exception 'Choose MSG91 or Meta'; end if;
  if tpl !~ '^[a-z0-9_]{1,100}$' then raise exception 'The template name has only small letters, digits and _'; end if;
  if lang !~ '^[a-z]{2,3}(_[A-Z]{2})?$' then raise exception 'The language code looks like en or en_US'; end if;
  if prov = 'msg91' then
    if num is null or num = 'bad' then raise exception 'Enter the WhatsApp number you connected in MSG91 (10 digits)'; end if;
    if ns !~ '^[A-Za-z0-9_-]{0,100}$' then raise exception 'The namespace has only letters, digits, _ and -'; end if;
  elsif pid !~ '^[0-9]{8,30}$' then raise exception 'The phone number ID is the long number shown under your WhatsApp number in Meta (digits only)';
  end if;
  if tok <> '' then
    if char_length(tok) > 1000 then raise exception 'That key is too long'; end if;
    if prov = 'meta' and tok !~ '^EA[A-Za-z0-9]{30,}$' then raise exception 'That doesn’t look like a WhatsApp access token (it starts with EA)'; end if;
    if prov = 'msg91' and tok !~ '^[A-Za-z0-9]{16,64}$' then raise exception 'That doesn’t look like an MSG91 authkey (letters and digits, from MSG91 → Authkey)'; end if;
    select id into sid from vault.secrets where name = 'whatsapp_token';
    if sid is null then perform vault.create_secret(tok, 'whatsapp_token', 'Rentilla: sends login codes on WhatsApp');
    else perform vault.update_secret(sid, tok); end if;
  end if;
  for k, v in select * from (values ('wa_provider', prov), ('wa_template', tpl), ('wa_lang', lang),
      ('wa_number', case when prov = 'msg91' then '91' || num end), ('wa_namespace', case when prov = 'msg91' then ns end),
      ('wa_phone_id', case when prov = 'meta' then pid end),
      ('wa_token_saved', case when tok <> '' then now()::text end), ('wa_token_provider', case when tok <> '' then prov end)) x(a, b) loop
    if v is not null then
      insert into public.site_settings (key, value, updated_at, updated_by) values (k, v, now(), who)
        on conflict (key) do update set value = excluded.value, updated_at = now(), updated_by = excluded.updated_by;
    end if;
  end loop;
  ready := public.wa_ready();
  insert into public.site_settings (key, value, updated_at, updated_by) values ('wa_on', case when want_on and ready then 'on' else 'off' end, now(), who)
    on conflict (key) do update set value = excluded.value, updated_at = now(), updated_by = excluded.updated_by;
  return json_build_object('ok', true, 'on', want_on and ready, 'ready', ready);
end $$;

-- founder: send a sample code to any mobile, to check that WhatsApp works (even before it's switched on for customers)
create or replace function public.wa_test(p_to text) returns json language plpgsql security definer set search_path = public as $$
declare n text := public.mobile10(p_to); e text;
begin
  if not public.is_founder() then raise exception 'Only the founder can send a test code'; end if;
  if n is null or n = 'bad' then raise exception 'Enter a 10-digit mobile number'; end if;
  e := public.wa_send_code('91' || n, lpad(floor(random() * 1000000)::integer::text, 6, '0'), 'test');
  if e is not null then raise exception '%', e; end if;
  return json_build_object('ok', true);
end $$;

-- team: the settings and the latest codes, with WhatsApp's (or MSG91's) answer to each
create or replace function public.wa_setup() returns json language plpgsql security definer set search_path = public as $$
begin
  if not public.is_admin() then raise exception 'Only the Rentilla team can see this'; end if;
  update public.otp_log l set
    status = case when r.status_code between 200 and 299 and coalesce(r.content, '') !~ '"hasError"\s*:\s*true' and coalesce(r.content, '') !~ '"status"\s*:\s*"fail'
                  then 'sent' else 'failed' end,
    error = case when r.status_code between 200 and 299 and coalesce(r.content, '') !~ '"hasError"\s*:\s*true' and coalesce(r.content, '') !~ '"status"\s*:\s*"fail' then null
                 else left(coalesce(substring(r.content from '"message"\s*:\s*"([^"]+)"'), substring(r.content from '"errors"\s*:\s*"([^"]+)"'),
                                    r.error_msg, case when r.timed_out then 'No answer from WhatsApp' end, 'WhatsApp answered ' || r.status_code), 300) end
  from net._http_response r where r.id = l.request_id and l.status = 'queued';
  update public.otp_log set status = 'failed', error = 'No answer from WhatsApp' where status = 'queued' and created_at < now() - interval '5 hours';
  return json_build_object(
    'provider', coalesce((select value from public.site_settings where key = 'wa_provider'), 'meta'),
    'number', (select value from public.site_settings where key = 'wa_number'),
    'namespace', (select value from public.site_settings where key = 'wa_namespace'),
    'phone_id', (select value from public.site_settings where key = 'wa_phone_id'),
    'template', coalesce((select value from public.site_settings where key = 'wa_template'), 'rentilla_login'),
    'lang', coalesce((select value from public.site_settings where key = 'wa_lang'), 'en'),
    'token_saved', (select updated_at from public.site_settings where key = 'wa_token_saved'),
    'token_provider', (select coalesce((select value from public.site_settings where key = 'wa_token_provider'), 'meta')
                       where exists (select 1 from public.site_settings where key = 'wa_token_saved')),
    'ready', public.wa_ready(),
    'on', public.login_channel() = 'whatsapp',
    'sent_24h', (select count(*) from public.otp_log where created_at > now() - interval '24 hours' and status in ('queued', 'sent')),
    'team_24h', (select count(*) from public.otp_log where created_at > now() - interval '24 hours' and status = 'team'),
    'recent', coalesce((select json_agg(x) from (select l.created_at as at, 'xxxxxx' || right(l.phone, 4) as phone, l.kind, l.status, l.error
                                                 from public.otp_log l order by l.id desc limit 15) x), '[]'::json));
end $$;

revoke execute on function public.my_account() from public, anon;
revoke execute on function public.my_place_order(jsonb) from public, anon;
revoke execute on function public.my_profile_save(jsonb) from public, anon;
revoke execute on function public.my_doc_saved(text, text) from public, anon;
revoke execute on function public.my_location(text, jsonb) from public, anon;
revoke execute on function public.my_autopay_check(text) from public, anon;
revoke execute on function public.check_doc(text, text, boolean, text) from public, anon;
revoke execute on function public.save_whatsapp(jsonb) from public, anon;
revoke execute on function public.login_codes_now(text) from public, anon;
revoke execute on function public.login_channel() from public;
revoke execute on function public.wa_test(text) from public, anon;
revoke execute on function public.wa_setup() from public, anon;
grant execute on function public.my_account() to authenticated;
grant execute on function public.my_place_order(jsonb) to authenticated;
grant execute on function public.my_profile_save(jsonb) to authenticated;
grant execute on function public.my_doc_saved(text, text) to authenticated;
grant execute on function public.my_location(text, jsonb) to authenticated;
grant execute on function public.my_autopay_check(text) to authenticated;
grant execute on function public.check_doc(text, text, boolean, text) to authenticated;
grant execute on function public.save_whatsapp(jsonb) to authenticated;
grant execute on function public.login_codes_now(text) to authenticated;
grant execute on function public.login_channel() to anon, authenticated;
grant execute on function public.wa_test(text) to authenticated;
grant execute on function public.wa_setup() to authenticated;
