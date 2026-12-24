#!/usr/bin/env python3
"""Rentilla.in static site generator (catalogue edition).
Outputs ./site2/ : index.html, rent/<city>/index.html for every city within 300 km
of Delhi, sitemap.xml, robots.txt. Product photos live in ./site2/img/.
Edit CONFIG / CATS / CITIES and re-run:  python3 build.py
"""
import json, math, os, html, datetime, shutil, re
import orders
import admin_products
import blog
import citylocal
import citypages
import cityadvice
import cityfurniture
import citycost
import cityguides
import adlp
import paybadge
import account

CONFIG = {
    "domain": "https://rentilla.in",
    "brand": "Rentilla",
    "phones": ["8510006470", "8510006430"],
    "whatsapp": "918510006470",
    "instagram": "https://instagram.com/rentilla.india",
    "insta_handle": "@rentilla.india",
    "email": "sales@rentilla.in",
    "complaints": "complaints@rentilla.in",
    "founder": "founder@rentilla.in",
    "founder_name": "Abhinav Gupta",
    "founder_city": "New Delhi",
    # shown on the contact page (payment partners ask for the business's legal details)
    "legal_name": "M/s Rentilla India",    # as in the partnership deed (11 March 2026); Rentilla is its trading name
    "legal_form": "a registered partnership firm (GST registered)",
    "office_address": "3rd Floor, 30 & 31, Pocket 9, Rohini Sector 21, New Delhi, Delhi 110086",   # principal place of business, as on the GST certificate
    "radius_km": 350,                 # city pages for places within about 350 km of Delhi
    # Start of every pincode in the usual delivery area (about 350 km by road from Delhi).
    # Pincodes outside it can still send a special order request; the team confirms case by case.
    "pin_prefixes": ["110", "121", "122", "123", "124", "125", "126", "127", "131", "132", "133", "134", "135", "136",
                     "140", "147", "148", "160", "173", "201", "202", "203", "204", "205", "207", "243", "244", "245",
                     "246", "247", "248", "249", "250", "251", "263", "281", "282", "283", "301", "302", "303", "321",
                     "328", "331", "332", "333", "476",
                     "141", "151", "171", "206", "242", "2620", "322", "474", "477"],
    # Delhi NCR core (within about 50 km of central Delhi): no minimum order. Everywhere else: min_order per month.
    "near_km": 50,
    "min_order": 2000,
    "near_pin_prefixes": ["110", "201", "122", "1210", "121101", "1310", "124501", "124507", "203207", "250609"],
    "package_from": 2500,
    # Supabase project (Settings > API). Leave empty for demo mode.
    "supabase_url": "",
    "supabase_anon_key": "",
}
OUT = os.environ.get("RENTILLA_OUT", "docs")          # the website folder GitHub Pages serves
SQL_DIR = os.environ.get("RENTILLA_SQL_DIR", "supabase")  # database setup (not served on the website)
PAGE_404 = """<!DOCTYPE html><html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Page not found | Rentilla</title><meta name="robots" content="noindex"><link rel="icon" href="/img/favicon.png">
<style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#0d2518;color:#eef2ec;font:17px/1.6 system-ui,sans-serif;text-align:center;padding:24px}
img{width:96px;height:96px;border-radius:50%}h1{font:700 34px Georgia,serif;margin:16px 0 6px}a{display:inline-block;margin:8px;padding:12px 22px;border-radius:999px;background:#e9a324;color:#1b1407;text-decoration:none;font-weight:700}a.l{background:none;color:#fff;border:1px solid #ffffff55}</style></head>
<body><main><img src="/img/logo-96.png" alt="Rentilla" width="72" height="72"><h1>Page not found</h1><p>The page you were looking for has moved.</p>
<a href="/">Go to Rentilla home</a><a class="l" href="/order/">Book online</a><a class="l" href="https://wa.me/918510006470">WhatsApp us</a></main></body></html>"""
FONT_CSS = '@font-face{font-family:Inter;src:url(/fonts/inter.woff2) format("woff2");font-weight:100 900;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}@font-face{font-family:Inter;src:url(/fonts/inter-rupee.woff2) format("woff2");font-weight:100 900;font-display:swap;unicode-range:U+20B9}@font-face{font-family:"Playfair Display";src:url(/fonts/playfair.woff2) format("woff2");font-weight:400 900;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}@font-face{font-family:"Playfair Display";src:url(/fonts/playfair-rupee.woff2) format("woff2");font-weight:400 900;font-display:swap;unicode-range:U+20B9}@font-face{font-family:"Playfair Display";src:url(/fonts/playfair-italic.woff2) format("woff2");font-weight:400 900;font-style:italic;font-display:swap;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD}@font-face{font-family:"Krona One";src:url(/fonts/krona-one.woff2) format("woff2");font-weight:400;font-display:swap}\n'
CONFIG_JS = """// Rentilla settings: paste your Supabase details here (Supabase > Project Settings > API).
// Use ONLY the public key ("Publishable key" sb_publishable_... or legacy "anon public").
// NEVER put the secret / service_role key or your database password here.
window.RENTILLA_CONFIG = {
  supabaseUrl: "",      // e.g. "https://abcdxyzcompany.supabase.co"
  supabaseAnonKey: ""   // publishable key (sb_publishable_...) or legacy anon public key
};
"""
HUB = (28.6139, 77.2090)

# (key, image no., tag, name, monthly price, bullets) ; one monthly plan, 6-month lock-in
CATS = [
 ("beds", "Beds &", "Mattresses", "Bedroom", [
  ("sb63",3,"Single bed","Single Bed without Storage — 6×3",300,["Premium seasoned solid wood","Strong hardware & joinery","Mattress size: 6×3 ft"]),
  ("sb64",4,"Single bed","Single Bed without Storage — 6×4",400,["Durable wood construction","Clean minimalist design","Mattress size: 6×4 ft"]),
  ("sbs63",5,"Single bed + storage","Single Bed with Storage — 6×3",350,["Space-saving storage design","Ideal for compact bedrooms","Mattress size: 6×3 ft"]),
  ("sbs64",6,"Single bed + storage","Single Bed with Storage — 6×4",500,["Built-in storage compartment","Strong frame, long-term use","Mattress size: 6×4 ft"]),
  ("db66",8,"Double bed","Double Bed without Storage — 6×6",700,["Spacious sleeping area","Mattress: 6×6 ft"]),
  ("db665",9,"Double bed","Double Bed without Storage — 6×6.5",700,["Practical modern design","Mattress: 6×6.5 ft"]),
  ("db67",10,"Double bed","Double Bed without Storage — 6×7",800,["Extra sleeping space","Mattress: 6×7 ft"]),
  ("dbs66",11,"With storage","Double Bed with Storage — 6×6",800,["Under-bed storage","Mattress: 6×6 ft"]),
  ("dbs665",12,"With storage","Double Bed with Storage — 6×6.5",900,["Smart storage design","Mattress: 6×6.5 ft"]),
  ("dbs67",13,"With storage","Double Bed with Storage — 6×7",1000,["King-size with storage","Mattress: 6×7 ft"]),
  ("m63",14,"Mattress","Mattress — Single 6×3",200,["Comfortable daily support","For 6×3 ft beds"]),
  ("m64",15,"Mattress","Mattress — Single 6×4",300,["Extra-width comfort","For 6×4 ft beds"]),
 ]),
 ("sofas", "Sofa", "Collection", "Living room", [
  ("s1",29,"Sofa","Single Seater Sofa",200,["Comfortable single seating","Durable upholstery"]),
  ("s2",30,"Sofa","Twin Seater Sofa",400,["Comfortable for 2","For apartments & studios"]),
  ("s3",31,"Sofa","3 Seater Sofa",600,["Premium quality fabric","High-density foam cushioning"]),
  ("s4",32,"Sofa","4 Seater Sofa",800,["Spacious seating for 4","For homes & shared flats"]),
  ("s5",33,"Sofa","5 Seater Sofa",1000,["Family-friendly design","For larger living rooms"]),
  ("s7",34,"Sofa","7 Seater Sofa",1400,["Large seating capacity","Table Rs. 200 (separate)"]),
 ]),
 ("dining", "Coffee &", "Dining Tables", "Dining & living", [
  ("ct",24,"Living","Coffee Table",200,["Compact and functional","Suitable for living rooms"]),
  ("dt2",25,"Dining","Dining Table — For 2",400,["Space-saving dining solution","For compact homes"]),
  ("dt4",26,"Dining","Dining Table — For 4",1000,["Comfortable for 4","Durable & stable build"]),
  ("dt6",27,"Dining","Dining Table — For 6",1500,["Seating for 6","Ideal for family dining"]),
 ]),
 ("study", "Study Tables &", "Chairs", "Workspace & seating", [
  ("st1",17,"Study","Basic Study Table",100,["Compact functional design","Ideal for study corners"]),
  ("st2",18,"Study","Study Table with Drawers",200,["Spacious work surface","Storage drawer for essentials"]),
  ("ch1",19,"Chair","Economic Office Chair",150,["Comfortable seat design","Study & office use"]),
  ("ch2",20,"Chair","Economic Revolving Chair",300,["Revolving base for mobility","Ideal for home office"]),
  ("ch3",21,"Chair","Wooden Chair",50,["Strong wooden build","Multipurpose use"]),
  ("ch4",22,"Chair","Plastic Chairs (Set of 4)",100,["Lightweight & durable","Indoor & outdoor use"]),
 ]),
 ("storage", "Wardrobes &", "Dressing Tables", "Storage & bedroom", [
  ("w1",36,"Wardrobe","Wardrobe Small — 6×2×5",400,["Compact storage","Strong engineered wood"]),
  ("w2",37,"Wardrobe","Wardrobe Medium — 4.5×2×6",600,["Balanced storage layout","Durable & easy to maintain"]),
  ("w3",38,"Wardrobe","Wardrobe Large — 8×2×8",1000,["Large storage capacity","Hanging & shelf utility"]),
  ("a1",39,"Almirah","Almirah Small",500,["Compact storage","Multipurpose usability"]),
  ("a2",40,"Almirah","Almirah Medium",600,["Organized storage","Durable functional design"]),
  ("d1",41,"Dressing table","Dressing Table with Door",200,["Mirror with enclosed storage","Practical organized design"]),
  ("d2",42,"Dressing table","Dressing Table — Full Size Mirror",150,["Full-length mirror","Compact & functional"]),
  ("d3",43,"Dressing table","Dressing Table — Mirror & Shelves",100,["Mirror with open shelves","Space-saving design"]),
 ]),
 ("laundry", "Refrigeration &", "Laundry", "Appliances & kitchen", [
  ("f1",44,"Refrigerator","Refrigerator — Single Door",500,["Approx. 190 L capacity","Toughened glass shelves","Energy-efficient cooling"]),
  ("f2",45,"Refrigerator","Refrigerator — Double Door",800,["Separate freezer section","Spacious storage layout","For larger households"]),
  ("wm1",46,"Washing machine","Washing Machine — Semi Auto",500,["6 kg capacity","Portable wheels","Multiple wash programs"]),
  ("wm2",47,"Washing machine","Washing Machine — Fully Auto",600,["Fully automatic convenience","Efficient wash performance"]),
  ("ro",48,"Water purifier","R/O Water Purifier",500,["Multi-stage RO purification","Storage tank included"]),
  ("gy",49,"Geyser","Geyser — Wall Mount",500,["Fast water heating","Compact wall-mount design"]),
 ]),
 ("kitchen", "Cooking &", "Kitchen", "Appliances & kitchen", [
  ("ind",50,"Cooktop","Induction Cooktop",250,["Fast heating","Energy-efficient cooking","Compact and portable"]),
  ("g2",51,"Gas stove","Gas Stove — 2 Burner",200,["Two-burner convenience","Durable steel body"]),
  ("g3",52,"Gas stove","Gas Stove — 3 Burner",300,["Three-burner setup","For family cooking"]),
  ("mw",53,"Microwave","Microwave Oven",500,["Quick heating & reheating","Compact kitchen utility"]),
  ("ex",54,"Exhaust","Kitchen Exhaust Fan",100,["Better kitchen ventilation","Easy maintenance"]),
 ]),
 ("cooling", "Cooling &", "Heating", "Climate & comfort", [
  ("co",58,"Cooler","Air Cooler — Portable",400,["Efficient room cooling","Portable and practical"]),
  ("ht",59,"Heater","Room Heater",200,["Fast heating","Bedrooms & small spaces"]),
 ]),
 ("screens", "Screens &", "Lighting", "Electronics & lighting", [
  ("tv32",60,"Television","TV — 32 Inch",500,["Clear picture quality","For compact rooms"]),
  ("tv42",61,"Television","TV — 42 Inch",800,["Larger display size","For living rooms"]),
  ("fan",62,"Ceiling fans","Ceiling Fans (Set of 2)",200,["Reliable air circulation","Daily-use comfort"]),
  ("tl",63,"Lighting","Tube Light",50,["Essential room illumination","Easy installation"]),
  ("bl",64,"Lighting","Light Bulbs (Set of 4)",100,["Set of 4 bulbs","Economical lighting"]),
 ]),
]
ITEMS = [dict(key=i[0], img=i[1], tag=i[2], name=i[3], price=i[4], bullets=i[5],
              unit=(i[6] if len(i) > 6 else "mo"), cat=c[0]) for c in CATS for i in c[4]]
MIN_PRICE = min(i["price"] for i in ITEMS)
CAT_TITLES = {c[0]: ((c[1].rstrip(" &") + " & " + c[2]) if "&" in c[1] else c[1] + " " + c[2]) for c in CATS}

# Actual photos of Rentilla stock (edited), files in img/real/ (1200 px) and img/real/t/ (thumbnails)
PHOTOS = {
 "double-bed-with-storage-velvet-1": "Double bed with storage, velvet upholstery",
 "double-bed-with-storage-velvet-2": "Double bed with two single mattresses",
 "double-bed-with-storage-velvet-3": "Double bed with storage, front view",
 "double-bed-with-storage-wood": "Double bed with storage, wood finish",
 "red-velvet-sofa-3-seater": "3 seater sofa, red velvet",
 "red-velvet-sofa-single-seater": "Single seater sofa, red velvet",
 "red-velvet-sofa-detail": "Red velvet sofa set",
 "lg-double-door-fridge": "LG double door refrigerator",
 "double-door-fridge-graphite": "Double door refrigerator, graphite",
 "lg-single-door-fridge-wine": "LG single door refrigerator",
 "whirlpool-single-door-fridge": "Whirlpool single door refrigerator",
 "samsung-single-door-fridge": "Samsung single door refrigerator",
 "lg-single-door-fridge-grey": "LG single door refrigerator, grey",
 "lg-single-door-fridge-inside-2": "Single door refrigerator, inside",
 "lg-single-door-fridge-inside-1": "Single door refrigerator, shelves",
 "ro-uv-water-purifier": "RO + UV water purifier, sealed",
 "ro-water-purifier-box": "RO water purifier in its box",
 "revolving-office-chair-red": "Revolving office chair",
 "single-bed-study-table-room": "Single bed, study table and office chair",
 "double-bed-room-setup": "Furnished bedroom with double bed",
}
REAL = {
 "dbs66": ["double-bed-with-storage-velvet-1", "double-bed-with-storage-velvet-2", "double-bed-with-storage-velvet-3", "double-bed-with-storage-wood"],
 "s3": ["red-velvet-sofa-3-seater", "red-velvet-sofa-detail"],
 "s1": ["red-velvet-sofa-single-seater", "red-velvet-sofa-detail"],
 "ch2": ["revolving-office-chair-red", "single-bed-study-table-room"],
 "f1": ["lg-single-door-fridge-wine", "whirlpool-single-door-fridge", "samsung-single-door-fridge", "lg-single-door-fridge-grey", "lg-single-door-fridge-inside-2", "lg-single-door-fridge-inside-1"],
 "f2": ["lg-double-door-fridge", "double-door-fridge-graphite"],
 "ro": ["ro-uv-water-purifier", "ro-water-purifier-box"],
}
# order of the "Actual photos" gallery (first 8 shown as tiles, all in the viewer)
GALLERY = ["double-bed-with-storage-velvet-1", "red-velvet-sofa-3-seater", "lg-double-door-fridge", "lg-single-door-fridge-wine",
           "ro-uv-water-purifier", "revolving-office-chair-red", "single-bed-study-table-room", "double-bed-room-setup",
           "double-bed-with-storage-wood", "red-velvet-sofa-single-seater", "whirlpool-single-door-fridge", "samsung-single-door-fridge",
           "double-door-fridge-graphite", "lg-single-door-fridge-grey", "lg-single-door-fridge-inside-2", "double-bed-with-storage-velvet-2",
           "double-bed-with-storage-velvet-3", "red-velvet-sofa-detail", "ro-water-purifier-box", "lg-single-door-fridge-inside-1"]
def _widths():
    """Pixel widths of our own photos: {file: (small width, thumbnail width)} for srcset."""
    from PIL import Image
    here = os.path.dirname(os.path.abspath(__file__)); out = {}
    for f in sorted(os.listdir(os.path.join(here, "docs/img/real/s"))):
        if f.endswith(".jpg") and os.path.exists(os.path.join(here, "docs/img/real/t", f)):
            out[f] = (Image.open(os.path.join(here, "docs/img/real/s", f)).size[0], Image.open(os.path.join(here, "docs/img/real/t", f)).size[0])
    return out
SRCW = _widths()
SIZES = "(max-width:520px) 45vw, 300px"
def srcset(u, pre):
    name = os.path.basename(u)
    if not u.startswith("img/real/") or name not in SRCW: return ""
    sw, tw = SRCW[name]; w = name.rsplit(".", 1)[0] + ".webp"
    return f' srcset="{pre}img/real/s/{w} {sw}w, {pre}img/real/t/{w} {tw}w" sizes="{SIZES}"'

def wp(u):
    """Our own photos are served as WebP (the .jpg originals stay for old links and the product database)."""
    return re.sub(r"^((?:\.\./)*img/.+)\.(?:jpe?g|png)$", r"\1.webp", u)

def thumb(u):
    """Small version of a photo path: img/real/x.jpg -> img/real/t/x.jpg (uploaded photos use <name>-t.jpg)."""
    if u.startswith("img/real/") and not u.startswith("img/real/t/"): return u.replace("img/real/", "img/real/t/", 1)
    if re.search(r"/storage/v1/object/public/products/.+\.jpg$", u) and not u.endswith("-t.jpg"): return u[:-4] + "-t.jpg"
    return u
def isrc(u, pre):
    """Address of a photo on a page: photos uploaded from the admin are full https links, our own are WebP files."""
    return u if u.startswith("https://") else f"{pre}{wp(u)}"
CAPTION = {f"img/real/{k}.jpg": v for k, v in PHOTOS.items()}
for _i in ITEMS:
    _i["real"] = REAL.get(_i["key"], [])
    _i["images"] = [f"img/real/{r}.jpg" for r in _i["real"]] or [f"img/p{_i['img']}.jpg"]
    _i["thumb"] = thumb(_i["images"][0])
STATIC_ITEMS, STATIC_CATS = [dict(i) for i in ITEMS], list(CATS)   # the original catalogue: seeds a new database

# ---------- Live catalogue: rebuild the pages from the products edited in /admin/products/ ----------
# RENTILLA_LIVE=1 (the nightly GitHub Action) reads them from Supabase; RENTILLA_PRODUCTS_JSON=<file> reads a saved copy.
def live_rows():
    f = os.environ.get("RENTILLA_PRODUCTS_JSON")
    if f: return json.load(open(f))
    if os.environ.get("RENTILLA_LIVE") != "1": return None
    import urllib.request
    cfg = open(os.path.join(OUT, "config.js")).read()
    url = re.search(r'supabaseUrl:\s*"([^"]+)"', cfg).group(1); key = re.search(r'supabaseAnonKey:\s*"([^"]+)"', cfg).group(1)
    req = urllib.request.Request(url.rstrip("/") + "/rest/v1/products?select=key,name,category,tag,price,features,images,sort&active=eq.true&order=sort.asc",
                                 headers={"apikey": key, "User-Agent": "rentilla-nightly-build"})
    return json.load(urllib.request.urlopen(req, timeout=60))

def _ok_url(u): return isinstance(u, str) and bool(re.match(r'^https://[^\s"\'<>]+$', u) or re.match(r"^img/[\w/.-]+$", u))
def _live_item(r, cat):
    imgs = [u for u in (r.get("images") or []) if _ok_url(u)] or ["img/logo.png"]
    real = [m.group(1) for u in imgs for m in [re.match(r"^img/real/([\w.-]+)\.jpg$", u)] if m]
    pimg = next((int(m.group(1)) for u in imgs for m in [re.match(r"^img/p(\d+)\.jpg$", u)] if m), 0)
    return dict(key=r["key"], img=pimg, tag=r.get("tag") or "", name=r["name"], price=int(r["price"]), bullets=[str(x) for x in (r.get("features") or [])][:8],
                unit="mo", cat=cat, real=real, images=imgs, thumb=thumb(imgs[0]))

def apply_live(rows):
    """Swap the built-in catalogue for the live one: same categories in the same order, new admin categories at the end."""
    global MIN_PRICE, CAT_TITLES
    rows = [r for r in (rows or []) if isinstance(r, dict) and r.get("key") and r.get("name") and isinstance(r.get("price"), (int, float))]
    if not rows: return 0
    groups = {}
    for r in rows: groups.setdefault(r.get("category") or "More", []).append(r)
    cats, items = [], []
    for c in STATIC_CATS:
        rs_ = groups.pop(c[0], [])
        if rs_: cats.append(c); items += [_live_item(r, c[0]) for r in rs_]
    for name, rs_ in groups.items():
        slug_ = "c-" + (re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "more")
        w = name.rsplit(" ", 1)
        cats.append((slug_, w[0] if len(w) > 1 else name, w[1] if len(w) > 1 else "", "New", []))
        items += [_live_item(r, slug_) for r in rs_]
    CATS[:] = cats; ITEMS[:] = items
    MIN_PRICE = min(i["price"] for i in ITEMS)
    CAT_TITLES = {c[0]: ((c[1].rstrip(" &") + " & " + c[2]) if "&" in c[1] else (c[1] + " " + c[2]).strip()) for c in CATS}
    return len(ITEMS)

CITIES = [
    ("Delhi","Delhi",28.6139,77.2090),("Noida","Uttar Pradesh",28.5355,77.3910),
    ("Greater Noida","Uttar Pradesh",28.4744,77.5040),("Ghaziabad","Uttar Pradesh",28.6692,77.4538),
    ("Gurugram","Haryana",28.4595,77.0266),("Faridabad","Haryana",28.4089,77.3178),
    ("Sonipat","Haryana",28.9931,77.0151),("Bahadurgarh","Haryana",28.6920,76.9240),
    ("Panipat","Haryana",29.3909,76.9635),("Karnal","Haryana",29.6857,76.9905),
    ("Kurukshetra","Haryana",29.9695,76.8783),("Ambala","Haryana",30.3782,76.7767),
    ("Yamunanagar","Haryana",30.1290,77.2674),("Panchkula","Haryana",30.6942,76.8606),
    ("Rohtak","Haryana",28.8955,76.6066),("Jind","Haryana",29.3159,76.3159),
    ("Hisar","Haryana",29.1492,75.7217),("Bhiwani","Haryana",28.7975,76.1322),
    ("Rewari","Haryana",28.1990,76.6194),("Palwal","Haryana",28.1487,77.3320),
    ("Kaithal","Haryana",29.8015,76.3998),("Chandigarh","Chandigarh",30.7333,76.7794),
    ("Mohali","Punjab",30.7046,76.7179),("Patiala","Punjab",30.3398,76.3869),
    ("Meerut","Uttar Pradesh",28.9845,77.7064),("Hapur","Uttar Pradesh",28.7306,77.7759),
    ("Bulandshahr","Uttar Pradesh",28.4070,77.8498),("Muzaffarnagar","Uttar Pradesh",29.4727,77.7085),
    ("Saharanpur","Uttar Pradesh",29.9680,77.5510),("Aligarh","Uttar Pradesh",27.8974,78.0880),
    ("Mathura","Uttar Pradesh",27.4924,77.6737),("Agra","Uttar Pradesh",27.1767,78.0081),
    ("Moradabad","Uttar Pradesh",28.8386,78.7733),("Rampur","Uttar Pradesh",28.8030,79.0250),
    ("Bareilly","Uttar Pradesh",28.3670,79.4304),("Haridwar","Uttarakhand",29.9457,78.1642),
    ("Roorkee","Uttarakhand",29.8543,77.8880),("Dehradun","Uttarakhand",30.3165,78.0322),
    ("Rishikesh","Uttarakhand",30.0869,78.2676),("Haldwani","Uttarakhand",29.2183,79.5130),
    ("Alwar","Rajasthan",27.5530,76.6346),("Bhiwadi","Rajasthan",28.2090,76.8606),
    ("Neemrana","Rajasthan",27.9881,76.3880),("Bharatpur","Rajasthan",27.2152,77.4890),
    ("Jaipur","Rajasthan",26.9124,75.7873),
    # hill stations, wildlife and heritage towns (Nov 2026)
    ("Shimla","Himachal Pradesh",31.1048,77.1734),("Kasauli","Himachal Pradesh",30.8986,76.9653),
    ("Chail","Himachal Pradesh",30.9670,77.1990),("Morni Hills","Haryana",30.6990,77.0870),
    ("Chakrata","Uttarakhand",30.7024,77.8693),("Mussoorie","Uttarakhand",30.4598,78.0644),
    ("Dhanaulti","Uttarakhand",30.4274,78.2424),("Lansdowne","Uttarakhand",29.8377,78.6871),
    ("Nainital","Uttarakhand",29.3919,79.4542),("Jim Corbett","Uttarakhand",29.3947,79.1265),
    ("Tijara","Rajasthan",27.9316,76.8539),("Mandawa","Rajasthan",28.0555,75.1494),
    ("Sariska","Rajasthan",27.3214,76.4377),("Fatehpur Sikri","Uttar Pradesh",27.0945,77.6679),
    ("Vrindavan","Uttar Pradesh",27.5650,77.6593),
]
# What kind of place each town is, so its page speaks to the people who actually rent there
KIND = {**{n: "hills" for n in ["Shimla", "Kasauli", "Chail", "Morni Hills", "Chakrata", "Mussoorie", "Dhanaulti", "Lansdowne", "Nainital"]},
        **{n: "wild" for n in ["Jim Corbett", "Sariska"]},
        **{n: "heritage" for n in ["Fatehpur Sikri", "Mandawa", "Tijara", "Neemrana"]},
        **{n: "pilgrim" for n in ["Vrindavan", "Mathura", "Haridwar", "Rishikesh"]}}
# Sights with no homes of their own, covered from the nearest city page
AROUND = {"Gurugram": "Sohna, Manesar, Damdama Lake and Sultanpur", "Alwar": "Sariska, Bhangarh and Tijara", "Jaipur": "Dausa and Abhaneri"}
def km(a, b):
    r = 6371; p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    h = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*r*math.asin(math.sqrt(h))
slug = lambda n: n.lower().replace(" ", "-")
E = html.escape
rs = lambda n: f"₹{n:,}"
CITY = [dict(name=n, state=s, lat=la, lon=lo, slug=slug(n), km=round(km(HUB,(la,lo)))) for n,s,la,lo in CITIES]
CITY = [c for c in CITY if c["km"] <= CONFIG["radius_km"]]
# tourist and hill-station pages: kept live for visitors but out of Google, the footer and the sitemap
NOINDEX_CITIES = {"chail", "kasauli", "chakrata", "morni-hills", "dhanaulti", "mussoorie", "nainital",
                  "jim-corbett", "lansdowne", "sariska", "mandawa", "fatehpur-sikri"}
indexed = lambda c: c["slug"] not in NOINDEX_CITIES
def zone_of(city):
    """near = Delhi NCR core (no minimum order); far = everywhere else (minimum order applies)."""
    return "near" if city["km"] <= CONFIG["near_km"] else "far"
NEAR_NAMES = [c["name"] for c in sorted(CITY, key=lambda c: c["km"]) if zone_of(c) == "near"]
citypages.INDEXED = indexed

FOUNDER_BIO = ("Abhinav Gupta founded Rentilla and runs it from New Delhi. He does his best work deep in focus, with a close eye "
               "for detail, and pairs that with an unusual knack for connecting the dots and seeing the bigger picture.")
FOUNDER_MORE = ("You can see both sides in how Rentilla works. In the details: one simple monthly plan, no hidden charges, and payment "
                "only after everything is installed and working. In the bigger picture: making it easy to set up a comfortable home "
                "anywhere around Delhi without buying everything outright.")
FOUNDER_SHORT = ("He pairs deep, focused work and an eye for detail with a knack for connecting the dots and seeing the bigger picture.")
def founder_ld(D):
    return {"@type": "Person", "@id": D + "/about/#founder", "name": CONFIG["founder_name"], "jobTitle": "Founder",
            "url": D + "/about/#founder", "description": FOUNDER_BIO, "worksFor": {"@id": D + "/#business"},
            "address": {"@type": "PostalAddress", "addressLocality": CONFIG["founder_city"], "addressRegion": "Delhi", "addressCountry": "IN"}}

FAQ = [
 ("Is there a minimum rental period?", "There is one simple monthly plan: you pay rent every month, with a 6-month lock-in period. After six months you can continue month to month or return the items."),
 ("How much is the security deposit?", "Two months of your total monthly rent. It is refundable when the items come back in good condition."),
 ("Do I have to pay online before delivery?", "No. There is no prepayment. You pay only after the items are delivered, inspected and installed at your home. After that, pay the rent by UPI each month, or set up autopay once (UPI, card or net banking) through Razorpay, our secure payment partner."),
 ("Are delivery and maintenance free?", "Yes. Every item is delivered and assembled free, and all repairs and maintenance are covered at no extra cost."),
 ("Do you have 1 BHK, 2 BHK and 3 BHK packages?", f"Yes. Packages start from just ₹{CONFIG['package_from']:,} a month. Students, professionals and families are welcome; our team builds your package within hours."),
 ("Are there hidden charges?", "None. Billing is transparent: you pay the monthly rent and a refundable deposit, nothing else."),
 ("How do I raise a complaint?", f"Email {CONFIG['complaints']} with your name, phone number and order details, or use the complaints page. Every complaint is logged and followed up by our team."),
 ("Is there a minimum order?", f"Not in Delhi NCR ({', '.join(NEAR_NAMES[:-1])} and {NEAR_NAMES[-1]}). For other cities the minimum order is "
  f"₹{CONFIG['min_order']:,} a month in rent. Smaller orders can be sent as a special request and our team will confirm what’s possible."),
 ("Which areas do you deliver to?", "Delhi NCR and cities across Haryana, western Uttar Pradesh, Uttarakhand, the Chandigarh tricity, Punjab and eastern Rajasthan, plus the towns around them. Further away? For larger orders we can often still deliver, so just ask us."),
]
def faq_for(city):
    if not city: return FAQ
    c = city["name"]
    return [
      (f"Do you rent furniture and appliances in {c}?", f"Yes. Rentilla delivers and assembles beds, sofas, wardrobes, fridges, washing machines, coolers and more across {c}, {city['state']}."),
      (f"What does renting cost in {c}?", f"Items start at ₹{MIN_PRICE} a month, and complete home packages start from ₹{CONFIG['package_from']:,} a month in {c}. Delivery is free."),
      (f"Is there a minimum order in {c}?", f"No. There is no minimum order in {c} or anywhere in Delhi NCR." if zone_of(city) == "near" else
        f"Yes, ₹{CONFIG['min_order']:,} a month in rent, and a 1 BHK package already covers it. Smaller orders can be sent as a special request and our team will confirm what’s possible."),
    ] + FAQ[:5]

def css():
    return FONT_CSS + """/*
VOICE: Rentilla's own catalogue brand: premium, warm, confident.
IDEA: the printed Rentilla catalogue brought online: dark forest cover, white product sheets.
PICTURE: real product photos floating on the forest-green cover, mascot logo, product cards.
COLOUR and TYPE: forest green ground, brand green, amber italic accent; Playfair Display + Krona One wordmark + Inter.
LAYOUT: contact bar, nav, cover hero, category rail, product sheets, perks, packages, plan, cities, FAQ, contact footer.
*/
:root{color-scheme:light;--bg:#f7f8f5;--ink:#14201a;--mut:#5f6b63;--forest:#0d2518;--forest2:#0a1c12;--green:#1d7a45;--mint:#e3f1e7;
--amber:#e9a324;--card:#fff;--line:#e2e8e2}
*{box-sizing:border-box;min-width:0}html{scroll-behavior:smooth;scroll-padding-top:130px}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Inter,system-ui,sans-serif;overflow-x:clip}
h1,h2,h3{font-family:"Playfair Display",Georgia,serif;line-height:1.06;margin:0 0 .35em;text-wrap:balance;font-weight:700}
h1{font-size:clamp(38px,6vw,68px)}h2{font-size:clamp(28px,3.6vw,42px)}em{font-style:italic;color:var(--amber)}
.light em{color:var(--green)}a{color:inherit}p{margin:0 0 1em;max-width:66ch}.wrap{max-width:1240px;margin:auto}
.band{padding:clamp(40px,6vw,84px) max(5vw,16px)}.mut{color:var(--mut)}
.top{background:var(--green);color:#fff;font-size:14px;padding:7px max(5vw,16px);display:flex;gap:8px 18px;flex-wrap:wrap;align-items:center;justify-content:space-between}
.top a{text-decoration:none;font-weight:600;white-space:nowrap}.top .c{display:flex;gap:6px 18px;flex-wrap:wrap}
.top select{font:inherit;font-size:14px;background:#145a32;color:#fff;border:1px solid #ffffff55;border-radius:8px;padding:5px 8px;min-height:36px}.top option{color:#14201a}
nav.main{position:sticky;top:0;z-index:20;background:#fffffff2;backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
nav.main .wrap{display:flex;align-items:center;gap:18px;flex-wrap:wrap;padding:10px max(5vw,16px)}
.logo{display:flex;align-items:center;gap:10px;text-decoration:none}.logo img{width:46px;height:46px;border-radius:50%;box-shadow:0 0 0 2px #fff,0 0 18px #3bd16f55}
.logo b{font:400 21px "Krona One",Inter,sans-serif;letter-spacing:.02em;display:block;line-height:1}.logo small{display:block;font-size:9.5px;letter-spacing:.22em;color:var(--green);margin-top:4px;white-space:nowrap}
.links{display:flex;gap:16px;flex-wrap:wrap;margin-left:auto}.links a{text-decoration:none;font-weight:500;padding:8px 0}.links a:hover{color:var(--green)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:46px;padding:0 22px;border-radius:999px;border:0;font:600 16px Inter,sans-serif;text-decoration:none;cursor:pointer;background:var(--green);color:#fff;white-space:nowrap}
.btn.amber{background:var(--amber);color:#1b1407}.btn.white{background:#fff;color:var(--forest)}.btn.line{background:transparent;border:1.5px solid currentColor;color:inherit}
a:focus-visible,button:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid var(--amber);outline-offset:2px}
.hero{background:radial-gradient(120% 90% at 85% 10%,#1c4a2e 0,var(--forest) 55%,var(--forest2) 100%);color:#f4f1ea;position:relative;overflow:hidden}
.hero .wrap{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:clamp(24px,4vw,60px);align-items:center}
.pill{display:inline-flex;gap:8px;align-items:center;border:1px solid #e9a32488;color:var(--amber);border-radius:999px;padding:4px 14px;font-size:13px;font-weight:600;margin-bottom:18px}
.hero p{color:#c4d1c8;font-size:18px}.crumb{font-size:14px;color:#a9bbad;margin-bottom:14px}.crumb a{color:#fff}
.pin{display:flex;gap:8px;flex-wrap:wrap;background:#ffffff10;border:1px solid #ffffff2a;padding:7px;border-radius:999px;max-width:460px;margin:24px 0 12px}
.pin input{flex:1 1 140px;font:16px Inter;border:0;background:transparent;color:#fff;padding:0 14px;min-height:46px}.pin input::placeholder{color:#a9bbad}
#pinmsg{font-size:15px;min-height:1.5em;color:#d6e2d9}#pinmsg a{color:var(--amber);font-weight:600}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px}.chips a{border:1px solid #ffffff30;border-radius:999px;padding:6px 14px;font-size:14px;text-decoration:none;color:#d6e2d9}.chips a:hover{border-color:var(--amber);color:#fff}
.collage{position:relative;aspect-ratio:1/0.92;max-width:600px;justify-self:end;width:100%}
.collage figure{position:absolute;margin:0;background:#fff;border-radius:22px;padding:10px;box-shadow:0 24px 50px #0007}
.collage figure img{display:block;width:100%;height:100%;object-fit:cover;border-radius:14px}
.collage .a{left:0;top:6%;width:58%;height:52%}.collage .b{right:0;top:0;width:38%;height:44%}.collage .c{right:4%;bottom:0;width:44%;height:48%}.collage .d{left:8%;bottom:2%;width:40%;height:36%}
.collage figure{background:#f4f3ef}
.p .ph.real{background:#f4f3ef}.phbtn{position:absolute;inset:0;border:0;padding:0;margin:0;background:none;cursor:zoom-in;display:block;width:100%;height:100%}
.p .ph.real img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;border-radius:0}
.rp{position:absolute;right:8px;bottom:8px;background:#0d2518d9;color:#fff;font:600 11.5px Inter,sans-serif;border-radius:999px;padding:4px 10px;pointer-events:none}
.gal{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));grid-auto-rows:210px;gap:12px;margin-top:22px}
.gal button{position:relative;border:0;padding:0;border-radius:16px;overflow:hidden;cursor:zoom-in;background:#f4f3ef;min-height:0}
.gal button:first-child{grid-column:span 2;grid-row:span 2}
.gal img{width:100%;height:100%;object-fit:cover;display:block;transition:transform .4s}.gal button:hover img{transform:scale(1.03)}
.gal span{position:absolute;left:0;right:0;bottom:0;padding:26px 12px 10px;background:linear-gradient(transparent,#0a1c12cc);color:#fff;font:600 13.5px/1.3 Inter,sans-serif;text-align:left}
.galmore{margin-top:16px}
.pk img{width:100%;height:auto;aspect-ratio:4/3;object-fit:cover;display:block;background:#f4f3ef}.pk .pt{padding:16px 20px 20px;display:block}
.lb{position:fixed;inset:0;z-index:80;background:rgba(7,20,13,.97);display:flex;flex-direction:column}.lb[hidden]{display:none}
.lbt{flex:1;display:flex;overflow-x:auto;scroll-snap-type:x mandatory;scrollbar-width:none;min-height:0}.lbt::-webkit-scrollbar{display:none}
.lbt figure{flex:0 0 100%;scroll-snap-align:center;margin:0;display:flex;align-items:center;justify-content:center;padding:64px 12px 8px;min-width:0}
.lbt img{max-width:min(100%,1100px);max-height:100%;object-fit:contain;border-radius:12px;background:#f4f3ef}
.lbc{color:#dfe6da;text-align:center;padding:10px 16px 22px;font-size:15px;min-height:56px}.lbc b{color:#fff}
.lbx{position:absolute;top:12px;right:12px;width:48px;height:48px;border-radius:50%;border:0;background:#ffffff1f;color:#fff;font-size:28px;cursor:pointer;z-index:2}
.lbn{position:absolute;top:50%;transform:translateY(-50%);width:48px;height:48px;border-radius:50%;border:0;background:#ffffff26;color:#fff;font-size:30px;line-height:1;cursor:pointer;z-index:2}
.lbn.p{left:12px}.lbn.n{right:12px}.lbn[disabled]{opacity:.25;cursor:default}
.badge{position:absolute;left:44%;top:46%;transform:translate(-50%,-50%);width:92px;height:92px;border-radius:50%;box-shadow:0 0 0 5px #fff,0 0 40px #3bd16f88;z-index:2}
.rail{position:sticky;top:67px;z-index:15;background:var(--bg);border-bottom:1px solid var(--line)}
.rail .wrap{display:flex;gap:8px;overflow-x:auto;padding:10px max(5vw,16px);scrollbar-width:none}.rail a{flex:none;text-decoration:none;font-size:14px;font-weight:500;border:1px solid var(--line);background:#fff;border-radius:999px;padding:8px 16px}
.rail a:hover{border-color:var(--green);color:var(--green)}
.sec{padding-top:44px}.shead{display:flex;justify-content:space-between;align-items:end;gap:10px;flex-wrap:wrap;margin-bottom:18px}
.eyebrow{display:inline-block;background:var(--mint);color:var(--green);font-size:12px;font-weight:700;border-radius:999px;padding:3px 12px;margin-bottom:8px}
.count{font-size:13px;color:var(--mut)}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,220px),1fr));gap:16px}
.p{background:var(--card);border:1px solid var(--line);border-top:3px solid var(--green);border-radius:16px;overflow:hidden;display:flex;flex-direction:column}
.p .ph{position:relative;aspect-ratio:4/3;background:#fff}.p .ph img{position:absolute;inset:10px;width:calc(100% - 20px);height:calc(100% - 20px);object-fit:contain}.tag{z-index:1}
.tag{position:absolute;left:10px;top:10px;background:var(--green);color:#fff;font-size:11px;font-weight:700;border-radius:999px;padding:2px 10px}
.p .bd{padding:12px 14px 14px;display:flex;flex-direction:column;gap:6px;flex:1;border-top:1px solid var(--line);background:#fbfdfb}
.p h3{font:600 15px/1.35 Inter,sans-serif;margin:0}.price{font:700 22px/1.25 "Playfair Display",Georgia,serif;color:var(--green)}.price span{white-space:nowrap}.price small{font:400 13px Inter;color:var(--mut)}
.p ul{margin:0;padding:0;list-style:none;font-size:13px;color:var(--mut)}.p li::before{content:"• ";color:var(--green)}
.ctl{margin-top:auto;padding-top:6px}.ctl .btn{width:100%;min-height:42px;font-size:15px}
.step{display:flex;align-items:center;justify-content:space-between;border:1.5px solid var(--green);border-radius:999px;min-height:42px;padding:0 4px}
.step button{width:36px;height:36px;border-radius:50%;border:0;background:var(--mint);color:var(--green);font-size:20px;font-weight:700;cursor:pointer}.step output{font-weight:700;color:var(--green)}
.promo{border-radius:16px;background:var(--mint);padding:22px;display:flex;flex-direction:column;justify-content:center}.promo.dark{background:var(--forest);color:#fff}
.promo small{font-size:12px;font-weight:700;color:var(--green)}.promo.dark small{color:#4fd07f}.promo h3{font-size:26px;margin:8px 0}.promo p{font-size:14px;color:var(--mut);margin:0}.promo.dark p{color:#b9c9bd}
.perks{background:var(--forest);color:#eef2ec}.pgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:14px;margin-top:26px}
.pgrid div{background:#ffffff0c;border:1px solid #ffffff1c;border-radius:16px;padding:18px 18px 18px 58px;position:relative}.pgrid div::before{content:"✓";position:absolute;left:16px;top:16px;width:28px;height:28px;border-radius:50%;background:#1d7a4555;color:#5fe08f;display:grid;place-items:center;font-weight:700}
.pgrid b{display:block;font-size:17px}.pgrid span{font-size:14px;color:#a9bbad}
.pk{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:16px;margin-top:22px}
.pk a{display:flex;flex-direction:column;text-decoration:none;background:#fff;border:1px solid var(--line);border-radius:18px;padding:0;overflow:hidden}.pk a:hover{border-color:var(--green)}
.pk b{font:700 28px "Playfair Display",serif;display:block}.pk span{color:var(--mut);font-size:15px}
.banner{background:var(--green);color:#fff;border-radius:20px;padding:22px 26px;display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;margin-top:22px}
.banner b{font:700 24px "Playfair Display",serif}.banner b em{color:#ffd27a}.banner p{margin:4px 0 0;font-size:14px;color:#fff}
.plan{display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr);gap:24px;align-items:start}
.rows{background:#fff;border:1px solid var(--line);border-radius:18px;padding:6px 16px}
.row{display:flex;align-items:center;gap:12px;padding:10px 0;border-bottom:1px solid var(--line)}.row:last-child{border:0}.row img{width:52px;height:52px;object-fit:contain;flex:none}
.row div{flex:1}.row small{display:block;color:var(--mut)}.row .step{min-height:40px;width:118px;flex:none}
.empty{padding:28px 6px;color:var(--mut)}
.sum{background:var(--forest);color:#eef2ec;border-radius:22px;padding:26px;position:sticky;top:140px}
.sum .big{font:700 clamp(40px,6vw,54px)/1 "Playfair Display",serif;color:#fff;margin:6px 0}.sum dl{display:grid;grid-template-columns:1fr auto;gap:8px 12px;margin:18px 0}.sum dd{margin:0;text-align:right;font-weight:600;white-space:nowrap}
.sum .btn{width:100%;margin-top:8px}.sum .fine{font-size:13px;color:#a9bbad;margin:12px 0 0}
.bar{position:fixed;left:12px;right:84px;bottom:14px;z-index:30;background:var(--forest);color:#fff;border-radius:999px;padding:8px 8px 8px 20px;display:flex;align-items:center;justify-content:space-between;gap:10px;box-shadow:0 10px 30px #0005;max-width:560px;margin:auto}
.bar[hidden]{display:none}.bar .btn{min-height:40px;font-size:14px;padding:0 16px}
.cities{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,180px),1fr));gap:10px;margin-top:22px}
.cities a{display:flex;justify-content:space-between;gap:8px;text-decoration:none;background:#fff;border:1px solid var(--line);border-radius:12px;padding:12px 14px}
.cities a:hover{border-color:var(--green)}
.hero p.minline{font-size:14px;color:#d6e2d9;margin:10px 0 0}.hero p.tl{display:flex;flex-wrap:wrap;gap:6px 14px;margin:12px 0 0;font-size:14px;font-weight:600;color:#cfe8d6}.sum p.minnote{font-size:14px;line-height:1.45;margin:14px 0 0;color:#eef2ec;background:#ffffff14;border-radius:12px;padding:10px 12px}
details{border-bottom:1px solid var(--line);padding:16px 0}summary{cursor:pointer;font:600 19px "Playfair Display",serif;list-style:none;display:flex;justify-content:space-between;gap:12px}
summary::after{content:"+";font:400 26px/1 Inter;color:var(--green)}details[open] summary::after{content:"–"}details p{margin:10px 0 0;color:var(--mut)}
.seo{columns:2 320px;column-gap:40px}
.author{display:flex;gap:14px;align-items:flex-start;max-width:760px;margin-top:24px;padding:16px 18px;background:#fff;border:1px solid var(--line);border-radius:16px}
.author p{margin:0;font-size:15px;line-height:1.55;color:var(--mut)}.author small{display:block;font-size:12px;letter-spacing:.06em;text-transform:uppercase}.author b{color:var(--ink)}.author a{color:var(--green);font-weight:600}
.mono{flex:none;width:52px;height:52px;border-radius:50%;display:grid;place-items:center;background:var(--forest);color:#fff;font:700 18px "Playfair Display",Georgia,serif}
.founder{display:flex;gap:14px;align-items:center;margin:4px 0 16px}.founder b{display:block;font-size:18px}.founder small{color:var(--mut);font-size:14px}.seo p{break-inside:avoid}
.cta{background:radial-gradient(100% 120% at 0 0,#173d27,var(--forest2));color:#eef2ec}
.cgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:14px;margin:28px 0}
.cgrid>div{background:#ffffff0c;border:1px solid #ffffff1c;border-top:3px solid var(--green);border-radius:14px;padding:16px 18px}.cgrid>div:nth-child(2){border-top-color:var(--amber)}.cgrid>div:nth-child(3){border-top-color:#c2553a}.cgrid>div:nth-child(4){border-top-color:#3b82c4}
.cgrid small{display:block;font-size:12px;letter-spacing:.08em;color:#8fa596;margin-bottom:6px}.cgrid a{display:block;color:#fff;font-weight:600;text-decoration:none;font-size:17px;padding:3px 0}
footer{background:var(--forest2);color:#b9c9bd;font-size:14px}footer a{color:#d6e2d9;text-decoration:none}footer a:hover{color:#fff}
.fcity{display:flex;flex-wrap:wrap;gap:4px 14px;margin:18px 0;padding:18px 0;border-block:1px solid #ffffff18}
.frow{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}
.wa{position:fixed;right:16px;bottom:14px;z-index:31;width:58px;height:58px;border-radius:50%;background:#25d366;display:grid;place-items:center;box-shadow:0 10px 24px #0004}
@media(max-width:900px){.hero .wrap,.plan{grid-template-columns:minmax(0,1fr)}.collage{justify-self:center}.sum{position:static}}
@media(max-width:760px){.links{display:none}.rail{top:67px}}
@media(max-width:700px){.gal{grid-template-columns:repeat(2,minmax(0,1fr));grid-auto-rows:150px;gap:8px}.lbn{display:none}}
@media(max-width:520px){.grid{display:flex;overflow-x:auto;scroll-snap-type:x mandatory;gap:10px;margin:0 calc(-1*max(5vw,16px));padding:2px max(5vw,16px) 12px;scroll-padding-inline:max(5vw,16px);scrollbar-width:none;overscroll-behavior-x:contain}
.grid::-webkit-scrollbar{display:none}.grid>*{flex:0 0 44%;min-width:0;scroll-snap-align:start}.grid>.promo{flex-basis:72%}
.grid>.p{content-visibility:auto;contain-intrinsic-size:auto 300px}
.sec.many .count::after{content:" · swipe →";color:var(--green);font-weight:600}
.cities{grid-template-columns:repeat(2,minmax(0,1fr));gap:8px}.cities a{padding:10px 12px;font-size:15px}.p .bd{padding:10px}.p ul{display:none}.price{font-size:19px}.logo small{display:none}.top>span{display:none}nav.main .btn{padding:0 14px;font-size:14px;min-height:40px}}
@media(prefers-reduced-motion:no-preference){.collage figure{animation:up .8s ease-out both}.collage .b{animation-delay:.1s}.collage .c{animation-delay:.2s}.collage .d{animation-delay:.3s}@keyframes up{from{opacity:0;transform:translateY(20px)}}}
""" + paybadge.CSS + """
.sum .rzpl{margin-top:12px}.sum .rzpt{color:#a9bbad;font-size:13px}
.rzpd{background:#fff;border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin:18px 0}.rzpd .rzpt{color:var(--ink);font-size:15px}
"""

WA_SVG = '<svg viewBox="0 0 32 32" width="30" height="30" fill="#fff" aria-hidden="true"><path d="M16 3a13 13 0 00-11.2 19.6L3 29l6.6-1.7A13 13 0 1016 3zm0 23.6c-2 0-4-.6-5.7-1.6l-.4-.2-3.9 1 1-3.8-.3-.4A10.6 10.6 0 1116 26.6zm5.8-7.9c-.3-.2-1.9-.9-2.2-1s-.5-.2-.7.2-.8 1-1 1.2-.4.2-.7.1a8.7 8.7 0 01-4.3-3.8c-.3-.6.3-.5 1-1.7.1-.2 0-.4 0-.6l-1-2.4c-.3-.6-.5-.5-.7-.5h-.6a1.2 1.2 0 00-.9.4 3.7 3.7 0 00-1.1 2.7 6.4 6.4 0 001.3 3.4 14.6 14.6 0 005.6 5c2.1.9 2.9 1 4 .8a3.4 3.4 0 002.2-1.6 2.8 2.8 0 00.2-1.6c-.1-.2-.3-.3-.6-.4z"/></svg>'

PROMOS = {  # promo tiles from the catalogue, placed at the end of a category grid
 "beds": ("FREE DELIVERY", "All items delivered & assembled.", "No extra charge.", False),
 "storage": ("FREE MAINTENANCE", "We fix it. Always. Free.", "All repairs & maintenance covered at no extra cost.", True),
 "cooling": ("ONE SIMPLE PLAN", "Monthly rent. 6-month lock-in.", "No term plans, no confusing tiers.", False),
}

LIVE_JS = r"""
/* Live catalogue: when Supabase is connected (config.js), load products, prices and photos edited in /admin/products/ */
(async()=>{const RC=window.RENTILLA_CONFIG||{};if(!RC.supabaseUrl||!RC.supabaseAnonKey)return;
 const PRE=__PRE__,WHERE=__WHERE__,TITLES=__TITLES__;
 const okUrl=u=>typeof u==="string"&&(/^https:\/\/[^\s"'<>]+$/.test(u)||/^img\/[\w\/.-]+$/.test(u));
 const src=u=>/^https:/.test(u)?u:PRE+u.replace(/\.(?:jpe?g|png)$/i,".webp");
 const thumb=u=>/^img\/real\/(?!t\/)/.test(u)?u.replace("img/real/","img/real/t/"):(/\/storage\/v1\/object\/public\/products\/.+\.jpg$/.test(u)&&!/-t\.jpg$/.test(u)?u.replace(/\.jpg$/,"-t.jpg"):u);
 const SRCW=__SRCW__,srcset=u=>{const m=/^img\/real\/(?:t\/)?([\w.-]+)$/.exec(u),w=m&&SRCW[m[1]];return w?' srcset="'+PRE+"img/real/s/"+m[1].replace(/\.jpe?g$/i,".webp")+" "+w[0]+"w, "+PRE+"img/real/t/"+m[1].replace(/\.jpe?g$/i,".webp")+" "+w[1]+'w" sizes="__SIZES__"':""};
 const slug=t=>String(t).toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-|-$/g,"")||"more";
 let rows;try{const r=await fetch(RC.supabaseUrl.replace(/\/$/,"")+"/rest/v1/products?select=key,name,category,tag,price,features,images,sort&active=eq.true&order=sort.asc",
  {headers:{apikey:RC.supabaseAnonKey}});if(!r.ok)return;rows=await r.json()}catch(e){return}
 if(!Array.isArray(rows)||!rows.length)return;
 rows=rows.filter(x=>x&&x.key&&x.name&&Number.isFinite(+x.price)).map(x=>Object.assign({},x,{price:+x.price,images:(x.images||[]).filter(okUrl),features:(x.features||[]).map(String)}));
 const card=it=>{const im=it.images,n=im.length,first=im[0]||"",cover=!!first&&!/^img\/p\d+\.jpg$/.test(first);
  const badge=cover?'<span class="rp">Actual photo'+(n>1?"s · "+n:"")+"</span>":(n>1?'<span class="rp">'+n+" photos</span>":"");
  const alt=it.name+" on rent"+(WHERE?" in "+WHERE:"");
  return '<article class="p" id="item-'+esc(it.key)+'"><div class="ph'+(cover?" real":"")+'">'+(it.tag?'<span class="tag">'+esc(it.tag)+"</span>":"")+
   (first?'<button class="phbtn" type="button" data-g="'+esc(it.key)+'" data-i="0"><img src="'+esc(src(thumb(first)))+'"'+srcset(first)+' alt="'+esc(alt)+'" loading="lazy" width="640" height="480">'+badge+"</button>":"")+
   '</div><div class="bd"><h3>'+esc(it.name)+'</h3><div class="price"><span>'+fmt(it.price)+'</span> <small>/month (6-month lock-in)</small></div><ul>'+
   it.features.slice(0,8).map(f=>"<li>"+esc(f)+"</li>").join("")+'</ul><div class="ctl" data-k="'+esc(it.key)+'"></div></div></article>'};
 const groups={};rows.forEach(r=>{(groups[r.category]=groups[r.category]||[]).push(r)});
 const wrap=document.querySelector("#catalogue .wrap"),rail=document.querySelector(".rail .wrap");if(!wrap)return;
 document.querySelectorAll("#catalogue section.sec").forEach(sec=>{const gk=groups[sec.id]?sec.id:Object.keys(groups).find(n=>"c-"+slug(n)===sec.id),list=gk?groups[gk]:[];if(gk)delete groups[gk];
  const grid=sec.querySelector(".grid"),promo=grid.querySelector(".promo");grid.innerHTML=list.map(card).join("");if(promo)grid.appendChild(promo);
  sec.hidden=!list.length;sec.classList.toggle("many",list.length+(promo?1:0)>2);const rl=rail&&rail.querySelector('a[href="#'+sec.id+'"]');if(rl)rl.hidden=!list.length;
  const c=sec.querySelector(".count");if(c&&list.length)c.textContent=list.length+" items · from "+fmt(Math.min(...list.map(x=>x.price)))});
 Object.keys(groups).forEach(name=>{const id="c-"+slug(name),list=groups[name],sec=document.createElement("section");sec.className="sec light"+(list.length>2?" many":"");sec.id=id;
  sec.innerHTML='<div class="shead"><div><h2>'+esc(TITLES[name]||name)+'</h2></div><span class="count">'+list.length+" items · from "+fmt(Math.min(...list.map(x=>x.price)))+'</span></div><div class="grid">'+list.map(card).join("")+"</div>";
  wrap.appendChild(sec);if(rail){const a=document.createElement("a");a.href="#"+id;a.textContent=TITLES[name]||name;rail.appendChild(a)}});
 for(const k in P)delete P[k];
 rows.forEach(r=>{P[r.key]={n:r.name,p:r.price,u:"mo",i:r.images[0]?src(thumb(r.images[0])):""};G[r.key]=r.images.map(u=>[src(u),r.name])});
 for(const k in q)if(!P[k])delete q[k];render();
})();
"""

def card(i, pre, where=""):
    unit = "/month"
    bl = "".join(f"<li>{E(b)}</li>" for b in i["bullets"])
    alt = f'{i["name"]} on rent{" in " + where if where else ""}'
    imgs = i["images"]; n = len(imgs); first = imgs[0]
    cover = not first.startswith("img/p")
    badge = (f'<span class="rp">Actual photo{"s · " + str(n) if n > 1 else ""}</span>' if cover
             else (f'<span class="rp">{n} photos</span>' if n > 1 else ""))
    ph = (f'<div class="ph{" real" if cover else ""}"><span class="tag">{E(i["tag"])}</span>'
          f'<button class="phbtn" type="button" data-g="{i["key"]}" data-i="0">'
          f'<img src="{isrc(thumb(first), pre)}"{srcset(first, pre)} alt="{E(alt)}{", actual photo" if cover else ""}" loading="lazy" width="640" height="480">{badge}</button></div>')
    return (f'<article class="p" id="item-{i["key"]}">{ph}'
            f'<div class="bd"><h3>{E(i["name"])}</h3><div class="price"><span>{rs(i["price"])}</span> <small>{unit} (6-month lock-in)</small></div><ul>{bl}</ul>'
            f'<div class="ctl" data-k="{i["key"]}"><button class="btn" type="button" data-add="{i["key"]}">Add to plan</button></div></div></article>')

# Rex carousel: Rex, the logo dinosaur, in an endless strip between the hero and the category rail (home + city pages).
# To add a scene: put img/rex/<stem>-640.webp and img/rex/<stem>-<width>.webp in docs/, then add a line below.
REX_SLIDES = [  # (file stem in img/rex/, full-size width, title, line, alt text)
    ("rex-free-delivery", 1280, "Free delivery", "Right to your doorstep, at no charge.",
     "Rex, the Rentilla dinosaur, waving from the delivery truck"),
    ("rex-free-installation", 1024, "Free installation", "We fit it and set it up, at no charge.",
     "Rex installing an RO water purifier in a kitchen"),
    ("rex-pay-after-installation", 1024, "Pay only after installation", "No advance. You pay after delivery and installation.",
     "Rex on a step ladder drilling to fit a split AC on the wall"),
    ("rex-easy-monthly-payments", 1024, "Easy monthly payments", "One simple monthly payment. No ownership hassle.",
     "Rex wheeling a new double-door fridge into a kitchen on a hand trolley"),
    ("rex-free-maintenance", 1024, "Free maintenance &amp; repairs", "We fix it whenever needed, always free.",
     "Rex connecting the inlet hose of a new front-loading washing machine"),
    ("rex-no-hidden-charges", 1024, "No hidden charges", "Transparent billing, no surprises.",
     "Rex carrying a big wooden bed headboard up a flight of stairs"),
    ("rex-checked-cleaned", 1280, "Checked &amp; cleaned", "Every item is checked and cleaned before delivery.",
     "Rex loading boxes into a Rentilla delivery truck"),
]
REX_RIBBON = ["Free delivery", "Free installation", "Free maintenance &amp; repairs", "No hidden charges",
              "Pay only after installation", "Checked &amp; cleaned before delivery"]
REX_CSS = r"""
.rxb{background:var(--bg);padding:clamp(40px,6vw,76px) 0 0;overflow:hidden}
.rxh{padding:0 max(5vw,16px)}.rxh h2{margin:0}.rxh p{margin:8px 0 0;max-width:52ch}
.rxc{position:relative;overflow-x:auto;scrollbar-width:none;padding:clamp(22px,3vw,32px) 0 clamp(30px,4vw,46px)}.rxc::-webkit-scrollbar{display:none}
.rxc.on{overflow:hidden;touch-action:pan-y;cursor:grab;-webkit-user-select:none;user-select:none;-webkit-mask-image:linear-gradient(90deg,transparent,#000 3%,#000 97%,transparent);mask-image:linear-gradient(90deg,transparent,#000 3%,#000 97%,transparent)}
.rxc.on.drag{cursor:grabbing}
.rxt{display:flex;gap:clamp(14px,1.8vw,24px);width:max-content;padding:0 max(5vw,16px)}.rxc.on .rxt{padding:0;will-change:transform}
.rxs{flex:none;width:min(80vw,480px);margin:0;background:#fff;border-radius:22px;padding:10px;box-shadow:0 1px 2px #0d25180d,0 24px 44px -26px #0d251880}
.rxs img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;border-radius:14px;background:#e9efe9;-webkit-user-drag:none;user-select:none;pointer-events:none}
.rxs figcaption{display:grid;grid-template-columns:auto 1fr;column-gap:12px;align-items:center;padding:12px 8px 6px}
.rxs figcaption::before{content:"\2713";grid-row:span 2;width:34px;height:34px;border-radius:50%;background:var(--mint);color:var(--green);display:grid;place-items:center;font-weight:800}
.rxs b{font:700 clamp(21px,2.1vw,25px)/1.15 "Playfair Display",Georgia,serif;color:var(--ink)}.rxs span{font-size:14px;line-height:1.4;color:var(--mut)}
.rxr{background:var(--green);color:#fff;overflow:hidden;padding:11px 0;font:600 14px/1.2 Inter,system-ui,sans-serif}
.rxr>div{display:flex;width:max-content;animation:rxr 46s linear infinite}
.rxr span{display:inline-flex;align-items:center;white-space:nowrap}.rxr span::after{content:"\2726";color:var(--amber);margin:0 18px;font-size:12px}
@keyframes rxr{to{transform:translate3d(-50%,0,0)}}
@media(prefers-reduced-motion:reduce){.rxr>div{animation:none}}
"""
REX_JS = r"""/* Rex carousel: endless, auto-moving, swipe/drag to scroll, pauses on hover */
(()=>{const c=document.querySelector(".rxc");if(!c)return;
/* starts once the page has loaded and the browser is idle, so it doesn't compete with the first paint */
const init=()=>{
const t=c.querySelector(".rxt"),base=[...t.children],n=base.length,still=matchMedia("(prefers-reduced-motion: reduce)");
let W=0,x=0,v=40,fl=0,last=0,hold=0,hover=false,seen=true,raf=0,drag=null;
c.classList.add("on");
const add=()=>base.forEach(s=>{const k=s.cloneNode(true);k.setAttribute("aria-hidden","true");k.inert=true;t.append(k)});
const build=()=>{const old=W;while(t.children.length>n)t.lastElementChild.remove();add();
 W=t.children[n].offsetLeft-t.children[0].offsetLeft;if(!(W>0)){W=0;return}
 for(let k=0;k<12&&t.offsetWidth<c.clientWidth+W+4;k++)add();
 v=Math.max(30,Math.min(64,base[0].offsetWidth/8));
 x=old?x/old*W:W-(c.clientWidth-base[0].offsetWidth)/2};
const tick=ts=>{const dt=last?Math.min(.05,(ts-last)/1e3):0;last=ts;
 if(!drag){if(fl){x+=fl*dt;fl*=Math.exp(-4*dt);if(Math.abs(fl)<8)fl=0}
  else if(!hover&&!still.matches&&ts>hold)x+=v*dt}
 if(W){x=(x%W+W)%W;t.style.transform="translate3d("+(-x).toFixed(2)+"px,0,0)"}
 raf=seen?requestAnimationFrame(tick):0};
const go=()=>{if(!raf){last=0;raf=requestAnimationFrame(tick)}};
c.addEventListener("pointerdown",e=>{if(e.button>0)return;fl=0;drag={id:e.pointerId,x:e.clientX,y:e.clientY,x0:x,on:false,px:x,pt:performance.now(),vx:0}});
c.addEventListener("pointermove",e=>{const d=drag;if(!d||e.pointerId!==d.id)return;const dx=e.clientX-d.x;
 if(!d.on){if(Math.abs(dx)<6)return;if(Math.abs(e.clientY-d.y)>Math.abs(dx)){drag=null;return}
  d.on=true;try{c.setPointerCapture(e.pointerId)}catch(_){}c.classList.add("drag")}
 x=d.x0-dx;const now=performance.now(),dt=now-d.pt;if(dt>0){d.vx=.8*((x-d.px)/dt*1e3)+.2*d.vx;d.px=x;d.pt=now}});
const up=e=>{const d=drag;if(!d||e.pointerId!==d.id)return;drag=null;c.classList.remove("drag");
 if(d.on&&performance.now()-d.pt<90)fl=Math.max(-2600,Math.min(2600,d.vx));hold=performance.now()+1800};
c.addEventListener("pointerup",up);c.addEventListener("pointercancel",up);
c.addEventListener("pointerenter",e=>{if(e.pointerType==="mouse")hover=true});
c.addEventListener("pointerleave",e=>{if(e.pointerType==="mouse")hover=false});
build();
if("ResizeObserver"in window){let w=c.clientWidth;new ResizeObserver(()=>{if(c.clientWidth!==w){w=c.clientWidth;build()}}).observe(c)}
if("IntersectionObserver"in window)new IntersectionObserver(es=>{seen=es[0].isIntersecting;if(seen)go()}).observe(c);
document.addEventListener("visibilitychange",()=>{seen=document.visibilityState==="visible";if(seen)go()});
go()};
const later=()=>"requestIdleCallback"in window?requestIdleCallback(init,{timeout:4000}):setTimeout(init,1500);
if(document.readyState==="complete")later();else addEventListener("load",later,{once:true})})();
"""

def rex_band(pre):
    slides = "".join(
        f'<figure class="rxs"><img src="{pre}img/rex/{s}-640.webp" srcset="{pre}img/rex/{s}-640.webp 640w, {pre}img/rex/{s}-{w}.webp {w}w" '
        f'sizes="(max-width:600px) 80vw, 480px" alt="{alt}" width="1280" height="720" decoding="async" draggable="false"{"" if k == 0 else " loading=\"lazy\""}>'
        f'<figcaption><b>{t}</b><span>{line}</span></figcaption></figure>' for k, (s, w, t, line, alt) in enumerate(REX_SLIDES))
    ribbon = "".join(f"<span>{r}</span>" for r in REX_RIBBON) * 4
    return ('<section class="rxb light" id="rex" aria-labelledby="rxh"><div class="rxh"><div class="wrap">'
            '<span class="eyebrow">Meet Rex</span><h2 id="rxh">Rent it. <em>Rex does the rest.</em></h2>'
            '<p class="mut">Free delivery, free installation and free maintenance with every rental. You pay only after installation.</p></div></div>'
            '<div class="rxc" role="region" aria-roledescription="carousel" aria-label="What every rental includes">'
            f'<div class="rxt">{slides}</div></div><div class="rxr" aria-hidden="true"><div>{ribbon}</div></div></section>')

def page(city=None):
    C = CONFIG; D = C["domain"]; b = C["brand"]; pre = "../../" if city else ""; home = pre or "./"
    ph1, ph2 = C["phones"]
    if city:
        c = city["name"]
        title = f"Furniture & Appliances on Rent in {c} | Rentilla"
        zc = zone_of(city)
        desc = (f"Furniture & appliances on rent in {c} from ₹{MIN_PRICE}/month: beds, sofas, fridges, washing machines. "
                f"Free delivery. Pay after installation.") if zc == "near" else (
                f"Furniture & appliances on rent in {c}: beds, sofas, fridges, washing machines. "
                f"Orders from ₹{C['min_order']:,}/month. Free delivery. Pay after installation.")
        url = f"{D}/rent/{city['slug']}/"
        h1 = f'Furniture &amp; appliances <em>on</em> rent in {E(c)}.'
        lede = (f"Curated, quality furniture and appliances delivered, assembled and maintained at your doorstep in {c}. "
                "One simple monthly payment. No ownership hassle.")
        if citylocal.is_local(city) and not citylocal.LOCAL[city["slug"]].get("keep_desc"):   # college towns: their own description and hero line
            desc, lede = citylocal.desc(city), citylocal.lede(city)
    else:
        title = "Furniture & Appliances on Rent in Delhi NCR | Rentilla"; zc = ""
        desc = (f"Furniture & appliances on rent in Delhi NCR and nearby cities from ₹{MIN_PRICE}/month: beds, sofas, fridges, "
                f"washing machines. Free delivery. Pay after installation.")
        url = f"{D}/"
        h1 = 'Premium furniture &amp; appliances <em>on</em> rent.'
        lede = ("Curated, quality furniture and appliances delivered, assembled and maintained at your doorstep. "
                "One simple monthly payment. No ownership hassle.")
    local_min = 0 if city and zone_of(city) == "near" else C["min_order"]   # no minimum order in Delhi NCR
    faqs = (citylocal.faqs(city, ITEMS, local_min) if citylocal.is_local(city) else []) + faq_for(city)

    month = lambda p: {"@type":"UnitPriceSpecification","price":p,"priceCurrency":"INR","unitCode":"MON","unitText":"month",
                       "referenceQuantity":{"@type":"QuantitativeValue","value":1,"unitCode":"MON"}}
    offers = [{"@type":"Product","name":i["name"],"image":(i["images"][0] if i["images"][0].startswith("https://") else f"{D}/{i['images'][0]}"),
               "category":"Rental","offers":{"@type":"Offer","price":i["price"],"priceCurrency":"INR","availability":"https://schema.org/InStock",
                                            "businessFunction":"http://purl.org/goodrelations/v1#LeaseOut","url":url,
                                            "seller":{"@id":D+"/#business"},"priceSpecification":month(i["price"])}} for i in ITEMS]
    org = {"@context":"https://schema.org","@type":"LocalBusiness","@id":D+"/#business","name":b,"url":D,
           "logo":D+"/img/logo.png","image":D+"/img/og.jpg","email":C["email"],"telephone":"+91"+ph1,
           "slogan":"Just Move In, We've Got You Covered.","sameAs":[C["instagram"]],"priceRange":f"₹{MIN_PRICE}–₹{max(i['price'] for i in ITEMS):,} per month",
           "description":desc,"address":{"@type":"PostalAddress","addressLocality":"Delhi","addressRegion":"Delhi","addressCountry":"IN"},
           "areaServed":[{"@type":"City","name":x["name"]} for x in CITY],
           "contactPoint":[{"@type":"ContactPoint","telephone":"+91"+p,"email":C["email"],"contactType":"sales","availableLanguage":["en","hi"]} for p in C["phones"]]+[{"@type":"ContactPoint","email":C["complaints"],"contactType":"customer support","availableLanguage":["en","hi"]}],
           "founder":{"@id":D+"/about/#founder","@type":"Person","name":C["founder_name"]},
           "hasOfferCatalog":{"@type":"OfferCatalog","name":"Rentilla rental catalogue","itemListElement":offers}}
    ld = [org, {"@context":"https://schema.org","@type":"FAQPage","mainEntity":[
        {"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in faqs]}]
    if city:
        ld.append({"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
            {"@type":"ListItem","position":1,"name":"Home","item":D+"/"},
            {"@type":"ListItem","position":2,"name":f"Rent in {city['name']}","item":url}]})
        ld.append({"@context":"https://schema.org","@type":"WebPage","url":url,"name":title,"inLanguage":"en-IN",
            "author":{"@id":D+"/about/#founder","@type":"Person","name":C["founder_name"]},"publisher":{"@id":D+"/#business"},
            **({"mentions": citylocal.mentions(city)} if citylocal.is_local(city) else {})})
        ld.append({"@context":"https://schema.org","@type":"Service","serviceType":"Furniture and appliance rental",
            "provider":{"@id":D+"/#business"},"areaServed":{"@type":"City","name":city["name"],"containedInPlace":{"@type":"State","name":city["state"]}}})
    ldj = "\n".join(f'<script type="application/ld+json">{json.dumps(x,ensure_ascii=False)}</script>' for x in ld)

    city_opts = "".join(f'<option value="{pre}rent/{x["slug"]}/"{" selected" if city and x["slug"]==city["slug"] else ""}>{E(x["name"])}</option>' for x in CITY)
    rail = "".join(f'<a href="#{c[0]}">{E(c[1].rstrip(" &"))}{" &amp; " if "&" in c[1] else " "}{E(c[2])}</a>' for c in CATS)
    secs = ""
    for key, t1, t2, eb, its in CATS:
        items = [i for i in ITEMS if i["cat"] == key]
        promo = ""
        if key in PROMOS:
            s, h, p, dark = PROMOS[key]
            extra = f'<a class="btn" href="tel:+91{ph1}" style="margin-top:12px;align-self:start">{ph1}</a>' if dark else ""
            promo = f'<div class="promo{" dark" if dark else ""}"><small>{s}</small><h3>{E(h)}</h3><p>{E(p)}</p>{extra}</div>'
        frm = min(i["price"] for i in items)
        many = " many" if len(items) + (1 if promo else 0) > 2 else ""   # more cards than fit on a phone screen
        secs += (f'<section class="sec light{many}" id="{key}"><div class="shead"><div><span class="eyebrow">{E(eb)}</span>'
                 f'<h2>{E(t1)} <em>{E(t2)}</em></h2></div><span class="count">{len(items)} items · from {rs(frm)}</span></div>'
                 f'{blog.section_links(key, pre, ITEMS)}<div class="grid">{"".join(card(i, pre, city["name"] if city else "") for i in items)}{promo}</div></section>')
    faq_html = "".join(f"<details><summary>{E(q)}</summary><p>{E(a)}</p></details>" for q,a in faqs)

    if city:
        near = sorted((x for x in CITY if x["slug"]!=city["slug"]), key=lambda x: km((city["lat"],city["lon"]),(x["lat"],x["lon"])))[:8]
        city_list = "".join(f'<a href="{pre}rent/{x["slug"]}/">{E(x["name"])}</a>' for x in near)
        cities_head = f'Also delivering near <em>{E(city["name"])}</em>'
        dist = lambda x: km((city["lat"], city["lon"]), (x["lat"], x["lon"]))
        initials = "".join(w[0] for w in C["founder_name"].split()[:2]).upper()
        same = [x["name"] for x in sorted(CITY, key=dist) if x["state"]==city["state"] and x["slug"]!=city["slug"]][:5]
        cn = E(city["name"]); pk = rs(C["package_from"])
        bed_from = min(i["price"] for i in ITEMS if i["cat"] == "beds")
        fridge_from = min((i["price"] for i in ITEMS if "fridge" in i["name"].lower() or "refrigerator" in i["name"].lower()), default=500)
        intro_p = {
          "hills": f"Setting up a homestay, a holiday home or staff quarters in {cn}? Buying furniture and appliances outright can cost lakhs. "
                   f"With {b} you rent beds, sofas, wardrobes, fridges, washing machines and room heaters for one monthly rent, with complete packages from {pk} a month.",
          "wild": f"Running a resort, homestay or farm stay near {cn}? Instead of buying everything, rent beds, sofas, fridges, washing machines "
                  f"and coolers for one monthly rent, with complete packages from {pk} a month.",
          "heritage": f"Opening a guest house or homestay in {cn}, or moving there for work? Rent beds, sofas, fridges and washing machines "
                      f"for one monthly rent instead of buying them, with complete packages from {pk} a month.",
          "pilgrim": f"Setting up a guest house, a long-stay home or a new flat in {cn}? Rent beds, sofas, fridges and washing machines "
                     f"for one monthly rent instead of buying them, with complete packages from {pk} a month.",
        }.get(KIND.get(city["name"], ""), f"Moving to {cn} for a job or college, or setting up a new flat? Furnishing it outright can cost lakhs. "
              f"With {b} you rent a bed from {rs(bed_from)} a month, a fridge from {rs(fridge_from)} and a complete 1 BHK, 2 BHK or 3 BHK package from {pk} a month.")
        zone_p = (f"There is no minimum order in {cn}. We deliver and assemble every item free, and you pay only after it is installed "
                  f"and working in your home. No hidden charges, ever." if zc == "near" else
                  f"In {cn} the minimum order is {rs(C['min_order'])} a month in rent, and a 1 BHK package from {pk} already covers it. "
                  f"Delivery and assembly are free, and you pay only after everything is installed and working. "
                  f"Need less? Send it as a special request and our team will see what’s possible.")
        also_p = ((f"Around {cn} we also deliver to {E(AROUND[city['name']])}. " if city["name"] in AROUND else "")
                  + (f"We also deliver in {E(', '.join(same))} and the towns around them." if same else f"We also deliver to the towns around {cn}."))
        local = (f'<div class="wrap local" id="students">{citylocal.section(city, ITEMS, pre, 0 if zone_of(city) == "near" else C["min_order"], {g["slug"] for g in blog.published(ITEMS)})}</div>\n'
                 if citylocal.is_local(city) else "")
        intro_html = "" if local else f"<p>{intro_p}</p>\n"
        seo = f'''<section class="band light">{local}<div class="wrap seo"><h2>Renting in {cn}, <em>made simple</em></h2>
{intro_html}<p>{zone_p}</p>
<p>There is one simple monthly plan (6-month lock-in) with a refundable deposit of two months’ rent. No term plans, no confusing tiers.
All repairs and maintenance are free throughout your rental.</p>
<p>{also_p} For larger orders we can often go further too. Call or WhatsApp
{ph1} or {ph2} and our team will build your package for {cn} within hours, not days.</p>
{blog.city_block(city["slug"], pre)}{citypages.city_section(city, ITEMS, CITY, pre)}</div>
<div class="wrap"><aside class="author" aria-label="About the author"><span class="mono" aria-hidden="true">{initials}</span>
<p><small>Written by</small><b>{E(C["founder_name"])}</b>, founder of Rentilla, based in {E(C["founder_city"])}. {E(FOUNDER_SHORT)}
<a href="{pre}about/#founder">More about {E(C["founder_name"].split()[0])}</a></p></aside></div></section>'''
        crumb = f'<div class="crumb"><a href="{home}">Home</a> / Rent in {E(city["name"])}</div>'
    else:
        city_list = "".join(f'<a href="rent/{x["slug"]}/">{E(x["name"])}</a>' for x in sorted(CITY,key=lambda x:x["name"]))
        cities_head = 'Cities we <em>deliver to</em>'; seo = ""; crumb = ""
    fcities = "".join(f'<a href="{pre}rent/{x["slug"]}/">Rent in {E(x["name"])}</a>' for x in CITY if indexed(x))
    hello = f"Hi Rentilla, I want to rent furniture/appliances{' in '+city['name'] if city else ''}."
    pdata = {i["key"]:{"n":i["name"],"p":i["price"],"u":i["unit"],"i":isrc(i["thumb"], pre)} for i in ITEMS}
    gal_all = [[f"{pre}img/real/{g}.webp", PHOTOS[g]] for g in GALLERY]
    gdata = {"all": gal_all}
    for i in ITEMS:
        gdata[i["key"]] = [[isrc(u, pre), CAPTION.get(u, i["name"])] for u in i["images"]]
    gal_tiles = "".join(f'<button type="button" data-g="all" data-i="{k}" ><img src="{pre}img/real/{"t/" if k == 0 else "s/"}{g}.webp" alt="{E(PHOTOS[g])}{" in " + E(city["name"]) if city else ""}, actual photo" loading="lazy"><span>{E(PHOTOS[g])}</span></button>' for k, g in enumerate(GALLERY[:9]))
    logo = f'<a class="logo" href="{home}"><img src="{pre}img/logo-96.webp" alt="" width="46" height="46"><span><b>RENTILLA</b><small>RENT FURNITURE &amp; APPLIANCES</small></span></a>'
    mo_min = rs(C["min_order"])
    minline = (f"No minimum order in Delhi NCR · {mo_min}/month minimum for other cities" if not city else
               f"No minimum order in {E(city['name'])} · free delivery &amp; installation" if zc == "near" else
               f"Minimum order in {E(city['name'])}: {mo_min}/month · free delivery &amp; installation")

    robots_tags = ('<meta name="robots" content="noindex,follow">' if city and not indexed(city) else
                   f'<link rel="canonical" href="{url}">\n<meta name="robots" content="index,follow,max-image-preview:large">')
    return f'''<!DOCTYPE html>
<html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}">{robots_tags}<meta name="theme-color" content="#0d2518">
<link rel="icon" type="image/png" href="{pre}img/favicon.png"><link rel="apple-touch-icon" href="{pre}img/logo.png">
<meta name="geo.region" content="IN"><meta name="geo.placename" content="{E(city['name'] if city else 'Delhi')}">
<meta property="og:type" content="website"><meta property="og:site_name" content="{b}"><meta property="og:title" content="{E(title)}">
<meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{D}/img/og.jpg"><meta property="og:locale" content="en_IN">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{E(title)}"><meta name="twitter:description" content="{E(desc)}"><meta name="twitter:image" content="{D}/img/og.jpg">
{orders.FONT_PRELOAD}
{ldj}
<style>{css()}{REX_CSS}{blog.SITE_CSS}{citylocal.CSS}{cityguides.CSS}</style></head><body>
<header class="top"><div class="c"><a href="tel:+91{ph1}">Call&nbsp;{ph1}</a><a href="tel:+91{ph2}">{ph2}</a><a href="mailto:{C["email"]}">{C["email"]}</a></div>
<span>Free delivery · Free maintenance · No hidden charges</span>
<label>City <select id="city" aria-label="Choose your city"><option value="{home}">All cities</option>{city_opts}</select></label></header>
<nav class="main" aria-label="Main"><div class="wrap">{logo}
<div class="links"><a href="#catalogue">Furniture</a><a href="#laundry">Appliances</a><a href="#packages">Packages</a><a href="#plan">My plan</a><a href="#cities">Cities</a><a href="{pre}blog/">Guides</a><a href="#faq">FAQ</a><a href="#contact">Contact</a></div>
<a class="btn" href="{pre}order/">Book now</a></div></nav>
<main>
<section class="hero band"><div class="wrap"><div>{crumb}
<h1>{h1}</h1><p>{E(lede)}</p>
<p class="tl"><span>✓ Pay only after installation</span><span>✓ 3 years in business</span><span>✓ GST-registered firm</span></p>
<form class="pin" id="pinf"><input id="pin" type="text" inputmode="numeric" maxlength="6" placeholder="Your pincode" aria-label="Pincode" autocomplete="postal-code"><button class="btn amber" type="submit">Check delivery</button></form>
<div id="pinmsg" role="status"></div><p class="minline">{minline}</p>
<div class="chips"><a href="#beds">Beds &amp; Mattresses</a><a href="#study">Study &amp; Chairs</a><a href="#dining">Dining Tables</a><a href="#sofas">Sofas</a><a href="#storage">Wardrobes &amp; Storage</a><a href="#laundry">Appliances</a></div></div>
<div class="collage" aria-hidden="true"><figure class="a"><img src="{pre}img/real/t/double-bed-with-storage-velvet-1.webp" srcset="{pre}img/real/t/double-bed-with-storage-velvet-1.webp 640w, {pre}img/real/double-bed-with-storage-velvet-1.webp 1200w" sizes="(max-width:900px) 80vw, 420px" alt="" width="640" height="480"></figure><figure class="b"><img src="{pre}img/real/s/lg-single-door-fridge-wine.webp" alt="" width="320" height="240"></figure>
<figure class="c"><img src="{pre}img/real/s/red-velvet-sofa-3-seater.webp" alt="" width="320" height="240"></figure><figure class="d"><img src="{pre}img/real/s/ro-uv-water-purifier.webp" alt="" width="320" height="240"></figure><img class="badge" src="{pre}img/logo-96.webp" alt="" width="92" height="92"></div></div></section>
{rex_band(pre)}
<nav class="rail" aria-label="Categories"><div class="wrap">{rail}</div></nav>
<div class="band" id="catalogue" style="padding-top:0"><div class="wrap">{secs}</div></div>

<section class="band light" id="photos"><div class="wrap"><span class="eyebrow">Actual photos</span><h2>Real products from <em>our own stock</em></h2>
<p class="mut">Photos of items from Rentilla’s own stock, cleaned up and well lit. Every item is checked and cleaned before delivery.</p>
<div class="gal">{gal_tiles}</div><button class="btn line galmore" type="button" data-g="all" data-i="0">See all {len(GALLERY)} photos</button></div></section>

<section class="band perks"><div class="wrap"><h2>Just move in. <em>We’ve got you covered.</em></h2><div class="pgrid">
<div><b>Free delivery &amp; installation</b><span>We bring it and build it, at no charge.</span></div>
<div><b>Free maintenance &amp; repairs</b><span>We fix it whenever needed, always free.</span></div>
<div><b>No hidden charges</b><span>Transparent billing, no surprises.</span></div>
<div><b>Easy monthly payments</b><span>Flexible, budget-friendly plans. Pay after installation, then by UPI or Razorpay autopay.</span></div></div></div></section>

<section class="band light" id="packages"><div class="wrap"><span class="eyebrow">Home packages</span><h2>Furnish a whole flat <em>in one go</em></h2>
<p class="mut">Tell us your home size and budget. Our team builds the perfect package for you within hours, not days.</p>
<div class="pk"><a data-pk="1 BHK" href="https://wa.me/{C["whatsapp"]}"><img src="{pre}img/real/t/single-bed-study-table-room.webp" alt="Single bed, study table and office chair set up in a room" loading="lazy" width="640" height="480"><span class="pt"><b>1 BHK</b><span>Students and working professionals</span></span></a>
<a data-pk="2 BHK" href="https://wa.me/{C["whatsapp"]}"><img src="{pre}img/real/t/double-bed-with-storage-velvet-2.webp" alt="Double bed with mattresses in a bedroom" loading="lazy" width="640" height="480"><span class="pt"><b>2 BHK</b><span>Couples and flatmates</span></span></a>
<a data-pk="3 BHK" href="https://wa.me/{C["whatsapp"]}"><img src="{pre}img/real/t/red-velvet-sofa-3-seater.webp" alt="Red velvet sofa set in a living room" loading="lazy" width="640" height="480"><span class="pt"><b>3 BHK</b><span>Families who want it all set up</span></span></a></div>
<div class="banner"><div><b>Start from just <em>Rs. {C["package_from"]:,}/month.</em></b><p>1 BHK, 2 BHK &amp; 3 BHK packages. Students, professionals &amp; families welcome.</p></div><a class="btn white" data-wa href="https://wa.me/{C["whatsapp"]}">Book now</a></div></div></section>

<section class="band" id="plan" style="background:#eef3ee"><div class="wrap light"><h2>Your <em>rental plan</em></h2><p class="mut">Add items from the catalogue. One monthly plan (6-month lock-in). Refundable deposit of two months’ rent.</p>
<div class="plan"><div class="rows" id="rows"></div>
<aside class="sum" aria-live="polite" aria-label="Your plan summary"><div>Monthly rent</div><div class="big" id="mo">₹0</div>
<dl><dt>Refundable deposit (2 months)</dt><dd id="dep">₹0</dd><dt>Due after installation</dt><dd id="due">₹0</dd>
<dt>Items</dt><dd id="cnt">0</dd></dl><p class="minnote" id="minNote"></p>
<a class="btn amber" id="orderPlan" href="{pre}order/">Place order online</a>
<a class="btn white" id="waPlan" href="https://wa.me/{C["whatsapp"]}" style="background:#ffffff1a;color:#fff">Book on WhatsApp</a>
<a class="btn line" href="tel:+91{ph1}">Call&nbsp;{ph1}</a>
<p class="fine">No prepayment. Due after installation = first month’s rent + deposit. Final prices confirmed by our team.</p>{paybadge.line(pre, "Then pay monthly by UPI, or set up autopay through Razorpay.")}</aside></div></div></section>
{seo}
<section class="band light" id="cities"><div class="wrap"><h2>{cities_head}</h2><p class="mut">We also deliver to the towns around these cities. Further away? For larger orders we can often still deliver, just ask.</p>
<div class="cities">{city_list}</div></div></section>
{"" if city else cityguides.home_section(CONFIG, ITEMS, STATIC_ITEMS, CITY, pre, lambda i, p: isrc(i["thumb"], p))}
<section class="band light" id="faq"><div class="wrap" style="max-width:860px"><h2>Questions, <em>answered</em></h2>{faq_html}</div></section>

<section class="band cta" id="contact"><div class="wrap"><h2>Ready to make your flat <em>feel like home?</em></h2>
<p style="color:#b9c9bd">Reach out today. Our team will build the perfect package for you within hours, not days.</p>
<div class="cgrid"><div><small>CALL / WHATSAPP</small><a href="tel:+91{ph1}">{ph1}</a><a href="tel:+91{ph2}">{ph2}</a></div>
<div><small>SALES &amp; BOOKINGS</small><a href="mailto:{C["email"]}">{C["email"]}</a></div>
<div><small>COMPLAINTS</small><a href="mailto:{C["complaints"]}">{C["complaints"]}</a><a href="{pre}complaints/" style="font-size:14px;color:#8fa596">Raise a complaint →</a></div>
<div><small>INSTAGRAM</small><a href="{C["instagram"]}">{C["insta_handle"]}</a></div></div>
<a class="btn amber" data-wa href="https://wa.me/{C["whatsapp"]}">Book now on WhatsApp</a></div></section>
</main>
<footer class="band" style="padding-block:28px"><div class="wrap"><div class="frow">{logo.replace('class="logo"','class="logo" style="color:#fff"')}<span>Just Move In, We’ve Got You Covered.</span></div>
<nav class="fcity" aria-label="Company"><a href="{pre}about/">About us</a><a href="{pre}contact/">Contact</a><a href="{pre}complaints/">Complaints</a><a href="{pre}track/">Track your order</a><a href="{pre}profile/">My profile</a><a href="{pre}terms/">Terms &amp; conditions</a><a href="{pre}privacy/">Privacy policy</a><a href="{pre}refund-cancellation/">Cancellation &amp; refunds</a><a href="{pre}shipping-delivery/">Delivery &amp; installation</a><a href="{pre}autopay/">Rent autopay</a></nav>
{blog.footer_nav(pre, ITEMS)}
<nav class="fcity" aria-label="Cities we deliver to">{fcities}</nav>
{paybadge.footer_row(pre)}
<div class="frow"><span>© {datetime.date.today().year} Rentilla. All rights reserved.</span><span><a href="tel:+91{ph1}">{ph1}</a> · <a href="tel:+91{ph2}">{ph2}</a> · <a href="mailto:{C["email"]}">{C["email"]}</a> · <a href="mailto:{C["complaints"]}">{C["complaints"]}</a> · <a href="{C["instagram"]}">{C["insta_handle"]}</a></span></div></div></footer>
<div class="lb" id="lb" hidden role="dialog" aria-modal="true" aria-label="Actual photos"><button class="lbx" id="lbx" type="button" aria-label="Close photos">×</button>
<button class="lbn p" id="lbp" type="button" aria-label="Previous photo">‹</button><button class="lbn n" id="lbn" type="button" aria-label="Next photo">›</button>
<div class="lbt" id="lbt"></div><div class="lbc" id="lbc" aria-live="polite"></div></div>
<div class="bar" id="bar" hidden><span id="barT"></span><a class="btn amber" href="#plan">View plan</a></div>
<aside aria-label="WhatsApp chat"><a class="wa" data-wa href="https://wa.me/{C["whatsapp"]}" aria-label="Chat on WhatsApp">{WA_SVG}</a></aside>
<script src="{pre}config.js"></script>
<script>{orders.TRACK_JS}</script>
<script>{{
const WA="{C["whatsapp"]}",HELLO={json.dumps(hello)},P={json.dumps(pdata,ensure_ascii=False)},G={json.dumps(gdata,ensure_ascii=False)};
const q={{}};try{{Object.assign(q,JSON.parse(localStorage.getItem("rentilla-plan")||"{{}}"))}}catch(e){{}}
for(const k in q)if(!P[k])delete q[k];
const MIN={C["min_order"]},ZC={json.dumps(zc)},PLACE={json.dumps(city["name"] if city else "")},CSLUG={json.dumps(city["slug"] if city else "")};
const OK={orders.pin_regex(C["pin_prefixes"])},NEAR={orders.pin_regex(C["near_pin_prefixes"])};
const zone=p=>!/^[1-9][0-9]{{5}}$/.test(p)?"":NEAR.test(p)?"near":OK.test(p)?"far":"out";
let PIN="",PINX=false;try{{PIN=localStorage.getItem("rentilla-pin")||""}}catch(e){{}}
let Z=ZC||zone(PIN);
const fmt=n=>"₹"+Math.round(n).toLocaleString("en-IN"),$=id=>document.getElementById(id);
const wa=t=>"https://wa.me/"+WA+"?text="+encodeURIComponent(t),esc=s=>String(s).replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";");
document.querySelectorAll("[data-wa]").forEach(a=>a.href=wa(HELLO));
document.querySelectorAll("[data-pk]").forEach(a=>a.href=wa(HELLO+" I'm interested in a "+a.dataset.pk+" package."));
$("city").addEventListener("change",e=>{{location.href=e.target.value}});
const stepper=k=>'<div class="step"><button type="button" data-k="'+k+'" data-d="-1" aria-label="Remove one">−</button><output>'+q[k]+'</output><button type="button" data-k="'+k+'" data-d="1" aria-label="Add one">+</button></div>';
function render(){{
 document.querySelectorAll(".ctl").forEach(c=>{{const k=c.dataset.k;c.innerHTML=q[k]?stepper(k):'<button class="btn" type="button" data-k="'+k+'" data-d="1">Add to plan</button>'}});
 let mo=0,n=0;const lines=[],rows=[];
 for(const k in q){{if(!q[k])continue;const it=P[k],t=it.p*q[k];n+=q[k];
  mo+=t;lines.push(q[k]+" x "+it.n+" ("+fmt(it.p)+"/mo)");
  rows.push('<div class="row"><img src="'+it.i+'" alt=""><div>'+esc(it.n)+'<small>'+fmt(it.p)+" / month"+'</small></div>'+stepper(k)+'</div>')}}
 $("rows").innerHTML=rows.join("")||'<p class="empty">Your plan is empty. Tap “Add to plan” on any item above.</p>';
 $("mo").textContent=fmt(mo);$("dep").textContent=fmt(mo*2);$("due").textContent=fmt(mo*3);$("cnt").textContent=n;
 const need=Z==="far"&&mo<MIN,where=PLACE?" in "+PLACE:" for your area";
 $("minNote").textContent=Z==="near"?"No minimum order"+(PLACE?" in "+PLACE:" in Delhi NCR")+".":Z==="far"?(mo>=MIN?"✓ Meets the "+fmt(MIN)+"/month minimum"+where+".":"Minimum order"+where+": "+fmt(MIN)+"/month. Add "+fmt(MIN-mo)+" more, or send it as a special request."):Z==="out"?"Outside our usual delivery area: we’ll confirm. Larger orders are easier for us to deliver.":"No minimum order in Delhi NCR. For other cities the minimum is "+fmt(MIN)+"/month.";
 $("waPlan").href=wa(HELLO+"\\nMy plan:\\n"+(lines.join("\\n")||"(not chosen yet)")+"\\nMonthly rent: "+fmt(mo)+"\\nDeposit: "+fmt(mo*2)+"\\nPlan: monthly (6-month lock-in)"+(PIN&&(PINX||!CSLUG)?"\\nPincode: "+PIN:"")+(need&&n?"\\nSpecial request: below the "+fmt(MIN)+" minimum":""));
 const ps=[];if(n)ps.push("items="+Object.keys(q).flatMap(k=>Array(q[k]).fill(k)).join(","));if(PIN&&(PINX||!CSLUG))ps.push("pin="+PIN);if(CSLUG)ps.push("city="+CSLUG);
 $("orderPlan").href="{pre}order/"+(ps.length?"?"+ps.join("&"):"");
 $("bar").hidden=!n;$("barT").textContent=n+" item"+(n>1?"s":"")+" · "+fmt(mo)+"/mo"+(need?" · min "+fmt(MIN):"");
 try{{localStorage.setItem("rentilla-plan",JSON.stringify(q))}}catch(e){{}}
}}
let lbG=[],lbBack=null;
function lbIdx(){{const t=$("lbt");return Math.round(t.scrollLeft/Math.max(1,t.clientWidth))}}
function lbCap(){{const i=lbIdx(),it=lbG[i];if(!it)return;$("lbc").innerHTML="<b>"+esc(it[1])+"</b> · "+(i+1)+" of "+lbG.length;$("lbp").disabled=i<=0;$("lbn").disabled=i>=lbG.length-1}}
function lbOpen(g,i,from){{lbG=G[g]||[];if(!lbG.length)return;lbBack=from;
 $("lbt").innerHTML=lbG.map(x=>'<figure><img src="'+esc(x[0])+'" alt="'+esc(x[1])+'"></figure>').join("");
 $("lb").hidden=false;document.documentElement.style.overflow="hidden";
 requestAnimationFrame(()=>{{const t=$("lbt");t.scrollTo({{left:i*t.clientWidth,behavior:"instant"}});lbCap();$("lbx").focus()}})}}
function lbClose(){{$("lb").hidden=true;document.documentElement.style.overflow="";if(lbBack)lbBack.focus()}}
function lbGo(d){{const t=$("lbt");t.scrollTo({{left:(lbIdx()+d)*t.clientWidth,behavior:"smooth"}})}}
$("lbt").addEventListener("scroll",()=>{{clearTimeout(window.__lbT);window.__lbT=setTimeout(lbCap,60)}});
$("lbx").addEventListener("click",lbClose);$("lbp").addEventListener("click",()=>lbGo(-1));$("lbn").addEventListener("click",()=>lbGo(1));
$("lb").addEventListener("click",e=>{{if(e.target.tagName==="FIGURE")lbClose()}});
document.addEventListener("keydown",e=>{{if($("lb").hidden)return;if(e.key==="Escape")lbClose();else if(e.key==="ArrowRight")lbGo(1);else if(e.key==="ArrowLeft")lbGo(-1)}});
document.addEventListener("click",e=>{{const g=e.target.closest("button[data-g]");if(g)lbOpen(g.dataset.g,+g.dataset.i||0,g)}});
document.addEventListener("click",e=>{{const b=e.target.closest("button[data-d]");if(!b)return;const k=b.dataset.k;q[k]=Math.max(0,(q[k]||0)+ +b.dataset.d);if(!q[k])delete q[k];render()}});
$("pinf").addEventListener("submit",e=>{{e.preventDefault();const v=$("pin").value.trim(),m=$("pinmsg");m.textContent="";
 if(!/^[1-9][0-9]{{5}}$/.test(v)){{m.textContent="Please enter a valid 6-digit pincode.";return}}
 PIN=v;PINX=true;Z=zone(v);try{{localStorage.setItem("rentilla-pin",v)}}catch(e){{}}
 const a=document.createElement("a");a.href=wa(HELLO+" My pincode is "+v+".");
 if(Z==="near"){{m.append("Good news: we deliver to "+v+", with no minimum order. ");a.textContent="Confirm on WhatsApp"}}
 else if(Z==="far"){{m.append("Good news: we deliver to "+v+". The minimum order there is "+fmt(MIN)+" a month. ");a.textContent="Confirm on WhatsApp"}}
 else{{m.append(v+" is outside our usual delivery area, but for larger orders we can often still deliver. ");a.textContent="Ask us on WhatsApp"}}
 m.append(a);render()}});
render();
{LIVE_JS.replace("__SRCW__", json.dumps(SRCW)).replace("__SIZES__", SIZES).replace("__PRE__", json.dumps(pre)).replace("__WHERE__", json.dumps(city["name"] if city else "")).replace("__TITLES__", json.dumps(CAT_TITLES, ensure_ascii=False))}
}}</script>
<script>{REX_JS}</script></body></html>'''

def back(slug_, title, desc, h1, body, script=""):
    C = CONFIG; D = C["domain"]; pre = "../"; home = pre; ph1, ph2 = C["phones"]
    founder_tag = ('<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", **founder_ld(D)}, ensure_ascii=False) + "</script>"
                   if slug_ == "about" else "")
    url = f"{D}/{slug_}/"
    logo = f'<a class="logo" href="{home}"><img src="{pre}img/logo-96.webp" alt="" width="46" height="46"><span><b>RENTILLA</b><small>RENT FURNITURE &amp; APPLIANCES</small></span></a>'
    hello = "Hi Rentilla, I have a question."
    crumbs = {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":"Home","item":D+"/"},{"@type":"ListItem","position":2,"name":title.split(" | ")[0],"item":url}]}
    return f"""<!DOCTYPE html>
<html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{url}">
<meta name="robots" content="index,follow"><meta name="theme-color" content="#0d2518"><link rel="icon" type="image/png" href="{pre}img/favicon.png">
<meta property="og:type" content="website"><meta property="og:site_name" content="Rentilla"><meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{url}"><meta property="og:image" content="{D}/img/og.jpg">
{orders.FONT_PRELOAD}
<script type="application/ld+json">{json.dumps(crumbs)}</script>{founder_tag}
<style>{css()}
.doc{{max-width:820px}}.doc h2{{font-size:26px;margin-top:1.6em}}.doc li{{margin:.35em 0}}.doc a{{color:var(--green);font-weight:600}}
.mail{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:14px;margin:24px 0}}
.mail div{{background:#fff;border:1px solid var(--line);border-top:3px solid var(--green);border-radius:14px;padding:16px 18px}}.mail small{{display:block;color:var(--mut);font-size:13px}}.mail a{{font-size:17px}}
.form{{display:grid;gap:14px;background:#fff;border:1px solid var(--line);border-radius:18px;padding:22px;margin:22px 0}}
.form label{{display:grid;gap:6px;font-weight:600;font-size:15px}}.form input,.form select,.form textarea{{font:16px Inter,sans-serif;padding:12px 14px;border:1px solid #cdd6cf;border-radius:12px;background:#fff;color:var(--ink);min-height:48px}}
.form textarea{{min-height:130px;resize:vertical}}.two{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:14px}}#fmsg{{font-weight:600;color:var(--green)}}
</style></head><body>
<header class="top"><div class="c"><a href="tel:+91{ph1}">Call&nbsp;{ph1}</a><a href="tel:+91{ph2}">{ph2}</a><a href="mailto:{C["email"]}">{C["email"]}</a></div><span>Free delivery · Free maintenance · No hidden charges</span></header>
<nav class="main" aria-label="Main"><div class="wrap">{logo}
<div class="links"><a href="{home}#catalogue">Catalogue</a><a href="{home}#packages">Packages</a><a href="{pre}blog/">Guides</a><a href="{pre}about/">About</a><a href="{pre}contact/">Contact</a><a href="{pre}complaints/">Complaints</a></div>
<a class="btn" data-wa href="https://wa.me/{C["whatsapp"]}">Book now</a></div></nav>
<main><section class="hero band" style="padding-block:clamp(36px,5vw,64px)"><div class="wrap"><div><div class="crumb"><a href="{home}">Home</a> / {E(title.split(" | ")[0])}</div><h1 style="font-size:clamp(34px,5vw,54px)">{h1}</h1></div></div></section>
<section class="band light"><div class="wrap doc">{body}</div></section></main>
<footer class="band" style="padding-block:28px"><div class="wrap"><div class="frow">{logo.replace('class="logo"','class="logo" style="color:#fff"')}<span>Just Move In, We’ve Got You Covered.</span></div>
<nav class="fcity" aria-label="Company"><a href="{pre}about/">About us</a><a href="{pre}contact/">Contact</a><a href="{pre}complaints/">Complaints</a><a href="{pre}track/">Track your order</a><a href="{pre}profile/">My profile</a><a href="{pre}terms/">Terms &amp; conditions</a><a href="{pre}privacy/">Privacy policy</a><a href="{pre}refund-cancellation/">Cancellation &amp; refunds</a><a href="{pre}shipping-delivery/">Delivery &amp; installation</a><a href="{pre}autopay/">Rent autopay</a></nav>
{blog.footer_nav(pre, ITEMS)}
{paybadge.footer_row(pre)}
<div class="frow"><span>© {datetime.date.today().year} Rentilla. All rights reserved.</span><span><a href="mailto:{C["email"]}">{C["email"]}</a> · <a href="mailto:{C["complaints"]}">{C["complaints"]}</a> · <a href="mailto:{C["founder"]}">{C["founder"]}</a></span></div></div></footer>
<aside aria-label="WhatsApp chat"><a class="wa" data-wa href="https://wa.me/{C["whatsapp"]}" aria-label="Chat on WhatsApp">{WA_SVG}</a></aside>
<script>{{const WA="{C["whatsapp"]}";document.querySelectorAll("[data-wa]").forEach(a=>a.href="https://wa.me/"+WA+"?text="+encodeURIComponent({json.dumps(hello)}));{script}}}</script>
<script src="{pre}config.js"></script><script>{orders.TRACK_JS}</script></body></html>"""

def back_pages():
    C = CONFIG; ph1, ph2 = C["phones"]; pre = "../"    # every page here lives one folder down (/terms/, /autopay/ ...)
    m = lambda e: f'<a href="mailto:{e}">{e}</a>'
    mails = f"""<div class="mail"><div><small>Sales, bookings &amp; packages</small>{m(C["email"])}</div>
<div><small>Complaints &amp; service issues</small>{m(C["complaints"])}</div>
<div><small>Founder: feedback, partnerships &amp; escalations</small>{m(C["founder"])}</div></div>"""
    pages = {}
    pages["about"] = ("About Rentilla | Furniture & Appliance Rental, Delhi NCR",
      "Rentilla rents quality furniture and appliances across Delhi NCR and nearby cities, with free delivery, installation and maintenance.",
      'About <em>Rentilla</em>',
      f"""<p>Rentilla rents beds, sofas, wardrobes, dining sets, fridges, washing machines, coolers and more to homes across Delhi NCR and the cities around it, from Agra and Jaipur to Dehradun and Chandigarh.</p>
<p>We started Rentilla so that students, working professionals and families could set up a comfortable home without buying everything outright. Pick what you need, we deliver and assemble it free, and you pay only after it is installed and working.</p>
<h2>What we stand for</h2><ul><li>No hidden charges: you pay the monthly rent and a refundable deposit, nothing else.</li>
<li>No prepayment: payment only after delivery, inspection and installation.</li><li>Free maintenance: we fix it whenever needed, always free.</li>
<li>Packages from ₹{C["package_from"]:,} a month for 1 BHK, 2 BHK and 3 BHK homes.</li></ul>
<h2 id="founder">Meet the <em>founder</em></h2>
<div class="founder"><span class="mono" aria-hidden="true">{"".join(w[0] for w in C["founder_name"].split()[:2]).upper()}</span><div><b>{E(C["founder_name"])}</b><small>Founder, Rentilla · {E(C["founder_city"])}</small></div></div>
<p>{E(FOUNDER_BIO)}</p><p>{E(FOUNDER_MORE)}</p>
<h2>Write to {E(C["founder_name"].split()[0])}</h2><p>Feedback, partnership ideas, bulk or corporate rentals, or an issue that hasn’t been resolved: write directly to {m(C["founder"])}.</p>{mails}""")
    pages["contact"] = ("Contact Rentilla | Call, WhatsApp & Email",
      f"Contact Rentilla: call or WhatsApp {ph1} / {ph2}, email {C['email']} for bookings or {C['complaints']} for complaints.",
      'Get in <em>touch</em>',
      f"""<p>Our team will build the perfect package for you within hours, not days.</p>
<div class="mail"><div><small>Call / WhatsApp</small><a href="tel:+91{ph1}">{ph1}</a><br><a href="tel:+91{ph2}">{ph2}</a></div><div><small>Instagram</small><a href="{C["instagram"]}">{C["insta_handle"]}</a></div></div>
{mails}<p class="mut">We deliver across Delhi NCR and the cities around it, and for larger orders we can often go further.</p>
<h2>Business details</h2><p><b>{E(C["legal_name"])}</b>{" (trading as Rentilla)" if C["legal_name"] != "Rentilla" else ""}, {E(C["legal_form"])}.{('<br>Registered office: ' + E(C["office_address"])) if C.get("office_address") else ""}</p>
<p>Payment partner: Razorpay ({paybadge.ENTITY}), for <a href="{pre}autopay/">rent autopay</a>.</p>
<p>Policies: <a href="{pre}terms/">Terms &amp; conditions</a> · <a href="{pre}refund-cancellation/">Cancellation &amp; refunds</a> · <a href="{pre}shipping-delivery/">Delivery &amp; installation</a> · <a href="{pre}privacy/">Privacy</a> · <a href="{pre}autopay/">Rent autopay</a></p>""")
    pages["complaints"] = ("Raise a Complaint | Rentilla",
      f"Raise a complaint about a Rentilla delivery, product, repair or billing issue. Email {C['complaints']}.",
      'Raise a <em>complaint</em>',
      f"""<p>Something not right with a delivery, a product, a repair or your bill? Tell us below and send it on WhatsApp or by email to {m(C["complaints"])}. Please include your registered phone number so we can find your order quickly.</p>
<form class="form" id="cf"><div class="two"><label>Your name<input id="cn" type="text" required autocomplete="name"></label><label>Phone number<input id="cp" type="tel" required inputmode="tel" autocomplete="tel"></label></div>
<div class="two"><label>City / pincode<input id="cc" type="text" autocomplete="postal-code"></label><label>Type of issue<select id="ct"><option>Delivery or installation</option><option>Product not working / repair</option><option>Billing or deposit</option><option>Pickup or return</option><option>Staff behaviour</option><option>Other</option></select></label></div>
<label>Describe the problem<textarea id="cm" required></textarea></label><div style="display:flex;gap:10px;flex-wrap:wrap"><button class="btn" type="submit" value="wa">Send on WhatsApp</button><button class="btn line" type="submit" value="mail">Send by email</button></div><div id="fmsg" role="status"></div></form>
<h2>If it isn’t resolved</h2><p>If your complaint is still open after our team’s reply, escalate it to the founder at {m(C["founder"])} with your complaint details.</p>
<p class="mut">For urgent issues you can also call {ph1} or {ph2}.</p>""",
      f"""const f=document.getElementById("cf");f.addEventListener("submit",e=>{{e.preventDefault();const v=id=>document.getElementById(id).value.trim();
const sub="Complaint: "+v("ct")+" - "+v("cn");const body="Name: "+v("cn")+"\\nPhone: "+v("cp")+"\\nCity/pincode: "+v("cc")+"\\nIssue: "+v("ct")+"\\n\\n"+v("cm");
if(e.submitter&&e.submitter.value==="wa"){{location.href="https://wa.me/{C["whatsapp"]}?text="+encodeURIComponent(sub+"\\n"+body);
document.getElementById("fmsg").textContent="WhatsApp should open with your complaint filled in. Press send there.";return}}
location.href="mailto:{C["complaints"]}?subject="+encodeURIComponent(sub)+"&body="+encodeURIComponent(body);
document.getElementById("fmsg").textContent="Your email app should open with the complaint filled in. Press send there. If it doesn’t open, email {C["complaints"]} directly.";}});""")
    pages["terms"] = ("Terms & Conditions | Rentilla",
      "Rentilla rental terms: tenure, monthly rent, refundable security deposit, delivery, maintenance and returns.",
      'Terms &amp; <em>conditions</em>',
      f"""<p>These terms apply to every rental from Rentilla, run by {E(C["legal_name"])}, {E(C["legal_form"])}. By placing an order you agree to them.</p>
<h2>Plan and rent</h2><ul><li>Rentilla has one monthly plan. Rent is charged every month at the price confirmed with your order.</li><li>The plan has a 6-month lock-in period. After six months you may continue month to month or return the items.</li></ul>
<h2>Security deposit</h2><ul><li>A refundable deposit equal to two months of your total monthly rent.</li>
<li>Deposits are refunded when items are returned in good condition, after adjusting any unpaid rent or damage beyond normal wear.</li></ul>
<h2>Payment</h2><ul><li>No prepayment is required. You pay after the items are delivered, inspected and installed.</li><li>Payment status and due dates are shared with you; reminders are sent before each due date.</li>
<li>You can pay the monthly rent by UPI each month, or set up <a href="{pre}autopay/">autopay</a> (UPI AutoPay, card or bank mandate). Autopay is optional and free.</li>
<li>To secure rented items, Rentilla may ask for a UPI mandate authorising deduction of an agreed amount if items are not returned.</li></ul>
<h2 id="autopay">Autopay (optional)</h2><ul>
<li>When you set up autopay, you authorise Rentilla, through its payment partner Razorpay ({paybadge.ENTITY}), to debit your monthly rent (the fixed amount shown on the approval link) every month on your due date, from the first to the last debit date shown, unless you cancel earlier.</li>
<li>Your bank or UPI app notifies you at least 24 hours before each debit. You may skip a debit or cancel the mandate at any time through your UPI app, bank or card issuer, or by writing to us. Cancelling autopay doesn’t end the rental: the rent remains payable by UPI.</li>
<li>If a debit fails, it is retried automatically for up to 3 days. After that, the rent is payable by UPI.</li>
<li>We cancel the mandate when your rental ends, and if your rent changes we cancel it and send a new link for the new amount. Anything debited after the rental has ended, or debited in error, is refunded as set out in the <a href="{pre}refund-cancellation/">cancellation &amp; refund policy</a>.</li>
<li>Rentilla charges nothing for autopay.</li></ul>
<h2>KYC</h2><p>A valid photo ID and address proof are required before delivery.</p>
<h2>Delivery, maintenance and returns</h2><ul><li>Delivery, assembly and installation are free within our service area (Delhi NCR, the cities listed on our website and the towns around them). For larger orders we may also deliver outside this area; we confirm this with you before accepting the order.</li>
<li>Outside Delhi NCR the minimum order is {rs(C["min_order"])} a month in rent. Smaller orders can be sent as a special request, which we confirm case by case.</li>
<li>Repairs and maintenance are free during the tenure. Report issues to {m(C["complaints"])} or call {ph1}.</li>
<li>Items remain Rentilla’s property. Please don’t sell, sub-let or move them to another address without telling us.</li><li>At the end of the tenure we pick up the items from your address.</li></ul>
<h2>Cancellation and refunds</h2><p>See the <a href="{pre}refund-cancellation/">cancellation &amp; refund policy</a> and the <a href="{pre}shipping-delivery/">delivery &amp; installation policy</a>.</p>
<h2>Governing law</h2><p>These terms are governed by the laws of India, and the courts at Delhi have jurisdiction.</p>
<h2>Contact</h2>{mails}<p class="note">These terms summarise Rentilla’s rental policy. Your order confirmation and rental agreement may include further details.</p>""")
    pages["privacy"] = ("Privacy Policy | Rentilla",
      "How Rentilla collects, uses and protects your personal information and KYC documents.",
      'Privacy <em>policy</em>',
      f"""<p>Rentilla ({E(C["legal_name"])}) respects your privacy. This page explains what we collect and why.</p>
<h2>What we collect</h2><ul><li>Name, phone number, email address and delivery address with pincode.</li><li>KYC documents (photo ID and address proof) for verification.</li><li>Order, payment status and rental history.</li></ul>
<h2>How we use it</h2><ul><li>To verify your identity, deliver and install items, and manage your rental.</li><li>To send order updates, payment reminders and receipts by WhatsApp, SMS or email.</li><li>To handle complaints and service requests.</li></ul>
<h2>Payments and autopay</h2><ul><li>Online payments and autopay are processed by Razorpay ({paybadge.ENTITY}), our payment partner. You enter your UPI, card or bank details only on Razorpay’s secure page.</li>
<li>Rentilla never sees or stores your UPI PIN, full card number, CVV or net-banking password.</li>
<li>From Razorpay we receive the payment status, amount, date, the type of method (UPI, card or bank) and the payment and mandate references, which we keep with your rental record.</li></ul>
<h2>Visit counting</h2><p>To see how many people use the website, it counts visits anonymously: a random ID kept in your browser, the page you are on, the website or ad that sent you, and whether you are on a phone or a computer. It doesn’t record your name, number or location.</p>
<h2>What we don’t do</h2><p>We don’t sell your personal information. We share it only with our staff and with the service partners who need it to run your rental: our database host (Supabase), our email service (Resend), our payment partner (Razorpay) and our delivery team. We also share it where the law requires.</p>
<h2>How long we keep it</h2><p>While you rent from us, and afterwards for as long as tax and accounting laws require us to keep payment and invoice records.</p>
<h2>Your choices</h2><p>To see, correct or delete your information, or to ask a privacy question, write to {m(C["founder"])}.</p>
<h2>Grievance officer</h2><p>{E(C["founder_name"])}, Founder, {m(C["founder"])}. We acknowledge every request within 48 hours.</p>
<h2>Contact</h2>{mails}""")
    pages["autopay"] = ("Rent Autopay: UPI AutoPay, Card or Bank Mandate | Rentilla",
      "Pay your Rentilla rent automatically by UPI AutoPay, card or bank mandate. Approve once, get a notice before every debit, cancel any time. Free.",
      'Rent <em>autopay</em>',
      f"""<p>Pay your monthly rent automatically with UPI AutoPay, a debit or credit card, or a bank mandate. You approve it once, and after that the rent is debited on your due date every month. Autopay is free and optional: you can always pay by UPI instead.</p>
<div class="rzpd rzpl">{paybadge.img(pre, lazy=False)}<p class="rzpt">Autopay is powered by Razorpay ({paybadge.ENTITY}). You approve it on Razorpay’s secure page, and Rentilla never sees your UPI PIN, card or bank details.</p></div>
<h2>How it works</h2><ol><li>Once your items are installed and your first payment (first month’s rent + deposit) is in, we send you a secure Razorpay link by email or WhatsApp.</li>
<li>Open it and approve with your UPI app and UPI PIN, a debit or credit card, or net banking. Razorpay may check your account with ₹5, which is refunded automatically.</li>
<li>From your next due date, the rent is debited every month. After each debit you get a receipt from us.</li></ol>
<h2>What you approve</h2><ul><li><b>Paid to:</b> Rentilla, through Razorpay, our payment partner.</li><li><b>Amount:</b> your monthly rent, a fixed amount shown on the link.</li>
<li><b>How often:</b> monthly, on your due date.</li><li><b>From and until:</b> the first and last debit dates are shown on the link (usually 24 months), unless you cancel earlier.</li>
<li><b>Purpose:</b> monthly rent for your Rentilla order.</li></ul>
<h2>A notice before every debit</h2><ul><li>Your bank or UPI app notifies you at least 24 hours before each debit, with the amount and date. You can skip that debit or cancel from there.</li>
<li>We also email you 3 days before each debit.</li><li>After each debit, your bank confirms it and we email you a receipt.</li></ul>
<h2>Pause or cancel any time</h2><ul><li><b>UPI AutoPay:</b> open your UPI app, go to Autopay (or Mandates), choose Rentilla, then pause or cancel.</li>
<li><b>Card or bank mandate:</b> through your bank or card issuer, or ask us.</li>
<li>Or write to {m(C["email"])} or WhatsApp us on {ph1}, and we cancel it the same working day.</li>
<li>We cancel autopay ourselves when your rental ends. If your rent changes, we cancel the old mandate and send you a new link.</li></ul>
<h2>Limits</h2><p>Under RBI rules, UPI AutoPay and card mandates can debit up to ₹15,000 at a time without asking you to approve each debit. If your monthly rent is above ₹15,000, use a bank mandate (net banking or debit card) instead.</p>
<h2>If a debit fails</h2><ul><li>Razorpay tries again automatically, once a day for up to 3 days, and we email you so you can keep the amount in your account. Please don’t pay separately during this time, so you don’t pay twice.</li>
<li>If every try fails, autopay stops and we ask you to pay by UPI. We can set autopay up again whenever you like.</li></ul>
<h2>Charges</h2><p>Rentilla charges nothing for autopay or for a failed debit. Your bank may have its own charges for a failed bank-mandate debit.</p>
<h2>Wrong debit?</h2><p>Write to {m(C["complaints"])} or WhatsApp us. Anything debited in error, or after your rental has ended, is refunded to the same account: we start the refund within 2 working days of confirming it, and banks usually take 5–7 working days to credit it. You can also raise it with your bank.</p>
<h2>Your details stay with Razorpay</h2><p>You enter your UPI, card or bank details only on Razorpay’s secure page. Rentilla never sees your UPI PIN, full card number, CVV or net-banking password. We receive only the payment status, amount, the type of method and Razorpay’s payment reference.</p>
<p class="mut">See also our <a href="{pre}terms/#autopay">terms</a>, <a href="{pre}refund-cancellation/">cancellation &amp; refund policy</a> and <a href="{pre}privacy/">privacy policy</a>.</p>{mails}""")
    pages["refund-cancellation"] = ("Cancellation & Refund Policy | Rentilla",
      "Rentilla's cancellation and refund policy: free cancellation before delivery, deposit refunds, early returns and refunds of wrong autopay debits.",
      'Cancellation &amp; <em>refunds</em>',
      f"""<p>Rentilla rents furniture and appliances by the month. This page explains how to cancel and how refunds work.</p>
<h2>Cancelling before delivery</h2><p>You can cancel any time before delivery, free of charge. Nothing is taken in advance: you pay only after the items are delivered, inspected and installed.</p>
<h2>At delivery</h2><p>If an item is damaged, doesn’t work or isn’t what you ordered, you can refuse it at delivery and pay nothing for it. We replace it or remove it from your order.</p>
<h2>Ending your rental</h2><ul><li>The plan has a 6-month lock-in. After six months you can continue month to month or return the items. To return, tell us at least 7 days before your next due date and we book a free pickup.</li>
<li>Rent is charged by the month. If you return items partway through a month you’ve paid for, that month’s rent isn’t refunded.</li>
<li>If you need to end the rental within the lock-in, write to us. Any charge for closing early is confirmed with you in writing before the pickup.</li></ul>
<h2>Security deposit</h2><p>Your deposit is refunded within 7 working days after pickup, to your bank account or UPI ID, after adjusting any unpaid rent or damage beyond normal wear. If we adjust anything, we tell you what and why before refunding the rest.</p>
<h2>Autopay refunds</h2><p>Anything debited in error, or after your rental has ended, is refunded to the same account. We start the refund within 2 working days of confirming it, and banks usually take 5–7 working days to credit it. You can cancel autopay any time (see <a href="{pre}autopay/">rent autopay</a>).</p>
<h2>How to ask</h2><p>Write to {m(C["email"])} with your order number, or WhatsApp us on {ph1}. For complaints, use {m(C["complaints"])}.</p>{mails}""")
    pages["shipping-delivery"] = ("Delivery & Installation Policy (Shipping) | Rentilla",
      "How Rentilla delivers: free delivery, assembly and installation by our own team across Delhi NCR and nearby cities, KYC first, pickup at the end.",
      'Delivery &amp; <em>installation</em>',
      f"""<p>Rentilla delivers with its own team and vans; we don’t send items by courier.</p>
<h2>Where we deliver</h2><ul><li>Delhi NCR and the cities listed on our website, and the towns around them.</li>
<li>Outside Delhi NCR the minimum order is {rs(C["min_order"])} a month in rent. Smaller orders and places further away can be sent as a special request, which we confirm case by case before accepting the order.</li></ul>
<h2>Before delivery</h2><ul><li>We confirm your order by phone or WhatsApp and check your KYC (photo ID and address proof).</li>
<li>We then agree the delivery date and time with you. If we can’t make the agreed date, we tell you in advance and agree a new one.</li></ul>
<h2>On the day</h2><ul><li>Delivery, assembly and installation are free within our service area.</li><li>Please check every item. You pay only after the items are delivered, inspected and installed; anything damaged or not working can be refused (see the <a href="{pre}refund-cancellation/">cancellation &amp; refund policy</a>).</li>
<li>You can follow the van live on a map from your order’s tracking link.</li></ul>
<h2>During your rental</h2><ul><li>Repairs and maintenance are free. Report issues to {m(C["complaints"])} or call {ph1}.</li><li>Moving home? Tell us before you move the items.</li></ul>
<h2>Pickup</h2><p>When your rental ends, we pick up the items from your address, free of charge.</p>{mails}""")
    return pages

def make_webp(root):
    """WebP copies of our own photos (about a third smaller than JPEG); originals are kept."""
    from PIL import Image
    made = 0
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x != "razorpay"]   # Razorpay's badge is served exactly as Razorpay made it (paybadge.py)
        for f in files:
            if not f.lower().endswith((".jpg", ".jpeg", ".png")) or f in ("favicon.png", "og.jpg"): continue
            src = os.path.join(d, f); dst = os.path.splitext(src)[0] + ".webp"
            if os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src): continue
            im = Image.open(src)
            im = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")
            im.save(dst, "WEBP", quality=90 if f.endswith(".png") else 80, method=6); made += 1
    return made

from indexnow import INDEXNOW_KEY   # public by design: served at /<key>.txt so IndexNow engines can verify the site

def force_https(out, domain):
    """GitHub Pages also serves the site over plain http, and Google has indexed some http:// copies. Until "Enforce HTTPS" is
    switched on in the repository's Pages settings, every page sends http visitors (and Googlebot, which runs scripts) to https."""
    tag = ('<script>if(location.protocol==="http:"&&(location.hostname==="' + domain + '"||location.hostname==="www.' + domain +
           '"))location.replace("https:"+location.href.slice(5))</script>')
    n = 0
    for root, _, files in os.walk(out):
        for f in files:
            if not f.endswith(".html"): continue
            fp = os.path.join(root, f); h = open(fp, encoding="utf-8").read()
            if 'location.protocol==="http:"' in h: continue
            i = h.find("<head>")
            if i < 0: continue
            open(fp, "w", encoding="utf-8").write(h[:i + 6] + tag + h[i + 6:]); n += 1
    return n

def write_sitemaps(out, D, groups):
    """/sitemap.xml is an index of one sitemap per kind of page, so Search Console can show indexing for each kind."""
    os.makedirs(f"{out}/sitemaps", exist_ok=True)
    idx = []
    for name, urls in groups:
        if not urls: continue
        open(f"{out}/sitemaps/{name}.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
            + "".join(f"  <url><loc>{u}</loc><lastmod>{lm}</lastmod><changefreq>weekly</changefreq><priority>{p}</priority></url>\n" for u, p, lm in urls) + "</urlset>\n")
        idx.append((f"{D}/sitemaps/{name}.xml", max(lm for _, _, lm in urls)))
    open(f"{out}/sitemap.xml", "w").write('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"  <sitemap><loc>{u}</loc><lastmod>{lm}</lastmod></sitemap>\n" for u, lm in idx) + "</sitemapindex>\n")
    return sum(len(u) for _, u in groups)

def main():
    os.makedirs(OUT, exist_ok=True)
    if os.path.isdir(f"{OUT}/img"): print("WebP photos made:", make_webp(f"{OUT}/img"))
    n_live = apply_live(live_rows())
    if n_live: print("Live catalogue:", n_live, "products in", len(CATS), "categories")
    open(f"{OUT}/index.html","w").write(page())
    for c in CITY:
        d = f"{OUT}/rent/{c['slug']}"; os.makedirs(d, exist_ok=True)
        open(f"{d}/index.html","w").write(page(c))
    # Google Ads landing pages (/furniture-for-rent/<town>/): towns within 100 km, out of Google's index and the sitemap
    lp_towns = adlp.towns(CITY, km, HUB, CONFIG["near_km"], slug)
    print("Ad landing pages:", adlp.write_all(OUT, lp_towns, adlp.pool(CITY, slug), CONFIG, ITEMS, CATS, km, FONT_CSS, orders.FONT_PRELOAD,
                                              orders.TRACK_JS, WA_SVG, isrc, PHOTOS))
    os.makedirs(f"{OUT}/order", exist_ok=True); os.makedirs(f"{OUT}/admin", exist_ok=True)
    order_cities = [(c["slug"], c["name"], zone_of(c)) for c in CITY] + [(t["slug"], t["name"], t["zone"]) for t in lp_towns if not t["own"]]
    open(f"{OUT}/order/index.html","w").write(orders.order_page(CONFIG, ITEMS, CATS, css(), cities=order_cities))
    # customer profile page: login with a WhatsApp code, details, documents, deposit/discount request, autopay (account.py)
    os.makedirs(f"{OUT}/profile", exist_ok=True)
    open(f"{OUT}/profile/index.html","w").write(account.profile_page(CONFIG, ITEMS, CATS, css()))
    open(f"{OUT}/admin/index.html","w").write(orders.admin_page(CONFIG, css()))
    os.makedirs(f"{OUT}/admin/products", exist_ok=True)
    open(f"{OUT}/admin/products/index.html","w").write(admin_products.page(CONFIG, STATIC_ITEMS, STATIC_CATS, css()))
    for k, f in (("track", orders.track_page), ("driver", orders.driver_page)):   # customer tracking + driver location pages
        os.makedirs(f"{OUT}/{k}", exist_ok=True); open(f"{OUT}/{k}/index.html","w").write(f(CONFIG, css()))
    shutil.copytree("vendor/leaflet", f"{OUT}/vendor/leaflet", dirs_exist_ok=True)   # self-hosted map library
    os.makedirs(f"{OUT}/js", exist_ok=True)
    shutil.copy("vendor/pincodes.json", f"{OUT}/js/pincodes.json")                  # pincode -> map position, delivery area
    os.makedirs(f"{OUT}/vendor", exist_ok=True); shutil.copy("vendor/qrcode.js", f"{OUT}/vendor/qrcode.js")  # UPI QR codes (MIT)
    shutil.copy("src/map.js", f"{OUT}/admin/map.js")                                # orders map for the dashboard
    os.makedirs(SQL_DIR, exist_ok=True)
    open(f"{SQL_DIR}/setup.sql","w").write(orders.SQL + admin_products.sql(STATIC_ITEMS) + orders.VISITORS_SQL + orders.OPS_SQL + orders.reminders_sql(CONFIG) + orders.autopay_sql(CONFIG) + orders.account_sql(CONFIG))
    # for a database that already has orders and products: everything added since (safe to run more than once)
    open(f"{SQL_DIR}/upgrade.sql","w").write("-- Rentilla upgrade: live visitor counter, founder discounts, rent payments, complaints, live van tracking, payment reminder emails, rent autopay and the customer profile page.\n"
        "-- Run once in Supabase > SQL Editor (paste everything, then Run). Running it again does no harm.\n" + orders.VISITORS_SQL + orders.OPS_SQL + orders.reminders_sql(CONFIG) + orders.autopay_sql(CONFIG) + orders.account_sql(CONFIG))
    if os.path.exists(f"{SQL_DIR}/visitors.sql"): os.remove(f"{SQL_DIR}/visitors.sql")  # now part of upgrade.sql
    os.makedirs(f"{OUT}/js", exist_ok=True)
    shutil.copy("vendor/supabase-2.119.2.js", f"{OUT}/js/supabase.js")  # self-hosted, pinned Supabase client
    if os.environ.get("RENTILLA_DOMAIN"):                    # add only after GoDaddy DNS points to GitHub
        open(f"{OUT}/CNAME","w").write(os.environ["RENTILLA_DOMAIN"] + "\n")
    open(f"{OUT}/.nojekyll","w").write("")
    open(f"{OUT}/404.html","w").write(PAGE_404)
    if not os.path.exists(f"{OUT}/config.js"):  # never overwrite your saved keys
        open(f"{OUT}/config.js","w").write(CONFIG_JS)
    bp = back_pages()
    for k,(t,d,h,b,*sc) in bp.items():
        os.makedirs(f"{OUT}/{k}", exist_ok=True)
        open(f"{OUT}/{k}/index.html","w").write(back(k,t,d,h,b,*(sc or [""])))
    # renting guides (/blog/): prices and photos come from the live catalogue loaded above
    blog_urls = blog.write_all(OUT, CONFIG, ITEMS, STATIC_ITEMS, CITY, css(), orders.FONT_PRELOAD, orders.TRACK_JS, WA_SVG,
                               lambda i, pre: isrc(i["thumb"], pre))
    print("Guides:", max(0, len(blog_urls) - 1))
    # city pages for each appliance and home combo (/rent/<city>/<page>/), released in batches of 10 cities a day
    cp_urls = citypages.write_all(OUT, CONFIG, ITEMS, STATIC_ITEMS, CITY, css(), orders.FONT_PRELOAD, orders.TRACK_JS, WA_SVG,
                                  lambda i, pre: isrc(i["thumb"], pre), zone_of, indexed)
    print("City item and combo pages:", len(cp_urls), "in", len(citypages.live_cities(CITY)), "cities")
    # five rent-versus-own guides per indexed city (/rent/<city>/<guide>/)
    ca_urls = cityadvice.write_all(OUT, CONFIG, ITEMS, STATIC_ITEMS, CITY, css(), orders.FONT_PRELOAD, orders.TRACK_JS, WA_SVG,
                                   lambda i, pre: isrc(i["thumb"], pre), zone_of, indexed)
    print("City rent-versus-own guides:", len(ca_urls))
    # five pages per furniture type per indexed city (/rent/<city>/<type>/ and its guides)
    cf_urls = cityfurniture.write_all(OUT, CONFIG, ITEMS, STATIC_ITEMS, CITY, css(), orders.FONT_PRELOAD, orders.TRACK_JS, WA_SVG,
                                      lambda i, pre: isrc(i["thumb"], pre), zone_of, indexed)
    print("City furniture pages:", len(cf_urls))
    # five cost-comparison pages per indexed city, and a guides page per city that lists everything
    cc_urls = citycost.write_all(OUT, CONFIG, ITEMS, STATIC_ITEMS, CITY, css(), orders.FONT_PRELOAD, orders.TRACK_JS, WA_SVG,
                                 lambda i, pre: isrc(i["thumb"], pre), zone_of, indexed)
    cg_urls = cityguides.write_all(OUT, CONFIG, ITEMS, STATIC_ITEMS, CITY, css(), orders.FONT_PRELOAD, orders.TRACK_JS, WA_SVG,
                                   lambda i, pre: isrc(i["thumb"], pre), zone_of, indexed)
    print("City cost pages:", len(cc_urls), "| city guide pages:", len(cg_urls))
    today = datetime.date.today().isoformat(); D = CONFIG["domain"]
    core = [(D+"/","1.0",today)] + [(f"{D}/{k}/","0.5",today) for k in bp] + [(u, "0.7", lm) for u, lm in blog_urls]
    hubs = [(f"{D}/rent/{c['slug']}/", "0.9" if c["km"]<60 else "0.8", today) for c in CITY if indexed(c)] + [(u, "0.6", lm) for u, lm in cg_urls]
    n = write_sitemaps(OUT, D, [("pages", core), ("cities", hubs),
                                ("city-appliances-and-packages", [(u, "0.6", lm) for u, lm in cp_urls]),
                                ("city-furniture", [(u, "0.6", lm) for u, lm in cf_urls]),
                                ("city-rent-or-buy", [(u, "0.6", lm) for u, lm in ca_urls]),
                                ("city-costs", [(u, "0.6", lm) for u, lm in cc_urls])])
    print("Sitemap URLs:", n)
    open(f"{OUT}/{INDEXNOW_KEY}.txt", "w").write(INDEXNOW_KEY)
    print("Pages sent to https:", force_https(OUT, os.environ.get("RENTILLA_DOMAIN", "rentilla.in")))
    open(f"{OUT}/robots.txt","w").write(f"User-agent: *\nAllow: /\nDisallow: /admin/\nDisallow: /driver/\nDisallow: /track/\nSitemap: {D}/sitemap.xml\n")
    print(len(ITEMS), "items;", len(CITY), "city pages")

if __name__ == "__main__": main()
