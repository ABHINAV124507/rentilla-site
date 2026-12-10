# Rentilla website (rentilla.in)

Furniture & appliance rental website for Delhi NCR and nearby cities (larger orders can go further).

## What's where
- `docs/` – the live website (GitHub Pages serves this folder at rentilla.in)
  - `docs/config.js` – the only settings file: Supabase project URL + public (publishable/anon) key
  - `docs/admin/` – orders dashboard · `docs/admin/products/` – products, prices and photos
  - `docs/order/` – online order page (link this from WhatsApp / Instagram ads)
- `supabase/setup.sql` – a brand-new database, run once in Supabase → SQL Editor (safe to run again)
- `supabase/upgrade.sql` – for the existing database: visitor counter, founder discounts, rent payments, complaints, order map, live van tracking, reminder emails and rent autopay (run once, safe to run again)
- `supabase/functions/` – the two Razorpay autopay Edge Functions (deployed from the Supabase dashboard)
- `docs/profile/` – customers' own page (made by `account.py` + `src/account.js`, database in `src/account.sql`): they log in with their mobile number and a 6-digit code (on WhatsApp once that's switched on; until then the founder reads it out from the dashboard), then for each order see the rent and deposit (set by the founder: deposit 2 months' rent unless changed in the dashboard; the page refreshes itself, so a change made at the door shows within seconds), fill in their details, upload documents (Aadhaar front and back, PAN, selfie, rent agreement or electricity bill, office/college/business ID), give the exact location and the landlord's contact, and start rent autopay. `/profile/?demo` shows it with sample data
- `docs/track/` – customers track their order (status, the van live on a map, rent paid-until) · `docs/driver/?run=…` – the driver's phone shares the van's location
- `docs/furniture-for-rent/<town>/` – Google Ads landing pages for "furniture for rent in <town>", one per town within 100 km of central Delhi (made by `adlp.py`; list of all of them at `/furniture-for-rent/`). Kept out of Google search and the sitemap; the booking links carry the ad's tags (`utm_content=lp-<town>`) so each order shows where it came from
- `src/` – scripts for the dashboard, orders map, tracking and driver pages · `vendor/leaflet` – map library (Leaflet 1.9.4, BSD-2) · `vendor/pincodes.json` – map position of every delivery-area pincode
- `.github/workflows/nightly-catalogue.yml` – every night at 3 am India time, rebuilds the pages from the live products (also runnable by hand under Actions)
- `build.py`, `orders.py`, `admin_products.py`, `adlp.py` – generate the pages (`python3 build.py`)
- `paybadge.py` + `docs/img/razorpay/` – Razorpay's official "Payments Powered by Razorpay" badge (Razorpay's own files, unchanged) in every footer, the plan box, the order page, the tracker's autopay box, the autopay page and the ad landing pages
- `vendor/` – pinned copy of the Supabase browser client (v2.119.2, MIT licence)
- `docs/fonts/` – self-hosted Inter, Playfair Display and Krona One (SIL Open Font Licence, files in the same folder)
- Delivery zone for the pincode checker: `pin_prefixes` in `CONFIG` at the top of `build.py` (first digits of each pincode)
- Minimum order outside Delhi NCR: `min_order` (₹ per month) and `near_pin_prefixes` (Delhi NCR pincodes with no minimum) in `CONFIG`.
  Orders below the minimum, or from outside the delivery zone, arrive in the dashboard marked "Special request".
- Photos are served as WebP; `build.py` makes a .webp copy of every .jpg/.png in `docs/img` (originals are kept), except Razorpay's badge

## Day-to-day
Prices, names, photos and show/hide are changed in **rentilla.in/admin/products** – no code needed.
Orders arrive in **rentilla.in/admin**: list, map (pins coloured by payment due, late payment, complaint, out for delivery) and vans.
Only founder@rentilla.in sees the Discount button; the database refuses discounts and price changes from any other login.
Delivery run: tick "Add to a van" on orders → Start delivery run → send the driver link. The driver keeps that page open while driving.
Payment reminder emails (Reminders tab): the database itself (pg_cron + pg_net) emails each customer from sales@rentilla.in through Resend,
3 days before and on the due date, between 8:30 and 10:30 am; the founder sets the UPI ID, the Resend key (kept in Supabase Vault) and the on/off switch.
The email's pay button opens the customer's tracking page, which shows the amount, a UPI app button and a QR code. Source: `src/reminders.sql`.
At delivery: open the order → Customer profile → Send on WhatsApp (the link is rentilla.in/profile/?o=RNT-…). When the customer asks for a login code, it shows in that
panel under "Login code" for 5 minutes (founder login only): read it out, or send it only to the same number. Mark the order Delivered and record the first payment;
the customer's "Set up autopay" button then works by itself. A discount or a different deposit: order → Discount & deposit (founder login only); the customer's page shows it within seconds.
Login codes (Reminders tab → Login codes): every code also shows to the founder for 5 minutes. To send them on WhatsApp too, choose MSG91 (keeps 8510006470 on the
WhatsApp Business app: MSG91 → WhatsApp → connect it as "WhatsApp Business App", then save the number and the MSG91 authkey) or Meta's Cloud API (phone number ID and
a permanent access token). The key is kept in Supabase Vault. Meta allows the "authentication" template (default name rentilla_login, language en, copy-code button) only
once the business is verified with Meta. Send a test code, then tick "Send login codes to customers on WhatsApp". In Supabase: Authentication → Sign In / Providers → Phone on,
Authentication → Hooks → Send SMS = Postgres function public.hook_send_sms, and Before User Created = public.hook_before_user_created (new logins only for Indian mobile numbers).
After changing `build.py`, rebuild with `RENTILLA_DOMAIN=rentilla.in python3 build.py` (it never overwrites `config.js`).

## Rent autopay (Razorpay)
Customers can approve a monthly UPI AutoPay, card or bank mandate once; the rent is then debited on the due date and recorded by itself.
- Set up from an order in the dashboard: **Autopay** → Create autopay link (after delivery, once the first payment is recorded and the next
  due date is at least 2 days away). The link is emailed and can be sent on WhatsApp; the order's tracking page shows it too.
- `supabase/functions/razorpay-autopay` – the dashboard's create / refresh / cancel buttons (checks the login is on the team).
- `supabase/functions/razorpay-webhook` – Razorpay reports approvals, debits, failures and cancellations here (signature checked).
- `src/autopay.sql` (part of setup.sql / upgrade.sql) – the autopay tables, recording each debit once, and the customer emails:
  link, reminder after 2 days, confirmation, notice 3 days before each debit, receipt, failed debit, stopped, cancelled, finished.
- Keys: `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` live only in Supabase → Edge Functions → Secrets.
  They are never in this repository, the database or the website. Test keys (rzp_test_) and live keys (rzp_live_) both work;
  each autopay remembers which mode made it.
- Marking an order Returned or Cancelled cancels its autopay. Anything debited after that is flagged to founder@rentilla.in for a refund.
- Customer-facing rules: rentilla.in/autopay/, /terms/#autopay, /refund-cancellation/, /shipping-delivery/.

## Security
- Only the public key goes in `config.js`. Never commit the Supabase secret/service_role key or database password.
- Only emails listed in the `admins` table (founder@rentilla.in, sales@rentilla.in) can edit products or see orders.
- Razorpay keys and the webhook secret are Edge Function secrets only. The webhook refuses any request without Razorpay's signature,
  and the autopay database functions can be run only by the two Edge Functions, never from the website.
- The admin pages carry a Content Security Policy (only their own scripts, our files and Supabase) and stay blank if another site frames them.
