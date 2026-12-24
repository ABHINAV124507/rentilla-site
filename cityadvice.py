"""Five rent-versus-own guides for every indexed city (Dec 2026): /rent/<city>/<guide>/

  rent-vs-buy-furniture        what a basic setup costs to buy, to rent, and to own for 6, 12 or 24 months
  appliance-maintenance-cost   what repairs and servicing cost once you own the appliances
  furniture-moving-cost        what it costs to move furniture within the city and out of it
  selling-used-furniture       what bought furniture is worth when you leave, and what selling involves
  short-term-furniture-rental  setting up for a 6 to 12 month stay

Outside figures come from the linked sources (online prices, Delhi NCR service rate cards, NoBroker moving estimates,
OLX's resale guide) and are shown as examples. Rentilla's own prices are live from the catalogue, and every claim about
Rentilla is from its published terms. The guides say plainly when buying is the better deal (long stays), so the advice
holds up. What changes from city to city: who rents there, the local notes, the delivery terms, the state's groundwater,
the climate, the distance from Delhi, and links to the same guide in the nearest cities.
"""
import datetime, html, os
import blog, citypages as cp
from citypages import choose, sent, who, climate, NOTE, WATER, nearby, pick_desc, pick_title, _plain, IST

E = html.escape
rs = lambda n: f"₹{n:,}"
PUBLISHED = datetime.date(2026, 12, 23)
ext = blog.ext

# ---------------------------------------------------------------------------------------------
# Outside figures (examples, with sources)
# ---------------------------------------------------------------------------------------------
SRC = dict(
    bed="https://www.flipkart.com/wakefit-cosmo-engineered-wood-queen-bed/p/itm1788af0684b3b",
    bed_box="https://www.flipkart.com/wakefit-orion-engineered-wood-queen-box-bed/p/itm53fc19fb3258c",
    mattress="https://www.flipkart.com/wakefit-dreampod-3-inch-queen-high-resilience-hr-foam-mattress/p/itmd2ce3a288155c",
    mattress8="https://flipkart.com/wakefit-orthopedic-memory-foam-8-inch-queen-pu-mattress/p/itmd7a35991ada6c",
    wardrobe="https://www.flipkart.com/q/wakefit-wardrobe",
    fridge="https://www.bajajfinserv.in/bmall/refrigerators/190-litre-fridge",
    washer="https://www.bajajfinserv.in/7-kg-semi-automatic-washing-machine",
    olx="https://olx.in/blog/expert-advice/how-to-determine-the-right-price-of-second-hand-items",
    nb_local="https://www.nobroker.in/packers-and-movers/guides/local-shifting-charges/",
    nb_delhi="https://www.nobroker.in/packers-and-movers/guides/packers-and-movers-charges-in-delhi",
    nb_300="https://www.nobroker.in/forum/how-much-does-intercity-shifting-cost-for-a-1bhk-home/",
    uc_fridge="https://www.urbancompany.com/delhi-ncr-refrigerator-repair-east-delhi",
    uc_wm="https://urbancompany.com/delhi-ncr-washing-machine-repair-nizamuddin-east-new-delhi",
    nb_fridge="https://www.nobroker.in/appliance-services/refrigerator-repair/malviya-nagar-delhi",
    croma_ro="https://croma.com/unboxed/what-is-the-maintenance-cost-of-a-water-purifier",
    bajaj_ro="https://www.bajajfinserv.in/water-purifier-annual-maintenance-cost",
)
# a basic setup bought new: (item, price used in totals, how the price is shown, source)
BUY = [
    ("Queen bed, engineered wood", 10499, "₹10,499", ext(SRC["bed"], "Wakefit on Flipkart")),
    ("Queen mattress, 3-inch foam", 5199, "₹5,199", ext(SRC["mattress"], "Wakefit on Flipkart")),
    ("2-door wardrobe", 9819, "₹9,819", ext(SRC["wardrobe"], "Wakefit on Flipkart")),
    ("190 L single-door fridge", 15000, "₹15,000 to ₹19,000", ext(SRC["fridge"], "LG models, Bajaj Finserv")),
    ("7 kg semi-automatic washing machine", 9990, "₹9,990 to ₹11,640", ext(SRC["washer"], "Bajaj Finserv")),
]
BUY_TOTAL = sum(b[1] for b in BUY)
RESALE = (0.4, 0.6)                       # OLX: good-condition used furniture sells for 40-60% of its original price
RENT_ROWS = [("db66", 1), ("m63", 2), (cp.WARDROBE, 1), ("f1", 1), ("wm1", 1)]   # the same setup from Rentilla
r100 = lambda n: int(round(n / 100.0)) * 100
NET = (r100(BUY_TOTAL * (1 - RESALE[1])), r100(BUY_TOTAL * (1 - RESALE[0])))   # owning, after selling it back
BACK = (r100(BUY_TOTAL * RESALE[0]), r100(BUY_TOTAL * RESALE[1]))              # what you might get back

LOCAL_MOVE = [("1 RK", "₹1,500 to ₹4,950"), ("1 BHK", "₹2,000 to ₹8,000"), ("2 BHK", "₹5,000 to ₹12,000"), ("3 BHK", "₹7,500 to ₹14,000")]
OUT_OF_DELHI = [("1 BHK", "₹5,000", "₹15,000"), ("2 BHK", "₹8,000", "₹20,000"), ("3 BHK", "₹12,000", "₹25,000")]

STAY = {"students": (10, "a 10-month academic year"), "work": (6, "a six-month posting"),
        "pilgrim": (6, "a six-month stay"), "family": (12, "a year")}

GUIDES = [
    dict(slug="rent-vs-buy-furniture", name="Rent or buy furniture", chip="Rent or buy?"),
    dict(slug="appliance-maintenance-cost", name="Appliance maintenance costs", chip="Repair and maintenance costs"),
    dict(slug="furniture-moving-cost", name="Furniture moving costs", chip="Moving costs"),
    dict(slug="selling-used-furniture", name="Selling used furniture", chip="Selling when you leave"),
    dict(slug="short-term-furniture-rental", name="Short-term furniture rental", chip="Short stays"),
]

def cities(all_cities, indexed=None):
    return cp.order(all_cities, indexed)

# ---------------------------------------------------------------------------------------------
# Shared pieces
# ---------------------------------------------------------------------------------------------
def rent_kit(c, cs):
    return blog.kit(c, RENT_ROWS, cs)

def buy_table():
    rows = [[E(n), shown, src] for n, _, shown, src in BUY]
    rows.append(["Total", f"<b>about {rs(r100(BUY_TOTAL))}</b>", "paid upfront"])
    return blog.table(["Item", "Price new", "Example from"], rows)

def rent_link(c, city, slug, label, pre):
    """A link to one of the city's item or combo pages (in Delhi, appliance pages are the Delhi guides)."""
    cs = city["slug"]
    p = next((x for x in cp.PRODUCTS if x["slug"] == slug), None)
    if cs == "delhi" and p:
        return c.gl(p["guide"], E(label))
    return f'<a href="{pre}rent/{cs}/{slug}/">{E(label)}</a>'

def other_guides(city, here, pre):
    cs = city["slug"]
    chips = "".join(f'<li><a href="{pre}rent/{cs}/{g["slug"]}/">{E(g["chip"])}</a></li>' for g in GUIDES if g["slug"] != here)
    return f'<ul class="chips">{chips}</ul>'

def rent_chips(c, city, slugs, pre):
    names = {x["slug"]: sent(x["name"]) for x in cp.PRODUCTS + cp.COMBOS}
    out = [f'<li>{rent_link(c, city, s, names[s], pre)}</li>' for s in slugs if s in names]
    out.append(f'<li><a href="{pre}rent/{city["slug"]}/">Everything in {E(city["name"])}</a></li>')
    return f'<ul class="chips">{"".join(out)}</ul>'

def near_guides(city, here, live, pre, label):
    xs = nearby(city, live)
    return '<ul class="chips">' + "".join(f'<li><a href="{pre}rent/{x["slug"]}/{here}/">{E(label)} in {E(x["name"])}</a></li>' for x in xs) + "</ul>"

def kit_total(c, slug):
    cb = next(x for x in cp.COMBOS if x["slug"] == slug)
    return blog.kit(c, cb["rows"], "x")[1]

def aud_line(aud, cn, key):
    return choose({
        "students": [f"In a college town like {cn}, a home is often for a few semesters: shared with flatmates, and left behind after the course.",
                     f"For a student in {cn}, a home is usually for a year or two at most, and often shared with flatmates.",
                     f"In {cn}, a lot of people setting up a home are students, who stay for the length of a course and then move on."],
        "work": [f"Many people setting up a home in {cn} have moved for a job, a posting or a project, and don’t know yet how long they’ll stay.",
                 f"In {cn}, plenty of people arrive for work: a new job, a transfer or a project that may last months rather than years.",
                 f"People who move to {cn} for work often stay for a posting or a project, then move again."],
        "pilgrim": [f"In {cn}, many people come for a season: pilgrims and devotees staying for weeks or months, and families who run guest houses.",
                    f"{cn} draws long-stay visitors who need a home for a season rather than for good."],
        "family": [f"Families moving to {cn} are sometimes setting up for good, and sometimes for a year or two before the next move.",
                   f"Not every move to {cn} is permanent: a transfer, a renovation or a wait for your own furniture can mean a home for a year or two.",
                   f"Some families moving to {cn} know they’ll stay for years; others are there for a posting, a course or a renovation."],
    }[aud], cn, key, "aud")

def zone_and_terms(c, city, zone, key):
    return cp.zone_terms(c, city, zone) + cp.terms_list("items", True, city["slug"], key)

# ---------------------------------------------------------------------------------------------
# Variety helpers
# ---------------------------------------------------------------------------------------------
import hashlib as _h

def pick_faqs(faqs, n, *key):
    """A stable choice of n FAQs per city (kept in their original order)."""
    ranked = sorted(range(len(faqs)), key=lambda i: _h.md5("|".join(key + (str(i),)).encode()).hexdigest())[:n]
    return [faqs[i] for i in sorted(ranked)]

def near_line(city, live, pre, key):
    xs = nearby(city, live, 3)
    if not xs: return ""
    links = [f'<a href="{pre}rent/{x["slug"]}/">{E(x["name"])}</a>' for x in xs]
    joined = ", ".join(links[:-1]) + " and " + links[-1] if len(links) > 1 else links[0]
    return "<p>" + choose([f"We also deliver in nearby {joined}.", f"Close by, we deliver in {joined} too.",
                           f"Moving nearby instead? We deliver in {joined} as well."], city["slug"], key, "near") + "</p>"

PERIODS = {"students": [(5, "One semester"), (10, "An academic year"), (20, "Two academic years")],
           "work": [(6, "Six months"), (12, "One year"), (24, "Two years")],
           "pilgrim": [(6, "One season (6 months)"), (9, "Nine months"), (12, "One year")],
           "family": [(12, "One year"), (24, "Two years"), (36, "Three years")]}

# ---------------------------------------------------------------------------------------------
# 1. Rent or buy
# ---------------------------------------------------------------------------------------------
def g_rent_vs_buy(c, city, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    k_html, rent = rent_kit(c, cs)
    lo_m, hi_m = NET[0] / rent, NET[1] / rent
    months, stay_txt = STAY[aud]
    rent_stay = rent * months
    verdict = ("less than" if rent_stay < NET[0] else "about the same as" if rent_stay <= NET[1] else
               "a little more than" if rent_stay <= NET[1] * 1.2 else "more than")
    rows = []
    for m, label in PERIODS[aud]:
        r = rent * (6 if m < 6 else m)
        rows.append([label + (" (6-month minimum)" if m < 6 else ""), rs(r), f"{rs(NET[0])} to {rs(NET[1])}"])
    compare = blog.table(["Stay", "Renting", "Buying, less resale"], rows)
    buyamt, rentamt = rs(r100(BUY_TOTAL)), rs(rent)
    answer = choose([
        f"For a short stay in {cn}, renting usually costs less. A basic setup (bed, mattress, wardrobe, fridge and washing machine) costs about "
        f"<strong>{buyamt} to buy</strong>, or <strong>{rentamt} a month to rent</strong> from Rentilla. Renting comes out cheaper for stays of up to about "
        f"{int(lo_m)} to {int(hi_m)} months; around a year it’s close; for two years or more, buying usually costs less.",
        f"It depends on how long you’ll stay in {cn}. Buying a basic setup (bed, mattress, wardrobe, fridge and washing machine) costs about <strong>{buyamt}</strong>; "
        f"renting it from Rentilla costs <strong>{rentamt} a month</strong>. Up to about {int(lo_m)} to {int(hi_m)} months, renting costs less. Around a year it’s close, "
        "and over two years buying usually wins.",
        f"Renting is cheaper for a short stay in {cn}, and buying for a long one. A bed, mattress, wardrobe, fridge and washing machine cost about "
        f"<strong>{buyamt}</strong> new, or <strong>{rentamt} a month</strong> on rent. The crossover comes at roughly {int(lo_m)} to {int(hi_m)} months, "
        "once you count what you’d get back by selling.",
    ], cs, "rvb", "ans")
    buy_intro = choose([
        "Here’s a simple setup for one or two people, priced with budget models sold online. Prices change often, so treat them as a guide:",
        f"To set up a room and a kitchen in {cn} from scratch, these are typical budget prices online. They change often, so use them as a guide:",
        "A basic setup for one or two people, at budget online prices (these move around, so take them as examples):",
    ], cs, "rvb", "buy-intro")
    extras = [
        f"<li><b>Cash upfront.</b> Buying needs about {buyamt} on day one. Renting needs the first month’s rent and the deposit, {rs(3 * rent)} in all, paid after installation.</li>",
        f"<li><b>Moving.</b> A local 1 BHK move costs ₹2,000 to ₹8,000 ({ext(SRC['nb_local'], 'NoBroker')}), and more if you leave {cn}. "
        f"See <a href=\"{pre}rent/{cs}/furniture-moving-cost/\">moving costs in {cn}</a>.</li>",
        f"<li><b>Repairs.</b> Once the warranty ends, you pay for visits and parts: a fridge gas refill is ₹1,400 on one Delhi rate card ({ext(SRC['nb_fridge'], 'NoBroker')}). "
        f"See <a href=\"{pre}rent/{cs}/appliance-maintenance-cost/\">repair and maintenance costs</a>.</li>",
        f"<li><b>Selling.</b> Listing, calls, visits and haggling, usually in your last busy weeks. See <a href=\"{pre}rent/{cs}/selling-used-furniture/\">selling furniture when you leave</a>.</li>",
    ]
    when_buy = choose([
        "<p>Buying is the better deal if you’ll stay in the same home for two years or more, own your home, want a particular model, and can pay upfront. "
        "Renting makes more sense when your stay is short or uncertain, you’d rather not tie up cash, or you don’t want to deal with repairs, moving and selling.</p>",
        "<p>Buy if you’re settling down: two years or more in one home, a particular model in mind, and the cash to pay upfront. "
        "Rent if your plans are short or unsure, or you’d rather someone else handled repairs, moving and the pickup at the end.</p>",
        "<p>Over two years or more in the same home, buying usually costs less, especially if you own the home and can pay upfront. "
        "For shorter or uncertain stays, renting avoids the big upfront cost and the work of repairing, moving and selling.</p>",
    ], cs, "rvb", "when")
    sections = [
        ("buy", choose(["What a basic setup costs to buy", "The price of buying a basic setup", "Buying it all new"], cs, "rvb", "h-buy"),
         f"<p>{buy_intro}</p>" + buy_table()
         + f"<p>A thicker mattress costs far more: an 8-inch orthopaedic queen mattress is about ₹16,700 ({ext(SRC['mattress8'], 'Flipkart')}), "
           f"and a queen bed with storage about ₹15,500 ({ext(SRC['bed_box'], 'Flipkart')}).</p>"),
        ("rent", choose([f"The same setup on rent in {cn}", f"What it costs to rent in {cn}", f"Renting the same things in {cn}"], cs, "rvb", "h-rent"),
         "<p>Rentilla’s prices are live from our catalogue:</p>" + k_html
         + f"<p>The deposit is two months’ rent ({rs(2 * rent)}), refunded when the items come back. Delivery, installation and repairs are free, "
           "and you pay only after installation.</p>"),
        ("compare", choose(["How long you stay decides it", "Which costs less, by length of stay", "Renting and buying, side by side"], cs, "rvb", "h-cmp"),
         f"<p>Owning isn’t free even if you sell when you leave: good-condition used furniture sells for about 40–60% of its original price, according to "
         f"{ext(SRC['olx'], 'OLX’s pricing guide')}. What owning really costs is the part you don’t get back: {rs(NET[0])} if you sell at 60%, "
         f"or {rs(NET[1])} if you sell at 40%.</p>" + compare
         + f"<p>{aud_line(aud, cn, 'rvb')} For {stay_txt}, renting this setup costs {rs(rent_stay)}: {verdict} buying it and selling it on, "
           "and that’s before moving it, repairing it or waiting for buyers.</p>"),
        ("extras", choose(["What the price tag leaves out", "Costs that come with owning", "The costs you don’t see in the shop"], cs, "rvb", "h-ext"),
         "<ul>" + "".join(extras) + "</ul>"),
        ("when-buy", choose(["When buying makes more sense", "When you should buy instead", "Is buying ever better?"], cs, "rvb", "h-when"), when_buy),
        ("local", f"Renting in {cn}", f"<p>{E(NOTE.get(cs, ''))}</p>" + zone_and_terms(c, city, zone, "rvb") + near_line(city, live, pre, "rvb")),
    ]
    faqs = pick_faqs([
        (f"Is it cheaper to rent or buy furniture in {city['name']}?",
         f"For stays of up to about {int(lo_m)} to {int(hi_m)} months, renting usually costs less. Around a year it’s close, and for two years or more buying usually costs less, "
         "if you can pay upfront and don’t mind selling or moving it later."),
        ("How much does a basic setup cost to buy?",
         f"About {buyamt} for a queen bed, a foam mattress, a 2-door wardrobe, a 190 L fridge and a semi-automatic washing machine, at budget online prices."),
        (f"How much does the same setup cost to rent in {city['name']}?",
         f"{rentamt} a month from Rentilla, with a refundable deposit of {rs(2 * rent)}. Delivery, installation and repairs are free."),
        ("What will I get back if I sell my furniture?",
         "Good-condition used furniture sells for about 40–60% of its original price, according to OLX’s pricing guide."),
        ("When is buying better than renting?", "When you’ll stay in one home for two years or more, can pay upfront, and don’t mind repairs, moving and selling later."),
        ("How much do I pay upfront to rent?", f"For this setup, {rs(3 * rent)}: the first month’s rent and a refundable deposit of two months’ rent, paid after installation."),
    ], 4, cs, "rvb")
    return dict(answer=answer, sections=sections, faqs=faqs, rent=rent,
                title=[f"Rent or Buy Furniture in {city['name']}? Costs Compared | Rentilla", f"Rent or Buy Furniture in {city['name']}? | Rentilla",
                       f"Rent or Buy Furniture in {city['name']}?"],
                h1=f"Rent or buy furniture in {city['name']}?",
                desc=[f"A basic setup costs about {buyamt} to buy, or {rentamt}/month to rent in {city['name']}. See which costs less for 6, 12 or 24 months.",
                      f"Rent or buy furniture in {city['name']}? Buying a basic setup costs about {buyamt}; renting costs {rentamt}/month. Compared for 6, 12 and 24 months.",
                      f"Rent or buy furniture in {city['name']}? Renting costs {rentamt}/month; buying about {buyamt}. See when each wins."],
                rent_slugs=["bedroom-set", "1-bhk-furniture-package", "fridge", "washing-machine"])

# ---------------------------------------------------------------------------------------------
# 2. Repairs and maintenance
# ---------------------------------------------------------------------------------------------
def g_maintenance(c, city, zone, live, pre):
    cn, cs, aud, cl = E(city["name"]), city["slug"], who(city), climate(city)
    level, water = WATER.get(city["state"], ("high", ""))
    ncr = zone == "near"
    where = "in Delhi NCR" if ncr else f"in Delhi NCR (rates in {cn} may differ)"
    differ = "" if ncr else f" (rates in {cn} may differ)"
    answer = choose([
        f"Owning appliances in {cn} means paying for every visit and part once the warranty ends. On published Delhi NCR rate cards{differ}, a technician’s check-up "
        "starts at about ₹160 before parts and a single-door fridge gas refill costs ₹1,400; an RO purifier costs ₹3,000 to ₹6,000 a year to maintain. "
        "When you rent from Rentilla, repairs and maintenance are free.",
        f"Once the warranty runs out, every repair in {cn} is yours to pay for. On Delhi NCR rate cards{differ}, check-ups start at about ₹160 plus parts and a "
        "single-door fridge gas refill costs ₹1,400; keeping an RO purifier running costs ₹3,000 to ₹6,000 a year. Rent from Rentilla and repairs cost nothing.",
        f"Appliances cost money after you buy them. Delhi NCR rate cards{differ} put a check-up from about ₹160 before parts and a single-door fridge gas refill at "
        "around ₹1,400, and an RO purifier’s filters cost ₹3,000 to ₹6,000 a year. With Rentilla, repairs and maintenance are free.",
    ], cs, "mnt", "ans")
    seasonal = {
        "plains": f"<p>In {cn}’s hot, dry summer a cooler needs its tank emptied and cleaned every week, because dengue mosquitoes breed in standing water "
                  f"(our <a href=\"{pre}blog/air-cooler-cleaning-dengue/\">cooler cleaning guide</a> shows how). "
                  "Geysers work hard through the winter, and fans gather dust that a wipe every few weeks keeps down.</p>",
        "dry": f"<p>{cn}’s dust settles on fan blades and cooler pads, so both need regular cleaning, and a cooler’s tank should be emptied every week because "
               f"dengue mosquitoes breed in standing water (see our <a href=\"{pre}blog/air-cooler-cleaning-dengue/\">cooler cleaning guide</a>).</p>",
        "foothills": f"<p>{cn}’s long monsoon is hard on anything left damp: clean and dry a cooler before storing it, and keep the washing machine’s drum open to air. "
                     "Geysers run for months in the cold season.</p>",
        "hills": "<p>In Shimla the geyser does the most work, and hard use means more wear on its heating element and thermostat. "
                 "Fans and coolers matter far less here.</p>",
    }[cl]
    new_city = {
        "students": "When you’ve just arrived for a course, you won’t yet know a technician you trust, and a broken fridge in exam week is the last thing you need.",
        "work": "When you’ve just moved for work, finding a technician you trust, and being home when they come, is hard to fit around office hours.",
        "pilgrim": "On a long stay away from home, you won’t know a local technician, and a breakdown can eat into the time you came for.",
        "family": "When you’ve just moved, you don’t yet know a technician you trust, and a family can’t go long without a fridge or a washing machine.",
    }[aud]
    fridge = choose([
        f"<p>A single-door fridge check-up starts at ₹160 {where} on {ext(SRC['uc_fridge'], 'Urban Company')}, and that covers the diagnosis visit only: parts are extra. "
        f"One Delhi rate card lists a single-door gas charge at ₹1,400, a cooling coil at ₹1,350 and a condenser coil at ₹1,000 ({ext(SRC['nb_fridge'], 'NoBroker')}).</p>",
        f"<p>When a fridge stops cooling, the first bill is the visit: from ₹160 {where} on {ext(SRC['uc_fridge'], 'Urban Company')}, before any parts. "
        f"The fix itself costs more: ₹1,400 for a single-door gas charge, ₹1,350 for a cooling coil or ₹1,000 for a condenser coil on one Delhi rate card "
        f"({ext(SRC['nb_fridge'], 'NoBroker')}).</p>",
    ], cs, "mnt", "fridge")
    washing = choose([
        f"<p>A semi-automatic washing machine check-up also starts at ₹160 {where}, with spare parts charged separately ({ext(SRC['uc_wm'], 'Urban Company')}). "
        "Drain blockages, a slipping spin and worn belts are the usual faults in machines that work hard.</p>",
        f"<p>Washing machines fail in familiar ways: a drain that won’t empty, a spin tub that won’t turn, a worn belt. A semi-automatic check-up starts at ₹160 {where}, "
        f"and parts are extra ({ext(SRC['uc_wm'], 'Urban Company')}).</p>",
    ], cs, "mnt", "wm")
    ro = choose([
        f"<p>Manufacturers generally recommend replacing the UF filter once a year and the carbon and other filters once or twice a year, depending on the "
        f"design and the quality of your water; a filter kit costs ₹1,000 to ₹3,000 ({ext(SRC['croma_ro'], 'Croma')}). In all, an RO purifier costs about "
        f"₹3,000 to ₹6,000 a year to maintain ({ext(SRC['bajaj_ro'], 'Bajaj Finserv')}).</p>",
        f"<p>An RO purifier is only as good as its filters. The UF filter is usually replaced once a year and the carbon and other filters once or twice a year, "
        f"more often where water is poor, at ₹1,000 to ₹3,000 a kit ({ext(SRC['croma_ro'], 'Croma')}). Allow ₹3,000 to ₹6,000 a year in all "
        f"({ext(SRC['bajaj_ro'], 'Bajaj Finserv')}).</p>",
    ], cs, "mnt", "ro")
    ro += (f"<p>{water} Water like this is exactly what an RO purifier is for, and its filters are what keep it working.</p>" if water and level == "high" else
           f"<p>{water} Lower salt content is gentler on filters, but they still need changing on schedule.</p>" if water else "")
    sections = [
        ("fridge", choose(["Fridge: check-ups, gas and coils", "When the fridge stops cooling", "Fridge repairs"], cs, "mnt", "h-fr"), fridge),
        ("washing", choose(["Washing machine: check-ups and parts", "Washing machine repairs", "When the washing machine breaks down"], cs, "mnt", "h-wm"), washing),
        ("ro", choose(["RO purifier: filters every year", "Keeping an RO purifier working", "RO filters and servicing"], cs, "mnt", "h-ro"), ro),
        ("seasonal", choose([f"Coolers, geysers and fans in {cn}", f"Seasonal appliances in {cn}", f"Upkeep through {cn}’s seasons"], cs, "mnt", "h-sea"), seasonal),
        ("new-city", choose(["Finding a technician in a new city", "Repairs when you’re new in town", "Who do you call?"], cs, "mnt", "h-new"),
         f"<p>{new_city} {aud_line(aud, cn, 'mnt')}</p>"),
        ("rentilla", choose(["With Rentilla, repairs are free", "Renting: repairs included", "No repair bills when you rent"], cs, "mnt", "h-rent"),
         "<ul><li><b>Free repairs and maintenance</b> for as long as you rent: message or call us and we arrange it.</li>"
         "<li><b>Checked at delivery:</b> if an item is damaged, doesn’t work or isn’t what you ordered, you can refuse it and pay nothing for it.</li>"
         "<li><b>No service contracts</b> to buy and no parts bills.</li></ul>"
         f"<p>Rent {rent_link(c, city, 'fridge', 'a fridge', pre)}, {rent_link(c, city, 'washing-machine', 'a washing machine', pre)} or "
         f"{rent_link(c, city, 'ro-water-purifier', 'an RO purifier', pre)} in {cn}, or a whole {rent_link(c, city, '1-bhk-furniture-package', '1 BHK package', pre)}.</p>"),
        ("local", f"Renting in {cn}", f"<p>{E(NOTE.get(cs, ''))}</p>" + zone_and_terms(c, city, zone, "mnt") + near_line(city, live, pre, "mnt")),
    ]
    faqs = pick_faqs([
        ("How much does a fridge gas refill cost?", "One Delhi rate card (NoBroker) lists a single-door fridge gas charge at ₹1,400, plus the check-up visit."),
        ("How much does it cost to maintain an RO purifier?", "About ₹3,000 to ₹6,000 a year, mostly for filters and the membrane. A filter kit alone costs ₹1,000 to ₹3,000."),
        ("How much is a washing machine check-up?", "From ₹160 in Delhi NCR on Urban Company for a semi-automatic machine, with spare parts charged separately."),
        ("Are repairs free when I rent from Rentilla?", "Yes. Repairs and maintenance are free for as long as you rent. Message or call us and we arrange it."),
        ("What if a rented appliance arrives damaged?", "You can refuse it at delivery and pay nothing for it. We replace it or remove it."),
        (f"Do you rent appliances in {city['name']}?",
         f"Yes: fridges, washing machines, RO purifiers, geysers, gas stoves, microwaves{', air coolers' if cl != 'hills' else ''} and ceiling fans, delivered and installed free."),
    ], 4, cs, "mnt")
    return dict(answer=answer, sections=sections, faqs=faqs,
                title=[f"Appliance Repair & Maintenance Costs in {city['name']} | Rentilla", f"Appliance Maintenance Costs in {city['name']} | Rentilla",
                       f"Appliance Maintenance in {city['name']} | Rentilla", f"Appliance Maintenance Costs in {city['name']}"],
                h1=f"Appliance repairs and maintenance in {city['name']}: what owning costs",
                desc=[f"What owning appliances in {city['name']} really costs: fridge gas refills, washing machine check-ups and RO filters. Rent from Rentilla and repairs are free.",
                      f"Fridge gas refills, washing machine check-ups and RO filters: the upkeep of owning appliances in {city['name']}. With Rentilla, repairs are free.",
                      f"Appliance upkeep in {city['name']}: gas refills, check-ups, RO filters. With Rentilla, repairs and maintenance are free."],
                rent_slugs=["fridge", "washing-machine", "ro-water-purifier", "geyser", "kitchen-appliances-combo"])

# ---------------------------------------------------------------------------------------------
# 3. Moving
# ---------------------------------------------------------------------------------------------
def g_moving(c, city, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    km = city["km"]
    local_tbl = blog.table(["Home", "Moving within a city"], [[a, b] for a, b in LOCAL_MOVE])
    if cs == "delhi":
        out_html = (f"<p>Moving out of Delhi costs far more than a local move. NoBroker’s estimates start at:</p>"
                    + blog.table(["Home", "Within Delhi", "Outside Delhi"], [list(r) for r in OUT_OF_DELHI])
                    + f"<p>({ext(SRC['nb_delhi'], 'NoBroker')})</p>")
    elif km >= 100:
        out_html = (f"<p>{cn} is about {km} km from Delhi, so leaving usually means an intercity move. NoBroker puts a 1 BHK move over 100 to 300 km "
                    f"at ₹11,000 to ₹21,000 ({ext(SRC['nb_300'], 'NoBroker')}), before anything breaks on the way.</p>")
    elif zone == "near":
        out_html = (f"<p>{cn} is part of Delhi NCR, about {km} km from Delhi. A move to another city costs far more than a local one: NoBroker’s estimates for "
                    f"moving out of Delhi start at ₹15,000 for a 1 BHK, ₹20,000 for a 2 BHK and ₹25,000 for a 3 BHK ({ext(SRC['nb_delhi'], 'NoBroker')}), "
                    "against ₹5,000 to ₹12,000 for a move within Delhi.</p>")
    else:
        out_html = (f"<p>{cn} is about {km} km from Delhi, so moving to Delhi or beyond is an intercity move. NoBroker’s estimates for intercity moves out of Delhi "
                    f"start at ₹15,000 for a 1 BHK, ₹20,000 for a 2 BHK and ₹25,000 for a 3 BHK ({ext(SRC['nb_delhi'], 'NoBroker')}).</p>")
    within = {
        "students": "Students often change flats between years, or move closer to campus once they know the area, and every move means hiring a vehicle and helpers again.",
        "work": "If your office moves, or you find a better flat once you know the city, owning furniture means paying movers again.",
        "pilgrim": "Moving between a guest house and a rented flat, or between flats, means carrying everything with you.",
        "family": "Families who move to a bigger or better-located flat after the first year pay to move every bed, wardrobe and appliance.",
    }[aud]
    answer = choose([
        f"Owning furniture means paying to move it: NoBroker puts a 1 BHK move within a city at ₹2,000 to ₹8,000, and a move of 100 to 300 km at "
        f"₹11,000 to ₹21,000. When you rent from Rentilla in {cn}, delivery and installation are free, and when you leave we pick everything up free.",
        f"Every move costs money when the furniture is yours. A 1 BHK move within a city costs ₹2,000 to ₹8,000 by NoBroker’s estimate, and ₹11,000 to ₹21,000 "
        f"over 100 to 300 km. Rent from Rentilla in {cn} and we deliver, install and finally pick everything up, free.",
        f"Moving bought furniture isn’t cheap: ₹2,000 to ₹8,000 for a 1 BHK within a city, and ₹11,000 to ₹21,000 for 100 to 300 km, by NoBroker’s estimates. "
        f"Rented from Rentilla in {cn}, it’s delivered and installed free, and picked up free when you leave.",
    ], cs, "mov", "ans")
    home = choose([
        "<p>Furniture bought online usually arrives flat-packed (‘knock down’) and is assembled at your home. Appliances need more: a washing machine has to be "
        "connected to a tap and a drain, an RO purifier to your water line, and a geyser mounted on the wall. If you buy from a local shop, ask what delivery to your floor "
        "and fitting will cost before you pay.</p>",
        f"<p>Buying in {cn} is only the start. Flat-packed beds and wardrobes have to be assembled; a washing machine needs a tap and a drain, an RO purifier a water "
        "connection and a geyser a wall mount. Ask a local shop what delivery to your floor and fitting will cost before you pay.</p>",
    ], cs, "mov", "home")
    wear = choose([
        "<p>Budget beds and wardrobes are mostly engineered wood, made to be assembled once. Each time they’re taken apart and put back together, "
        "screw holes loosen and panels chip. Fridges and washing machines get knocked about in a moving van, and a fridge should stand upright for a while "
        "after the move before it’s switched on.</p>",
        "<p>Engineered-wood furniture is built to be put together once; every dismantling loosens screw holes and chips edges. Appliances take knocks in the van, "
        "and a fridge needs to stand upright for a while after a move before you switch it on.</p>",
    ], cs, "mov", "wear")
    sections = [
        ("bringing-home", choose([f"Getting it home in {cn}", f"Bringing new furniture home in {cn}", "The first move: from shop to flat"], cs, "mov", "h-home"), home),
        ("within", f"Changing flats within {cn}",
         f"<p>{within} NoBroker’s estimates for a move within a city ({ext(SRC['nb_local'], 'NoBroker')}):</p>" + local_tbl),
        ("leaving", f"Moving out of {cn}", out_html),
        ("wear", choose(["What moving does to furniture", "The wear and tear of moving", "Why furniture doesn’t like moving"], cs, "mov", "h-wear"), wear),
        ("rentilla", choose(["Renting: nothing to move", "With Rentilla, we do the moving", "Let us do the carrying"], cs, "mov", "h-rent"),
         "<ul><li><b>Free delivery and installation</b> by Rentilla’s own team and vans, including connecting appliances.</li>"
         "<li><b>Free pickup when you leave:</b> tell us at least 7 days before your next due date and we book it.</li>"
         "<li><b>Moving home?</b> Tell us before you move the items, and we’ll tell you what’s possible.</li></ul>"
         f"<p>See our {rent_link(c, city, '1-bhk-furniture-package', '1 BHK package', pre)} or {rent_link(c, city, 'bedroom-set', 'bedroom set', pre)} in {cn}.</p>"),
        ("local", f"Renting in {cn}", f"<p>{E(NOTE.get(cs, ''))}</p>" + zone_and_terms(c, city, zone, "mov") + near_line(city, live, pre, "mov")),
    ]
    faqs = pick_faqs([
        ("How much does it cost to move a 1 BHK within a city?", "NoBroker’s estimate is ₹2,000 to ₹8,000, and ₹5,000 to ₹12,000 for a 2 BHK."),
        (f"How much does it cost to move out of {city['name']}?",
         (f"NoBroker puts a 1 BHK move of 100 to 300 km at ₹11,000 to ₹21,000." if km >= 100 else
          "NoBroker’s estimates for an intercity move out of Delhi start at ₹15,000 for a 1 BHK and ₹20,000 for a 2 BHK.")),
        ("Does Rentilla charge for delivery or pickup?", "No. Delivery, installation and the pickup when you return the items are free."),
        ("What if I move to another flat while renting?", "Tell us before you move the items. Please don’t move them to another address without telling us."),
        ("How much notice do I give to return items?", "At least 7 days before your next due date. We then book a free pickup from your address."),
        ("Who installs the appliances?", "Our own team. Delivery and installation are free, including connecting the washing machine, RO purifier and geyser."),
    ], 4, cs, "mov")
    return dict(answer=answer, sections=sections, faqs=faqs,
                title=[f"Moving Furniture in {city['name']}: What It Costs | Rentilla", f"Furniture Moving Costs in {city['name']} | Rentilla",
                       f"Furniture Moving Costs in {city['name']}"],
                h1=f"Moving furniture in and out of {city['name']}: what it costs",
                desc=[f"Moving a 1 BHK within a city costs ₹2,000 to ₹8,000, and much more to leave {city['name']}. What moving costs, and how renting avoids it.",
                      f"What it costs to move furniture within or out of {city['name']}, with NoBroker’s estimates. With Rentilla, delivery and pickup are free.",
                      f"Furniture moving costs in {city['name']}, and why renting from Rentilla means free delivery, installation and pickup."],
                rent_slugs=["1-bhk-furniture-package", "2-bhk-furniture-package", "bedroom-set"])

# ---------------------------------------------------------------------------------------------
# 4. Selling when you leave
# ---------------------------------------------------------------------------------------------
def g_selling(c, city, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    rows = [[E(n), rs(p) if "to" not in shown else f"{rs(p)}+", f"{rs(r100(p * RESALE[0]))} to {rs(r100(p * RESALE[1]))}"] for n, p, shown, _ in BUY]
    rows.append(["Total", f"about {rs(r100(BUY_TOTAL))}", f"<b>{rs(BACK[0])} to {rs(BACK[1])}</b>"])
    worth = blog.table(["Item", "Paid new", "Resale at 40–60%"], rows)
    timing = {
        "students": f"Courses end on fixed dates, so in {cn} you may be selling a bed and a fridge in the same weeks as other students leaving, and buyers know you can’t wait.",
        "work": "A posting ends on a fixed date, and selling has to fit around handing over work and finding your next home.",
        "pilgrim": "A season ends when it ends, and selling a room’s worth of furniture in your last days is hard to do well.",
        "family": "A family move means selling a whole household at once, while packing everything else.",
    }[aud]
    answer = choose([
        f"Used furniture in good condition sells for about 40–60% of its original price, according to OLX’s pricing guide, and selling takes time. "
        f"A setup that cost about {rs(r100(BUY_TOTAL))} might bring back {rs(BACK[0])} to {rs(BACK[1])}. Rented furniture just goes back: when you leave {cn}, "
        "Rentilla picks it up free and refunds your deposit within 7 working days.",
        f"Expect to get back 40–60% of what you paid, if everything is in good condition (OLX’s pricing guide), and to spend your last weeks in {cn} selling it. "
        f"On a {rs(r100(BUY_TOTAL))} setup, that’s {rs(BACK[0])} to {rs(BACK[1])}. Rented furniture is simpler: Rentilla picks it up free and refunds your deposit "
        "within 7 working days.",
        f"Bought furniture loses about 40–60% of its value by the time you sell it (OLX’s pricing guide puts good-condition used furniture at 40–60% of its price). "
        f"A {rs(r100(BUY_TOTAL))} setup might fetch {rs(BACK[0])} to {rs(BACK[1])}. With Rentilla, leaving {cn} means a free pickup and your deposit back within 7 working days.",
    ], cs, "sel", "ans")
    selling = choose([
        "<ul><li>Photos and a listing for each item, then calls and messages, many from people who never turn up.</li>"
        "<li>Haggling: buyers expect to bargain, especially when they can see you’re moving.</li>"
        "<li>Getting it out: someone has to carry a wardrobe down the stairs and into the buyer’s vehicle.</li>"
        "<li>Whatever doesn’t sell has to be moved, stored or given away.</li></ul>",
        "<ul><li><b>Listing:</b> photos, a price and a description for every item.</li>"
        "<li><b>Buyers:</b> calls, questions and visits, and plenty of no-shows.</li>"
        "<li><b>Bargaining:</b> offers drop as your moving date gets closer.</li>"
        "<li><b>Leftovers:</b> anything unsold has to be moved, stored or given away.</li></ul>",
    ], cs, "sel", "how")
    returning = choose([
        "<ol><li><b>Tell us</b> at least 7 days before your next due date.</li>"
        "<li><b>We pick everything up</b> from your address, free.</li>"
        "<li><b>Your deposit is refunded</b> within 7 working days after pickup, to your bank account or UPI ID, after adjusting any unpaid rent or damage beyond normal wear. "
        "If we adjust anything, we tell you what and why.</li></ol>",
        "<ol><li><b>Give us notice</b> at least 7 days before your next due date.</li>"
        "<li><b>We collect the items</b> from your home, free of charge.</li>"
        "<li><b>You get your deposit back</b> within 7 working days of the pickup, to your bank or UPI ID, less any unpaid rent or damage beyond normal wear "
        "(we tell you what and why if we adjust anything).</li></ol>",
    ], cs, "sel", "ret")
    sections = [
        ("worth", choose(["What your furniture is worth when you leave", "What you’d get back", "Resale value: the numbers"], cs, "sel", "h-worth"),
         f"<p>OLX’s guide to pricing second-hand items puts good-condition used furniture at 40–60% of its original price ({ext(SRC['olx'], 'OLX')}). "
         "Applied to a basic setup bought new:</p>" + worth
         + "<p>Anything scratched, stained or wobbly fetches less, and used mattresses are harder to sell than other furniture.</p>"),
        ("selling", choose(["What selling involves", "The work of selling", "Selling, step by step"], cs, "sel", "h-sell"), selling),
        ("timing", f"Timing your exit from {cn}", f"<p>{timing} {aud_line(aud, cn, 'sel')}</p>"),
        ("moving-instead", choose(["If you keep it instead", "Or take it with you?", "Keeping it means moving it"], cs, "sel", "h-keep"),
         f"<p>Taking it with you avoids the loss, but moving costs money too: NoBroker puts a 1 BHK move within a city at ₹2,000 to ₹8,000 "
         f"({ext(SRC['nb_local'], 'NoBroker')}), and much more to leave town. See <a href=\"{pre}rent/{cs}/furniture-moving-cost/\">moving costs in {cn}</a>.</p>"),
        ("returning", choose(["Returning rented furniture", "With Rentilla, it just goes back", "How returns work at Rentilla"], cs, "sel", "h-ret"),
         returning + "<p>The plan has a 6-month lock-in. If you need to leave sooner, write to us: any charge for closing early is confirmed with you in writing before the pickup.</p>"),
        ("local", f"Renting in {cn}", f"<p>{E(NOTE.get(cs, ''))}</p>" + zone_and_terms(c, city, zone, "sel") + near_line(city, live, pre, "sel")),
    ]
    faqs = pick_faqs([
        ("How much can I sell used furniture for?", "Good-condition used furniture sells for about 40–60% of its original price, according to OLX’s pricing guide."),
        ("How do I return rented furniture to Rentilla?", "Tell us at least 7 days before your next due date and we book a free pickup from your address."),
        ("When is the deposit refunded?", "Within 7 working days after pickup, to your bank account or UPI ID, after adjusting any unpaid rent or damage beyond normal wear."),
        ("Can I return items before six months?", "The plan has a 6-month lock-in. Write to us if you need to leave sooner; any charge for closing early is confirmed in writing before the pickup."),
        ("Is the pickup free?", "Yes. When your rental ends, we pick up the items from your address free of charge."),
        ("What if I return items partway through a month?", "Rent is charged by the month, so the rent for a month you’ve already paid isn’t refunded."),
    ], 4, cs, "sel")
    return dict(answer=answer, sections=sections, faqs=faqs,
                title=[f"Selling Furniture When You Leave {city['name']} | Rentilla", f"Selling Used Furniture in {city['name']} | Rentilla",
                       f"Selling Used Furniture in {city['name']}"],
                h1=f"Leaving {city['name']}? What happens to furniture you bought",
                desc=[f"Used furniture sells for about 40–60% of its price in good condition. What to expect when you leave {city['name']}, and why renting means a free pickup.",
                      f"Leaving {city['name']}? Good-condition used furniture fetches about 40–60% of its price. With Rentilla, we pick it up free and refund your deposit.",
                      f"What bought furniture is worth when you leave {city['name']}, what selling involves, and how returns work at Rentilla."],
                rent_slugs=["bedroom-set", "1-bhk-furniture-package", "kitchen-appliances-combo"])

# ---------------------------------------------------------------------------------------------
# 5. Short stays
# ---------------------------------------------------------------------------------------------
def g_short(c, city, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    b1 = kit_total(c, "1-bhk-furniture-package"); bs = kit_total(c, "bedroom-set"); kc = kit_total(c, "kitchen-appliances-combo")
    mo = c.cfg["min_order"]
    pk = [("bedroom-set", "Bedroom set", bs), ("1-bhk-furniture-package", "1 BHK package", b1), ("kitchen-appliances-combo", "Kitchen appliances combo", kc)]
    rows = [[rent_link(c, city, s, n, pre), rs(t), rs(6 * t), rs(2 * t)] for s, n, t in pk]
    costs = blog.table(["Package", "Per month", "First 6 months", "Deposit (refundable)"], rows)
    if zone == "far" and kc < mo:
        costs += f"<p>Outside Delhi NCR the minimum order is {rs(mo)} a month, so the kitchen combo on its own needs an item or two added.</p>"
    options = blog.table(["", "Upfront", "Repairs", "When you leave"], [
        ["Furnished flat", "Rent and deposit set by the landlord", "Depends on the landlord", "Nothing to move, but you get only what the landlord provides"],
        ["Buy new", f"About {rs(r100(BUY_TOTAL))} for a basic setup", "Yours after the warranty", "Sell at a loss, or pay to move it"],
        ["Buy used", "Less, but you take what’s available", "Yours from day one", "Sell again, or pay to move it"],
        ["Rent from Rentilla", "First month and a refundable deposit, after installation", "Free while you rent", "Free pickup; deposit refunded"],
    ])
    who_txt = {
        "students": f"Students in {cn} usually need a home for the length of a course: a bed, a study table, a fridge and a way to wash clothes.",
        "work": f"People posted to {cn} for a project or a new job often need a working home within days, without knowing how long they’ll stay.",
        "pilgrim": f"Long-stay visitors in {cn} need a comfortable room for a season, and guest houses need rooms furnished before the rush.",
        "family": f"Families in {cn} sometimes need a home for a year or two: a transfer, a renovation, or a wait for their own furniture.",
    }[aud]
    answer = choose([
        f"For a stay of 6 to 12 months in {cn}, renting is usually the simplest choice: Rentilla delivers and installs everything free, repairs it free, "
        f"and picks it up when you leave. A 1 BHK package costs {rs(b1)} a month, with a 6-month minimum and nothing to pay until it’s installed.",
        f"Staying in {cn} for 6 to 12 months? Rent rather than buy: a 1 BHK package from Rentilla costs {rs(b1)} a month, delivered, installed and repaired free, "
        "and picked up free when you go. The minimum is six months, and you pay only after installation.",
        f"A short stay in {cn} doesn’t need a shopping trip. Rentilla’s 1 BHK package costs {rs(b1)} a month with free delivery, installation and repairs, "
        "a 6-month minimum, and a free pickup when you leave. You pay once everything is installed.",
    ], cs, "sho", "ans")
    how = choose([
        "<ol><li><b>Choose</b> a package or single items, online or on WhatsApp.</li>"
        "<li><b>Share your KYC:</b> a photo ID and an address proof.</li>"
        "<li><b>We deliver and install</b> everything, and you check it works.</li>"
        "<li><b>Pay after installation:</b> the first month’s rent and the refundable deposit.</li>"
        "<li><b>After six months,</b> keep everything month to month, or return it with a free pickup.</li></ol>",
        "<ol><li><b>Pick</b> your items or a package on our website or on WhatsApp.</li>"
        "<li><b>Send KYC:</b> photo ID and address proof.</li>"
        "<li><b>Delivery and installation:</b> our team sets everything up and you test it.</li>"
        "<li><b>Then pay</b> the first month’s rent and the refundable deposit.</li>"
        "<li><b>From month seven,</b> continue month to month or book a free pickup.</li></ol>",
    ], cs, "sho", "how")
    sections = [
        ("who", choose([f"Who needs a short-stay home in {cn}", f"Short stays in {cn}", "Setting up for months, not years"], cs, "sho", "h-who"),
         f"<p>{who_txt} {E(NOTE.get(cs, ''))}</p>"),
        ("options", choose(["Your options for a short stay", "Four ways to furnish a short stay", "Furnished, bought or rented?"], cs, "sho", "h-opt"), options),
        ("costs", f"What a short stay costs with Rentilla in {cn}",
         "<p>Prices are live from our catalogue, and you can change any item in a package:</p>" + costs),
        ("how", choose(["How a 6-month plan works", "Renting for six months, step by step", "From booking to pickup"], cs, "sho", "h-how"), how),
        ("terms", f"Delivery and terms in {cn}", zone_and_terms(c, city, zone, "sho") + near_line(city, live, pre, "sho")),
    ]
    faqs = pick_faqs([
        ("What is the minimum rental period?", "Six months. After that you can keep everything month to month, or return it with a free pickup."),
        (f"How much does a 1 BHK package cost in {city['name']}?", f"{rs(b1)} a month, with a refundable deposit of {rs(2 * b1)}. Delivery, installation and repairs are free."),
        ("Do I pay before delivery?", "No. You pay the first month’s rent and the deposit only after the items are delivered and installed."),
        (f"Is there a minimum order in {city['name']}?",
         f"No. {city['name']} is in Delhi NCR, where there’s no minimum order." if zone == "near" else f"Yes, {rs(mo)} a month in rent, as everywhere outside Delhi NCR."),
        ("What documents do I need?", "A photo ID and an address proof for KYC."),
        ("Can I change what’s in a package?", "Yes. Add, remove or swap any item, and the monthly rent changes item by item."),
    ], 4, cs, "sho")
    return dict(answer=answer, sections=sections, faqs=faqs,
                title=[f"Short-Term Furniture Rental in {city['name']} | Rentilla", f"Short-Term Furniture Rental in {city['name']}",
                       f"Short-Term Rental in {city['name']} | Rentilla"],
                h1=f"Furniture for a short stay in {city['name']}",
                desc=[f"Staying in {city['name']} for 6 to 12 months? Rent furniture and appliances with free delivery, installation and repairs, and a free pickup when you leave.",
                      f"Short stay in {city['name']}? Rent a bedroom set, a 1 BHK package or appliances: free delivery, installation and repairs, pay after installation.",
                      f"Furniture on rent for a short stay in {city['name']}: free delivery, installation, repairs and pickup."],
                rent_slugs=["bedroom-set", "1-bhk-furniture-package", "2-bhk-furniture-package", "kitchen-appliances-combo"])

BUILD = {"rent-vs-buy-furniture": g_rent_vs_buy, "appliance-maintenance-cost": g_maintenance, "furniture-moving-cost": g_moving,
         "selling-used-furniture": g_selling, "short-term-furniture-rental": g_short}

# ---------------------------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------------------------
def render(g, city, c, cfg, items, live, zone, css, font_preload, track_js, wa_svg):
    D = cfg["domain"]; pre = "../../../"
    cs, cn = city["slug"], city["name"]
    url = f"{D}/rent/{cs}/{g['slug']}/"
    b = BUILD[g["slug"]](c, city, zone, live, pre)
    title, desc = pick_title(b["title"]), pick_desc(b["desc"])
    secs = list(b["sections"])
    secs.append(("more", f"More guides for {E(cn)}", other_guides(city, g["slug"], pre)
                 + f"<p>Ready to rent? {choose(['See what we rent', 'Browse our range', 'Start here'], cs, g['slug'], 'rent-lead')} in {E(cn)}:</p>"
                 + rent_chips(c, city, b["rent_slugs"], pre) + __import__("cityfurniture").item_chips(city, list(c.live.values()), pre)
                 + __import__("cityguides").hub_links(city, pre)
                 + (blog.city_block(cs, pre) if cs == "haridwar" else "")))
    secs.append(("nearby", f"{E(sent(g['name']))} near {E(cn)}", near_guides(city, g["slug"], live, pre, sent(g["name"]))))
    body = "".join(f'<h2 id="{sid}">{h}</h2>\n{content}\n' for sid, h, content in secs)
    toc = "".join(f'<li><a href="#{sid}">{_plain(h)}</a></li>' for sid, h, _ in secs) + '<li><a href="#faq">FAQs</a></li>'
    faqs = "".join(f"<h3>{E(q)}</h3><p>{E(a)}</p>" for q, a in b["faqs"])
    cta_h = choose([f"Rent instead in {cn}", f"Skip the buying, moving and selling in {cn}", f"Set up your home in {cn} the easy way"], cs, g["slug"], "cta")
    cta = (f'<div class="cta"><h2>{E(cta_h)}</h2><p>Free delivery, installation and repairs. No prepayment: you pay after installation.</p>'
           f'<div class="row"><a class="btn amber" href="{c.order_in(cs)}">Book now</a>'
           f'<a class="btn line" href="{c.wa(f"Hi Rentilla, I am moving to {cn} and want to rent furniture.")}">Chat on WhatsApp</a></div></div>')
    content = (f'<article class="post"><div class="answer"><p>{b["answer"]}</p></div>'
               '<p class="lead-note">Rentilla’s prices are live from our catalogue. Outside prices are examples from the linked sources and change often.</p>'
               f'<nav class="toc" aria-label="On this page"><b>On this page</b><ol>{toc}</ol></nav>'
               f'{body}<h2 id="faq">{E(sent(g["name"]))} in {E(cn)}: FAQs</h2><div class="faqs">{faqs}</div>{cta}</article>')
    hero = (f'<div class="crumb"><a href="{pre}">Home</a> / <a href="{pre}rent/{cs}/">Rent in {E(cn)}</a> / {E(g["name"])}</div>'
            f'<h1 style="font-size:clamp(30px,4.4vw,48px)">{E(b["h1"])}</h1>'
            f'<p class="byline"><span>{E(cn)}, {E(city["state"])}</span><span>Updated {PUBLISHED.strftime("%B %Y")}</span></p>')
    ld = [
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": D + "/"},
            {"@type": "ListItem", "position": 2, "name": f"Rent in {cn}", "item": f"{D}/rent/{cs}/"},
            {"@type": "ListItem", "position": 3, "name": g["name"], "item": url}]},
        {"@context": "https://schema.org", "@type": "Article", "@id": url + "#article", "headline": b["h1"], "description": desc,
         "url": url, "mainEntityOfPage": url, "inLanguage": "en-IN", "datePublished": PUBLISHED.isoformat(), "dateModified": PUBLISHED.isoformat(),
         "author": {"@id": D + "/#business"}, "publisher": {"@id": D + "/#business"}, "image": f"{D}/img/og.jpg",
         "about": {"@type": "City", "name": cn, "containedInPlace": {"@type": "State", "name": city["state"]}}},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in b["faqs"]]},
    ]
    return blog._shell(cfg, pre, title, desc, url, f"{D}/img/og.jpg", "Rentilla: furniture and appliances on rent", "", ld, content, hero,
                       css + cp.CSS, font_preload, track_js, wa_svg, blog.footer_nav(pre, items), og_type="article")

def write_all(out, cfg, items, static_items, all_cities, css, font_preload, track_js, wa_svg, img, zone_of, indexed):
    """Writes every guide for every indexed city. Returns sitemap entries [(url, lastmod)]."""
    D = cfg["domain"]
    live = cities(all_cities, indexed)
    urls = []
    for city in live:
        c = blog.Ctx(items, static_items, cfg, all_cities, "../../../", img)
        for g in GUIDES:
            d = f"{out}/rent/{city['slug']}/{g['slug']}"; os.makedirs(d, exist_ok=True)
            open(f"{d}/index.html", "w").write(render(g, city, c, cfg, items, live, zone_of(city), css, font_preload, track_js, wa_svg))
            urls.append((f"{D}/rent/{city['slug']}/{g['slug']}/", PUBLISHED.isoformat()))
    return urls

def hub_list(city, pre, indexed=None):
    """For a city page: the five guides, under the item and combo lists."""
    cn = E(city["name"])
    li = "".join(f'<li><a href="{pre}rent/{city["slug"]}/{g["slug"]}/">{E(g["chip"])}</a></li>' for g in GUIDES)
    return f'<h3 class="cgh">Renting or buying in {cn}?</h3><ul class="chips">{li}</ul>'

def item_links(city, pre):
    """For an item or combo page: a line pointing to the rent-or-buy guides."""
    cs, cn = city["slug"], E(city["name"])
    return (f'<p>Renting or buying? See <a href="{pre}rent/{cs}/rent-vs-buy-furniture/">what each costs in {cn}</a>, '
            f'<a href="{pre}rent/{cs}/appliance-maintenance-cost/">repair costs</a> and <a href="{pre}rent/{cs}/furniture-moving-cost/">moving costs</a>, '
            f'or try the <a href="{pre}rent/{cs}/rent-vs-buy-calculator/">rent vs buy calculator</a>. <a href="{pre}rent/{cs}/guides/">All guides for {cn}</a>.</p>')
