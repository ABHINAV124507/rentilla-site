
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
      jsonb_build_object('p', 'Questions? Reply to this email or WhatsApp us on __PHONE__.'));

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
      jsonb_build_object('p', 'Questions? Reply to this email or WhatsApp us on __PHONE__.'));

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
      jsonb_build_object('p', 'Questions? Reply to this email or WhatsApp us on __PHONE__.'));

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
      jsonb_build_object('p', 'To avoid paying twice, please don’t pay separately while we retry. If you’d rather pay another way, WhatsApp us on __PHONE__ first so we can make sure you pay only once.'));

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
      jsonb_build_object('p', 'Questions? Reply to this email or WhatsApp us on __PHONE__.'));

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
      jsonb_build_object('p', 'Didn’t ask for this? Reply to this email or WhatsApp us on __PHONE__.'));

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
