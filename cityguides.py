"""Where readers find the guides (Dec 2026).

  /rent/<city>/guides/   every guide for one city on a single page: cost comparisons, renting or buying,
                         the five pages for each furniture type, appliances and packages, how-to guides
  home page              a "Guides and blog" section: featured posts, popular guides and a link to every city's guides
  /blog/                 a "Guides for your city" list
"""
import datetime, html, os
import blog, citypages as cp, cityadvice as ca, citycost as cc, cityfurniture as cf
from citypages import sent, nearby, pick_title, pick_desc, who, choose, NOTE
from furnituredata import F

E = html.escape
PUBLISHED = datetime.date(2026, 12, 24)
FEATURED = ["why-ro-water-is-essential", "fridge-temperature-food-safety", "how-to-use-semi-automatic-washing-machine",
            "geyser-electricity-consumption", "air-cooler-cleaning-dengue", "fridge-on-rent-delhi"]

CSS = (".bgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px;margin:18px 0}"
       ".bcard{display:flex;flex-direction:column;gap:6px;border:1px solid var(--line);border-radius:16px;padding:16px 18px;background:#fff;color:inherit;text-decoration:none}"
       ".bcard:hover{border-color:var(--green)}.bcard small{color:var(--green);font-weight:700;text-transform:uppercase;letter-spacing:.04em;font-size:12px}"
       ".bcard b{font-size:17px;line-height:1.3}.bcard span{color:var(--mut);font-size:14px;line-height:1.45}.bcard em{color:var(--green);font-style:normal;font-weight:600;font-size:14px;margin-top:auto}"
       ".gidx td,.gidx th{white-space:nowrap}@media(max-width:600px){.bgrid .bcard:nth-child(n+5){display:none}}")

START = {   # where each kind of reader should begin
    "students": [("short-term-furniture-rental", "renting for a course or a short stay"), ("rent-vs-second-hand", "renting vs buying second-hand"),
                 ("rent-vs-buy-calculator", "the rent vs buy calculator")],
    "work": [("rent-vs-emi", "renting vs buying on EMI"), ("furniture-moving-cost", "what moving costs"), ("total-cost-of-furnishing", "the full cost of furnishing a home")],
    "pilgrim": [("short-term-furniture-rental", "renting for a season"), ("installation-and-dismantling-cost", "installation and dismantling costs"),
                ("selling-used-furniture", "selling when you leave")],
    "family": [("total-cost-of-furnishing", "the full cost of furnishing a home"), ("rent-vs-emi", "renting vs EMI"),
               ("appliance-maintenance-cost", "what appliances cost to keep running")],
}

def city_list(all_cities):
    return cp.order(all_cities)

def chips(links):
    return '<ul class="chips">' + "".join(f'<li><a href="{h}">{E(t)}</a></li>' for h, t in links) + "</ul>"

# ---------------------------------------------------------------------------------------------
# The guides page for one city
# ---------------------------------------------------------------------------------------------
def page(city, c, cfg, items, live, css, font_preload, track_js, wa_svg, zone):
    D = cfg["domain"]; pre = "../../../"; cs, cn = city["slug"], city["name"]
    aud = who(city)
    url = f"{D}/rent/{cs}/guides/"
    keys = set(c.live)
    cost = chips([(f"{pre}rent/{cs}/{g['slug']}/", g["chip"]) for g in cc.GUIDES])
    advice = chips([(f"{pre}rent/{cs}/{g['slug']}/", g["chip"]) for g in ca.GUIDES])
    ftypes = cf.live_types(keys)
    rows = []
    for fid in ftypes:
        cells = [f'<a href="{pre}rent/{cs}/{cf.slug_of(fid, k)}/">{E(lab)}</a>' for k, lab in
                 (("rent", "On rent"), ("care", "Care tips"), ("types", "Types"), ("rvb", "Rent or buy?"), ("brand", "Branded or local?"))]
        rows.append([E(F[fid]["Pl"])] + cells)
    ftable = blog.table(["Furniture", "Prices", "Care", "Types", "Rent or buy", "Branded or local"], rows).replace('class="tbl', 'class="tbl gidx', 1)
    pages = cp.pages_for(city, items)
    appl = [(f"{pre}rent/{cs}/{s['slug']}/", f"{sent(s['name'])} on rent") for k, s in pages if k == "p"]
    if cs == "delhi":
        appl = [(f"{pre}blog/{p['guide']}/", f"{sent(p['name'])} on rent") for p in cp.PRODUCTS if any(x in keys for x in p["keys"])]
    combos = [(f"{pre}rent/{cs}/{s['slug']}/", sent(s["name"])) for k, s in pages if k == "c"]
    howto = [(f"{pre}blog/{g['slug']}/", g["title"]) for g in blog.published(items) if g.get("kind") == "explainer"]
    near = chips([(f"{pre}rent/{x['slug']}/guides/", f"Guides for {x['name']}") for x in nearby(city, live)])
    n_pages = 5 + 5 + 5 * len(ftypes) + len(appl) + len(combos)
    picks = [f'<a href="{pre}rent/{cs}/{sl}/">{E(t)}</a>' for sl, t in START[aud]]
    rent = cc.rent_month(c)
    where = ("" if cs == "delhi" else f"{E(cn)} is part of Delhi NCR, so there’s no minimum order. " if zone == "near" else
             f"{E(cn)} is about {city['km']} km from Delhi; outside Delhi NCR the minimum order is ₹{cfg['min_order']:,} a month in rent. ")
    body = (f'<article class="post"><div class="answer"><p>' + choose([
                f"Everything we’ve written for renting in {E(cn)}: {n_pages} pages on costs, furniture and appliances, with live prices and links to their sources.",
                f"{n_pages} guides for {E(cn)}, on what renting, buying and owning furniture and appliances really cost, with live prices and sources.",
                f"All {n_pages} of our guides for {E(cn)} in one place: costs, care, types and prices, with sources you can check."], cs, "gd", "ans")
            + f" {ca.aud_line(aud, E(cn), 'gd')} A good place to start: {picks[0]}, {picks[1]} or {picks[2]}.</p></div>"
            f'<p>{E(NOTE.get(cs, ""))} {where}A basic setup (bed, mattress, wardrobe, fridge and washing machine) rents for <b>{cc.rs(rent)} a month</b> here, '
            f'delivered and installed free.</p>'
            f'<h2 id="costs">Costs: renting, buying, EMI and second-hand</h2>{cost}'
            f'<h2 id="renting-or-buying">Renting or buying in {E(cn)}</h2>{advice}'
            f'<h2 id="furniture">Furniture guides for {E(cn)}</h2><p>Prices, care tips, types, and whether to rent or buy, for each kind of furniture:</p>{ftable}'
            + (f'<h2 id="appliances">Appliances on rent in {E(cn)}</h2>{chips(appl)}' if appl else "")
            + (f'<h2 id="packages">Home packages and combos in {E(cn)}</h2>{chips(combos)}' if combos else "")
            + (f'<h2 id="how-to">Using your appliances</h2>{chips(howto)}' if howto else "")
            + (f'<h2 id="haridwar">Living in Haridwar</h2>{blog.city_block(cs, pre)}' if cs == "haridwar" else "")
            + f'<h2 id="nearby">Guides for cities near {E(cn)}</h2>{near}'
            + f'<p>Ready to rent? See <a href="{pre}rent/{cs}/">everything we rent in {E(cn)}</a>, with prices.</p></article>')
    title = pick_title([f"Rental Guides for {cn}: Costs, Care & More | Rentilla", f"Rental Guides for {cn} | Rentilla", f"Rental Guides for {cn}"])
    desc = pick_desc([f"Every Rentilla guide for {cn}: renting vs buying, EMI and second-hand costs, care tips, types and prices for furniture and appliances, in one place.",
                      f"All our guides for {cn}: cost comparisons, furniture and appliance prices, care tips and rent-or-buy advice, in one place.",
                      f"Rental guides for {cn}: costs, furniture, appliances and care tips."])
    hero = (f'<div class="crumb"><a href="{pre}">Home</a> / <a href="{pre}rent/{cs}/">Rent in {E(cn)}</a> / Guides</div>'
            f'<h1 style="font-size:clamp(30px,4.4vw,48px)">Rental guides for {E(cn)}</h1>'
            f'<p class="byline"><span>{E(cn)}, {E(city["state"])}</span><span>{n_pages} guides</span></p>')
    ld = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": 1, "name": "Home", "item": D + "/"},
              {"@type": "ListItem", "position": 2, "name": f"Rent in {cn}", "item": f"{D}/rent/{cs}/"},
              {"@type": "ListItem", "position": 3, "name": "Guides", "item": url}]},
          {"@context": "https://schema.org", "@type": "CollectionPage", "@id": url + "#page", "url": url, "name": f"Rental guides for {cn}",
           "description": desc, "inLanguage": "en-IN", "publisher": {"@id": D + "/#business"}, "about": {"@type": "City", "name": cn}}]
    return blog._shell(cfg, pre, title, desc, url, f"{D}/img/og.jpg", "Rentilla: furniture and appliances on rent", "", ld, body, hero,
                       css + cp.CSS + CSS, font_preload, track_js, wa_svg, blog.footer_nav(pre, items), og_type="website")

def write_all(out, cfg, items, static_items, all_cities, css, font_preload, track_js, wa_svg, img, zone_of, indexed):
    D = cfg["domain"]; live = cp.order(all_cities, indexed); urls = []
    for city in live:
        c = blog.Ctx(items, static_items, cfg, all_cities, "../../../", img)
        d = f"{out}/rent/{city['slug']}/guides"; os.makedirs(d, exist_ok=True)
        open(f"{d}/index.html", "w").write(page(city, c, cfg, items, live, css, font_preload, track_js, wa_svg, zone_of(city)))
        urls.append((f"{D}/rent/{city['slug']}/guides/", PUBLISHED.isoformat()))
    return urls

# ---------------------------------------------------------------------------------------------
# Home page and blog index
# ---------------------------------------------------------------------------------------------
def home_section(cfg, items, static_items, all_cities, pre, img):
    c = blog.Ctx(items, static_items, cfg, all_cities, pre, img)
    gs = {g["slug"]: g for g in blog.published(items) if not g.get("city")}
    feat = [gs[s] for s in FEATURED if s in gs] or list(gs.values())[:6]
    def card(g):
        eyebrow = "How-to guide" if g.get("kind") == "explainer" else "Rental guide"
        return (f'<a class="bcard" href="{pre}blog/{g["slug"]}/"><small>{eyebrow}</small><b>{E(g["title"])}</b>'
                f'<span>{E(g["desc"](c))}</span><em>Read the guide →</em></a>')
    live = cp.order(all_cities)
    popular = [(f"{pre}rent/delhi/total-cost-of-furnishing/", "Cost of furnishing a home"), (f"{pre}rent/delhi/rent-vs-buy-calculator/", "Rent vs buy calculator"),
               (f"{pre}rent/delhi/rent-vs-emi/", "Renting vs EMI"), (f"{pre}rent/delhi/rent-vs-second-hand/", "Renting vs second-hand"),
               (f"{pre}rent/delhi/rent-vs-buy-furniture/", "Rent or buy furniture?"), (f"{pre}rent/delhi/types-of-sofas/", "Types of sofas"),
               (f"{pre}rent/delhi/mattress-care-tips/", "Mattress care tips"), (f"{pre}rent/delhi/branded-vs-local-bed/", "Branded or local bed?")]
    cities = [(f"{pre}rent/{x['slug']}/guides/", x["name"]) for x in live]
    return (f'<section class="band" id="blog"><div class="wrap"><h2>Guides and <em>blog</em></h2>'
            '<p class="mut">Straight answers on renting, buying and looking after furniture and appliances, with real prices and sources.</p>'
            f'<div class="bgrid">{"".join(card(g) for g in feat)}</div>'
            f'<h3 class="cgh">Popular in Delhi</h3>{chips(popular)}'
            f'<h3 class="cgh">Guides for your city</h3><p class="mut" style="margin:4px 0">Cost comparisons, care tips, types and prices, written for each city:</p>{chips(cities)}'
            f'<p style="margin-top:18px"><a class="btn line" href="{pre}blog/">See all guides</a></p></div></section>')

def hub_section(all_cities, pre="../"):
    live = cp.order(all_cities)
    return ('<h2 id="city-guides" class="hubh">Guides for your city</h2>'
            '<p class="mut">Renting vs buying, EMI and second-hand costs, furniture care, types and prices, for each city we deliver to:</p>'
            + chips([(f"{pre}rent/{x['slug']}/guides/", x["name"]) for x in live]))

def hub_links(city, pre):
    """For a city page: the cost guides and a link to all the city's guides."""
    cs, cn = city["slug"], E(city["name"])
    return (f'<h3 class="cgh">Costs: renting vs buying in {cn}</h3>'
            + chips([(f"{pre}rent/{cs}/{g['slug']}/", g["chip"]) for g in cc.GUIDES])
            + f'<p style="margin-top:10px"><a href="{pre}rent/{cs}/guides/"><b>All guides for {cn} →</b></a></p>')
