"""Google Ads landing pages: /furniture-for-rent/<town>/, one focused page per town within 100 km of central Delhi,
written for the search "furniture for rent in <town>".

They are kept out of Google's search index and the sitemap (the /rent/<city>/ pages handle organic search), and
nothing on the site links to them, so each page only gets visitors from its own ad. Google's ad crawler can still read
them (noindex doesn't stop it). Prices and item photos come from the live catalogue, like the rest of the site.
"""
import datetime, html, os, urllib.parse
import paybadge

E = html.escape
PATH = "furniture-for-rent"
RADIUS_KM = 100
# towns within 100 km that have no /rent/ page of their own: (name, state, lat, lon)
EXTRA = [("Loni", "Uttar Pradesh", 28.7500, 77.2900), ("Manesar", "Haryana", 28.3515, 76.9428),
         ("Sohna", "Haryana", 28.2473, 77.0650), ("Modinagar", "Uttar Pradesh", 28.8350, 77.5800),
         ("Jhajjar", "Haryana", 28.6063, 76.6565), ("Dharuhera", "Haryana", 28.2050, 76.7980),
         ("Khurja", "Uttar Pradesh", 28.2540, 77.8550)]
SKIP = {"tijara"}    # a heritage town with hardly anyone renting
ALSO = {"haridwar"}  # /rent/ cities beyond 100 km that get an ad page anyway
# well-known areas named on a town's page
LOCAL = {"haridwar": ["SIDCUL", "BHEL Ranipur", "Shivalik Nagar", "Jwalapur", "Kankhal", "Bahadrabad"]}
# fresh photos for one town's page, kept in img/lp/<town>/ (a .jpg and .webp at 1200 px, and t/<name>.webp at 640 px):
# [(file name without extension, caption)]. The first one becomes the big photo at the top.
TOWN_PHOTOS = {}
FURNITURE = ("beds", "sofas", "dining", "study", "storage")
SHORT = {"beds": "Beds & mattresses", "sofas": "Sofas", "dining": "Dining & coffee tables", "study": "Study tables & chairs",
         "storage": "Wardrobes & storage"}
PHOTOS = ["double-bed-with-storage-velvet-1", "red-velvet-sofa-3-seater", "single-bed-study-table-room",
          "double-bed-with-storage-wood", "revolving-office-chair-red", "red-velvet-sofa-single-seater", "double-bed-room-setup"]
rs = lambda n: f"₹{n:,}"

PHONE_SVG = ('<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor" aria-hidden="true"><path d="M6.6 10.8a15.1 15.1 0 006.6 6.6l2.2-2.2a1 1 0 011-.25 11.4 11.4 0 003.6.57 1 1 0 011 1V20a1 1 0 01-1 1A17 17 0 013 4a1 1 0 011-1h3.5a1 1 0 011 1c0 1.25.2 2.45.57 3.57a1 1 0 01-.25 1z"/></svg>')
PIN_SVG = ('<svg viewBox="0 0 24 24" width="16" height="16" fill="currentColor" aria-hidden="true"><path d="M12 2a7 7 0 00-7 7c0 5.2 7 13 7 13s7-7.8 7-13a7 7 0 00-7-7zm0 9.5A2.5 2.5 0 1112 6.5a2.5 2.5 0 010 5z"/></svg>')

CSS = """
:root{--bg:#f7f8f5;--ink:#14201a;--mut:#5f6b63;--forest:#0d2518;--green:#1d7a45;--mint:#e3f1e7;--amber:#e9a324;--line:#e2e8e2;--wa:#1b8f4c}
*{box-sizing:border-box;min-width:0}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 Inter,system-ui,sans-serif;padding-bottom:78px;overflow-x:clip}
h1,h2,h3{font-family:"Playfair Display",Georgia,serif;line-height:1.08;margin:0 0 .4em;font-weight:700;text-wrap:balance}
h1{font-size:clamp(38px,6.6vw,64px)}h2{font-size:clamp(27px,3.6vw,40px)}
h3{font:700 16px/1.3 Inter,system-ui,sans-serif}em{font-style:italic;color:var(--amber)}
a{color:inherit}p{margin:0 0 1em}.mut{color:var(--mut)}
.w{max-width:1160px;margin:auto;padding:0 max(5vw,16px)}.band{padding:clamp(40px,6vw,76px) 0}.tight{padding-top:0}
a:focus-visible,summary:focus-visible{outline:3px solid var(--amber);outline-offset:2px;border-radius:8px}
.bar{position:sticky;top:0;z-index:20;background:#fffffff2;backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.bar .w{display:flex;align-items:center;gap:12px;min-height:64px}
.logo{display:flex;align-items:center;gap:9px;text-decoration:none;margin-right:auto}
.logo img{width:40px;height:40px;border-radius:50%}
.logo b{font:400 18px "Krona One",Inter,sans-serif;letter-spacing:.02em;display:block;line-height:1}
.logo small{display:block;font-size:8.5px;letter-spacing:.2em;color:var(--green);margin-top:4px;white-space:nowrap}
.tel{display:inline-flex;align-items:center;gap:6px;font-weight:700;text-decoration:none;white-space:nowrap;color:var(--forest)}
@media(max-width:560px){.tel span,.bar .btn{display:none}.tel{width:44px;height:44px;justify-content:center;border:1.5px solid var(--line);border-radius:50%}}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:48px;padding:0 22px;border-radius:999px;border:0;
 font:700 16px Inter,system-ui,sans-serif;text-decoration:none;cursor:pointer;background:var(--green);color:#fff;white-space:nowrap}
.btn.amber{background:var(--amber);color:#1b1407}.btn.wa{background:var(--wa);color:#fff}.btn.ghost{background:transparent;color:inherit;box-shadow:inset 0 0 0 1.5px currentColor}
.btn.sm{min-height:40px;padding:0 16px;font-size:14.5px}.btn svg{width:20px;height:20px;flex:none}
.hero{background:radial-gradient(ellipse at 88% 0,#1d7a4566,transparent 60%),var(--forest);color:#eef4ef}
.hero .w{display:grid;gap:30px;padding-top:clamp(26px,5vw,64px);padding-bottom:clamp(34px,5vw,64px)}
@media(min-width:900px){.hero .w{grid-template-columns:1.12fr .88fr;align-items:center}}
.where{display:inline-flex;gap:6px;align-items:center;font-size:13px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:#a6dcb9;margin-bottom:12px}
.lede{font-size:clamp(17px,2vw,19px);color:#d3e0d6;max-width:56ch}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0 24px;padding:0;list-style:none}
.chips li{background:#ffffff12;border:1px solid #ffffff2e;border-radius:999px;padding:6px 13px;font-size:14px;color:#d3e0d6}.chips b{color:#fff}
@media(max-width:560px){.chips{margin:16px 0 20px}.chips li.x{display:none}}
.ctas{display:flex;flex-wrap:wrap;gap:10px}
.ticks{display:flex;flex-wrap:wrap;gap:6px 18px;margin:22px 0 0;padding:0;list-style:none;font-size:14.5px;color:#d3e0d6}
.ticks li:before{content:"\\2713\\00a0";color:var(--amber);font-weight:800}
.zone{margin:16px 0 0;font-size:14px;color:#b6c8bb;max-width:60ch}
.shot{margin:0;position:relative}
.shot img{display:block;width:100%;height:auto;aspect-ratio:4/3;object-fit:cover;border-radius:22px;background:#fff;box-shadow:0 22px 60px #0008}
.shot figcaption{position:absolute;left:12px;bottom:12px;background:#0d2518e0;color:#fff;font-size:13px;border-radius:999px;padding:5px 12px}
.eyebrow{display:inline-block;background:var(--mint);color:var(--green);font-size:12px;font-weight:700;border-radius:999px;padding:3px 12px;margin-bottom:10px;letter-spacing:.03em}
.head{display:flex;flex-wrap:wrap;align-items:end;justify-content:space-between;gap:10px 24px;margin-bottom:20px}.head p{margin:0;color:var(--mut);max-width:56ch}
.cats{display:flex;gap:8px;overflow-x:auto;margin:0 0 18px;padding:0 0 4px;list-style:none;scrollbar-width:none}
.cats li{flex:none;background:#fff;border:1px solid var(--line);border-radius:12px;padding:7px 13px;font-size:14px;white-space:nowrap}.cats b{color:var(--green)}
.grid{display:grid;grid-template-columns:repeat(2,1fr);gap:12px}
@media(min-width:700px){.grid{grid-template-columns:repeat(3,1fr)}}@media(min-width:1020px){.grid{grid-template-columns:repeat(5,1fr);gap:16px}}
.card{background:#fff;border:1px solid var(--line);border-radius:16px;overflow:hidden;display:flex;flex-direction:column}
.card img{display:block;width:100%;height:auto;aspect-ratio:1;object-fit:contain;background:#fff;padding:8px}
.card div{padding:4px 12px 14px;display:flex;flex-direction:column;gap:8px;flex:1}
.card h3{margin:0;font-size:14.5px;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.card .pr{margin:auto 0 0;font-size:14px;color:var(--mut)}.card .pr b{font-size:19px;color:var(--ink)}
.more{margin-top:20px;display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center}
.photos{display:grid;grid-auto-flow:column;grid-auto-columns:min(74%,300px);gap:12px;overflow-x:auto;scroll-snap-type:x mandatory;padding-bottom:6px;scrollbar-width:thin}
.photos figure{margin:0;scroll-snap-align:start}.photos img{display:block;width:100%;height:auto;aspect-ratio:4/3;object-fit:cover;border-radius:14px;background:#fff}
.photos figcaption{font-size:13px;color:var(--mut);margin-top:6px}
.pack{display:grid;gap:18px;background:var(--green);color:#fff;border-radius:22px;padding:clamp(22px,4vw,40px)}
@media(min-width:820px){.pack{grid-template-columns:1fr auto;align-items:center}}.pack h2{margin-bottom:.25em}.pack p{color:#dcefe2;margin:0;max-width:60ch}
.steps{display:grid;gap:14px;counter-reset:s;padding:0;margin:0;list-style:none}@media(min-width:820px){.steps{grid-template-columns:repeat(3,1fr)}}
.steps li{background:#fff;border:1px solid var(--line);border-radius:16px;padding:20px;counter-increment:s}
.steps li:before{content:counter(s);display:grid;place-items:center;width:36px;height:36px;border-radius:50%;background:var(--mint);color:var(--green);font-weight:800;margin-bottom:10px}
.steps h3{margin:0 0 4px}.steps p{margin:0;color:var(--mut);font-size:15px}
.costs{display:grid;gap:20px}@media(min-width:900px){.costs{grid-template-columns:1.1fr .9fr;align-items:start}}
.costs dl{margin:0;background:#fff;border:1px solid var(--line);border-radius:16px;overflow:hidden}
.costs dl div{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.25fr);gap:16px;padding:13px 18px;border-top:1px solid var(--line)}.costs dl div:first-child{border-top:0}
.costs dt{color:var(--mut)}.costs dd{margin:0;font-weight:700;text-align:right}
.eg{background:var(--mint);border-radius:16px;padding:20px}.eg h3{margin:0 0 8px}.eg p{margin:0 0 .6em}.eg p:last-child{margin:0}
.faq details{background:#fff;border:1px solid var(--line);border-radius:14px;margin-bottom:10px}
.faq summary{cursor:pointer;padding:15px 18px;font-weight:700;list-style:none;display:flex;justify-content:space-between;gap:12px}
.faq summary::-webkit-details-marker{display:none}.faq summary:after{content:"+";color:var(--green);font-size:22px;line-height:1}
.faq details[open] summary:after{content:"\\2013"}.faq details p{padding:0 18px 16px;margin:0;color:var(--mut)}
.final{background:var(--forest);color:#eef4ef;text-align:center}.final p{color:#d3e0d6;margin:0 auto 22px;max-width:54ch}.final .ctas{justify-content:center}
footer{background:#0a1c12;color:#a9b9ad;font-size:14px;padding:30px 0 34px}footer a{color:#e1ebe4}footer p{margin:0 0 10px;max-width:none}
footer .links{display:flex;flex-wrap:wrap;gap:6px 16px;margin:0 0 12px}
.dock{position:fixed;left:0;right:0;bottom:0;z-index:30;display:grid;grid-template-columns:1fr .8fr 1.2fr;gap:8px;
 padding:10px 12px calc(10px + env(safe-area-inset-bottom));background:#fffffff5;border-top:1px solid var(--line);box-shadow:0 -8px 24px #0d251814}
.dock .btn{min-height:46px;padding:0 8px;font-size:15px}.dock .call{background:#fff;color:var(--forest);box-shadow:inset 0 0 0 1.5px var(--forest)}
@media(min-width:900px){body{padding-bottom:0}.dock{display:none}}
.list{display:grid;gap:10px;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));padding:0;list-style:none}
.list a{display:block;background:#fff;border:1px solid var(--line);border-radius:14px;padding:14px 16px;text-decoration:none}.list small{display:block;color:var(--mut)}
"""

# Keeps the ad's tracking tags on the way to the booking page, so each order shows which ad and town it came from.
JS = """(()=>{try{const qs=new URLSearchParams(location.search),keep=new URLSearchParams();
for(const k of ["utm_source","utm_medium","utm_campaign","utm_term","utm_content"])if(qs.get(k))keep.set(k,qs.get(k).slice(0,100));
if(!keep.get("utm_source")&&(qs.get("gclid")||qs.get("gbraid")||qs.get("wbraid"))){keep.set("utm_source","google");keep.set("utm_medium","cpc")}
if(!keep.get("utm_content"))keep.set("utm_content",document.body.dataset.lp);
document.querySelectorAll("a[data-o]").forEach(a=>{const u=new URL(a.getAttribute("href"),location.href);keep.forEach((v,k)=>u.searchParams.set(k,v));a.href=u.pathname+u.search})
}catch(e){}})();"""


def towns(city, km, hub, near_km, slugify):
    """Every town the ads can target: the /rent/ cities within 100 km plus the extra towns, nearest first."""
    out = [dict(c, own=True) for c in city if (c["km"] <= RADIUS_KM or c["slug"] in ALSO) and c["slug"] not in SKIP]
    have = {t["slug"] for t in out}
    for n, s, la, lo in EXTRA:
        d = round(km(hub, (la, lo)))
        if d <= RADIUS_KM and slugify(n) not in have:
            out.append(dict(name=n, state=s, lat=la, lon=lo, slug=slugify(n), km=d, own=False))
    for t in out:
        t["zone"] = "near" if t["km"] <= near_km else "far"
    return sorted(out, key=lambda t: (t["km"], t["name"]))


def pool(city, slugify):
    """Every place we deliver that has a name on the site: the /rent/ cities plus the extra towns."""
    have = {c["slug"] for c in city}
    return list(city) + [dict(name=n, state=s, lat=la, lon=lo, slug=slugify(n)) for n, s, la, lo in EXTRA if slugify(n) not in have]


def _nearby(t, places, km, n=3):
    others = sorted((o for o in places if o["slug"] != t["slug"]), key=lambda o: km((t["lat"], t["lon"]), (o["lat"], o["lon"])))
    return [o["name"] for o in others[:n]]


def _photos(slug, captions):
    """(small, large, caption) for the town's own photos first, then our standard actual photos."""
    own = [(f"/img/lp/{slug}/t/{f}.webp", f"/img/lp/{slug}/{f}.webp", cap) for f, cap in TOWN_PHOTOS.get(slug, [])]
    return own + [(f"/img/real/t/{p}.webp", f"/img/real/{p}.webp", captions.get(p, "Rentilla furniture")) for p in PHOTOS]


def _picks(items, cats):
    """Up to two items per furniture category: one with our own photos where there is one, and the cheapest different kind."""
    out = []
    for c in cats:
        if c[0] not in FURNITURE: continue
        group = [i for i in items if i.get("cat") == c[0]]
        if not group: continue
        group.sort(key=lambda i: (0 if i.get("real") else 1, i["price"]))
        first = group[0]; out.append(first)
        other = [i for i in group[1:] if i.get("tag") != first.get("tag") and (c[0] != "beds" or "bed" in i["name"].lower())]
        second = min(other, key=lambda i: i["price"]) if other else (group[1] if len(group) > 1 else None)
        if second: out.append(second)
    return out[:10]


def _frm(items, test):
    p = [i["price"] for i in items if test(i)]
    return min(p) if p else None


def _where(name, areas, near3):
    near = f"{', '.join(near3[:-1])} and {near3[-1]}"
    if areas:
        return f"We deliver across {name}, including {', '.join(areas[:-1])} and {areas[-1]}, and to nearby {near}."
    return f"We also deliver to {near}."


def page(t, places, C, items, cats, km, font_css, font_preload, track_js, wa_svg, isrc, captions):
    name, slug = t["name"], t["slug"]
    n_ = E(name)
    ph1, ph2 = C["phones"]
    furn = [i for i in items if i.get("cat") in FURNITURE]
    bed = _frm(furn, lambda i: i["cat"] == "beds" and "bed" in i["name"].lower())
    sofa = _frm(furn, lambda i: i["cat"] == "sofas")
    study = _frm(furn, lambda i: i["cat"] == "study" and "table" in i["name"].lower()) or _frm(furn, lambda i: i["cat"] == "study")
    wardrobe = _frm(furn, lambda i: i["cat"] == "storage" and ("wardrobe" in i["name"].lower() or "almirah" in i["name"].lower()))
    pk = C["package_from"]
    far = t["zone"] == "far"
    book = f"/order/?city={slug}"
    hello = f"Hi Rentilla! I'm looking for furniture on rent in {name}."
    wa = f"https://wa.me/{C['whatsapp']}?text=" + urllib.parse.quote(hello)
    wa_pk = f"https://wa.me/{C['whatsapp']}?text=" + urllib.parse.quote(f"Hi Rentilla! I'd like a home furniture package in {name}.")
    near3 = _nearby(t, places, km)
    areas = LOCAL.get(slug, [])
    pics = _photos(slug, captions)
    title = f"Furniture for Rent in {name}" + (f" | Beds from {rs(bed)}/month" if bed else "") + " | Rentilla"
    desc = (f"Rent beds, sofas, wardrobes and study tables in {name}" + (f" from {rs(min(i['price'] for i in furn))}/month" if furn else "") +
            ". Free delivery and installation. Pay only after installation. One monthly plan with a 6-month lock-in.")
    minimum = (f"Orders in {name} start at {rs(C['min_order'])} a month in rent; a 1 BHK package covers that. Smaller orders can go as a special request."
               if far else f"No minimum order in {name}: rent a single chair or a whole flat.")

    chips = [("Beds", bed, ""), ("Sofas", sofa, ""), ("Study tables", study, " class=\"x\""), ("Wardrobes", wardrobe, " class=\"x\"")]
    chips_h = "".join(f"<li{x}>{k} from <b>{rs(v)}</b>/mo</li>" for k, v, x in chips if v) + f"<li>Home packages from <b>{rs(pk)}</b>/mo</li>"
    cats_h = "".join(f"<li>{E(SHORT.get(c[0], c[0]))} <b>from {rs(_frm(furn, lambda i, k=c[0]: i['cat'] == k))}</b></li>"
                     for c in cats if c[0] in FURNITURE and _frm(furn, lambda i, k=c[0]: i["cat"] == k))
    cards = "".join(
        f'<article class="card"><img src="{E(isrc(i["thumb"], "/"))}" alt="{E(i["name"])}" width="400" height="400" loading="lazy">'
        f'<div><h3>{E(i["name"])}</h3><p class="pr"><b>{rs(i["price"])}</b> /month</p>'
        f'<a class="btn sm" data-o href="/order/?items={E(urllib.parse.quote(i["key"]))}&amp;city={slug}">Rent this</a></div></article>'
        for i in _picks(items, cats))
    photos = "".join(f'<figure><img src="{a}" alt="{E(c)}" width="640" height="480" loading="lazy"><figcaption>{E(c)}</figcaption></figure>' for a, b, c in pics[1:] + pics[:1])
    eg = None
    b1 = next((i for i in furn if i["cat"] == "beds" and "bed" in i["name"].lower() and "double" in i["name"].lower()), None)
    s1 = next((i for i in sorted(furn, key=lambda i: i["price"]) if i["cat"] == "sofas" and "3" in i["name"]), None)
    if b1 and s1:
        mo = b1["price"] + s1["price"]
        eg = (f'<div class="eg"><h3>Example</h3><p>{E(b1["name"])} ({rs(b1["price"])}) and a {E(s1["name"].lower())} ({rs(s1["price"])}): '
              f'<b>{rs(mo)} a month</b>.</p><p>Deposit {rs(mo * 2)}, refunded when the items come back. After installation you pay '
              f'{rs(mo * 3)} (the first month plus the deposit), then {rs(mo)} each month.</p>'
              + (f'<p>In {n_} the minimum order is {rs(C["min_order"])} a month, so add a little more or ask for a special order.</p>'
                 if far and mo < C["min_order"] else "") + '</div>')
    faqs = [
        (f"How much does furniture on rent cost in {name}?",
         (f"Beds start at {rs(bed)} a month" if bed else "Items start low") + (f", sofas at {rs(sofa)}" if sofa else "") +
         f", and complete 1 BHK, 2 BHK and 3 BHK packages from {rs(pk)} a month. Delivery and installation are free."),
        ("Is there a minimum rental period?", "There is one simple monthly plan with a 6-month lock-in. After six months you can continue month to month or return the items."),
        ("How much is the security deposit?", "Two months of your total monthly rent. It is refundable when the items come back in good condition."),
        ("Do I have to pay before delivery?", "No. There is no prepayment. You pay only after the furniture is delivered, inspected and installed at your home. "
         "After that, pay the rent by UPI each month, or set up autopay once (UPI, card or net banking) through Razorpay, our secure payment partner."),
        (f"Is there a minimum order in {name}?", minimum),
        ("What if something breaks?", "Repairs and maintenance are included at no extra cost. Message us on WhatsApp and our team will sort it out."),
        ("Do you rent appliances too?", "Yes. Fridges, washing machines, coolers, heaters and more, on the same monthly plan. Add them when you book."),
    ]
    if areas:
        faqs.insert(1, (f"Which areas of {name} do you deliver to?", _where(name, areas, near3) + " Delivery and installation are free."))
    faq_h = "".join(f"<details><summary>{E(q)}</summary><p>{E(a)}</p></details>" for q, a in faqs)
    rows = [("Monthly rent", f"From {rs(min(i['price'] for i in furn))} per item" if furn else "Monthly"),
            ("Security deposit", "2 months' rent, refundable"), ("Delivery and installation", "Free"),
            ("Repairs and maintenance", "Included"), ("Lock-in", "6 months, then month to month"),
            ("When you pay", "After installation"), ("How you pay", "UPI, or autopay through Razorpay"), (f"Minimum order in {name}", f"{rs(C['min_order'])}/month" if far else "None")]
    rows_h = "".join(f"<div><dt>{E(a)}</dt><dd>{E(b)}</dd></div>" for a, b in rows)
    yr = datetime.date.today().year
    hero_src, hero_big, hero_cap = pics[0]
    return f"""<!DOCTYPE html>
<html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><meta name="robots" content="noindex,follow">
<meta name="theme-color" content="#0d2518"><link rel="icon" type="image/png" href="/img/favicon.png">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:image" content="{C['domain']}/img/og.jpg">
{font_preload}<link rel="preload" as="image" href="{hero_src}" fetchpriority="high">
<style>{font_css}{CSS}{paybadge.CSS}</style></head><body data-lp="lp-{slug}">
<header class="bar"><div class="w"><a class="logo" href="/"><img src="/img/logo-96.webp" alt="" width="40" height="40"><span><b>RENTILLA</b><small>RENT FURNITURE &amp; APPLIANCES</small></span></a>
<a class="tel" href="tel:+91{ph1}" aria-label="Call {ph1}">{PHONE_SVG}<span>{ph1}</span></a><a class="btn wa sm" href="{wa}">{wa_svg}WhatsApp</a></div></header>
<main>
<section class="hero"><div class="w"><div>
<p class="where">{PIN_SVG}Delivering across {n_}{", " + E(t["state"]) if t["state"] != name else ""}</p>
<h1>Furniture for Rent in {n_}</h1>
<p class="lede">Beds, mattresses, sofas, wardrobes, dining and study tables for one monthly rent. We deliver and install everything free, and you pay only once it's set up.</p>
<ul class="chips">{chips_h}</ul>
<div class="ctas"><a class="btn amber" data-o href="{book}">Choose furniture &amp; book</a><a class="btn wa" href="{wa}">{wa_svg}WhatsApp us</a></div>
<ul class="ticks"><li>Free delivery &amp; installation</li><li>Pay only after installation</li><li>Repairs included</li><li>No hidden charges</li></ul>
<p class="zone">{E(minimum)} {E(_where(name, areas, near3))}</p>
</div>
<figure class="shot"><img src="{hero_src}" srcset="{hero_src} 640w, {hero_big} 1200w" sizes="(min-width:900px) 470px, 92vw" width="640" height="480" alt="{E(hero_cap)}" fetchpriority="high"><figcaption>Actual photo · {E(hero_cap)}</figcaption></figure>
</div></section>
<section class="band" id="furniture"><div class="w">
<div class="head"><div><span class="eyebrow">Monthly prices</span><h2>Furniture on rent in {n_}</h2></div><p>Rent per item, per month. Pick what you need now and add more when you book.</p></div>
<ul class="cats">{cats_h}</ul>
<div class="grid">{cards}</div>
<div class="more"><a class="btn" data-o href="{book}">See all items and prices</a><span class="mut">Fridges, washing machines and coolers are on the same plan.</span></div>
</div></section>
<section class="band tight"><div class="w">
<div class="head"><div><span class="eyebrow">Actual photos</span><h2>See what you <em>actually</em> get</h2></div><p>Real photos of our own furniture, not catalogue pictures.</p></div>
<div class="photos">{photos}</div></div></section>
<section class="band tight" id="packages"><div class="w"><div class="pack"><div><h2>Furnish a whole flat in one go</h2>
<p>1 BHK, 2 BHK and 3 BHK packages from {rs(pk)} a month for students, professionals and families in {n_}. Tell us your home size and budget, and our team builds your package within hours.</p></div>
<a class="btn amber" href="{wa_pk}">Get a package quote</a></div></div></section>
<section class="band tight" id="how"><div class="w"><div class="head"><div><span class="eyebrow">How it works</span><h2>Three steps to a furnished home</h2></div></div>
<ol class="steps"><li><h3>Pick your furniture</h3><p>Choose online, or tell us on WhatsApp what you need and your budget.</p></li>
<li><h3>We deliver and install</h3><p>Free delivery and assembly at your home in {n_}, and our team checks that everything works.</p></li>
<li><h3>Pay after installation</h3><p>Pay the first month's rent and the refundable deposit once it's set up. After that, pay monthly by UPI, or set up autopay through Razorpay.</p></li></ol></div></section>
<section class="band tight" id="costs"><div class="w"><div class="head"><div><span class="eyebrow">No hidden charges</span><h2>What you pay</h2></div><p>The monthly rent and a refundable deposit. Nothing else.</p></div>
<div class="costs"><div><dl>{rows_h}</dl>{paybadge.line("/", "Autopay by UPI, card or net banking runs securely through Razorpay, an RBI-authorised payment aggregator.")}</div>{eg or ""}</div></div></section>
<section class="band tight faq" id="faq"><div class="w"><div class="head"><div><span class="eyebrow">Questions</span><h2>Renting furniture in {n_}</h2></div></div>{faq_h}</div></section>
<section class="band final"><div class="w"><h2>Ready to move in? <em>We'll handle the furniture.</em></h2>
<p>Book online or message us on WhatsApp. We deliver, install and look after everything in {n_}; you pay after it's set up.</p>
<div class="ctas"><a class="btn amber" data-o href="{book}">Book now</a><a class="btn wa" href="{wa}">{wa_svg}WhatsApp us</a><a class="btn ghost" href="tel:+91{ph1}">{PHONE_SVG}Call {ph1}</a></div></div></section>
</main>
<footer><div class="w"><div class="links"><a href="/">Rentilla home</a><a href="/about/">About us</a><a href="/contact/">Contact</a><a href="/terms/">Terms</a><a href="/privacy/">Privacy</a><a href="/refund-cancellation/">Refunds &amp; cancellation</a><a href="/shipping-delivery/">Delivery</a><a href="/complaints/">Complaints</a></div>
{paybadge.footer_row("/")}
<p>Rentilla is the trading name of {E(C['legal_name'])}, {E(C['legal_form'])}. Registered office: {E(C['office_address'])}.</p>
<p>Call <a href="tel:+91{ph1}">{ph1}</a> or <a href="tel:+91{ph2}">{ph2}</a> · <a href="mailto:{C['email']}">{C['email']}</a> · <a href="mailto:{C['complaints']}">{C['complaints']}</a> · © {yr} Rentilla</p></div></footer>
<nav class="dock" aria-label="Contact Rentilla"><a class="btn wa" href="{wa}">{wa_svg}WhatsApp</a><a class="btn call" href="tel:+91{ph1}">{PHONE_SVG}Call</a><a class="btn amber" data-o href="{book}">Book now</a></nav>
<script src="/config.js"></script>
<script>{track_js}</script>
<script>{JS}</script>
</body></html>"""


def index(all_towns, C, font_css, font_preload):
    """A list of every landing page with its address, for setting up the ads (kept out of Google too)."""
    far_ = [t["name"] for t in all_towns if t["km"] > RADIUS_KM]
    li = "".join(f'<li><a href="/{PATH}/{t["slug"]}/"><b>{E(t["name"])}</b><small>{t["km"]} km from central Delhi · '
                 f'{"no minimum order" if t["zone"] == "near" else "minimum ₹" + format(C["min_order"], ",") + "/month"}</small>'
                 f'<small>{C["domain"]}/{PATH}/{t["slug"]}/</small></a></li>' for t in all_towns)
    return f"""<!DOCTYPE html>
<html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Furniture for rent: city pages | Rentilla</title><meta name="robots" content="noindex,follow">
<meta name="theme-color" content="#0d2518"><link rel="icon" type="image/png" href="/img/favicon.png">{font_preload}
<style>{font_css}{CSS}body{{padding-bottom:0}}</style></head><body>
<header class="bar"><div class="w"><a class="logo" href="/"><img src="/img/logo-96.webp" alt="" width="40" height="40"><span><b>RENTILLA</b><small>RENT FURNITURE &amp; APPLIANCES</small></span></a></div></header>
<main class="band"><div class="w"><span class="eyebrow">For Google Ads</span><h1 style="font-size:clamp(32px,5vw,48px)">Furniture for rent: one page per town</h1>
<p class="mut">{len(all_towns)} towns: every town within {RADIUS_KM} km of central Delhi{"" if not far_ else ", plus " + E(", ".join(far_))}. Use each address as the final URL of that town's ad group.</p>
<ul class="list">{li}</ul></div></main></body></html>"""


def write_all(out, all_towns, places, C, items, cats, km, font_css, font_preload, track_js, wa_svg, isrc, captions):
    for t in all_towns:
        d = os.path.join(out, PATH, t["slug"]); os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(page(t, places, C, items, cats, km, font_css, font_preload, track_js, wa_svg, isrc, captions))
    with open(os.path.join(out, PATH, "index.html"), "w", encoding="utf-8") as f:
        f.write(index(all_towns, C, font_css, font_preload))
    return len(all_towns)
