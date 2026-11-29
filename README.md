# Rentilla website (rentilla.in)

Furniture & appliance rental website for Delhi NCR and nearby cities (larger orders can go further).

## What's where
- `docs/` – the live website (GitHub Pages serves this folder at rentilla.in)
  - `docs/config.js` – the only settings file: Supabase project URL + public (publishable/anon) key
  - `docs/admin/` – orders dashboard · `docs/admin/products/` – products, prices and photos
  - `docs/order/` – online order page (link this from WhatsApp / Instagram ads)
- `supabase/setup.sql` – a brand-new database, run once in Supabase → SQL Editor (safe to run again)
- `supabase/upgrade.sql` – for the existing database: visitor counter, founder discounts, rent payments, complaints, order map and live van tracking (run once, safe to run again)
- `docs/track/` – customers track their order (status, the van live on a map, rent paid-until) · `docs/driver/?run=…` – the driver's phone shares the van's location
- `src/` – scripts for the dashboard, orders map, tracking and driver pages · `vendor/leaflet` – map library (Leaflet 1.9.4, BSD-2) · `vendor/pincodes.json` – map position of every delivery-area pincode
- `.github/workflows/nightly-catalogue.yml` – every night at 3 am India time, rebuilds the pages from the live products (also runnable by hand under Actions)
- `build.py`, `orders.py`, `admin_products.py` – generate the pages (`python3 build.py`)
- `vendor/` – pinned copy of the Supabase browser client (v2.119.2, MIT licence)
- `docs/fonts/` – self-hosted Inter, Playfair Display and Krona One (SIL Open Font Licence, files in the same folder)
- Delivery zone for the pincode checker: `pin_prefixes` in `CONFIG` at the top of `build.py` (first digits of each pincode)
- Minimum order outside Delhi NCR: `min_order` (₹ per month) and `near_pin_prefixes` (Delhi NCR pincodes with no minimum) in `CONFIG`.
  Orders below the minimum, or from outside the delivery zone, arrive in the dashboard marked "Special request".
- Photos are served as WebP; `build.py` makes a .webp copy of every .jpg/.png in `docs/img` (originals are kept)

## Day-to-day
Prices, names, photos and show/hide are changed in **rentilla.in/admin/products** – no code needed.
Orders arrive in **rentilla.in/admin**: list, map (pins coloured by payment due, late payment, complaint, out for delivery) and vans.
Only founder@rentilla.in sees the Discount button; the database refuses discounts and price changes from any other login.
Delivery run: tick "Add to a van" on orders → Start delivery run → send the driver link. The driver keeps that page open while driving.
Payment reminder emails (Reminders tab): the database itself (pg_cron + pg_net) emails each customer from sales@rentilla.in through Resend,
3 days before and on the due date, between 8:30 and 10:30 am; the founder sets the UPI ID, the Resend key (kept in Supabase Vault) and the on/off switch.
The email's pay button opens the customer's tracking page, which shows the amount, a UPI app button and a QR code. Source: `src/reminders.sql`.
After changing `build.py`, rebuild with `RENTILLA_DOMAIN=rentilla.in python3 build.py` (it never overwrites `config.js`).

## Security
- Only the public key goes in `config.js`. Never commit the Supabase secret/service_role key or database password.
- Only emails listed in the `admins` table (founder@rentilla.in, sales@rentilla.in) can edit products or see orders.
- The admin pages carry a Content Security Policy (only their own scripts, our files and Supabase) and stay blank if another site frames them.
