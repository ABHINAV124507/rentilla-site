# Rentilla website (rentilla.in)

Furniture & appliance rental website for Delhi NCR and 300 km around.

## What's where
- `docs/` – the live website (GitHub Pages serves this folder at rentilla.in)
  - `docs/config.js` – the only settings file: Supabase project URL + public (publishable/anon) key
  - `docs/admin/` – orders dashboard · `docs/admin/products/` – products, prices and photos
  - `docs/order/` – online order page (link this from WhatsApp / Instagram ads)
- `supabase/setup.sql` – run once in Supabase → SQL Editor (safe to run again)
- `build.py`, `orders.py`, `admin_products.py` – generate the pages (`python3 build.py`)
- `vendor/` – pinned copy of the Supabase browser client (v2.119.2, MIT licence)

## Day-to-day
Prices, names, photos and show/hide are changed in **rentilla.in/admin/products** – no code needed.
Orders arrive in **rentilla.in/admin**.

## Security
- Only the public key goes in `config.js`. Never commit the Supabase secret/service_role key or database password.
- Only emails listed in the `admins` table (founder@rentilla.in, sales@rentilla.in) can edit products or see orders.
