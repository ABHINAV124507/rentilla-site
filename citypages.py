"""City landing pages for each appliance and home combo: /rent/<city>/<page>/ (Dec 2026).

For every indexed city page (hill-station and tourist pages stay out of Google, so they get none):
  - one page per appliance type in the live catalogue (fridge, washing machine, RO, geyser, gas stove, microwave,
    air cooler, ceiling fans). Delhi gets none: its appliance pages are the existing "<appliance> on rent in Delhi" guides.
  - five combo pages: bedroom set, 1 BHK, 2 BHK and 3 BHK packages, and a kitchen appliances combo.

What makes each page its own, rather than the same page with the name swapped:
  - the products and prices actually on offer, from the live catalogue, with booking links that preselect the city;
  - the city's real delivery terms (no minimum order in Delhi NCR; a minimum order elsewhere, with what it takes to reach it);
  - state-level groundwater findings from CGWB's 2024 report on RO pages; the city's climate on cooler, geyser and fan pages;
  - who rents in that city (students near named campuses, people moving for work, pilgrims and guest houses, families),
    which changes the advice and the order of options;
  - links to the same page in the nearest cities, to the city's other pages and to the matching guides.
No facts are made up: campus and place names are well-known public institutions; every price is live.

Rollout: cities are released in batches of 10, nearest to Delhi first, STEP_DAYS apart from ROLLOUT_START (Indian time),
so the nightly rebuild publishes the next batch by itself. STEP_DAYS = 0 releases every batch on ROLLOUT_START: on 23 Dec 2026
the owner asked for all of them to go live at once. RENTILLA_CITYPAGES_BATCHES=n forces n batches (for testing).
"""
import datetime, hashlib, html, json, os
import blog

E = html.escape
rs = lambda n: f"₹{n:,}"
IST = datetime.timezone(datetime.timedelta(hours=5, minutes=30))
ROLLOUT_START = datetime.date(2026, 12, 23)
BATCH = 10
STEP_DAYS = 0     # days between batches; 0 = every batch goes live on ROLLOUT_START
INDEXED = lambda c: True      # build.py sets this to its own test (hill-station and tourist pages are out of Google)

# ---------------------------------------------------------------------------------------------
# What we know about each city (only well-known, checkable facts)
# ---------------------------------------------------------------------------------------------
NOTE = {
    "delhi": "From student flats near the university campuses to family homes across the city, we deliver all over Delhi.",
    "noida": "Noida’s offices, IT parks and high-rise housing societies bring in a steady stream of people moving for work.",
    "ghaziabad": "Ghaziabad’s societies in Indirapuram, Vaishali, Raj Nagar Extension and Crossings Republik are home to many people who work across Delhi NCR.",
    "gurugram": "Gurugram’s offices, from Cyber City to Golf Course Road, mean a steady stream of people moving in for new jobs.",
    "faridabad": "Faridabad is one of Haryana’s big industrial cities, with family homes across its sectors and in Greater Faridabad.",
    "bahadurgarh": "Bahadurgarh, on the Delhi–Rohtak road and linked to Delhi by the Metro, has industrial estates and a lot of new housing.",
    "greater-noida": "Greater Noida’s Knowledge Park and the campuses around it, including Sharda, Galgotias and Gautam Buddha University, bring in thousands of students.",
    "sonipat": "Sonipat has Education City, with Ashoka University and O.P. Jindal Global University nearby, and industrial areas around Kundli and Rai.",
    "palwal": "Palwal sits on the Delhi–Mathura highway south of Faridabad.",
    "bhiwadi": "Bhiwadi’s industrial area brings in factory staff and managers who need a home set up quickly.",
    "hapur": "Hapur sits east of Ghaziabad, on the highway towards Garhmukteshwar.",
    "meerut": "Meerut is one of western Uttar Pradesh’s biggest student cities, with CCS University, Subharti, Shobhit, IIMT and LLRM Medical College.",
    "rohtak": "Rohtak has some of Haryana’s biggest campuses: Maharshi Dayanand University, PGIMS, IIM Rohtak and Baba Mastnath University.",
    "bulandshahr": "Bulandshahr lies south-east of Greater Noida, in western Uttar Pradesh.",
    "rewari": "Rewari, in south Haryana, is one of the region’s main railway junctions.",
    "tijara": "Tijara, in the Alwar district, is known for its Jain temple and the Tijara Fort-Palace.",
    "panipat": "Panipat, known as the City of Weavers, is a textile and refinery town on the Delhi–Karnal highway.",
    "neemrana": "Neemrana has an industrial zone with a Japanese industrial park, as well as the well-known Neemrana Fort-Palace.",
    "bhiwani": "Bhiwani, in central Haryana, is famous for its boxers.",
    "muzaffarnagar": "Muzaffarnagar, on the Delhi–Haridwar highway, is one of India’s biggest sugar and jaggery markets.",
    "jind": "Jind sits in the middle of Haryana, between Rohtak and Kaithal.",
    "aligarh": "Aligarh is home to Aligarh Muslim University, Mangalayatan University and Raja Mahendra Pratap Singh State University.",
    "karnal": "Karnal, on the GT Road, is home to the National Dairy Research Institute.",
    "vrindavan": "Vrindavan’s temples, ashrams and guest houses draw pilgrims all year, and many stay for weeks or months.",
    "alwar": "Alwar is the gateway to the Sariska Tiger Reserve and Bhangarh.",
    "mathura": "Mathura is a temple town and a college town, with GLA University, Sanskriti University and the veterinary university (DUVASU).",
    "roorkee": "Roorkee is home to IIT Roorkee, one of India’s oldest engineering institutes.",
    "kurukshetra": "Kurukshetra has Kurukshetra University and NIT Kurukshetra.",
    "kaithal": "Kaithal lies in north Haryana, between Kurukshetra and Jind.",
    "saharanpur": "Saharanpur is known across India for its wood carving.",
    "moradabad": "Moradabad, India’s Brass City, also has Teerthanker Mahaveer University.",
    "hisar": "Hisar has CCS Haryana Agricultural University and Guru Jambheshwar University of Science and Technology.",
    "bharatpur": "Bharatpur is home to Keoladeo National Park, the bird sanctuary.",
    "yamunanagar": "Yamunanagar is one of India’s biggest plywood-making centres.",
    "haridwar": "Haridwar brings together pilgrims, the BHEL township and the SIDCUL industrial estate, where many people move for work.",
    "agra": "Agra has Dr. Bhimrao Ambedkar University and Dayalbagh Educational Institute, along with its tourism trade.",
    "rampur": "Rampur is known for the Rampur Raza Library.",
    "rishikesh": "Rishikesh draws pilgrims and yoga students, and AIIMS Rishikesh brings in medical staff and students.",
    "ambala": "Ambala, with its cantonment and railway junction, sits on the road to Chandigarh.",
    "dehradun": "Dehradun is Uttarakhand’s main education hub, with UPES, Graphic Era, DIT, Uttaranchal University and Doon University.",
    "patiala": "Patiala has Punjabi University and the Thapar Institute of Engineering and Technology.",
    "bareilly": "Bareilly is home to MJP Rohilkhand University.",
    "panchkula": "Panchkula is part of the Chandigarh tricity, with Chandigarh and Mohali.",
    "haldwani": "Haldwani is the gateway to Nainital and the Kumaon hills.",
    "jaipur": "Jaipur, Rajasthan’s capital, has MNIT, the University of Rajasthan and a large services sector.",
    "mohali": "Mohali has its IT City, IISER Mohali and the Indian School of Business’s Mohali campus.",
    "chandigarh": "Chandigarh has Panjab University and PGIMER, and forms a tricity with Mohali and Panchkula.",
    "shimla": "Shimla, Himachal Pradesh’s capital, has cool summers and cold winters.",
}
STUDENT = {"greater-noida", "sonipat", "meerut", "rohtak", "aligarh", "mathura", "roorkee", "kurukshetra", "hisar", "agra", "dehradun",
           "patiala", "bareilly", "jaipur", "mohali", "chandigarh", "moradabad"}
WORK = {"noida", "gurugram", "ghaziabad", "faridabad", "bahadurgarh", "bhiwadi", "neemrana", "panipat", "haridwar", "yamunanagar", "mohali"}
PILGRIM = {"vrindavan", "haridwar", "rishikesh", "mathura"}
FOOTHILLS = {"dehradun", "rishikesh", "haldwani"}
HILLS = {"shimla"}

def who(city):
    s = city["slug"]
    if s in PILGRIM and s not in STUDENT: return "pilgrim"
    if s in STUDENT: return "students"
    if s in WORK: return "work"
    return "family"

def climate(city):
    s, st = city["slug"], city["state"]
    if s in HILLS: return "hills"
    if s in FOOTHILLS: return "foothills"
    if st == "Rajasthan": return "dry"
    return "plains"

# Groundwater by state, from CGWB's Annual Ground Water Quality Report 2024 (samples taken in May 2023)
CGWB = "https://cgwb.gov.in/cgwbpnm/public/uploads/documents/17363272771910393216file.pdf"
W_TRIBUNE = "https://www.tribuneindia.com/news/punjab/high-on-toxicity-punjab-haryana-groundwater-unsafe-for-drinking"
W_MONGABAY = "https://india.mongabay.com/2025/01/government-report-highlights-groundwater-contamination-across-india/"
W_MPOST = "https://www.millenniumpost.in/nation/high-nitrate-levels-in-groundwater-threaten-public-health-in-440-districts-593289"
W_DTE = "https://www.downtoearth.org.in/amp/story/water/indias-groundwater-quality-report-underscores-systemic-inertia-and-fragmented-efforts-undermining-water-security"
WATER = {
    "Haryana": ("high", f"In Haryana, 14.56% of the groundwater samples in the Central Ground Water Board’s 2024 report had nitrate above the 45 mg/L limit, "
                        f"and 16 districts had uranium above 30 ppb ({blog.ext(W_TRIBUNE, 'The Tribune')})."),
    "Punjab": ("high", f"In Punjab, 12.58% of the groundwater samples in the Central Ground Water Board’s 2024 report had too much nitrate, "
                       f"and 20 districts had uranium above 30 ppb ({blog.ext(W_TRIBUNE, 'The Tribune')})."),
    "Rajasthan": ("high", f"In Rajasthan, more than 40% of the groundwater samples in the Central Ground Water Board’s 2024 report exceeded the nitrate limit "
                          f"({blog.ext(W_MONGABAY, 'Mongabay')}), and fluoride is one of the state’s main concerns ({blog.ext(W_MPOST, 'Millennium Post')})."),
    "Uttar Pradesh": ("high", "Uttar Pradesh is one of the states where nitrate in groundwater rose between 2017 and 2023 "
                              f"({blog.ext(W_MPOST, 'Millennium Post')}), and more of its districts had uranium above 30 ppb in 2023 than in 2019 "
                              f"({blog.ext(W_MONGABAY, 'Mongabay')}), according to the Central Ground Water Board’s 2024 report."),
    "Uttarakhand": ("low", "Uttarakhand’s groundwater is less salty than most: in the Central Ground Water Board’s 2024 report, over 83% of the samples from "
                           f"Himachal Pradesh, Uttarakhand and Meghalaya had chloride below 250 mg/L ({blog.ext(W_DTE, 'Down To Earth')})."),
    "Himachal Pradesh": ("low", "Himachal’s groundwater is less salty than most: in the Central Ground Water Board’s 2024 report, over 83% of the samples from "
                                f"Himachal Pradesh, Uttarakhand and Meghalaya had chloride below 250 mg/L ({blog.ext(W_DTE, 'Down To Earth')})."),
    "Chandigarh": ("high", f"Chandigarh is one of the places where the Central Ground Water Board’s 2024 report found arsenic in groundwater "
                           f"({blog.ext(W_MONGABAY, 'Mongabay')})."),
}

# ---------------------------------------------------------------------------------------------
# The pages
# ---------------------------------------------------------------------------------------------
PRODUCTS = [
    dict(slug="fridge", keys=["f1", "f2"], name="Fridge", noun="fridge", a="a fridge", guide="fridge-on-rent-delhi", ex="fridge-temperature-food-safety"),
    dict(slug="washing-machine", keys=["wm1", "wm2"], name="Washing Machine", noun="washing machine", a="a washing machine",
         guide="washing-machine-on-rent-delhi", ex="how-to-use-semi-automatic-washing-machine"),
    dict(slug="ro-water-purifier", keys=["ro"], name="RO Water Purifier", noun="RO water purifier", a="an RO water purifier",
         guide="ro-water-purifier-on-rent-delhi", ex="why-ro-water-is-essential"),
    dict(slug="geyser", keys=["gy"], name="Geyser", noun="geyser", a="a geyser", guide="geyser-on-rent-delhi", ex="geyser-electricity-consumption"),
    dict(slug="gas-stove", keys=["g2", "g3"], name="Gas Stove", noun="gas stove", a="a gas stove", guide="gas-stove-on-rent-delhi", ex="how-to-save-lpg-gas"),
    dict(slug="microwave", keys=["mw"], name="Microwave", noun="microwave", a="a microwave", guide="microwave-on-rent-delhi", ex="is-microwave-cooking-safe"),
    dict(slug="air-cooler", keys=["co"], name="Air Cooler", noun="air cooler", a="an air cooler", guide="air-cooler-on-rent-delhi", ex="air-cooler-cleaning-dengue"),
    dict(slug="ceiling-fan", keys=["fan"], name="Ceiling Fans", noun="ceiling fans", a="ceiling fans", guide="ceiling-fan-on-rent-delhi",
         ex="ceiling-fan-power-consumption", plural=True, sing="Ceiling Fan"),
]
WARDROBE = ("w1", "a2", "a1")
COMBOS = [
    dict(slug="bedroom-set", name="Bedroom Set", short="bedroom set", rows=[("db66", 1), ("m63", 2), (WARDROBE, 1), ("d2", 1)]),
    dict(slug="1-bhk-furniture-package", name="1 BHK Furniture Package", short="1 BHK package",
         rows=[("db66", 1), ("m63", 2), (WARDROBE, 1), ("s2", 1), ("ct", 1), ("f1", 1), ("wm1", 1), ("g2", 1), ("fan", 1)]),
    dict(slug="2-bhk-furniture-package", name="2 BHK Furniture Package", short="2 BHK package",
         rows=[("db66", 2), ("m63", 4), (WARDROBE, 2), ("s3", 1), ("ct", 1), ("dt4", 1), (("f2", "f1"), 1), ("wm1", 1), ("g3", 1), ("ro", 1), ("fan", 2)]),
    dict(slug="3-bhk-furniture-package", name="3 BHK Furniture Package", short="3 BHK package",
         rows=[("db66", 3), ("m63", 6), (WARDROBE, 3), ("s5", 1), ("ct", 1), ("dt6", 1), ("f2", 1), ("wm2", 1), ("g3", 1), ("ro", 1), ("mw", 1), ("gy", 1), ("fan", 3)]),
    dict(slug="kitchen-appliances-combo", name="Kitchen Appliances Combo", short="kitchen combo", rows=[("f1", 1), ("g2", 1), ("mw", 1), ("ro", 1)]),
]
ALL = [("p", p) for p in PRODUCTS] + [("c", c) for c in COMBOS]

def sent(name):
    """Sentence case for headings and links: "RO Water Purifier" -> "RO water purifier"."""
    w = name.split(" ")
    return " ".join([w[0]] + [x if x.isupper() or any(ch.isdigit() for ch in x) else x.lower() for x in w[1:]])

def _v(*parts):
    """A stable choice between phrasings, so neighbouring cities don't read the same."""
    return int(hashlib.md5("|".join(parts).encode()).hexdigest(), 16)

def choose(opts, *parts): return opts[_v(*parts) % len(opts)]

# ---------------------------------------------------------------------------------------------
# Which cities are live (batches of 10, a batch a day)
# ---------------------------------------------------------------------------------------------
def order(cities, indexed=None):
    indexed = indexed or INDEXED
    return sorted([c for c in cities if indexed(c)], key=lambda c: (c["km"], c["slug"]))

def live_batches(n_cities):
    total = -(-n_cities // BATCH)
    forced = os.environ.get("RENTILLA_CITYPAGES_BATCHES")
    if forced: return max(0, min(total, int(forced)))
    today = datetime.datetime.now(IST).date()
    if today < ROLLOUT_START: return 0
    if not STEP_DAYS: return total
    return max(0, min(total, (today - ROLLOUT_START).days // STEP_DAYS + 1))

def schedule(cities, indexed=None):
    """[(city, batch number, go-live date)] for every indexed city."""
    return [(c, i // BATCH + 1, ROLLOUT_START + datetime.timedelta(days=(i // BATCH) * STEP_DAYS)) for i, c in enumerate(order(cities, indexed))]

def live_cities(cities, indexed=None):
    o = order(cities, indexed)
    return o[: BATCH * live_batches(len(o))]

def pages_for(city, items):
    """The (kind, spec) pages a city gets, given what's in the live catalogue."""
    keys = {i["key"] for i in items}
    out = []
    for kind, spec in ALL:
        if kind == "p":
            if city["slug"] == "delhi": continue                       # the Delhi guides are these pages
            if spec["slug"] == "air-cooler" and climate(city) == "hills": continue
            if not any(k in keys for k in spec["keys"]): continue
        else:
            have = [r for r in spec["rows"] if any(x in keys for x in (r[0] if isinstance(r[0], tuple) else (r[0],)))]
            if len(have) < len(spec["rows"]) - 1: continue             # too much of the combo is out of stock
        out.append((kind, spec))
    return out

def url_of(city, spec): return f"rent/{city['slug']}/{spec['slug']}/"

# ---------------------------------------------------------------------------------------------
# Shared pieces
# ---------------------------------------------------------------------------------------------
CSS = (".lead-note{font-size:14px;color:var(--mut);margin:-8px 0 18px}"
       ".cpages h3{font-size:18px;margin:16px 0 4px}")

def nearby(city, live, n=5):
    others = [c for c in live if c["slug"] != city["slug"]]
    return sorted(others, key=lambda c: (c["lat"] - city["lat"]) ** 2 + (c["lon"] - city["lon"]) ** 2)[:n]

def zone_terms(c, city, zone, thing_price=None, thing="", plural=False):
    """Delivery terms in this city: Delhi NCR has no minimum order; elsewhere there is one."""
    cn = E(city["name"])
    if zone == "near":
        return choose([
            f"<p>{cn} is part of Delhi NCR, where there’s no minimum order, so you can rent just {thing or 'one item'} if that’s all you need.</p>",
            f"<p>There’s no minimum order in {cn}: it’s inside Delhi NCR, so a single item is fine.</p>",
            f"<p>Because {cn} is in Delhi NCR, there’s no minimum order. Rent one item or a whole flat’s worth.</p>"], city["slug"], "zone")
    mo = c.cfg["min_order"]
    gap = (f" Renting {thing} on {'their' if plural else 'its'} own comes to {rs(thing_price)} a month, below the minimum, so add {'them' if plural else 'it'} to a bigger order, such as a bed and mattress or other appliances."
           if thing_price and thing_price < mo else "")
    return (f"<p>Outside Delhi NCR, including {cn}, the minimum order is {rs(mo)} a month in rent.{gap} "
            "Smaller orders can still be sent as a special request, and our team will confirm what’s possible.</p>")

def terms_list(thing, plural, *key):
    gives, comes = ("give", "come") if plural else ("gives", "comes")
    return choose([
        ("<ul><li><b>Free delivery and installation</b>, and we check that everything works.</li>"
         f"<li><b>Free repairs and maintenance</b> for as long as you rent the {thing}.</li>"
         "<li><b>No prepayment:</b> you pay the first month’s rent and the refundable deposit only after installation.</li>"
         "<li><b>A refundable deposit</b> of two months’ rent, and no hidden charges.</li>"
         "<li><b>One plan:</b> a 6-month lock-in, then month to month for as long as you like.</li></ul>"),
        ("<ul><li><b>Delivered and installed free,</b> then tested in front of you.</li>"
         "<li><b>Repairs and servicing are on us</b> for the whole rental.</li>"
         "<li><b>Pay after installation:</b> the first month’s rent and the refundable deposit, nothing upfront.</li>"
         f"<li><b>Deposit:</b> two months’ rent, refunded when the {thing} {comes} back.</li>"
         "<li><b>Plan:</b> six months minimum, then month to month.</li></ul>"),
        ("<ul><li><b>No delivery or installation charge.</b> We set everything up and test it.</li>"
         f"<li><b>No repair bills:</b> if the {thing} {gives} trouble while you rent, we fix {'them' if plural else 'it'} free.</li>"
         f"<li><b>Nothing to pay before delivery:</b> rent and deposit are due once {'they’re' if plural else 'it’s'} installed.</li>"
         "<li><b>Refundable deposit</b> of two months’ rent; no other charges.</li>"
         f"<li><b>A 6-month lock-in,</b> then keep {'them' if plural else 'it'} month to month or return {'them' if plural else 'it'}.</li></ul>"),
    ], *key, "terms")

def more_in_city(c, city, here, pages, pre):
    """Links to the city's other item and combo pages, and to the city page itself."""
    cs = city["slug"]
    chips = []
    for kind, spec in pages:
        if spec["slug"] == here: continue
        chips.append(f'<li><a href="{pre}rent/{cs}/{spec["slug"]}/">{E(sent(spec["name"]))}</a></li>')
    if cs == "delhi":   # Delhi's appliance pages are the guides
        for p in PRODUCTS:
            if c.has(p["keys"][0]) or any(c.has(k) for k in p["keys"]):
                chips.append(f'<li>{c.gl(p["guide"], E(sent(p["name"])))}</li>')
    cn, hub = E(city["name"]), f'<a href="{pre}rent/{cs}/">{E(city["name"])} page</a>'
    lead = choose([f"Everything we rent in {cn}, with prices, is on our {hub}. You can also browse by item:",
                   f"Furnishing more than one room? See the full catalogue on our {hub}, or jump to an item:",
                   f"Beds, sofas, wardrobes and the rest of our range are on our {hub}. Other pages for {cn}:"], cs, here, "more")
    import cityadvice, cityfurniture
    return (f'<p>{lead}</p><ul class="chips">{"".join(chips)}</ul>' + cityfurniture.item_chips(city, list(c.live.values()), pre)
            + cityadvice.item_links(city, pre))

def near_links(c, city, spec, live, pre, label, has_page):
    out = []
    cand = [x for x in live if x["slug"] != city["slug"] and (has_page(x["slug"], spec["slug"]) or (x["slug"] == "delhi" and "guide" in spec))]
    for x in nearby(city, cand):
        if x["slug"] == "delhi" and "guide" in spec:
            out.append(f'<li>{c.gl(spec["guide"], E(label) + " in Delhi")}</li>')
        else:
            out.append(f'<li><a href="{pre}rent/{x["slug"]}/{spec["slug"]}/">{E(label)} in {E(x["name"])}</a></li>')
    return f'<ul class="chips">{"".join(out)}</ul>' if out else ""

def pick_desc(cands):
    for d in cands:
        if 120 <= len(d) <= 160: return d
    d = cands[0]
    return d if len(d) <= 160 else d[:157].rsplit(" ", 1)[0] + "…"

def pick_title(cands):
    for t in cands:
        if len(t) <= 60: return t
    return cands[-1]

# ---------------------------------------------------------------------------------------------
# Appliance pages
# ---------------------------------------------------------------------------------------------
def product_body(c, city, p, zone, live, pages, pre, has_page):
    cn, cs = E(city["name"]), city["slug"]
    ks = [k for k in p["keys"] if c.has(k)]
    lo = min(c.p(k) for k in ks)
    aud, cl = who(city), climate(city)
    n = p["noun"]
    best, order_ks, choose_html, local_html, faq_extra = {}, list(ks), "", "", []

    if p["slug"] == "fridge":
        best = {"f1": "About 190 litres: for 1–2 people", "f2": "Separate freezer: for families"}
        if aud == "family" and "f2" in ks: order_ks = ["f2", "f1"]
        choose_html = {
            "students": choose(["<p>For a student room or a shared flat, a single door fridge is usually enough: milk, curd, vegetables, leftovers and cold water. "
                        "If four or more of you share a kitchen, a double door gives you a separate freezer.</p>", "<p>Students sharing a flat can start with a single door fridge. It holds a week of milk, curd and vegetables; go double door if four or more of you share the kitchen.</p>"], cs, "aud", "students"),
            "work": choose(["<p>Living alone or as a couple, a single door fridge is plenty. Pick a double door if you cook in bulk, freeze food or share the flat.</p>", "<p>A single door fridge is plenty if you live alone or as a couple and cook a few times a week. A double door makes sense if you batch-cook or freeze food.</p>"], cs, "aud", "work"),
            "pilgrim": "<p>For a long stay, a single door fridge keeps milk, fruit and cooked food fresh. A guest house with a shared kitchen is better off with a double door.</p>",
            "family": choose(["<p>Families are usually better off with a double door fridge, for the separate freezer and extra space. A single door suits one or two people.</p>", "<p>For a family, a double door fridge is the better choice: the separate freezer takes ice and frozen food, and there’s room for a week’s groceries.</p>"], cs, "aud", "family"),
        }[aud]
        local_html = {
            "plains": choose([f"<p>Summers in {cn} are hot, and cooked food spoils fast at room temperature, so a fridge isn’t optional for long.</p>",
                              f"<p>From April to June, a kitchen in {cn} is warm enough for cooked food to go off within hours; a fridge keeps dal, milk and curd good for days.</p>",
                              f"<p>In {cn}’s summer heat, milk turns and leftovers spoil quickly. A fridge means cooking twice a week instead of every day.</p>"], cs, "fr-cl"),
            "dry": f"<p>{cn}’s long, hot summers are hard on food left out, so a fridge pays for itself quickly.</p>",
            "foothills": f"<p>Summers in {cn} are milder than in Delhi, but cooked food still spoils within hours at room temperature.</p>",
            "hills": f"<p>Shimla’s cool weather is kinder to food, but milk, curd and leftovers still keep far longer in a fridge.</p>",
        }[cl]
        faq_extra = [(f"Should I rent a single door or double door fridge in {city['name']}?",
                      "A single door suits one or two people; a double door, with a separate freezer, suits families and shared flats.")]
    elif p["slug"] == "washing-machine":
        best = {"wm1": "6 kg, on wheels: works with a bucket", "wm2": "Fully automatic: load it and go"}
        if aud == "family" and "wm2" in ks: order_ks = ["wm2", "wm1"]
        choose_html = {
            "students": choose(["<p>For most students, the semi-automatic machine makes sense: it costs less, and you can fill it with a bucket if the flat has no tap point near the drain.</p>", "<p>On a student budget, the semi-automatic machine is the pick: lower rent, and it works with a bucket if there’s no tap near the drain.</p>"], cs, "aud", "students"),
            "work": choose(["<p>If you’re out at work all day, a fully automatic machine saves the most time. A semi-automatic one costs less and works without a fixed tap connection.</p>", "<p>Short on time? A fully automatic machine washes, rinses and spins on its own while you’re at work. The semi-automatic one is cheaper and doesn’t need a fixed tap.</p>"], cs, "aud", "work"),
            "pilgrim": "<p>For a long stay or a guest house, a semi-automatic machine copes with heavy loads and irregular water supply.</p>",
            "family": choose(["<p>Families with daily laundry often go fully automatic. If water pressure is low or the supply comes at fixed times, a semi-automatic machine is easier.</p>", "<p>With laundry every day, a fully automatic machine saves a family the most time. Where water comes at fixed hours or the pressure is low, a semi-automatic machine copes better.</p>"], cs, "aud", "family"),
        }[aud]
        local_html = {
            "plains": choose([f"<p>In {cn}’s monsoon months, clothes take a long time to dry, and a good spin makes the biggest difference.</p>",
                              f"<p>July and August are when a washing machine earns its rent in {cn}: humid air slows drying, and the spin squeezes out most of the water.</p>",
                              f"<p>In {cn}’s monsoon, hand-washed clothes can stay damp for days; a machine’s spin gets them dry much faster.</p>"], cs, "wm-cl"),
            "dry": f"<p>{cn}’s dry heat dries clothes quickly for most of the year; the spin helps most in the monsoon.</p>",
            "foothills": f"<p>{cn} gets a long, wet monsoon, when a strong spin saves days of drying.</p>",
            "hills": f"<p>Damp winters in the hills make drying slow, so the spin tub does a lot of the work.</p>",
        }[cl]
        faq_extra = [("Do I need a tap connection for the washing machine?",
                      "Only for the fully automatic machine. The semi-automatic one can be filled with a hose or a bucket.")]
    elif p["slug"] == "ro-water-purifier":
        level, line = WATER.get(city["state"], ("high", ""))
        choose_html = ("<p>Our purifier combines RO with UV and UF stages, a mineral cartridge and a TDS controller, and has a storage tank. "
                       f"We install it, connect it to your water line and service it free while you rent. Our guide to {c.gl(p['ex'], 'why RO water is essential')} "
                       "explains what each stage removes.</p>")
        if level == "low":
            local_html = (f"<p>{line} So test before you decide: if {cn}’s water reaching you is treated supply with low TDS, you may not need RO; "
                          "if it’s from a borewell or a tanker, or the TDS is above 500 mg/L, RO is the right choice.</p>")
            faq_extra = [(f"Do I need an RO purifier in {city['name']}?",
                          "Not always. If your water is treated supply with TDS under 500 mg/L, you may not need RO. Borewell or tanker water, or TDS above 500 mg/L, needs RO.")]
        else:
            local_html = (f"<p>{line} Boiling doesn’t remove nitrate, fluoride or uranium; an RO membrane does. If your home in {cn} relies on a borewell, a tanker "
                          "or mixed supply, RO is the safe choice, and a lab test once a year tells you exactly what’s in your water.</p>")
            faq_extra = [(f"Do I need an RO purifier in {city['name']}?",
                          f"If your water comes from a borewell, a tanker or mixed supply, or its TDS is above 500 mg/L, yes. {city['state']}’s groundwater often has "
                          "nitrate, fluoride or salts that boiling can’t remove.")]
    elif p["slug"] == "geyser":
        choose_html = ("<p>Our wall-mount geyser heats water fast. We mount it on the wall, connect it to your water lines and check that it heats. "
                       f"Our guide to {c.gl(p['ex'], 'geyser electricity use')} shows what it adds to a power bill and how to keep that down.</p>")
        local_html = {
            "plains": choose([f"<p>From December to February, mornings in {cn} are cold and tank water is icy. A geyser rented in October covers the whole winter on our 6-month plan.</p>",
                              f"<p>Winter mornings in {cn} are cold enough that a bath without hot water is a real test. Rent in October and our 6-month plan runs to March.</p>",
                              f"<p>In {cn}, the geyser season runs through the cold months of December and January and either side of them. A geyser rented in October covers it all.</p>"], cs, "gy-cl"),
            "dry": f"<p>Winter nights in {cn} get cold even after warm days, and tank water stays chilly in the mornings. Rent in October and the 6-month plan covers the winter.</p>",
            "foothills": f"<p>Winters in {cn} are colder and longer than in Delhi, so a geyser earns its keep for months, and you may want it all year.</p>",
            "hills": "<p>In Shimla, hot water is a need for most of the year, not just in winter.</p>",
        }[cl]
        faq_extra = [("Is geyser installation included?", "Yes. We mount it, connect it to your water lines and check that it heats, free. You need an earthed power point nearby.")]
    elif p["slug"] == "gas-stove":
        best = {"g2": "With safety pipe and regulator", "g3": "With safety pipe and regulator: for family cooking"}
        if aud == "family" and "g3" in ks: order_ks = ["g3", "g2"]
        choose_html = {
            "students": choose(["<p>A 2 burner stove is enough for one or two people cooking simple meals. Pair it with a microwave for quick reheating.</p>", "<p>Two burners are enough for tea and simple meals for one or two people; add a microwave for reheating.</p>"], cs, "aud", "students"),
            "work": choose(["<p>Cooking for one or two, a 2 burner stove is plenty. Choose 3 burners if you cook full meals every day.</p>", "<p>Cooking for yourself, a 2 burner stove does the job. If you cook full meals every day, the 3 burner is worth the extra.</p>"], cs, "aud", "work"),
            "pilgrim": "<p>For a long stay, a 2 burner stove covers tea and simple meals. A guest house kitchen is better off with 3 burners.</p>",
            "family": choose(["<p>A family cooking dal, sabzi and rotis at the same time is better off with 3 burners.</p>", "<p>Three burners let you make dal, sabzi and rotis at the same time, which most families need.</p>"], cs, "aud", "family"),
        }[aud]
        local_html = (f"<p>Both stoves come with a safety pipe and regulator. You’ll need your own LPG connection from a gas distributor in {cn}. "
                      "If your building has piped gas (PNG), tell us before delivery, because LPG stoves need different burner jets for PNG. "
                      f"Our guide on {c.gl(p['ex'], 'how to save LPG gas')} helps a cylinder last longer.</p>")
        faq_extra = [("Is the LPG cylinder included?", "No. You need your own LPG connection from a gas distributor. The stove comes with a safety pipe and regulator.")]
    elif p["slug"] == "microwave":
        choose_html = {
            "students": choose(["<p>For students, a microwave turns a fridge of leftovers into quick meals and saves cooking every day.</p>", "<p>A microwave makes student life easier: reheat dinner, make poha or noodles, and skip lighting the stove for small meals.</p>"], cs, "aud", "students"),
            "work": choose(["<p>After a long day at work, a microwave reheats dinner in two minutes and defrosts what you cooked at the weekend.</p>", "<p>Batch-cook at the weekend and reheat on weekdays: that’s where a microwave earns its rent.</p>"], cs, "aud", "work"),
            "pilgrim": "<p>For a long stay, a microwave warms meals and milk without lighting the stove.</p>",
            "family": choose(["<p>In a family kitchen, a microwave handles reheating and defrosting while the stove does the cooking.</p>", "<p>In a family kitchen, the microwave is best for reheating and defrosting, which frees the stove for cooking.</p>"], cs, "aud", "family"),
        }[aud]
        local_html = (f"<p>Ours is for heating, reheating, defrosting and quick cooking. If you need a convection model for baking, ask us before you book. "
                      f"Read {c.gl(p['ex'], 'is microwave cooking safe?')} for how to reheat food safely.</p>")
        faq_extra = [("Can I bake in the microwave?", "Ours is for heating, reheating and quick cooking. If you need a convection model for baking, ask us before you book.")]
    elif p["slug"] == "air-cooler":
        choose_html = ("<p>Our portable cooler needs no installation: plug it in and fill the tank. Clean the tank every week, because dengue mosquitoes breed "
                       f"in standing water. Our guide to {c.gl(p['ex'], 'air cooler cleaning')} shows how.</p>")
        local_html = {
            "plains": choose([f"<p>A cooler works best in dry heat, which is what {cn} gets from April to June. In the humid monsoon it cools less, so use the fan mode on muggy days. "
                               "Rent it in April and the 6-month plan runs to September.</p>",
                              f"<p>{cn}’s dry heat from April to June is exactly what coolers are made for. Once the monsoon makes the air humid, switch to fan mode. "
                               "A cooler rented in April runs to September on our 6-month plan.</p>"], cs, "co-cl"),
            "dry": f"<p>{cn}’s dry summer heat is exactly where a cooler shines: it cools by evaporating water, and dry air takes up a lot of it.</p>",
            "foothills": f"<p>{cn}’s summers are milder than Delhi’s, but May and June can still be hot, and a cooler makes those weeks comfortable.</p>",
        }[cl]
        faq_extra = [("Does the cooler need installation?", "No. It’s portable: plug it in, fill the tank and switch it on.")]
    elif p["slug"] == "ceiling-fan":
        choose_html = ("<p>You get a set of two ceiling fans, installed free. A fan uses a fraction of the power of an AC: our guide to "
                       f"{c.gl(p['ex'], 'ceiling fan power consumption')} shows the numbers.</p>")
        local_html = {
            "plains": choose([f"<p>Fans run for most of {cn}’s year, from the first warm days in March to the end of the monsoon, so it’s worth getting them installed right.</p>",
                              f"<p>In {cn}, fans usually come on in March and stay on until the monsoon ends, which makes them some of the most-used things in the house.</p>"], cs, "fan-cl"),
            "dry": f"<p>In {cn}’s long summers, fans run for months, on their own or with a cooler.</p>",
            "foothills": f"<p>In {cn}, fans are most useful from April to September.</p>",
            "hills": "<p>In Shimla, fans are mostly needed for a few summer weeks, and in kitchens and rooms that get the sun.</p>",
        }[cl]
        faq_extra = [("Are both fans installed?", "Yes. You get two ceiling fans, both installed free on your ceiling hooks.")]

    first = c.R(order_ks[0])
    pl = p.get("plural", False)
    it, its, gives = ("them", "they’re", "they give") if pl else ("it", "it’s", "it gives")
    opts = ", ".join(E(c.name(k)) for k in order_ks)
    intro = choose([
        f"Rent {p['a']} in {cn} from <strong>{rs(lo)} a month</strong>, delivered and installed free, with free repairs for as long as you rent.",
        f"In {cn}, you can rent {p['a']} from <strong>{rs(lo)} a month</strong>. We deliver and install {it} free and fix {it} free if {gives} trouble.",
        f"Need {p['a']} in {cn}? Ours start at <strong>{rs(lo)} a month</strong>, with free delivery, installation and repairs.",
    ], cs, p["slug"], "intro")
    intro += " " + choose([
        f"You pay only after {its} installed and working.",
        f"There’s no prepayment: you pay once {its} installed.",
        "Nothing is paid upfront; you pay after installation.",
    ], cs, p["slug"], "pay")
    if zone == "near": intro += f" There’s no minimum order in {cn}."
    note = NOTE.get(cs, "")

    sections = [
        ("options", choose([f"{E(sent(p.get('sing', p['name'])))} options in {cn}", f"What you can rent in {cn}", f"Our {E(n)} range in {cn}"], cs, p["slug"], "h-opt"),
         blog.cards(c, order_ks, best, city=cs, where=city["name"]) + choose_html),
        ("local", choose([f"Renting {E(p['a'])} in {cn}", f"{E(sent(p.get('sing', p['name'])))} rental in {cn}: good to know", f"Why rent {E(p['a'])} in {cn}"], cs, p["slug"], "h-loc"),
         f"<p>{E(note)}</p>" + local_html + (blog.city_block(cs, pre) if cs == "haridwar" else "")),
        ("terms", f"Delivery and terms in {cn}",
         zone_terms(c, city, zone, lo, p["a"], p.get("plural", False)) + terms_list(n, p.get("plural", False), cs, p["slug"])
         + f"<p>For prices across sizes, renting versus buying and how it all works, see our guide to {c.gl(p['guide'], E(p['noun']) + ' rental')}.</p>"),
        ("more", f"More to rent in {cn}", more_in_city(c, city, p["slug"], pages, pre)),
    ]
    nl = near_links(c, city, p, live, pre, sent(p["name"]) + " on rent", has_page)
    if nl: sections.append(("nearby", f"{E(sent(p['name']))} on rent near {cn}", nl))
    faqs = [
        (f"How much does it cost to rent {p['a']} in {city['name']}?",
         f"From {rs(lo)} a month" + (f" ({', '.join(c.name(k) + ' ' + c.R(k) for k in order_ks)})" if len(order_ks) > 1 else "")
         + ". The deposit is two months’ rent and is refundable, and delivery, installation and repairs are free."),
        (f"Is there a minimum order in {city['name']}?",
         f"No. {city['name']} is in Delhi NCR, where there’s no minimum order." if zone == "near" else
         f"Yes, {rs(c.cfg['min_order'])} a month in rent, as everywhere outside Delhi NCR. Smaller orders can be sent as a special request."),
    ] + faq_extra + [
        choose([("What if a fan stops working?", "Message or call us. Repairs and maintenance are free for as long as you rent."),
                ("Who repairs the fans if they break down?", "We do, free, for as long as you rent. Message or call us and we arrange the repair."),
                ("What happens if a fan develops a fault?", "Tell us on WhatsApp or by phone and we fix it. Repairs and maintenance cost nothing extra while you rent.")]
               if p.get("plural") else
               [("What if it stops working?", "Message or call us. Repairs and maintenance are free for as long as you rent."),
                ("Who repairs it if it breaks down?", "We do, free, for as long as you rent. Message or call us and we arrange the repair."),
                ("What happens if it develops a fault?", "Tell us on WhatsApp or by phone and we fix it. Repairs and maintenance cost nothing extra while you rent.")],
               cs, p["slug"], "fq-rep"),
    ]
    return dict(intro=intro, sections=sections, faqs=faqs, lo=lo, ks=order_ks, opts=opts, first=first)

# ---------------------------------------------------------------------------------------------
# Combo pages
# ---------------------------------------------------------------------------------------------
def combo_body(c, city, cb, zone, live, pages, pre, has_page):
    cn, cs = E(city["name"]), city["slug"]
    aud, cl = who(city), climate(city)
    k_html, total = blog.kit(c, cb["rows"], cs)
    keys = [blog.pick(c, r[0]) for r in cb["rows"]]
    pieces = sum(q for (r, q), k in zip(cb["rows"], keys) if k)
    keys = [k for k in keys if k]
    mo = c.cfg["min_order"]
    swaps = []
    def delta(a, b, text):
        if c.has(a) and c.has(b):
            d = c.p(b) - c.p(a)
            if d: swaps.append(f"<li>{text}: {'+' if d > 0 else '−'}{rs(abs(d))} a month</li>")
    if cb["slug"] in ("bedroom-set", "1-bhk-furniture-package", "2-bhk-furniture-package", "3-bhk-furniture-package"):
        delta("db66", "dbs66", "A double bed with storage instead of without")
    if cb["slug"] == "1-bhk-furniture-package" and all(c.has(k) for k in ("sb63", "db66", "m63")):
        save = c.p("db66") + 2 * c.p("m63") - c.p("sb63") - c.p("m63")
        swaps.append(f"<li>A single bed and one mattress instead of the double bed and two mattresses: −{rs(save)} a month</li>")
    if cb["slug"] in ("1-bhk-furniture-package", "kitchen-appliances-combo"):
        delta("f1", "f2", "A double door fridge instead of a single door")
        delta("g2", "g3", "A 3 burner stove instead of 2 burners")
    if cb["slug"] in ("1-bhk-furniture-package", "2-bhk-furniture-package"):
        delta("wm1", "wm2", "A fully automatic washing machine instead of semi-automatic")
    if cb["slug"] == "kitchen-appliances-combo" and c.has("dt4"):
        swaps.append(f"<li>Add a dining table for 4: +{c.R('dt4')} a month</li>")
    if cb["slug"] in ("2-bhk-furniture-package", "3-bhk-furniture-package") and c.has("co") and climate(city) != "hills":
        swaps.append(f"<li>Add an air cooler for the summer: +{c.R('co')} a month</li>")
    if cb["slug"] in ("1-bhk-furniture-package", "2-bhk-furniture-package") and c.has("gy"):
        swaps.append(f"<li>Add a geyser for the winter: +{c.R('gy')} a month</li>")
    def add(k, text):
        if c.has(k) and k not in keys: swaps.append(f"<li>{text}: +{c.R(k)} a month</li>")
    if aud == "students":
        add("st2", "Add a study table with drawers"); add("ch1", "Add an ergonomic office chair")
    elif aud == "work":
        add("st2", "Add a study table with drawers, for working from home"); add("ch2", "Add an ergonomic revolving chair")
    elif aud == "pilgrim":
        if c.has("ch3"): swaps.append(f"<li>Add wooden chairs for visitors: +{c.R('ch3')} a month each</li>")
        if cb["slug"] != "kitchen-appliances-combo": add("sb63", "Add a single bed for an extra guest (mattress extra)")
    elif cb["slug"] in ("bedroom-set", "1-bhk-furniture-package", "kitchen-appliances-combo") and not any(k in keys for k in ("dt4", "dt6")):
        if cb["slug"] != "kitchen-appliances-combo": add("dt4", "Add a dining table for 4")
    else:
        add("st1", "Add a basic study table")

    suits = {
        "bedroom-set": {"students": "students who want a proper bed instead of a thin mattress on the floor, and flatmates sharing a room",
                        "work": "anyone who has just moved for a job and wants the bedroom sorted on day one",
                        "pilgrim": "long-stay visitors and guest houses furnishing a room",
                        "family": "couples, and families adding a bedroom or a guest room"},
        "1-bhk-furniture-package": {"students": "students and young professionals moving into their first flat",
                                    "work": "people who’ve moved for work and want a ready flat without buying anything",
                                    "pilgrim": "long-stay visitors setting up a small flat",
                                    "family": "couples and small families starting out"},
        "2-bhk-furniture-package": {"students": "students sharing a flat, with a bedroom each and a common kitchen",
                                    "work": "colleagues sharing a flat, or a couple who work from home",
                                    "pilgrim": "families on a long stay, and small guest houses",
                                    "family": "families of three or four"},
        "3-bhk-furniture-package": {"students": "groups of students sharing a big flat",
                                    "work": "families relocating for work, and companies setting up staff flats",
                                    "pilgrim": "guest houses and big families on a long stay",
                                    "family": "larger families who want the whole home set up at once"},
        "kitchen-appliances-combo": {"students": "students who cook for themselves and want clean drinking water",
                                     "work": "people living alone who cook a few times a week",
                                     "pilgrim": "long-stay visitors who want to cook their own food",
                                     "family": "families who already have furniture but need the kitchen sorted"},
    }[cb["slug"]][aud]
    intro = choose([
        f"Our {cb['short']} for {cn} brings together {pieces} pieces for <strong>{rs(total)} a month</strong>, delivered and set up free.",
        f"A typical {cb['short']} in {cn} costs <strong>{rs(total)} a month</strong> with Rentilla, with free delivery, installation and repairs.",
        f"Furnish with our {cb['short']} in {cn} for <strong>{rs(total)} a month</strong>: every item delivered, installed and repaired free.",
    ], cs, cb["slug"], "intro")
    intro += f" It suits {suits}. The deposit is two months’ rent ({rs(2 * total)}), refundable, and you pay only after installation."
    if "bhk" in cb["slug"]:
        intro += f" Every home is different, so we build packages to fit: they start from {c.package_from} a month."
    note = NOTE.get(cs, "")
    tip = choose({
        "students": ["Sharing with flatmates? One of you can book, and you split the monthly rent between you.",
                     "Need a study table and chair too? Add them from the list above; they’re among the cheapest items we rent.",
                     "Here for a degree, not forever? After the 6-month lock-in the rental runs month to month, so you can return everything after your last semester."],
        "work": ["On a posting of six months or so? Our 6-month lock-in matches it, and you can continue month to month if the posting is extended.",
                 "Not sure how long you’ll stay? After the 6-month lock-in the rental runs month to month, so you can return everything when you move on.",
                 "Working from home some days? Add a study table and an ergonomic chair to the order."],
        "pilgrim": ["Staying for a season? After the 6-month lock-in you can keep everything month to month for as long as your stay lasts.",
                    "Running a guest house? You can rent several sets on one order, and repairs stay free for as long as you rent."],
        "family": ["Renovating, or waiting for your own furniture? Renting bridges the gap: six months minimum, then month to month.",
                   "Not sure what you need yet? Start with the essentials and add items later; each item is priced separately.",
                   "Every item is delivered, installed and repaired free, so there’s nothing to assemble yourself."],
    }[aud], cs, cb["slug"], "tip")
    zone_html = zone_terms(c, city, zone)
    if zone == "far":
        zone_html += (f"<p>This combo comes to {rs(total)} a month, so it already covers the minimum order.</p>" if total >= mo else
                      f"<p>This combo comes to {rs(total)} a month, {rs(mo - total)} short of the minimum, so add an item or two, such as a washing machine or a bed.</p>")
    sections = [
        ("whats-in", choose([f"What’s in the {cb['short']}", f"The {cb['short']}, item by item", f"Inside our {cb['short']} for {cn}"], cs, cb["slug"], "h-in"),
         choose([f"<p>Photos and details of every item are on our <a href=\"{pre}rent/{cs}/\">{cn} page</a>; the rents below are today’s.</p>",
                 f"<p>Here’s everything in the {cb['short']}, with today’s monthly rent. See photos of each item on our <a href=\"{pre}rent/{cs}/\">{cn} page</a>.</p>",
                 f"<p>Each line below is a separate item you can keep, swap or drop. Photos are on our <a href=\"{pre}rent/{cs}/\">{cn} page</a>.</p>"],
                cs, cb["slug"], "kit-lead") + k_html),
        ("swap", "Swap or add items",
         ("<p>" + choose(["Change anything you like. Some ideas, with the difference in monthly rent:",
                          "Make it yours. A few options and what they do to the monthly rent:",
                          "Nothing here is fixed. Here’s what a few changes would cost or save each month:"], cs, cb["slug"], "swap-lead")
          + "</p><ul>" + "".join(swaps) + "</ul>" if swaps else
          "<p>Change anything you like: tell us what to add or leave out and we’ll adjust the price.</p>")),
        ("local", choose([f"Furnishing a home in {cn}", f"Setting up in {cn}", f"Who rents this in {cn}"], cs, cb["slug"], "h-loc"),
         f"<p>{E(note)}</p><p>{tip}</p>" + (blog.city_block(cs, pre) if cs == "haridwar" else "")),
        ("terms", f"Delivery and terms in {cn}", zone_html + terms_list("items", True, cs, cb["slug"])),
        ("more", f"More to rent in {cn}", more_in_city(c, city, cb["slug"], pages, pre)),
    ]
    nl = near_links(c, city, cb, live, pre, sent(cb["name"]), has_page)
    if nl: sections.append(("nearby", f"{E(sent(cb['name']))} near {cn}", nl))
    faqs = [
        (f"How much does a {cb['short']} cost in {city['name']}?",
         f"Our typical {cb['short']} costs {rs(total)} a month, with a refundable deposit of {rs(2 * total)}. Delivery, installation and repairs are free."),
        choose([("Can I change what’s in the package?", "Yes. Add, remove or swap any item, and the price changes by that item’s rent."),
                ("Can I customise the combo?", "Yes. Leave out what you already have, add what you need, and the monthly rent changes item by item."),
                ("Do I have to take every item?", "No. Drop anything you don’t need or add more; you pay only for what you rent.")], cs, cb["slug"], "fq-chg"),
        (f"Is there a minimum order in {city['name']}?",
         f"No. {city['name']} is in Delhi NCR, where there’s no minimum order." if zone == "near" else
         f"Yes, {rs(mo)} a month in rent, as everywhere outside Delhi NCR."),
        choose([("How long do I have to rent for?", "Six months is the minimum. After that you can keep everything month to month for as long as you like, or return it."),
                ("What is the minimum rental period?", "Six months. Then continue month to month, or return some or all of the items."),
                ("Is there a lock-in?", "Yes, six months. After that the rental runs month to month until you return the items.")], cs, cb["slug"], "fq-lock"),
    ]
    return dict(intro=intro, sections=sections, faqs=faqs, total=total, keys=keys)

# ---------------------------------------------------------------------------------------------
# Rendering
# ---------------------------------------------------------------------------------------------
def render(kind, spec, city, c, cfg, items, live, pages, zone, css, font_preload, track_js, wa_svg, has_page):
    D = cfg["domain"]; pre = "../../../"
    cs, cn = city["slug"], city["name"]
    url = f"{D}/{url_of(city, spec)}"
    if kind == "p":
        b = product_body(c, city, spec, zone, live, pages, pre, has_page)
        lo = b["lo"]
        title = pick_title([f"{spec['name']} on Rent in {cn} from {rs(lo)}/month | Rentilla", f"{spec['name']} on Rent in {cn} from {rs(lo)} | Rentilla",
                            f"{spec['name']} on Rent in {cn} | Rentilla", f"{spec['name']} on Rent in {cn}"])
        h1 = f"{sent(spec['name'])} on rent in {cn}"
        its = "they’re" if spec.get("plural") else "it’s"
        desc = pick_desc([
            f"Rent {spec['a']} in {cn} from {rs(lo)}/month. Free delivery, installation and repairs, refundable deposit, pay after {its} installed. No minimum order."
            if zone == "near" else
            f"Rent {spec['a']} in {cn} from {rs(lo)}/month: free delivery, installation and repairs, a refundable deposit and nothing to pay until {its} installed.",
            f"{spec['name']} on rent in {cn} from {rs(lo)}/month with free delivery, installation and repairs. Pay after installation.",
            f"Rent {spec['a']} in {cn} from {rs(lo)} a month, with free delivery, installation and repairs.",
        ])
        crumb_name = f"{sent(spec['name'])} on rent"
        cta_h = choose([f"Book {spec['a']} in {cn}", f"Ready to rent {spec['a']} in {cn}?", f"Get {spec['a']} delivered in {cn}"], cs, spec["slug"], "cta")
        book = c.order_in(cs, *b["ks"][:1])
        wa = c.wa(f"Hi Rentilla, I want to rent {spec['a']} in {cn}.")
        offer = {"@type": "AggregateOffer", "priceCurrency": "INR", "lowPrice": lo, "highPrice": max(c.p(k) for k in b["ks"]), "offerCount": len(b["ks"])}
        service = f"{spec['name']} rental"
    else:
        b = combo_body(c, city, spec, zone, live, pages, pre, has_page)
        total = b["total"]
        title = pick_title([f"{spec['name']} on Rent in {cn} | Rentilla", f"{spec['name']} on Rent in {cn}", f"{spec['name']} in {cn} | Rentilla"])
        h1 = f"{sent(spec['name'])} on rent in {cn}"
        desc = pick_desc([
            f"Rent a {spec['short']} in {cn} for {rs(total)}/month: every item delivered, installed and repaired free. Change any item. Pay after installation.",
            f"{spec['name']} on rent in {cn} for {rs(total)}/month. Free delivery, installation and repairs; swap any item; pay after installation.",
            f"Rent a {spec['short']} in {cn} for {rs(total)} a month, with free delivery, installation and repairs.",
        ])
        crumb_name = sent(spec["name"])
        cta_h = choose([f"Book your {spec['short']} in {cn}", f"Set up your home in {cn}", f"Ready to move in, {cn}?"], cs, spec["slug"], "cta")
        book = c.order_in(cs, *b["keys"])
        wa = c.wa(f"Hi Rentilla, I want a {spec['short']} in {cn}.")
        offer = {"@type": "Offer", "priceCurrency": "INR", "price": total,
                 "priceSpecification": {"@type": "UnitPriceSpecification", "price": total, "priceCurrency": "INR", "unitText": "MONTH"}}
        service = f"{spec['name']} rental"
    secs = "".join(f'<h2 id="{sid}">{h}</h2>\n{content}\n' for sid, h, content in b["sections"])
    toc = "".join(f'<li><a href="#{sid}">{_plain(h)}</a></li>' for sid, h, _ in b["sections"]) + '<li><a href="#faq">FAQs</a></li>'
    faqs = "".join(f"<h3>{E(q)}</h3><p>{E(a)}</p>" for q, a in b["faqs"])
    cta = (f'<div class="cta"><h2>{E(cta_h)}</h2><p>Book online or on WhatsApp. No prepayment: you pay after installation.</p>'
           f'<div class="row"><a class="btn amber" href="{book}">Book now</a>'
           f'<a class="btn line" href="{wa}">Chat on WhatsApp</a></div></div>')
    content = (f'<article class="post"><div class="answer"><p>{b["intro"]}</p></div>'
               f'<p class="lead-note">Prices are live from our catalogue and updated every day.</p>'
               f'<nav class="toc" aria-label="On this page"><b>On this page</b><ol>{toc}</ol></nav>'
               f'{secs}<h2 id="faq">{E(h1)}: FAQs</h2><div class="faqs">{faqs}</div>{cta}</article>')
    hero = (f'<div class="crumb"><a href="{pre}">Home</a> / <a href="{pre}rent/{cs}/">Rent in {E(cn)}</a> / {E(crumb_name)}</div>'
            f'<h1 style="font-size:clamp(32px,4.6vw,52px)">{E(h1)}</h1>'
            f'<p class="byline"><span>{E(cn)}, {E(city["state"])}</span><span>{"Delhi NCR · no minimum order" if zone == "near" else "Minimum order " + rs(cfg["min_order"]) + "/month"}</span></p>')
    ld = [
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": D + "/"},
            {"@type": "ListItem", "position": 2, "name": f"Rent in {cn}", "item": f"{D}/rent/{cs}/"},
            {"@type": "ListItem", "position": 3, "name": crumb_name, "item": url}]},
        {"@context": "https://schema.org", "@type": "Service", "@id": url + "#service", "name": f"{h1}", "serviceType": service,
         "url": url, "provider": {"@id": D + "/#business"},
         "areaServed": {"@type": "City", "name": cn, "containedInPlace": {"@type": "State", "name": city["state"]}}, "offers": offer},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in b["faqs"]]},
    ]
    og_img, og_alt = f"{D}/img/og.jpg", "Rentilla: furniture and appliances on rent"
    return blog._shell(cfg, pre, title, desc, url, og_img, og_alt, "", ld, content, hero, css + CSS, font_preload, track_js, wa_svg,
                       blog.footer_nav(pre, items), og_type="website")

def _plain(h):
    import re
    return re.sub(r"<[^>]+>", "", h)

def write_all(out, cfg, items, static_items, cities, css, font_preload, track_js, wa_svg, img, zone_of, indexed):
    """Write the live cities' pages. Returns sitemap entries [(url, lastmod)]."""
    D = cfg["domain"]
    live = live_cities(cities, indexed)
    went_live = {c["slug"]: d.isoformat() for c, _, d in schedule(cities, indexed)}   # stable lastmod: the day a city's pages went live
    pageset = {x["slug"]: {s["slug"] for _, s in pages_for(x, items)} for x in live}
    has_page = lambda cs, ps: ps in pageset.get(cs, ())
    urls = []
    for city in live:
        c = blog.Ctx(items, static_items, cfg, cities, "../../../", img)
        pages = pages_for(city, items)
        for kind, spec in pages:
            d = f"{out}/{url_of(city, spec)}"; os.makedirs(d, exist_ok=True)
            open(f"{d}/index.html", "w").write(render(kind, spec, city, c, cfg, items, live, pages, zone_of(city), css, font_preload, track_js, wa_svg, has_page))
            urls.append((f"{D}/{url_of(city, spec)}", went_live[city["slug"]]))
    return urls

# ---------------------------------------------------------------------------------------------
# Links into these pages from the rest of the site
# ---------------------------------------------------------------------------------------------
def city_section(city, items, cities, pre, indexed=None):
    """For a city page (/rent/<city>/): its item and combo pages, once its batch is live."""
    if city["slug"] not in {c["slug"] for c in live_cities(cities, indexed)}: return ""
    pages = pages_for(city, items)
    keys = {i["key"] for i in items}
    cn, cs = E(city["name"]), city["slug"]
    prod = [f'<li><a href="{pre}rent/{cs}/{s["slug"]}/">{E(sent(s["name"]))} on rent in {cn}</a></li>' for k, s in pages if k == "p"]
    if cs == "delhi":
        prod = [f'<li><a href="{pre}blog/{p["guide"]}/">{E(sent(p["name"]))} on rent in Delhi</a></li>' for p in PRODUCTS if any(x in keys for x in p["keys"])]
    comb = [f'<li><a href="{pre}rent/{cs}/{s["slug"]}/">{E(sent(s["name"]))} in {cn}</a></li>' for k, s in pages if k == "c"]
    import cityadvice, cityfurniture
    return (f'<div class="cpages"><h3 class="cgh">Appliances on rent in {cn}</h3><ul class="chips">{"".join(prod)}</ul>'
            f'<h3 class="cgh">Home packages and combos in {cn}</h3><ul class="chips">{"".join(comb)}</ul>'
            f'{cityfurniture.hub_list(city, items, pre)}{cityadvice.hub_list(city, pre)}{__import__("cityguides").hub_links(city, pre)}</div>')

def guide_section(guide_slug, items, cities, pre, indexed=None):
    """For an "<appliance> on rent in Delhi" guide: the same appliance in every live city."""
    p = next((x for x in PRODUCTS if x["guide"] == guide_slug), None)
    if not p: return ""
    links = []
    for city in live_cities(cities, indexed):
        if city["slug"] == "delhi": continue
        if any(k == "p" and s["slug"] == p["slug"] for k, s in pages_for(city, items)):
            links.append(f'<li><a href="{pre}rent/{city["slug"]}/{p["slug"]}/">{E(city["name"])}</a></li>')
    if not links: return ""
    return (f'<h2 id="by-city">{E(sent(p["name"]))} on rent in your city</h2><p>Prices, delivery terms and local tips for renting {p["a"]} where you live:</p>'
            f'<ul class="chips">{"".join(links)}</ul>')
