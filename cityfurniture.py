"""Five pages for every furniture type in every indexed city (Dec 2026): /rent/<city>/<page>/

  <type>/                    {type} on rent in {city}: live options and prices, delivery terms
  <type>-care-tips/          how to use and look after it, for the city's climate
  types-of-<types>/          the kinds, sizes and materials, and which suits whom
  rent-vs-buy-<type>/        what it costs to buy, to rent, and to own for a stay of a given length
  branded-vs-local-<type>/   branded online furniture against a local market or carpenter, and renting

for beds, mattresses, sofas, coffee tables, dining tables, study tables, chairs, wardrobes, almirahs and dressing tables.
What each type needs (sizes, materials, care, sourced prices) is in furnituredata.py; what changes from city to city is who
rents there, the climate, the delivery terms, the local notes and the nearest cities. Rentilla's prices are live.
"""
import datetime, html, os, re
import blog, citypages as cp, cityadvice as ca
from citypages import choose, sent, who, climate, NOTE, nearby, pick_desc, pick_title, _plain
from furnituredata import F, ORDER, CLIMATE

E = html.escape
rs = lambda n: f"₹{n:,}"
PUBLISHED = datetime.date(2026, 12, 24)
r100 = ca.r100
strip = lambda h: re.sub(r"<[^>]+>", "", h)

BRANDS = {"bed": "Wakefit and Godrej Interio", "mattress": "Wakefit and Duroflex", "sofa": "Wakefit, Godrej Interio and Duroflex",
          "coffee-table": "Wakefit and Spacewood", "dining-table": "Wakefit and RoyalOak", "study-table": "Wakefit and Green Soul",
          "chair": "Green Soul and Wakefit", "wardrobe": "Wakefit and Godrej Interio", "almirah": "Godrej Interio", "dressing-table": "Wakefit"}

def art(s): return "an" if s[:1].lower() in "aeiou" else "a"
NUM = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}

def live_types(keys):
    """Furniture types with something to rent and a buying example to compare against."""
    return [fid for fid in ORDER if any(k in keys for k in F[fid]["keys"]) and any(bk in keys for _, _, _, bk in F[fid]["buy"])]

def slug_of(fid, kind):
    f = F[fid]
    return {"rent": fid, "care": f"{fid}-care-tips", "types": f"types-of-{f['plslug']}",
            "rvb": f"rent-vs-buy-{fid}", "brand": f"branded-vs-local-{fid}"}[kind]

KINDS = ["rent", "care", "types", "rvb", "brand"]
def label_of(fid, kind):
    f = F[fid]
    return {"rent": f"{sent(f['name'])} on rent", "care": f"{sent(f['name'])} care tips", "types": f"Types of {f['pl']}",
            "rvb": f"Rent or buy {f['a']}?", "brand": f"Branded or local {f['noun']}?"}[kind]

def live_keys(c, f, aud):
    return [k for k in f["order"][aud] if c.has(k)]

def guide_chips(city, fid, here, pre):
    cs = city["slug"]
    out = [f'<li><a href="{pre}rent/{cs}/{slug_of(fid, k)}/">{E(label_of(fid, k))}</a></li>' for k in KINDS if k != here]
    return f'<ul class="chips">{"".join(out)}</ul>'

def topic_chips(c, city, fid, kind, pre):
    """The same kind of page for the city's other furniture types."""
    cs = city["slug"]
    out = [f'<li><a href="{pre}rent/{cs}/{slug_of(x, kind)}/">{E(label_of(x, kind))}</a></li>'
           for x in live_types(set(c.live)) if x != fid]
    return f'<ul class="chips">{"".join(out)}</ul>'

def near_chips(city, fid, kind, live, pre):
    xs = nearby(city, live)
    lab = label_of(fid, kind).rstrip("?")
    return '<ul class="chips">' + "".join(f'<li><a href="{pre}rent/{x["slug"]}/{slug_of(fid, kind)}/">{E(lab)} in {E(x["name"])}</a></li>' for x in xs) + "</ul>"

def climate_line(f, city):
    return CLIMATE[f["mat"]][climate(city)].format(cn=E(city["name"]))

def renting_block(c, city, zone, fid, kind, live, pre, thing_price=None, f=None):
    cn, cs = E(city["name"]), city["slug"]
    terms = cp.zone_terms(c, city, zone, thing_price, f["a"] if f else "", False) if thing_price else cp.zone_terms(c, city, zone)
    return (f"<p>{E(NOTE.get(cs, ''))}</p>" + terms + cp.terms_list(f["noun"] if f else "items", False, cs, fid + kind)
            + ca.near_line(city, live, pre, fid + kind) + (blog.city_block(cs, pre) if cs == "haridwar" else ""))

# ---------------------------------------------------------------------------------------------
# 1. On rent in the city
# ---------------------------------------------------------------------------------------------
def k_rent(c, city, fid, f, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    ks = live_keys(c, f, aud); lo = min(c.p(k) for k in ks)
    intro = choose([
        f"Rent {f['a']} in {cn} from <strong>{rs(lo)} a month</strong>, delivered and set up free, with free repairs for as long as you rent.",
        f"In {cn}, you can rent {f['a']} from <strong>{rs(lo)} a month</strong>. We deliver it, set it up and repair it free.",
        f"Need {f['a']} in {cn}? Ours start at <strong>{rs(lo)} a month</strong>, with free delivery, installation and repairs.",
    ], cs, fid, "intro") + " " + choose(["You pay only after it’s installed.", "There’s no prepayment: you pay once it’s installed.",
                                         "Nothing is paid upfront; you pay after installation."], cs, fid, "pay")
    if zone == "near": intro += f" There’s no minimum order in {cn}."
    sections = [
        ("options", choose([f"{E(sent(f['name']))} options in {cn}", f"What you can rent in {cn}", f"Our {E(f['pl'])} in {cn}"], cs, fid, "h-opt"),
         blog.cards(c, ks, f["best"], city=cs, where=city["name"]) + f"<p>{f['advice'][aud]}</p>"),
        ("local", choose([f"Renting {E(f['a'])} in {cn}", f"{E(sent(f['name']))} rental in {cn}: good to know", f"Why rent {E(f['a'])} in {cn}"], cs, fid, "h-loc"),
         f"<p>{E(NOTE.get(cs, ''))}</p><p>{f['use']} {climate_line(f, city)}</p>" + (blog.city_block(cs, pre) if cs == "haridwar" else "")),
        ("terms", f"Delivery and terms in {cn}", cp.zone_terms(c, city, zone, lo, f["a"], False) + cp.terms_list(f["noun"], False, cs, fid)
         + ca.near_line(city, live, pre, fid + "rent")),
    ]
    faqs = [
        (f"How much does it cost to rent {f['a']} in {city['name']}?",
         f"From {rs(lo)} a month" + (f" ({', '.join(c.name(k) + ' ' + c.R(k) for k in ks)})" if len(ks) > 1 else "")
         + ". The deposit is two months’ rent and is refundable; delivery, installation and repairs are free."),
        (f"Is there a minimum order in {city['name']}?",
         f"No. {city['name']} is in Delhi NCR, where there’s no minimum order." if zone == "near" else
         f"Yes, {rs(c.cfg['min_order'])} a month in rent, as everywhere outside Delhi NCR. Smaller orders can be sent as a special request."),
    ] + f["faq"] + [("What if it gets damaged or breaks?", "Tell us. Repairs and maintenance are free for as long as you rent.")]
    return dict(answer=intro, sections=sections, faqs=faqs, ks=ks, lo=lo,
                title=[f"{f['name']} on Rent in {city['name']} from {rs(lo)}/month | Rentilla", f"{f['name']} on Rent in {city['name']} from {rs(lo)} | Rentilla",
                       f"{f['name']} on Rent in {city['name']} | Rentilla", f"{f['name']} on Rent in {city['name']}"],
                h1=f"{sent(f['name'])} on rent in {city['name']}",
                desc=[f"Rent {f['a']} in {city['name']} from {rs(lo)}/month: free delivery, installation and repairs, refundable deposit, pay after installation."
                      + (" No minimum order." if zone == "near" else ""),
                      f"{sent(f['name'])} on rent in {city['name']} from {rs(lo)}/month, with free delivery, installation and repairs. Pay after installation.",
                      f"Rent {f['a']} in {city['name']} from {rs(lo)} a month, with free delivery, installation and repairs, and a refundable deposit."])

# ---------------------------------------------------------------------------------------------
# 2. Care tips
# ---------------------------------------------------------------------------------------------
def k_care(c, city, fid, f, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    ks = live_keys(c, f, aud); lo = min(c.p(k) for k in ks)
    t0, t1 = strip(f["care"][0]), strip(f["care"][1])
    answer = choose([
        f"A few habits keep {f['a']} in good shape. {t0} {t1} In {cn}, the climate matters too, and if you rent from Rentilla, repairs are free.",
        f"{t0} {t1} Those two habits do most of the work; {cn}’s climate adds a few more, below. Renting from Rentilla? Repairs and maintenance are free.",
        f"Looking after {f['a']} in {cn} comes down to everyday habits and the local climate. Start with two: {t0} {t1}",
    ], cs, fid, "care-ans")
    sections = [
        ("everyday", choose(["Everyday care", f"Habits that make {E(f['pl'])} last", "The basics"], cs, fid, "h-every"),
         "<ul>" + "".join(f"<li>{t}</li>" for t in f["care"]) + "</ul>"),
        ("climate", choose([f"{E(sent(f['name']))} care in {cn}’s climate", f"{cn}’s weather and your {E(f['noun'])}", f"Through the seasons in {cn}"], cs, fid, "h-cl"),
         f"<p>{climate_line(f, city)}</p>"),
        ("cleaning", choose(["Spills and cleaning", "Cleaning it properly", "When something spills"], cs, fid, "h-clean"), f"<p>{f['stains']}</p>"),
    ]
    if f["heavy"]:
        sections.append(("moving", choose(["Moving it without damage", "Moving day", "Shifting it safely"], cs, fid, "h-move"),
                         f"<p>{E(f['pl'].capitalize())} are heavy: lift rather than drag, with two people, and take off doors, drawers or legs where they come off. "
                         f"If you own it, a local 1 BHK move costs ₹2,000 to ₹8,000 ({blog.ext(ca.SRC['nb_local'], 'NoBroker')}). If you rent from Rentilla, tell us before you move the items.</p>"))
    sections += [
        ("rented", choose(["If you rent it from Rentilla", "Renting? What we take care of", "What Rentilla looks after"], cs, fid, "h-rent"),
         "<ul><li><b>Repairs and maintenance are free</b> while you rent: tell us when something needs fixing, and don’t try a DIY repair.</li>"
         "<li><b>Normal wear is expected.</b> When you return the items, the deposit is refunded after adjusting any unpaid rent or damage beyond normal wear, and we tell you what and why.</li>"
         "<li><b>Moving home?</b> Tell us before you move the items.</li></ul>"),
        ("local", f"Renting in {cn}", f"<p>{f['advice'][aud]}</p>" + renting_block(c, city, zone, fid, "care", live, pre, lo, f)),
    ]
    faqs = ca.pick_faqs(f["faq"] + [
        (f"How do I look after {f['a']}?", strip(" ".join(f["care"][:3]))),
        (f"How does {city['name']}’s climate affect {f['pl']}?", strip(climate_line(f, city))),
        ("Who repairs rented furniture?", "Rentilla does, free, for as long as you rent. Tell us when something needs fixing."),
        ("What happens to the deposit if something gets worn?", "Normal wear is expected. The deposit is refunded after adjusting any unpaid rent or damage beyond normal wear."),
    ], 4, cs, fid, "care")
    return dict(answer=answer, sections=sections, faqs=faqs, ks=ks, lo=lo,
                title=[f"{f['name']} Care Tips for {city['name']} Homes | Rentilla", f"{f['name']} Care Tips in {city['name']} | Rentilla",
                       f"{f['name']} Care Tips: {city['name']} | Rentilla", f"{f['name']} Care Tips: {city['name']}"],
                h1=f"{sent(f['name'])} care tips for {city['name']} homes",
                desc=[f"{sent(f['name'])} care tips for {city['name']} homes: everyday habits, cleaning and the local climate, plus what Rentilla looks after when you rent.",
                      f"How to look after {f['a']} in {city['name']}: daily care, spills and cleaning, and the local climate. Renting from Rentilla? Repairs are free.",
                      f"Care tips for {f['pl']} in {city['name']}: cleaning, climate and the everyday habits that make furniture last longer."])

# ---------------------------------------------------------------------------------------------
# 3. Types
# ---------------------------------------------------------------------------------------------
def k_types(c, city, fid, f, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    ks = live_keys(c, f, aud); lo = min(c.p(k) for k in ks)
    rows = []
    for name, what, keys in f["types"]:
        lk = [k for k in keys if c.has(k)]
        rows.append([f"<b>{E(name)}</b>", E(what), (f"Yes, from {rs(min(c.p(k) for k in lk))}/month" if lk else "Not at present")])
    table = blog.table(["Type", "What it is", "Rent from Rentilla"], rows)
    names = [t[0] for t in f["types"]]
    have = [t[0].lower() for t in f["types"] if any(c.has(k) for k in t[2])]
    answer = choose([
        f"The main types of {f['pl']} are {', '.join(n.lower() for n in names[:-1])} and {names[-1].lower()}. "
        f"In {cn}, Rentilla rents {NUM.get(len(have), str(len(have)))} of these, from {rs(lo)} a month, delivered and set up free.",
        f"{E(f['pl'].capitalize())} come in a few main types: {', '.join(n.lower() for n in names[:4])}. Which one suits you depends on your room and how you’ll use it. "
        f"Rentilla’s {f['pl']} in {cn} start at {rs(lo)} a month.",
        f"Choosing {f['a']} starts with the type: {', '.join(n.lower() for n in names[:3])}, and more. Here’s what each is for, "
        f"and which ones you can rent in {cn} from {rs(lo)} a month.",
    ], cs, fid, "types-ans")
    sections = [
        ("types", choose([f"The main types of {E(f['pl'])}", f"Types of {E(f['pl'])} at a glance", f"{E(f['pl'].capitalize())}: the options"], cs, fid, "h-types"), table),
        ("sizes", choose(["Sizes and space", "Getting the size right", "Measure first"], cs, fid, "h-size"), f"<p>{f['sizes']}</p>"),
        ("materials", choose(["Materials", "What they’re made of", "Materials and what they mean"], cs, fid, "h-mat"), f"<p>{f['materials']}</p>"),
        ("which", choose([f"Which {E(f['noun'])} suits you in {cn}", f"Choosing {E(f['a'])} in {cn}", "Which type is right for you?"], cs, fid, "h-which"),
         f"<p>{ca.aud_line(aud, cn, fid + 'types')} {f['advice'][aud]}</p><p>{climate_line(f, city)}</p>"),
        ("ours", f"The {E(f['pl'])} we rent in {cn}", blog.cards(c, ks, f["best"], city=cs, where=city["name"])),
        ("local", f"Renting in {cn}", renting_block(c, city, zone, fid, "types", live, pre, lo, f)),
    ]
    faqs = ca.pick_faqs([
        (f"What are the main types of {f['pl']}?", ", ".join(names) + "."),
        (f"Which types of {f['pl']} can I rent in {city['name']}?", (", ".join(t[0] for t in f["types"] if any(c.has(k) for k in t[2])) or "See the list above") + f", from {rs(lo)} a month."),
        (f"How do I choose the right {f['noun']}?", strip(f["advice"][aud]) + " Measure the space first."),
    ] + f["faq"] + [(f"How much does it cost to rent {f['a']} in {city['name']}?", f"From {rs(lo)} a month, with a refundable deposit of two months’ rent.")], 4, cs, fid, "types")
    return dict(answer=answer, sections=sections, faqs=faqs, ks=ks, lo=lo,
                title=[f"Types of {f['Pl']}: Which to Rent in {city['name']} | Rentilla", f"Types of {f['Pl']} to Rent in {city['name']} | Rentilla",
                       f"Types of {f['Pl']} in {city['name']} | Rentilla", f"Types of {f['Pl']}: {city['name']} Guide"],
                h1=f"Types of {f['pl']}: which one to rent in {city['name']}",
                desc=[f"Types of {f['pl']} explained: sizes, materials and which one suits you in {city['name']}. See what Rentilla rents, from {rs(lo)} a month, delivered free.",
                      f"The main types of {f['pl']}, their sizes and materials, and which to rent in {city['name']}. Rentilla’s {f['pl']} start at {rs(lo)} a month.",
                      f"Types of {f['pl']}, their sizes and materials, and which one to rent in {city['name']}, from {rs(lo)} a month."])

# ---------------------------------------------------------------------------------------------
# 4. Rent or buy
# ---------------------------------------------------------------------------------------------
def k_rvb(c, city, fid, f, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    ks = live_keys(c, f, aud); lo = min(c.p(k) for k in ks)
    res = f.get("resale", (0.4, 0.6))
    comps = [(lab, p, src, k) for lab, p, src, k in f["buy"] if c.has(k)]
    lab0, p0, src0, k0 = comps[0]; rent0 = c.p(k0)
    net = (r100(p0 * (1 - res[1])), r100(p0 * (1 - res[0])))
    lo_m, hi_m = net[0] / rent0, net[1] / rent0
    if hi_m < 6: span = "buying and selling it on can cost less even for six months, if you sell it well"
    elif lo_m < 6: span = f"it’s close at the 6-month minimum, and buying usually wins beyond about {int(hi_m)} months"
    else: span = f"renting costs less for stays of up to about {int(lo_m)} to {int(hi_m)} months"
    if fid == "mattress":
        resale_txt = (f"Used mattresses are hard to sell, so you may get nothing back; even if you sold it like good-condition furniture, OLX’s pricing guide puts that at 40–60% of the original price "
                      f"({blog.ext(ca.SRC['olx'], 'OLX')}). So owning a {rs(p0)} mattress costs you {rs(net[0])} to the full {rs(net[1])}.")
    else:
        resale_txt = (f"Good-condition used furniture sells for about 40–60% of its original price, according to {blog.ext(ca.SRC['olx'], 'OLX’s pricing guide')}. "
                      f"So owning a {rs(p0)} {f['noun']} costs you the part you don’t get back: {rs(net[0])} if you sell at 60%, or {rs(net[1])} at 40%.")
    buy_rows = [[E(l), rs(p), s] for l, p, s, _ in comps]
    cmp_rows = []
    for l, p, s, k in comps:
        n0, n1 = r100(p * (1 - res[1])), r100(p * (1 - res[0]))
        m0, m1 = n0 / c.p(k), n1 / c.p(k)
        cmp_rows.append([E(l), E(c.name(k)) + f", {c.R(k)}/month",
                         f"Up to about {int(m1)} months (the minimum is 6)" if m0 < 6 <= m1 else f"Not even 6 months" if m1 < 6 else f"{int(m0)} to {int(m1)} months"])
    stay_rows = [[lab + (" (6-month minimum)" if m < 6 else ""), rs(rent0 * max(m, 6)), f"{rs(net[0])} to {rs(net[1])}"] for m, lab in ca.PERIODS[aud]]
    answer = choose([
        f"For a short stay in {cn}, renting {f['a']} usually costs less. {art(lab0).capitalize()} {lab0[0].lower() + lab0[1:]} costs about {rs(p0)} new; Rentilla rents {art(c.name(k0))} {E(c.name(k0))} for {rs(rent0)} a month. "
        f"Counting what you’d get back by selling, {span}.",
        f"It depends on how long you’ll stay in {cn}. Buying {art(lab0)} {lab0[0].lower() + lab0[1:]} means about {rs(p0)} upfront; renting one from Rentilla costs {rs(rent0)} a month. {span[0].upper() + span[1:]}.",
        f"Renting wins for short stays and buying for long ones. In {cn}, {art(c.name(k0))} {E(c.name(k0))} rents for {rs(rent0)} a month, against about {rs(p0)} to buy new; {span}.",
    ], cs, fid, "rvb-ans")
    months, stay_txt = ca.STAY[aud]
    sections = [
        ("buy", choose([f"What {E(f['a'])} costs to buy", f"Buying {E(f['a'])} new", "The price of buying"], cs, fid, "h-buy"),
         "<p>" + choose(["Typical online prices for comparable models (they change often, so take them as examples):",
                         f"What comparable {f['pl']} cost new online; prices move often, so use them as a guide:",
                         f"Budget to mid-range {f['pl']} sold online, as examples (prices change often):"], cs, fid, "rvb-buy") + "</p>"
         + blog.table(["Item", "Price new", "Example from"], buy_rows)),
        ("rent", choose([f"What it costs to rent in {cn}", f"Renting {E(f['a'])} in {cn}", f"Rentilla’s prices in {cn}"], cs, fid, "h-rent"),
         blog.cards(c, ks, f["best"], city=cs, where=city["name"])
         + "<p>" + choose(["The deposit is two months’ rent, refunded when the items come back. Delivery, installation and repairs are free, and you pay only after installation.",
                           f"In {cn}, you pay the first month’s rent and a refundable deposit of two months’ rent only after installation; delivery, set-up and repairs cost nothing.",
                           "Nothing is paid before installation. Then it’s the first month’s rent plus a deposit of two months’ rent, which comes back when you return the items."],
                          cs, fid, "rvb-dep") + "</p>"),
        ("compare", choose(["When renting stops being cheaper", "The break-even point", "Renting and buying, side by side"], cs, fid, "h-cmp"),
         f"<p>{resale_txt}</p>" + blog.table(["Buying", "Renting instead", "Renting costs less for"], cmp_rows)
         + f"<p>{ca.aud_line(aud, cn, fid + 'rvb')} For {stay_txt}:</p>" + blog.table(["Stay", f"Renting ({E(c.name(k0))})", "Buying, less resale"], stay_rows)),
        ("extras", choose(["What the price tag leaves out", "The costs of owning", "Costs you don’t see in the shop"], cs, fid, "h-ext"),
         "<ul>"
         f"<li><b>Cash upfront.</b> About {rs(p0)} on day one, against the first month’s rent and a deposit of two months’ rent when you rent, paid after installation.</li>"
         + (f"<li><b>Moving.</b> {E(f['pl'].capitalize())} are bulky: a local 1 BHK move costs ₹2,000 to ₹8,000 ({blog.ext(ca.SRC['nb_local'], 'NoBroker')}). "
            f"See <a href=\"{pre}rent/{cs}/furniture-moving-cost/\">moving costs in {cn}</a>.</li>" if f["heavy"] else "")
         + "<li><b>Repairs.</b> " + choose(["Yours to arrange and pay for once you own it; free while you rent from Rentilla.",
                                          "Once it’s yours, so is every repair bill; Rentilla repairs rented items free.",
                                          "Owners pay for repairs; renters from Rentilla don’t."], cs, fid, "rvb-rep") + "</li>"
         + f"<li><b>Upkeep.</b> {climate_line(f, city)}</li>"
         f"<li><b>Selling.</b> Listing, calls, visits and haggling when you leave. See <a href=\"{pre}rent/{cs}/selling-used-furniture/\">selling furniture when you leave {cn}</a>.</li>"
         "</ul>"),
        ("when-buy", choose(["When buying makes more sense", "When you should buy instead", "Is buying ever better?"], cs, fid, "h-when"),
         "<p>" + choose([f"Buy if you’ll keep the same {f['noun']} for a few years, want a particular model, and can pay upfront. Rent if your stay is short or uncertain, "
                          "or you’d rather not deal with repairs, moving and selling.",
                          f"If you’re settling in {cn} for years and can pay upfront, buying usually costs less in the end. For a course, a posting or any stay you can’t pin down, renting is the safer bet.",
                          f"Buying pays off over a few years in the same home. Renting pays off when the stay is short, the plans are loose, or you’d rather someone else handled repairs and the pickup at the end."],
                         cs, fid, "rvb-when") + "</p>"),
        ("local", f"Renting in {cn}", renting_block(c, city, zone, fid, "rvb", live, pre, lo, f)),
    ]
    faqs = ca.pick_faqs([
        (f"Is it cheaper to rent or buy {f['a']} in {city['name']}?", f"Counting resale, {span}."),
        (f"How much does {f['a']} cost to buy?", f"About {rs(p0)} for {art(lab0)} {lab0[0].lower() + lab0[1:]} at online prices; prices vary with brand and material."),
        (f"How much does it cost to rent {f['a']} in {city['name']}?", f"From {rs(lo)} a month, with a refundable deposit of two months’ rent."),
        ("What will I get back if I sell it?", "Good-condition used furniture sells for about 40–60% of its original price, according to OLX’s pricing guide." if fid != "mattress"
         else "Used mattresses are hard to sell, so you may get little or nothing back."),
        ("What is the minimum rental period?", "Six months. After that you can continue month to month, or return the items with a free pickup."),
        ("When is buying better than renting?", f"When you’ll keep the same {f['noun']} for a few years and can pay upfront."),
    ], 4, cs, fid, "rvb")
    return dict(answer=answer, sections=sections, faqs=faqs, ks=ks, lo=lo,
                title=[f"Rent or Buy {f['a'].split()[0]} {f['name']} in {city['name']}? | Rentilla",
                       f"Rent or Buy {f['a'].split()[0]} {f['name']} in {city['name']}?", f"Rent or Buy {f['name']}: {city['name']} | Rentilla",
                       f"Rent or Buy {f['name']}: {city['name']}"],
                h1=f"Rent or buy {f['a']} in {city['name']}?",
                desc=[f"Rent or buy {f['a']} in {city['name']}? Buying costs about {rs(p0)}; renting from {rs(lo)}/month. See which costs less for your stay.",
                      f"Should you rent or buy {f['a']} in {city['name']}? New ones cost about {rs(p0)}; Rentilla rents from {rs(lo)}/month. Compared by length of stay.",
                      f"Rent or buy {f['a']} in {city['name']}? Buying costs about {rs(p0)}, renting {rs(lo)} a month. Which costs less, by length of stay."])

# ---------------------------------------------------------------------------------------------
# 5. Branded or local
# ---------------------------------------------------------------------------------------------
def k_brand(c, city, fid, f, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    ks = live_keys(c, f, aud); lo = min(c.p(k) for k in ks)
    ex = "".join(f"<li>{E(l)}: {rs(p)} ({s})</li>" for l, p, s, _ in f["buy"])
    p0 = min(p for _, p, _, _ in f["buy"])
    answer = choose([
        f"A branded {f['noun']} (from makers like {BRANDS[fid]}) costs more but comes with a written warranty and fitting; a local one from a market or a carpenter in {cn} can cost less and be made to your size, "
        "but its quality and after-sales depend on the seller. For a short stay, renting from Rentilla avoids the choice: delivery, set-up and repairs are free.",
        f"Branded or local comes down to what you value. Brands such as {BRANDS[fid]} sell online from about {rs(p0)} with warranties and installation; local {f['pl']} in {cn} can be cheaper or custom-made, "
        f"but you have to check the materials yourself. Renting from Rentilla, from {rs(lo)} a month, includes free repairs.",
        f"In {cn} you can buy a branded {f['noun']} online, buy local, or rent. Branded ones (from about {rs(p0)}) bring a warranty and fitting; local ones bring choice and bargaining but no guarantee. "
        f"Renting costs {rs(lo)} a month or more, with repairs included.",
    ], cs, fid, "brand-ans")
    compare = blog.table(["", "Branded (online)", f"Local (market or carpenter)", "Rented from Rentilla"], [
        ["Price", f"From about {rs(p0)}, often discounted", "Varies; you can bargain", f"From {rs(lo)} a month, plus a refundable deposit"],
        ["Warranty and repairs", "Written warranty for a fixed period", "Depends on the seller", "Free repairs while you rent"],
        ["Delivery and fitting", "Usually delivered flat-packed and installed", "Ask the seller", "Free delivery and installation"],
        ["Choice", "What’s listed online", "Custom sizes and finishes", "What’s in our catalogue"],
        ["When you leave", "Sell it, or pay to move it", "Sell it, or pay to move it", "Free pickup; deposit refunded"],
    ])
    sections = [
        ("branded", choose([f"Buying a branded {E(f['noun'])}", f"What branded {E(f['pl'])} cost", f"The branded route"], cs, fid, "h-br"),
         f"<p>Brands such as {BRANDS[fid]} sell {f['pl']} online. Examples:</p><ul>{ex}</ul><p>{f['warranty']}</p>"),
        ("local", choose([f"Buying a local {E(f['noun'])} in {cn}", f"Local markets and carpenters in {cn}", f"The local route in {cn}"], cs, fid, "h-loc"),
         "<p>" + choose([f"In {cn} you can also buy from a local furniture market or have a carpenter make one. You see it before you pay, can choose the size and finish, "
                          "and can bargain; but there’s no brand standing behind it, so the materials and the after-sales service are only as good as the seller. What to check:",
                          f"Local shops and carpenters in {cn} offer what online brands can’t: you can touch it, change the size, and negotiate. The catch is that quality and after-sales "
                          "depend entirely on who you buy from. Before you pay, check:",
                          f"Buying local in {cn} means seeing the piece, bargaining, and often getting it made to measure. Without a brand behind it, though, you have to judge the materials "
                          "and workmanship yourself. Check these:"], cs, fid, "br-loc") + "</p>"
         "<ul>" + "".join(f"<li>{t}</li>" for t in f["local"]) + "</ul>"),
        ("compare", choose(["Branded, local or rented?", "The three options side by side", "How they compare"], cs, fid, "h-cmp"), compare),
        ("materials", choose(["What it’s made of matters more than the label", "Materials", "Look past the brand"], cs, fid, "h-mat"),
         f"<p>{f['materials']}</p><p>" + choose([f"Whichever you choose, the climate counts: {climate_line(f, city)}",
                                                 f"Local conditions matter as much as the label. {climate_line(f, city)}",
                                                 f"{climate_line(f, city)} That applies to branded and local {f['pl']} alike."], cs, fid, "br-cl") + "</p>"),
        ("who", choose([f"Which suits you in {cn}?", "Branded, local or rented: who should pick what", f"Deciding in {cn}"], cs, fid, "h-who"),
         "<p>" + {"students": f"For a student in {cn}, a branded {f['noun']} is a big spend for a few semesters, and a local one still has to be sold or moved at the end. Renting fits a course better.",
                  "work": f"If you’ve moved to {cn} for work and may move again, owning {f['a']} means selling or shifting it later. Renting keeps you free to go.",
                  "pilgrim": f"For a season in {cn}, buying anything big rarely makes sense. Renting, then a free pickup, is simpler.",
                  "family": f"A family settling in {cn} for years may well buy, branded for the warranty or local for the price. For a year or two, renting avoids both decisions."}[aud]
         + "</p>"),
        ("rentilla", f"Renting {E(f['a'])} from Rentilla in {cn}",
         blog.cards(c, ks, f["best"], city=cs, where=city["name"])
         + "<p>" + choose(["Every item is checked at delivery: if it’s damaged, doesn’t work or isn’t what you ordered, you can refuse it and pay nothing for it. "
                           "Repairs and maintenance are free for as long as you rent.",
                           f"You see it in your home in {cn} before you pay a rupee: anything damaged, not working or not what you ordered can be refused, and you pay nothing for it. "
                           "After that, repairs are on us.",
                           "Inspect it when it arrives: if it’s damaged, faulty or not what you ordered, refuse it and pay nothing. While you rent, repairs and maintenance are free."],
                          cs, fid, "br-rent") + "</p>"),
        ("terms", f"Renting in {cn}", renting_block(c, city, zone, fid, "brand", live, pre, lo, f)),
    ]
    faqs = ca.pick_faqs([
        (f"Is a branded {f['noun']} better than a local one?", "Not always. Branded ones come with a written warranty and fitting; local ones can be good value if you check the materials and the finish yourself."),
        (f"Do branded {f['pl']} come with a warranty?", strip(f["warranty"])),
        (f"What should I check when buying a local {f['noun']}?", " ".join(f["local"][:3])),
        (f"Can I see a rented {f['noun']} before paying?", "Yes. You pay only after it’s delivered and installed, and you can refuse anything damaged and pay nothing for it."),
        (f"How much does it cost to rent {f['a']} in {city['name']}?", f"From {rs(lo)} a month, with a refundable deposit of two months’ rent."),
        ("Who repairs rented furniture?", "Rentilla does, free, for as long as you rent."),
    ], 4, cs, fid, "brand")
    return dict(answer=answer, sections=sections, faqs=faqs, ks=ks, lo=lo,
                title=[f"Branded vs Local {f['name']} in {city['name']} | Rentilla", f"Branded vs Local {f['name']}: {city['name']} | Rentilla",
                       f"Branded vs Local {f['name']} in {city['name']}", f"Branded vs Local {f['name']}: {city['name']}"],
                h1=f"Branded or local {f['noun']} in {city['name']}: which is better?",
                desc=[f"Branded or local {f['noun']} in {city['name']}? Prices, warranties and what to check before you buy, and how renting from Rentilla compares.",
                      f"Branded vs local {f['noun']} in {city['name']}: what each costs, what to check, and why renting from Rentilla can beat both for a short stay.",
                      f"Branded or local {f['noun']} in {city['name']}: prices, warranties, materials and what to check before you buy."])

BUILD = {"rent": k_rent, "care": k_care, "types": k_types, "rvb": k_rvb, "brand": k_brand}

# ---------------------------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------------------------
def render(fid, kind, city, c, cfg, items, live, zone, css, font_preload, track_js, wa_svg):
    D = cfg["domain"]; pre = "../../../"
    f = F[fid]; cs, cn = city["slug"], city["name"]
    slug = slug_of(fid, kind); url = f"{D}/rent/{cs}/{slug}/"
    b = BUILD[kind](c, city, fid, f, zone, live, pre)
    title, desc = pick_title(b["title"]), pick_desc(b["desc"])
    secs = list(b["sections"])
    secs.append(("guides", choose([f"More about {E(f['pl'])} in {E(cn)}", f"{E(sent(f['name']))} guides for {E(cn)}", f"Other {E(f['noun'])} pages for {E(cn)}"], cs, fid + kind, "h-g"),
                 guide_chips(city, fid, kind, pre)))
    other = {"rent": f"More furniture on rent in {E(cn)}", "care": f"More care guides for {E(cn)}", "types": f"More furniture types, {E(cn)}",
             "rvb": f"Rent or buy other furniture in {E(cn)}", "brand": f"Branded or local: other furniture, {E(cn)}"}[kind]
    secs.append(("more", other, topic_chips(c, city, fid, kind, pre)
                 + (f'<p>Furnishing a whole home? See our <a href="{pre}rent/{cs}/bedroom-set/">bedroom set</a> and '
                    f'<a href="{pre}rent/{cs}/1-bhk-furniture-package/">1 BHK package</a>, <a href="{pre}rent/{cs}/total-cost-of-furnishing/">what it costs to furnish a home in {E(cn)}</a>, '
                    f'or <a href="{pre}rent/{cs}/rent-vs-buy-furniture/">rent or buy furniture in {E(cn)}</a>. <a href="{pre}rent/{cs}/guides/">All guides for {E(cn)}</a>.</p>')))
    secs.append(("nearby", f"{E(label_of(fid, kind).rstrip('?'))} near {E(cn)}", near_chips(city, fid, kind, live, pre)))
    body = "".join(f'<h2 id="{sid}">{h}</h2>\n{content}\n' for sid, h, content in secs)
    toc = "".join(f'<li><a href="#{sid}">{_plain(h)}</a></li>' for sid, h, _ in secs) + '<li><a href="#faq">FAQs</a></li>'
    faqs = "".join(f"<h3>{E(q)}</h3><p>{E(a)}</p>" for q, a in b["faqs"])
    first = b["ks"][0]
    cta_h = choose([f"Rent {f['a']} in {cn}", f"Ready for {f['a']} in {cn}?", f"Get {f['a']} delivered in {cn}"], cs, fid + kind, "cta")
    wa_text = "Hi Rentilla, I want to rent " + f["a"] + " in " + cn + "."
    cta = (f'<div class="cta"><h2>{E(cta_h)}</h2><p>Free delivery, installation and repairs. No prepayment: you pay after installation.</p>'
           f'<div class="row"><a class="btn amber" href="{c.order_in(cs, first)}">Book now</a>'
           f'<a class="btn line" href="{c.wa(wa_text)}">Chat on WhatsApp</a></div></div>')
    note = ('<p class="lead-note">Prices are live from our catalogue and updated every day.</p>' if kind == "rent" else
            '<p class="lead-note">Rentilla’s prices are live from our catalogue. Outside prices are examples from the linked sources and change often.</p>')
    content = (f'<article class="post"><div class="answer"><p>{b["answer"]}</p></div>{note}'
               f'<nav class="toc" aria-label="On this page"><b>On this page</b><ol>{toc}</ol></nav>'
               f'{body}<h2 id="faq">{E(label_of(fid, kind).rstrip("?"))} in {E(cn)}: FAQs</h2><div class="faqs">{faqs}</div>{cta}</article>')
    rent_url = f"{D}/rent/{cs}/{fid}/"
    crumbs = [("Home", D + "/"), (f"Rent in {cn}", f"{D}/rent/{cs}/")]
    if kind != "rent": crumbs.append((f"{sent(f['name'])} on rent", rent_url))
    crumbs.append((label_of(fid, kind).rstrip("?") if kind != "rent" else f"{sent(f['name'])} on rent", url))
    crumb_html = " / ".join(f'<a href="{pre}{u[len(D) + 1:]}">{E(n)}</a>' for n, u in crumbs[:-1]) + f" / {E(crumbs[-1][0])}"
    hero = (f'<div class="crumb">{crumb_html}</div>'
            f'<h1 style="font-size:clamp(30px,4.4vw,48px)">{E(b["h1"])}</h1>'
            f'<p class="byline"><span>{E(cn)}, {E(city["state"])}</span><span>'
            + ("Delhi NCR · no minimum order" if zone == "near" and kind == "rent" else f"Minimum order {rs(cfg['min_order'])}/month" if kind == "rent" else f"Updated {PUBLISHED.strftime('%B %Y')}")
            + "</span></p>")
    ld = [{"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
              {"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs)]},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
              {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in b["faqs"]]}]
    if kind == "rent":
        ks = b["ks"]
        ld.insert(1, {"@context": "https://schema.org", "@type": "Service", "@id": url + "#service", "name": b["h1"], "serviceType": f"{f['name']} rental",
                      "url": url, "provider": {"@id": D + "/#business"},
                      "areaServed": {"@type": "City", "name": cn, "containedInPlace": {"@type": "State", "name": city["state"]}},
                      "offers": {"@type": "AggregateOffer", "priceCurrency": "INR", "lowPrice": min(c.p(k) for k in ks),
                                 "highPrice": max(c.p(k) for k in ks), "offerCount": len(ks)}})
    else:
        ld.insert(1, {"@context": "https://schema.org", "@type": "Article", "@id": url + "#article", "headline": b["h1"], "description": desc,
                      "url": url, "mainEntityOfPage": url, "inLanguage": "en-IN", "datePublished": PUBLISHED.isoformat(), "dateModified": PUBLISHED.isoformat(),
                      "author": {"@id": D + "/#business"}, "publisher": {"@id": D + "/#business"}, "image": f"{D}/img/og.jpg",
                      "about": {"@type": "City", "name": cn, "containedInPlace": {"@type": "State", "name": city["state"]}}})
    return blog._shell(cfg, pre, title, desc, url, f"{D}/img/og.jpg", "Rentilla: furniture and appliances on rent", "", ld, content, hero,
                       css + cp.CSS, font_preload, track_js, wa_svg, blog.footer_nav(pre, items), og_type="website" if kind == "rent" else "article")

def types_for(c):
    return live_types(set(c.live))

def write_all(out, cfg, items, static_items, all_cities, css, font_preload, track_js, wa_svg, img, zone_of, indexed):
    """Writes every furniture page for every indexed city. Returns sitemap entries [(url, lastmod)]."""
    D = cfg["domain"]
    live = cp.order(all_cities, indexed)
    urls = []
    for city in live:
        c = blog.Ctx(items, static_items, cfg, all_cities, "../../../", img)
        for fid in types_for(c):
            for kind in KINDS:
                slug = slug_of(fid, kind)
                d = f"{out}/rent/{city['slug']}/{slug}"; os.makedirs(d, exist_ok=True)
                open(f"{d}/index.html", "w").write(render(fid, kind, city, c, cfg, items, live, zone_of(city), css, font_preload, track_js, wa_svg))
                urls.append((f"{D}/rent/{city['slug']}/{slug}/", PUBLISHED.isoformat()))
    return urls

# ---------------------------------------------------------------------------------------------
# Links from the rest of the site
# ---------------------------------------------------------------------------------------------
def hub_list(city, items, pre):
    keys = {i["key"] for i in items}
    cn = E(city["name"])
    li = "".join(f'<li><a href="{pre}rent/{city["slug"]}/{fid}/">{E(sent(F[fid]["name"]))} on rent in {cn}</a></li>' for fid in live_types(keys))
    return f'<h3 class="cgh">Furniture on rent in {cn}</h3><ul class="chips">{li}</ul>'

def item_chips(city, items, pre):
    keys = {i["key"] for i in items}
    li = "".join(f'<li><a href="{pre}rent/{city["slug"]}/{fid}/">{E(sent(F[fid]["name"]))}</a></li>' for fid in live_types(keys))
    return f'<p>Furniture on rent in {E(city["name"])}:</p><ul class="chips">{li}</ul>'
