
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
    || '<p style="margin:0;font-size:14px;line-height:1.5;color:#33423a">Questions? Reply to this email or WhatsApp us on __PHONE__.</p>'
    || '</td></tr><tr><td style="padding:14px 24px;background:#f7f9f7;color:#6b7a70;font-size:12px;line-height:1.5">Rentilla · furniture and appliances on rent · <a href="https://rentilla.in" style="color:#1d7a45">rentilla.in</a><br>'
    || 'You are getting this because you rent from Rentilla (order ' || html_esc(o.code) || ').</td></tr></table></td></tr></table></body></html>';
  txt := 'Hi ' || first || ',' || chr(10) || chr(10) || head || chr(10) || chr(10)
    || 'Amount: ' || amount || chr(10) || 'Due date: ' || day_txt || chr(10) || 'Order: ' || o.code || chr(10) || 'Items: ' || coalesce(items, '') || chr(10) || chr(10)
    || 'Pay by UPI: ' || link || chr(10)
    || case when upi is not null then 'Or pay from any UPI app to ' || upi || ' (' || payee || ') with ' || o.code || ' in the note.' || chr(10) else '' end
    || chr(10) || 'Already paid? Thank you, please ignore this email.' || chr(10)
    || case when offer then 'Tired of paying every month? Reply "autopay" and we’ll send you a secure link to pay automatically. It’s free and you can cancel any time.' || chr(10) else '' end
    || 'Questions? Reply to this email or WhatsApp us on __PHONE__.'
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
