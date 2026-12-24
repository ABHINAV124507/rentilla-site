"""Rentilla blog: one renting guide for every appliance in the catalogue.

build.py calls write_all() after the live catalogue is loaded, so the prices, names and photos in
every guide follow the products edited in /admin/products/ (the nightly rebuild keeps them in step).
A guide is published only while its main product is in the catalogue.

SEO, following the Ahrefs on-page checklist and blog SEO guide:
  * one target keyword per guide, used as the short URL slug (no dates), matched to search intent
    (the results for "<appliance> on rent in Delhi" are rental guides and listings: prices first);
  * a short title tag that is also the H1, a meta description built on the snippets that rank;
  * the answer in the first paragraph (featured-snippet friendly), descriptive subheadings,
    a table of contents, short paragraphs, lists and tables;
  * information gain: our own terms, real stock photos and first-hand installation advice;
  * experience shown: author box, byline, visible "updated" date;
  * internal links out (catalogue, order page, city pages, related guides) and in (nav, footer and
    catalogue sections on every page), credible external sources (BIS, BEE, PMUY, Delhi government);
  * BlogPosting, BreadcrumbList and FAQPage structured data, Open Graph and Twitter cards;
  * canonical URLs, sitemap entries (with real last-modified dates) and an RSS feed;
  * fast pages: static HTML, inline CSS, self-hosted fonts, WebP images with width and height.
"""
import datetime, html, json, os, re
import paybadge

E = html.escape

PUBLISHED = "2026-12-03"

# ---------------------------------------------------------------------------------------------
# Helpers the guides use
# ---------------------------------------------------------------------------------------------
class Ctx:
    """Everything a guide needs: live prices and links, relative to the guide's folder."""
    def __init__(self, items, static_items, cfg, cities, pre, img):
        self.live = {i["key"]: i for i in items}
        self.static = {i["key"]: i for i in static_items}
        self.cfg, self.cities, self.pre, self._img = cfg, cities, pre, img

    def has(self, k): return k in self.live
    def item(self, k): return self.live.get(k) or self.static[k]
    def p(self, k): return self.item(k)["price"]
    def name(self, k): return self.item(k)["name"]
    def R(self, k): return rs(self.p(k))
    def D(self, k): return rs(2 * self.p(k))
    def S6(self, k): return rs(6 * self.p(k))
    def img(self, k): return self._img(self.item(k), self.pre)
    def litres(self, k):
        m = re.search(r"(\d{2,3})\s*L\b", " ".join(self.item(k).get("bullets", [])))
        return int(m.group(1)) if m else None
    def kg(self, k):
        m = re.search(r"(\d+(?:\.\d)?)\s*kg\b", " ".join(self.item(k).get("bullets", [])), re.I)
        return m.group(1) if m else None
    # links
    def order(self, *ks): return f"{self.pre}order/?items={','.join(ks)}"
    def order_in(self, city, *ks):
        """The order page with the city already chosen (and items in the plan, if any)."""
        return f"{self.pre}order/?city={city}" + (f"&amp;items={','.join(ks)}" if ks else "")
    def at(self, k): return f"{self.pre}#item-{k}"
    def at_in(self, city, k): return f"{self.pre}rent/{city}/#item-{k}"
    def guide(self, slug): return f"{self.pre}blog/{slug}/"
    def gl(self, slug, text):
        """A link to another guide, only while that guide is published (its product is in the catalogue)."""
        if not hasattr(self, "_pub"):
            self._pub = {g["slug"] for g in published(list(self.live.values()))}
        return f'<a href="{self.guide(slug)}">{text}</a>' if slug in self._pub else text
    def city(self, slug): return f"{self.pre}rent/{slug}/"
    def wa(self, text): return f"https://wa.me/{self.cfg['whatsapp']}?text=" + _q(text)
    @property
    def min_order(self): return rs(self.cfg["min_order"])
    @property
    def package_from(self): return rs(self.cfg.get("package_from", 2500))

def rs(n): return f"₹{n:,}"
def _q(s):
    from urllib.parse import quote
    return quote(s, safe="")

def ext(url, text):
    """A link to a credible outside source."""
    return f'<a href="{url}" target="_blank" rel="noopener">{text}</a>'

SRC = {
    "bis": "https://www.bis.gov.in/other/DrinWatIS10500.pdf",
    "bee": "https://beeindia.gov.in/en/node/39650",
    "wm_bee": "https://powermin.gov.in/en/content/rulesregulations-under-energy-conservation-act-2001",
    "fan_bee": "https://www.deccanherald.com/amp/story/business%2Fceiling-fans-to-get-costlier-as-bees-revised-norms-mandate-star-labelling-1178996.html",
    "lpg": "https://pmuy.gov.in/docs/Consumer_Guidance.pdf",
    "dengue": "https://edudel.nic.in/upload/upload_2025_26/22_27_dt_15042025.pdf",
}

def cards(c, keys, best=None, city=None, where=""):
    """Price cards: photo, name, monthly rent, deposit and a booking link (for a city, the city is preselected)."""
    best = best or {}
    out = []
    for k in keys:
        if not c.has(k): continue
        i = c.item(k)
        href = c.order_in(city, k) if city else c.order(k)
        out.append(
            f'<div class="pc"><img src="{c.img(k)}" alt="{E(i["name"])} on rent{" in " + E(where) if where else ""}" width="300" height="225" loading="lazy" decoding="async">'
            f'<h3>{E(i["name"])}</h3>'
            + (f'<p class="pcb">{E(best[k])}</p>' if k in best else "")
            + f'<p class="pcp"><b>{c.R(k)}</b> / month</p><p class="pcd">Refundable deposit {c.D(k)} · 6-month lock-in</p>'
            f'<a class="btn" href="{href}">Book this</a></div>')
    return f'<div class="pcards">{"".join(out)}</div>'

def pick(c, k):
    """A key, or the first of several alternatives (a tuple), that is in the live catalogue; None if none is."""
    return next((x for x in (k if isinstance(k, tuple) else (k,)) if c.has(x)), None)

def kit(c, rows, city):
    """A sample set-up: each item (linked to its card on the city page), quantity and monthly rent, with the total.
    Items that aren't in the live catalogue are left out. Returns (html, total)."""
    lines, total = [], 0
    for k, q in rows:
        k = pick(c, k)
        if not k: continue
        p = c.p(k) * q
        total += p
        lines.append([f'<a href="{c.at_in(city, k)}">{E(c.name(k))}</a>', str(q), rs(p)])
    lines.append(["Total", "", f"<b>{rs(total)}</b> a month"])
    return table(["Item", "Qty", "Monthly rent"], lines), total

def table(head, rows):
    th = "".join(f"<th scope=\"col\">{h}</th>" for h in head)
    tr = "".join("<tr>" + "".join((f"<th scope=\"row\">{r[0]}</th>" if j == 0 else f"<td>{x}</td>") for j, x in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="tbl"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'

def included(c, thing, setup):
    return f"""<ul>
<li><b>Free delivery</b> to your door, anywhere in our delivery area.</li>
<li><b>Free installation:</b> {setup}</li>
<li><b>Free repairs and maintenance</b> for as long as you rent. If the {thing} gives trouble, we fix it.</li>
<li><b>No prepayment:</b> you pay only after the {thing} is delivered, inspected and working in your home.</li>
<li><b>A refundable deposit</b> of two months’ rent, and nothing else. No hidden charges.</li></ul>"""

def how(c, k, thing):
    return f"""<ol>
<li><b>Check your pincode</b> on our <a href="{c.pre}#pinf">home page</a>, or just message us on WhatsApp.</li>
<li><b>Book</b> the {thing} <a href="{c.order(k)}">online</a> or on WhatsApp. You don’t pay anything to book.</li>
<li><b>Complete KYC:</b> share a photo ID and address proof before delivery.</li>
<li><b>We deliver and install it free,</b> and check that it works.</li>
<li><b>Pay the first month’s rent and the refundable deposit</b> only once it’s installed and working.</li>
<li><b>Pay rent monthly.</b> We email a reminder before each due date. After six months, keep the {thing} month to month or return it.</li></ol>"""

def areas(c, thing):
    near = [x for x in sorted(c.cities, key=lambda x: x["km"]) if x["km"] <= c.cfg["near_km"]]
    pick = [x for x in near if x["slug"] in ("delhi", "noida", "gurugram", "ghaziabad", "faridabad", "greater-noida")] or near[:6]
    links = ", ".join(f'<a href="{c.city(x["slug"])}">{E(x["name"])}</a>' for x in pick[:-1]) + f' and <a href="{c.city(pick[-1]["slug"])}">{E(pick[-1]["name"])}</a>'
    # college towns with their own local pages (citylocal.py), in order of distance from Delhi
    tw = [x for s in ("rohtak", "meerut", "aligarh", "mathura", "dehradun") for x in c.cities if x["slug"] == s]
    towns = ("including college towns like " + ", ".join(f'<a href="{c.city(x["slug"])}">{E(x["name"])}</a>' for x in tw[:-1])
             + f' and <a href="{c.city(tw[-1]["slug"])}">{E(tw[-1]["name"])}</a>') if len(tw) > 1 else "from Agra and Jaipur to Dehradun and Chandigarh"
    return (f"<p>We deliver {thing}s across Delhi NCR with no minimum order, including {links}. "
            f"We also deliver to <a href=\"{c.pre}#cities\">{len(c.cities)} cities</a> up to about {c.cfg['radius_km']} km from Delhi, "
            f"{towns}. Outside Delhi NCR the minimum order is {c.min_order} a month in rent; "
            f"smaller orders can be sent as a special request.</p>")

def min_faq(c, thing):
    return (f"Do you deliver {thing}s outside Delhi?",
            f"Yes. We deliver across Delhi NCR with no minimum order, and to cities up to about {c.cfg['radius_km']} km from Delhi, "
            f"where the minimum order is {c.min_order} a month in rent.")

DEPOSIT_FAQ = ("Is the security deposit refundable?",
               "Yes. The deposit is two months’ rent. It is refunded when the item comes back in good condition, after adjusting any unpaid rent or damage beyond normal wear.")
LOCKIN_FAQ = lambda thing: (f"What is the minimum rental period for a {thing}?",
                            f"Six months. After that you can keep the {thing} month to month for as long as you like, or return it.")

# ---------------------------------------------------------------------------------------------
# The guides
# ---------------------------------------------------------------------------------------------
def g_fridge(c):
    l = c.litres("f1")
    cap = f" (about {l} litres)" if l else ""
    diff = rs(c.p("f2") - c.p("f1"))
    photos = ""
    if c.has("f1") and c.has("f2"):
        pr = c.pre
        photos = (f'<figure class="duo"><img src="{pr}img/real/t/lg-single-door-fridge-wine.webp" alt="LG single door refrigerator from Rentilla’s rental stock" width="640" height="480" loading="lazy" decoding="async">'
                  f'<img src="{pr}img/real/t/lg-double-door-fridge.webp" alt="LG double door refrigerator from Rentilla’s rental stock" width="640" height="480" loading="lazy" decoding="async">'
                  f'<figcaption>Actual photos from our stock: a single door fridge (left) and a double door fridge.</figcaption></figure>')
    return dict(
        answer=(f"A fridge on rent in Delhi costs <strong>{c.R('f1')} a month for a single door</strong>{cap} and "
                f"<strong>{c.R('f2')} a month for a double door</strong> with a separate freezer, at Rentilla. Delivery, installation and repairs are free, "
                f"the deposit is two months’ rent and refundable, and you pay only after the fridge is installed and cooling."),
        sections=[
            ("prices", "Fridge rental prices in Delhi",
             cards(c, ["f1", "f2"], {"f1": "Best for 1–2 people", "f2": "Best for families of 3 or more"})
             + "<p>Both are on our one monthly plan: a 6-month lock-in, then month to month for as long as you like. "
               "There are no term plans to compare and no hidden charges.</p>"),
            ("single-or-double", "Single door or double door: which fridge should you rent?",
             "<p>Choose by how many people eat at home and how much you freeze.</p>"
             + table(["", "Single door", "Double door"], [
                 ["Best for", "1–2 people, students, a first flat", "Families of 3 or more, people who cook every day"],
                 ["Freezer", "Small ice compartment inside the fridge", "Separate freezer section"],
                 ["Defrosting", "Usually direct-cool: defrost by hand when ice builds up", "Usually frost-free: no manual defrosting"],
                 ["Monthly rent", c.R("f1"), c.R("f2")],
                 ["Refundable deposit", c.D("f1"), c.D("f2")]])
             + f"<p>If you mostly keep milk, vegetables and leftovers, a single door is enough. If you store frozen food, shop for the week, "
               f"or have a family at home, the double door’s separate freezer and extra shelves are worth the extra {diff} a month.</p>"
             + photos
             + f"<p>We stock fridges from brands such as LG, Samsung and Whirlpool; the exact model depends on what’s available when you book. "
               f"Frost-free fridges sold in India must carry a {ext(SRC['bee'], 'BEE star label')}, so you can see how energy-efficient yours is.</p>"),
            ("included", "What’s included when you rent a fridge",
             included(c, "fridge", "we place the fridge where you want it, level it and switch it on.")),
            ("rent-vs-buy", "Renting vs buying a fridge",
             f"<p>Renting a single door fridge for six months costs {c.S6('f1')} in rent, plus a refundable deposit of {c.D('f1')}. "
             f"For a double door it’s {c.S6('f2')} in rent and a {c.D('f2')} deposit.</p>"
             "<p>Buying makes sense if you will live in the same home for years and want to pick the exact model. Renting makes more sense when:</p>"
             "<ul><li>you’re in Delhi for a job, a course or a project, and may move;</li>"
             "<li>you’d rather not spend a large amount upfront;</li>"
             "<li>you don’t want to pay for repairs, or find a way to move a fridge when you leave. You just return it.</li></ul>"),
            ("how-it-works", "How renting a fridge works", how(c, "f1", "fridge")),
            ("tips", "Tips for your rented fridge",
             "<ul><li>Leave a few inches of space behind and beside the fridge so it can release heat.</li>"
             "<li>Let hot food cool before you put it in.</li>"
             "<li>Defrost a single door (direct-cool) fridge when the ice in the freezer gets thick: switch it off, empty it and let the ice melt. A thick layer of ice makes it work harder.</li>"
             "<li>If the voltage in your building drops often, tell us when you book and we’ll tell you whether you need a stabilizer.</li>"
             f"<li>If it stops cooling or makes an unusual noise, <a href=\"{c.wa('Hi Rentilla, my rented fridge needs a check.')}\">message us on WhatsApp</a>. Repairs are free while you rent.</li></ul>"),
            ("areas", "Where we deliver fridges", areas(c, "fridge")),
        ],
        faqs=[
            ("How much does it cost to rent a fridge in Delhi?",
             f"At Rentilla a single door fridge costs {c.R('f1')} a month and a double door {c.R('f2')} a month, with free delivery, installation and repairs. The deposit is two months’ rent and is refundable."),
            LOCKIN_FAQ("fridge"), DEPOSIT_FAQ,
            ("What happens if the rented fridge stops working?", "Tell us on WhatsApp or by phone. Repairs and maintenance are free for as long as you rent."),
            min_faq(c, "fridge"),
        ])

def g_washing(c):
    kg = c.kg("wm1")
    diff = rs(c.p("wm2") - c.p("wm1"))
    return dict(
        answer=(f"A washing machine on rent in Delhi costs <strong>{c.R('wm1')} a month for a semi-automatic</strong> and "
                f"<strong>{c.R('wm2')} a month for a fully automatic</strong> at Rentilla. We deliver and install it free, repairs are free while you rent, "
                f"and you pay only after it’s installed and running. The deposit is two months’ rent, refundable."),
        sections=[
            ("prices", "Washing machine rental prices in Delhi",
             cards(c, ["wm1", "wm2"], {"wm1": "Best for students, PGs and small homes", "wm2": "Best for busy professionals and families"})
             + "<p>Both are on one monthly plan with a 6-month lock-in, then month to month. No term plans, no hidden charges.</p>"),
            ("semi-or-fully", "Semi-automatic or fully automatic: which should you rent?",
             table(["", "Semi-automatic", "Fully automatic"], [
                 ["How it works", "Two tubs: wash in one, then move the clothes to the other to spin", "One drum washes, rinses and spins on its own"],
                 ["Water", "Fill it with a hose or a bucket; no fixed tap needed", "Needs a tap nearby with steady water pressure, and a drain"],
                 ["Your effort", "Stay close by to switch tubs", "Load it, press start, walk away"],
                 ["Best for", "Students, PGs, homes without a tap where the machine will stand", "Working people and families who want to save time"],
                 ["Monthly rent", c.R("wm1"), c.R("wm2")]])
             + f"<p>If the spot where the machine will stand has a tap with steady pressure, the fully automatic is worth the extra {diff} a month: "
               "you load it and come back to washed, spun clothes. If it doesn’t, or you want the lowest rent, a semi-automatic does the job well.</p>"
             + (f"<p>Our semi-automatic holds {kg} kg, which suits everyday loads for one to three people.</p>" if kg else "")),
            ("before-installation", "What you need before installation",
             "<ul><li>A power socket with proper earthing near where the machine will stand.</li>"
             "<li>For a fully automatic: a tap within reach of the inlet hose, with a threaded outlet, and a floor drain or outlet for the drain hose.</li>"
             "<li>A level, dry spot. A bathroom corner or a covered balcony works; avoid places where rain can reach the machine.</li></ul>"
             f"<p>Not sure your tap will fit? <a href=\"{c.wa('Hi Rentilla, here is a photo of the tap for my washing machine.')}\">Send us a photo on WhatsApp</a> before delivery and we’ll tell you.</p>"),
            ("included", "What’s included when you rent a washing machine",
             included(c, "washing machine", "we connect the water and drain hoses, level the machine and run a test cycle.")),
            ("rent-vs-buy", "Renting vs buying a washing machine",
             f"<p>Six months of a semi-automatic costs {c.S6('wm1')} in rent, and a fully automatic {c.S6('wm2')}, plus a refundable deposit of two months’ rent. "
             "Repairs and service visits are included, which matters with an appliance full of moving parts.</p>"
             "<p>If you buy instead, check the star label: the government made BEE star labels "
             f"{ext(SRC['wm_bee'], 'mandatory for washing machines')} in a notification issued in October 2023, and more stars mean lower running costs. "
             "Buying is the better deal only if you’ll stay put for several years.</p>"),
            ("how-it-works", "How renting a washing machine works", how(c, "wm1", "washing machine")),
            ("tips", "Tips for your rented washing machine",
             "<ul><li>Don’t pack the drum full; clothes need room to move to get clean.</li>"
             "<li>Use detergent made for your machine: top-load or front-load.</li>"
             "<li>Clean the lint filter every few washes.</li>"
             "<li>Keep the drain hose free of kinks and the inlet tap fully open while it runs.</li>"
             "<li>If it leaks, won’t drain or won’t spin, stop it and message us. Repairs are free while you rent.</li></ul>"),
            ("areas", "Where we deliver washing machines", areas(c, "washing machine")),
        ],
        faqs=[
            ("How much does a washing machine on rent cost in Delhi?",
             f"At Rentilla a semi-automatic costs {c.R('wm1')} a month and a fully automatic {c.R('wm2')} a month, with free delivery, installation and repairs."),
            ("Do I need a water tap for a fully automatic washing machine?",
             "Yes. A fully automatic fills itself through an inlet hose, so it needs a tap nearby with steady water pressure, plus a drain. A semi-automatic can be filled with a hose or a bucket."),
            ("Which is better on rent, semi-automatic or fully automatic?",
             "A fully automatic saves time if you have a tap where the machine will stand. A semi-automatic costs less and works anywhere, but you move clothes between tubs yourself."),
            ("Who pays if the washing machine breaks down?", "We do. Repairs and maintenance are free for as long as you rent."),
            LOCKIN_FAQ("washing machine"),
        ])

def g_ro(c):
    yr = rs(12 * c.p("ro"))
    photo = (f'<figure class="lead small"><img src="{c.pre}img/real/t/ro-uv-water-purifier.webp" alt="RO plus UV water purifier from Rentilla’s rental stock, sealed before delivery" '
             f'width="640" height="480" loading="lazy" decoding="async"><figcaption>Actual photo from our stock: an RO + UV purifier, sealed before delivery.</figcaption></figure>')
    return dict(
        answer=(f"An RO water purifier on rent in Delhi costs <strong>{c.R('ro')} a month</strong> at Rentilla, with free installation and free servicing and repairs "
                f"for as long as you rent. There’s no prepayment: you pay after it’s installed and giving clean water. The deposit is two months’ rent ({c.D('ro')}), refundable."),
        sections=[
            ("price", "RO water purifier rental price",
             cards(c, ["ro"], {"ro": "Multi-stage RO with a storage tank"})
             + f"<p>That’s {yr} a year, with service visits and repairs included. One monthly plan, a 6-month lock-in, then month to month.</p>"),
            ("do-you-need-ro", "Do you need an RO purifier in Delhi?",
             "<p>It depends on the TDS (total dissolved solids) in the water at your tap. India’s drinking water standard, "
             f"{ext(SRC['bis'], 'IS 10500')}, sets an acceptable limit of 500 mg/L for TDS, and allows up to 2,000 mg/L only where no other source is available.</p>"
             "<p>Water from borewells and tankers in many parts of Delhi NCR has high TDS, which is why RO purifiers are so common here. Treated piped water is often lower. "
             f"A TDS meter tells you in seconds; if you’re not sure, ask us when you book. For what’s in Delhi’s groundwater and what boiling can’t remove, read "
             f"{c.gl('why-ro-water-is-essential', 'why RO water is essential')}.</p>"),
            ("ro-or-uv", "RO, UV or both?",
             "<p>RO pushes water through a very fine membrane that removes dissolved salts and many other impurities. UV uses light to kill bacteria and viruses, "
             "but it does not lower TDS. Our purifier is a multi-stage RO with a storage tank, so purified water is ready when you need it.</p>" + photo),
            ("included", "What’s included when you rent an RO purifier",
             included(c, "purifier", "we mount it, connect it to your water line and set up the drain line for the waste (reject) water.")),
            ("rent-vs-buy", "Renting vs buying an RO purifier",
             f"<p>Renting costs {c.S6('ro')} for the first six months, plus a refundable deposit of {c.D('ro')}. When you buy a purifier you pay the full price upfront, "
             "and service visits and repairs cost extra once the warranty ends. Renting covers servicing and repairs in one monthly amount.</p>"
             "<p>Buying is worth it if you own your home and will stay for many years. If you rent your flat or may move, renting the purifier means nothing to uninstall, carry or sell later.</p>"),
            ("how-it-works", "How renting an RO purifier works", how(c, "ro", "purifier")),
            ("tips", "Tips for your rented RO purifier",
             "<ul><li>Reuse the reject water for mopping, flushing or watering plants instead of letting it run down the drain.</li>"
             "<li>Keep the purifier out of direct sunlight.</li>"
             "<li>If the water flow slows down or the taste changes, message us. It usually means the purifier needs a service, which is free while you rent.</li></ul>"),
            ("areas", "Where we deliver RO purifiers", areas(c, "RO purifier")),
        ],
        faqs=[
            ("How much does an RO water purifier on rent cost in Delhi?",
             f"At Rentilla it’s {c.R('ro')} a month, with free installation, servicing and repairs. The deposit is two months’ rent and is refundable."),
            ("What TDS level is acceptable for drinking water?",
             "India’s drinking water standard, IS 10500, sets 500 mg/L as the acceptable limit for TDS, and permits up to 2,000 mg/L only when no other source is available."),
            ("Is servicing included when I rent an RO purifier?", "Yes. Servicing, repairs and maintenance are free for as long as you rent."),
            LOCKIN_FAQ("purifier"), DEPOSIT_FAQ,
        ])

def g_geyser(c):
    return dict(
        answer=(f"A wall-mount geyser on rent in Delhi costs <strong>{c.R('gy')} a month</strong> at Rentilla. We install it free, repairs are free while you rent, "
                f"and you pay only after it’s fitted and heating water. With a 6-month lock-in, one rental covers a whole Delhi winter."),
        sections=[
            ("price", "Geyser rental price in Delhi",
             cards(c, ["gy"], {"gy": "Wall-mount electric geyser"})
             + "<p>One monthly plan: a 6-month lock-in, then month to month. No hidden charges.</p>"),
            ("worth-it", "Is renting a geyser worth it?",
             "<p>Delhi needs hot water for a few cold months, roughly November to February. If you rent your flat, or are in the city to study or work for a season or two, "
             "renting saves you buying a geyser, paying someone to fit it, and having it taken down when you move.</p>"
             "<p>If you own your home and plan to stay for years, buying makes more sense. Either way, sort it out before the first cold week.</p>"),
            ("installation", "What geyser installation involves",
             "<ul><li>We mount the geyser on a bathroom wall that can take its weight when full.</li>"
             "<li>We connect the cold-water inlet and the hot-water outlet to your bathroom fittings.</li>"
             "<li>It needs its own power point with proper earthing near the geyser.</li>"
             "<li>We switch it on and check that it heats before you pay.</li></ul>"
             f"<p>If there’s no power point near where the geyser will go, <a href=\"{c.wa('Hi Rentilla, I want to rent a geyser. Here is a photo of my bathroom.')}\">send us a photo</a> before delivery.</p>"),
            ("safety", "Using a geyser safely",
             "<ul><li>Make sure the power point is properly earthed and protected by an MCB. An RCCB (ELCB) adds protection against electric shock.</li>"
             "<li>Switch the geyser on a little before you need hot water and off when you’re done. It’s safer and saves electricity.</li>"
             "<li>If the water comes out far too hot, or you see a leak or hear hissing, switch it off and call us.</li>"
             f"<li>Electric storage geysers sold in India must carry a {ext(SRC['bee'], 'BEE star label')}; more stars mean better energy efficiency.</li></ul>"),
            ("included", "What’s included when you rent a geyser",
             included(c, "geyser", "we mount it, connect the water lines and test it.")),
            ("how-it-works", "How renting a geyser works", how(c, "gy", "geyser")),
            ("areas", "Where we deliver geysers", areas(c, "geyser")),
        ],
        faqs=[
            ("How much does a geyser on rent cost in Delhi?",
             f"At Rentilla a wall-mount geyser costs {c.R('gy')} a month, with free installation and repairs. The deposit is two months’ rent and is refundable."),
            ("Can I rent a geyser just for the winter?",
             "Yes. The minimum rental is six months, which covers a Delhi winter with time to spare. After that you can return it or keep it month to month."),
            ("Is geyser installation free?", "Yes. We mount the geyser, connect the inlet and outlet and test it at no charge."),
            ("What if the geyser stops heating?", "Switch it off and message us. Repairs are free for as long as you rent."),
            DEPOSIT_FAQ,
        ])

def g_stove(c):
    return dict(
        answer=(f"A gas stove on rent in Delhi costs <strong>{c.R('g2')} a month for a 2 burner</strong> and <strong>{c.R('g3')} a month for a 3 burner</strong> at Rentilla. "
                f"Both come with a safety pipe and regulator, delivery and setup are free, and you pay only after it’s connected and working. You’ll need your own LPG cylinder connection."),
        sections=[
            ("prices", "Gas stove rental prices in Delhi",
             cards(c, ["g2", "g3"], {"g2": "Best for 1–2 people", "g3": "Best for families"})
             + "<p>One monthly plan with a 6-month lock-in, then month to month. No hidden charges.</p>"),
            ("2-or-3-burner", "2 burner or 3 burner?",
             "<p>A 2 burner suits one or two people and simple meals: tea on one burner, sabzi on the other. "
             "A 3 burner helps families who cook dal, sabzi and rotis at the same time, or anyone who often cooks for guests.</p>"
             + table(["", "2 burner", "3 burner"], [
                 ["Best for", "Students, PGs, couples", "Families, people who cook every day"],
                 ["Comes with", "Safety pipe and regulator", "Safety pipe and regulator"],
                 ["Monthly rent", c.R("g2"), c.R("g3")]])),
            ("what-you-need", "What you need before delivery",
             "<ul><li>Your own LPG cylinder from a gas distributor. Cylinders are not part of the rental.</li>"
             "<li>A non-flammable platform for the stove, with the cylinder kept upright and below the level of the stove.</li>"
             "<li>If your flat has piped natural gas (PNG), tell us before delivery: stoves made for LPG need different burner jets to run on PNG.</li></ul>"),
            ("safety", "Gas safety tips",
             f"<p>These follow standard LPG safety advice, including the {ext(SRC['lpg'], 'consumer guidance for LPG users')} issued under the government’s Ujjwala scheme.</p>"
             "<ul><li>Use a ‘Suraksha’ LPG hose and keep it uncovered and visible, away from the hot burner.</li>"
             "<li>Turn the regulator off when you finish cooking and before you go to bed.</li>"
             "<li>Check for leaks with soapy water, never with a flame.</li>"
             "<li>If you smell gas: turn off the burners and the regulator, open the doors and windows, don’t touch any electrical switch, "
             "and call the LPG emergency helpline, 1906.</li>"
             "<li>Get your LPG installation checked every two years.</li></ul>"),
            ("included", "What’s included when you rent a gas stove",
             included(c, "stove", "we set the stove up and connect it to your cylinder with the safety pipe and regulator.")),
            ("how-it-works", "How renting a gas stove works", how(c, "g2", "stove")),
            ("areas", "Where we deliver gas stoves", areas(c, "gas stove")),
        ],
        faqs=[
            ("How much does a gas stove on rent cost in Delhi?",
             f"At Rentilla a 2 burner costs {c.R('g2')} a month and a 3 burner {c.R('g3')} a month, with a safety pipe and regulator, free delivery and free repairs."),
            ("Is the LPG cylinder included?", "No. You need your own LPG cylinder connection from a gas distributor. The stove comes with a safety pipe and regulator."),
            ("Does the stove work with piped gas (PNG)?", "Stoves made for LPG need different burner jets to run on PNG. Tell us before delivery if your flat has piped gas."),
            LOCKIN_FAQ("gas stove"),
            ("What if a burner stops working?", "Message us. Repairs and maintenance are free for as long as you rent."),
        ])

def g_microwave(c):
    return dict(
        answer=(f"A microwave oven on rent in Delhi costs <strong>{c.R('mw')} a month</strong> at Rentilla, with free delivery, setup and repairs. "
                f"You pay after it’s delivered and working, and the deposit is two months’ rent ({c.D('mw')}), refundable."),
        sections=[
            ("price", "Microwave rental price in Delhi",
             cards(c, ["mw"], {"mw": "For heating, reheating and quick cooking"})
             + "<p>One monthly plan: a 6-month lock-in, then month to month. No hidden charges.</p>"),
            ("who", "Who a microwave on rent suits",
             "<ul><li>Students and working people in PGs or shared flats who heat food more than they cook.</li>"
             "<li>Anyone who carries lunch to work and wants to reheat dinner or breakfast in a minute.</li>"
             "<li>Families who want quick milk, leftovers and snacks without lighting the stove.</li></ul>"),
            ("types", "Solo, grill or convection?",
             "<p>A <b>solo</b> microwave heats, reheats, defrosts and cooks simple dishes. A <b>grill</b> model adds browning and toasting. "
             "A <b>convection</b> model also works as an oven for baking.</p>"
             "<p>Ours is for heating, reheating and quick cooking. If you need a convection model for baking, ask us before you book.</p>"),
            ("rent-just-one", "Can you rent just a microwave?",
             f"<p>Yes. In Delhi NCR there’s no minimum order, so you can rent a microwave on its own. In cities beyond Delhi NCR the minimum order is {c.min_order} "
             f"a month in rent, so add the microwave to a bigger order (a fridge, a bed, a <a href=\"{c.pre}#packages\">home package</a>) or send it as a special request.</p>"),
            ("safety", "Using a microwave safely",
             "<ul><li>Use microwave-safe glass, ceramic or plastic. No steel utensils, foil or plates with metallic rims.</li>"
             "<li>Never run it empty.</li><li>Cover food loosely so steam can escape, and stir halfway for even heating.</li>"
             "<li>Keep a little space around the vents, and plug it into an earthed socket.</li>"
             "<li>If it sparks, smells burnt or stops heating, switch it off and message us. Repairs are free while you rent.</li></ul>"),
            ("included", "What’s included when you rent a microwave",
             included(c, "microwave", "we set it up on your counter or shelf and check that it heats.")),
            ("how-it-works", "How renting a microwave works", how(c, "mw", "microwave")),
            ("areas", "Where we deliver microwaves", areas(c, "microwave")),
        ],
        faqs=[
            ("How much does a microwave on rent cost in Delhi?",
             f"At Rentilla a microwave oven costs {c.R('mw')} a month, with free delivery and repairs. The deposit is two months’ rent and is refundable."),
            ("Can I rent only a microwave?",
             f"Yes, anywhere in Delhi NCR, where there’s no minimum order. In other cities the minimum order is {c.min_order} a month, or you can send a special request."),
            ("Can I bake in it?", "Ours is for heating, reheating and quick cooking. If you need a convection model for baking, ask us before you book."),
            LOCKIN_FAQ("microwave"), DEPOSIT_FAQ,
        ])

def g_cooler(c):
    return dict(
        answer=(f"A portable air cooler on rent in Delhi costs <strong>{c.R('co')} a month</strong> at Rentilla, with free delivery and repairs and no wall installation. "
                f"Coolers work best in Delhi’s hot, dry months, April to June. In humid monsoon weeks they cool less, and an AC does better."),
        sections=[
            ("price", "Air cooler rental price in Delhi",
             cards(c, ["co"], {"co": "Portable, no installation needed"})
             + "<p>One monthly plan: a 6-month lock-in, then month to month. Rent in April and your six months run through the monsoon into September.</p>"),
            ("cooler-or-ac", "Cooler or AC: when does a cooler make sense?",
             "<p>An air cooler blows air through wet pads. As the water evaporates it pulls heat out of the air, so the cooler works best when the air is hot and dry, "
             "as it is in Delhi before the monsoon. It needs fresh air coming in, so keep a window or door open.</p>"
             "<ul><li><b>A cooler suits you</b> if the heat is dry, the room can stay ventilated, and you want low running costs: a cooler uses a fraction of an AC’s electricity.</li>"
             "<li><b>It suits rented flats:</b> it’s portable, with no drilling, no outdoor unit and nothing to ask your landlord about.</li>"
             "<li><b>An AC does better</b> in sticky monsoon weather and in closed rooms.</li></ul>"),
            ("use", "Getting the most from your cooler",
             "<ul><li>Place it at or near an open window so it pulls in fresh outside air.</li>"
             "<li>Leave a door or window open on the other side of the room so humid air can escape.</li>"
             "<li>Keep the tank filled with clean water, and switch off the pump when the tank runs low.</li>"
             f"<li>Empty, scrub and dry the tank every week before refilling. Delhi’s {ext(SRC['dengue'], 'dengue prevention advisories')} ask for this every year, "
             "because dengue mosquitoes breed in clean standing water.</li></ul>"),
            ("included", "What’s included when you rent a cooler",
             included(c, "cooler", "we deliver it to your room, fill it and check it runs.")),
            ("how-it-works", "How renting a cooler works", how(c, "co", "cooler")),
            ("areas", "Where we deliver coolers", areas(c, "cooler")),
        ],
        faqs=[
            ("How much does an air cooler on rent cost in Delhi?",
             f"At Rentilla a portable air cooler costs {c.R('co')} a month, with free delivery and repairs. The deposit is two months’ rent and is refundable."),
            ("Does a rented cooler need installation?", "No. It’s portable: we deliver it, fill it and check it runs. There’s nothing to drill or fix to the wall."),
            ("How often should I clean the cooler?", "Empty, scrub and dry the water tank once a week before refilling, to stop mosquitoes breeding in it."),
            LOCKIN_FAQ("cooler"), DEPOSIT_FAQ,
        ])

def g_fans(c):
    return dict(
        answer=(f"Ceiling fans on rent in Delhi cost <strong>{c.R('fan')} a month for a set of two</strong> at Rentilla, installed free. "
                f"Repairs are free while you rent, you pay after they’re installed and running, and the deposit is two months’ rent ({c.D('fan')}), refundable."),
        sections=[
            ("price", "Ceiling fan rental price in Delhi",
             cards(c, ["fan"], {"fan": "A set of two, installed"})
             + "<p>One monthly plan: a 6-month lock-in, then month to month. No hidden charges.</p>"),
            ("who", "Who rents ceiling fans?",
             "<p>People moving into bare flats, where the previous tenant took the fans along, and people setting up a room for a few months who "
             "don’t want to buy fans they’ll have to take down and carry when they move.</p>"),
            ("installation", "What installation needs",
             "<ul><li>A ceiling hook (fan hook) in each room.</li>"
             "<li>A wired fan point with a switch; a regulator lets you control the speed.</li>"
             "<li>We fit each fan, connect it and check it runs smoothly, without wobbling, before you pay.</li></ul>"
             f"<p>Not sure your rooms have fan hooks or wiring? <a href=\"{c.wa('Hi Rentilla, I want to rent ceiling fans. Here are photos of my rooms.')}\">Send us photos</a> before delivery.</p>"),
            ("efficiency", "Fans and your electricity bill",
             f"<p>Since January 2023, every ceiling fan sold in India must carry a {ext(SRC['fan_bee'], 'BEE star label')}, from 1 star to 5. "
             "Fans run for hours every day in a Delhi summer, so efficiency adds up. If you have a cooler, run the fans with it to spread the cool air around the room.</p>"),
            ("tips", "Tips for your rented fans",
             "<ul><li>Wipe the blades every few weeks in dusty months; dust makes them work harder and wobble.</li>"
             "<li>If a fan wobbles, hums or runs slow, switch it off and message us. Repairs are free while you rent.</li></ul>"),
            ("included", "What’s included when you rent ceiling fans",
             included(c, "fans", "we fit both fans to your ceiling hooks and connect them.")),
            ("how-it-works", "How renting ceiling fans works", how(c, "fan", "fans")),
            ("areas", "Where we deliver ceiling fans", areas(c, "ceiling fan")),
        ],
        faqs=[
            ("How much do ceiling fans on rent cost in Delhi?",
             f"At Rentilla a set of two ceiling fans costs {c.R('fan')} a month, installed free, with free repairs. The deposit is two months’ rent and is refundable."),
            ("Can I rent just one fan?", "The fans come as a set of two. If you need a different number, ask us."),
            ("Is installation free?", "Yes. We fit both fans to your ceiling hooks, connect them and check they run smoothly."),
            LOCKIN_FAQ("set of fans"), DEPOSIT_FAQ,
        ])

# ---------------------------------------------------------------------------------------------
# Why RO water is essential: an informational guide built around the RO purifier we rent.
# Delhi figures are from CGWB's December 2024 report on Delhi (103 groundwater samples).
# ---------------------------------------------------------------------------------------------
SRC.update({
    "cgwb_delhi": "https://www.cgwb.gov.in/cgwbpnm/public/uploads/documents/17422999301875928722file.pdf",
    "bs_delhi": "https://www.business-standard.com/health/uranium-lead-rising-delhi-groundwater-how-families-can-stay-safe-125120300549_1.html",
    "cgwb_national": "https://india.mongabay.com/2025/01/government-report-highlights-groundwater-contamination-across-india/",
    "cdc_boil": "https://www.cdc.gov/global-water-sanitation-hygiene/about/about-household-water-treatment.html",
    "who_fluoride": "https://who.int/publications/m/item/chemical-fact-sheets--fluoride",
    "who_nitrate": "https://who.int/publications/m/item/chemical-fact-sheets--nitrate-nitrite",
    "who_tds": "https://guidelines.nhmrc.gov.au/australian-drinking-water-guidelines/part-5/physical-chemical-characteristics/total-dissolved-solids",
    "ngt_ro": "https://www.downtoearth.org.in/news/water/ban-ro-systems-if-dissolved-solids-are-less-than-500-mg-l-ngt-64795",
    "ngt_panel": "https://www.deccanherald.com/india/ngt-pulls-up-moef-for-delay-in-banning-ro-purifiers-776842.html",
    "ngt_order": "https://www.greentribunal.gov.in/sites/default/files/all_documents/134-2015.pdf",
    "ngt_recovery": "https://www.downtoearth.org.in/amp/story/water/no-relief-to-ro-companies-from-supreme-court-67879",
})

def g_ro_essential(c):
    tested = table(["What was tested (India’s limit)", "Samples over the limit", "Why it matters"], [
        ["Salinity (EC above 3,000 µS/cm)", "23.3%", "Water that tastes salty or bitter. Boiling makes it saltier."],
        ["Nitrate (above 45 mg/L)", "20.4%", f"The {ext(SRC['who_nitrate'], 'WHO')} sets its nitrate limit to protect bottle-fed babies from methaemoglobinaemia (blue baby syndrome)."],
        ["Fluoride (above 1.5 mg/L)", "16.5%", f"Above 1.5 mg/L the risk of dental fluorosis rises, and years of water with 3–6 mg/L can harm bones ({ext(SRC['who_fluoride'], 'WHO')})."],
        ["Uranium (above 30 ppb)", "10.7%", "A health risk with long-term exposure."],
        ["Arsenic (above 10 ppb)", "2.9%", "A health risk with long-term exposure, found at a few places."]])
    tds = table(["TDS reading (mg/L)", "What it means"], [
        ["Under 300", "Excellent taste, on the WHO’s scale"],
        ["300–500", "Good, and within India’s acceptable limit"],
        ["500–2,000", "Over India’s acceptable limit; allowed only where there’s no other source"],
        ["Over 2,000", "Over India’s maximum for drinking water"]])
    stages = table(["Stage", "What it deals with"], [
        ["Pre-filters (sediment and carbon)", "Sand, rust and silt, plus chlorine and odour. They protect the RO membrane."],
        ["Reverse osmosis (RO) membrane", "Dissolved salts (TDS), nitrate, fluoride, uranium and heavy metals such as lead"],
        ["UV lamp", "Kills bacteria and viruses"],
        ["UF membrane", "Fine particles and cysts: a second barrier against germs"],
        ["Mineral cartridge and TDS controller", "Put back some minerals and let you set the taste, so the water isn’t flat"]])
    return dict(
        answer=("RO water is essential when your water carries things you can’t see, taste or boil away: dissolved salts, nitrate, fluoride, uranium and heavy metals. "
                "That’s common in Delhi. In the Central Ground Water Board’s December 2024 report on the city, almost one groundwater sample in four was too salty "
                "and one in five had too much nitrate. A reverse osmosis membrane removes these, and UV and UF stages deal with germs. "
                f"Rentilla’s 10-stage RO + UV + UF purifier does both, and you can rent it for <strong>{c.R('ro')} a month</strong>, installed and serviced free."),
        sections=[
            ("delhi-water", "What’s in Delhi’s groundwater",
             "<p>Not every home in Delhi NCR drinks treated piped water. Lakhs of households depend on borewells, hand pumps, private tankers or mixed supply, "
             f"where piped water is topped up from a borewell, and groundwater is where the problems are ({ext(SRC['bs_delhi'], 'Business Standard')}).</p>"
             "<p>For its December 2024 report on Delhi, the Central Ground Water Board (CGWB) tested 103 groundwater samples from across the city. "
             "This is how many were over India’s limits for drinking water:</p>"
             + tested
             + f"<p>Source: {ext(SRC['cgwb_delhi'], 'CGWB, Ground Water Quality of Delhi, 2024')}. The problems aren’t limited to one corner of the city: the report found "
               "nitrate over the limit at places in seven of Delhi’s districts and fluoride in six. CGWB’s national report adds that arsenic, fluoride, uranium and nitrate "
               f"are serious health risks through long-term exposure ({ext(SRC['cgwb_national'], 'Mongabay')}).</p>"),
            ("boiling", "Why boiling isn’t enough",
             f"<p>Boiling kills germs, but it can’t take chemicals out of water ({ext(SRC['cdc_boil'], 'CDC')}). Salts, nitrate, fluoride, uranium and metals stay in the pot, "
             f"and as some of the water boils off, what’s left gets more concentrated, so the TDS goes up ({ext(SRC['bs_delhi'], 'Business Standard')}). "
             "Candle and carbon filters on their own don’t remove heavy metals, nitrate or fluoride either.</p>"
             "<p>Taking out what’s dissolved in water needs a membrane fine enough to hold back dissolved salts and metals. That’s what reverse osmosis does.</p>"),
            ("what-ro-removes", "What RO removes, and what the other stages do",
             "<p>A good purifier for Delhi’s water combines RO with stages that handle what RO doesn’t:</p>"
             + stages
             + f"<p>RO is the stage that matters most for groundwater: it reduces salinity, nitrate, uranium and heavy metals ({ext(SRC['bs_delhi'], 'Business Standard')}). "
               "UV and UF matter when water is stored in tanks or comes by tanker, where germs can get in.</p>"),
            ("when-not-needed", "When you may not need RO",
             "<p>RO isn’t right for every home. In 2019 the National Green Tribunal told the government to restrict RO purifiers where water has less than 500 mg/L of TDS, "
             f"and to require purifiers to recover more than 60% of the water ({ext(SRC['ngt_ro'], 'Down To Earth')}). An expert panel had told the tribunal that below 500 mg/L, "
             f"RO removes useful minerals and wastes water without doing much good ({ext(SRC['ngt_panel'], 'Deccan Herald')}).</p>"
             "<p>A TDS meter gives you a reading in seconds. This is what it means:</p>"
             + tds
             + f"<p>Limits from India’s drinking water standard, {ext(SRC['bis'], 'IS 10500')}; taste ratings from the WHO, as summarised in "
               f"{ext(SRC['who_tds'], 'Australia’s drinking water guidelines')}.</p>"
               "<ul><li><b>Only treated piped water, with TDS under 500 mg/L?</b> You may not need RO.</li>"
               "<li><b>Borewell, tanker or mixed supply, or TDS over 500 mg/L?</b> RO is the right choice.</li>"
               "<li><b>TDS isn’t the whole story.</b> A TDS meter can’t pick out nitrate, fluoride or uranium. If your home relies on groundwater, "
               f"get it tested at a lab at least once a year ({ext(SRC['bs_delhi'], 'Business Standard')}).</li></ul>"),
            ("rentilla-ro", "Inside Rentilla’s 10-stage RO purifier",
             "<p>The purifier we rent is a wall-mounted RO + UV + UF unit with 10 stages of purification, a storage tank and a water-level indicator. "
             "In plain terms, its stages do four jobs:</p>"
             "<ol><li><b>Pre-filtration:</b> sediment and carbon stages catch sand, rust and silt and take out chlorine and odour, so the RO membrane lasts.</li>"
             "<li><b>Reverse osmosis:</b> the membrane removes dissolved salts, nitrate, fluoride, uranium and heavy metals.</li>"
             "<li><b>UV and UF:</b> UV light kills bacteria and viruses, and the UF membrane holds back fine particles and cysts.</li>"
             "<li><b>Taste and minerals:</b> a mineral cartridge and a TDS controller keep the water from tasting flat. The National Green Tribunal has also asked for RO water "
             f"to keep a minimum TDS of 150 mg/L, or minimum levels of calcium and magnesium ({ext(SRC['ngt_order'], 'NGT order, 2019')}).</li></ol>"
             + cards(c, ["ro"], {"ro": "10-stage RO + UV + UF, with storage tank"})),
            ("how-to-use", "How to use your RO purifier",
             "<ul><li><b>Keep it switched on.</b> The pump and the UV lamp run on electricity, and the tank refills by itself; the water-level indicator shows how much is stored. "
             "If power cuts are common where you live, keep a covered jug of purified water aside.</li>"
             "<li><b>Run off the first tankful</b> after installation or a service, to flush the new filters.</li>"
             "<li><b>Set the TDS controller for your water.</b> If your water has high nitrate, fluoride or uranium, keep it at the lowest setting, so almost all the water "
             "you drink has been through the RO membrane.</li>"
             "<li><b>Use RO water for cooking too.</b> Dal, rice and tea take in the water they’re cooked in.</li>"
             "<li><b>Reuse the reject water.</b> Purifiers send part of the water down the drain with the salts they remove; the tribunal noted that many recovered only about "
             f"20% ({ext(SRC['ngt_recovery'], 'Down To Earth')}). Collect it for mopping, flushing or washing the car.</li>"
             "<li><b>Message us if anything changes:</b> slower flow, a new taste or smell, a tank that won’t fill, or a leak. Servicing and repairs are free while you rent.</li></ul>"),
            ("rent", "Renting Rentilla’s RO: cost and how it works",
             f"<p>Rentilla’s 10-stage RO costs {c.R('ro')} a month, with a refundable deposit of two months’ rent ({c.D('ro')}). We install it free: we mount it on the wall, "
             "connect it to your water line and set up the drain line for the reject water. Servicing and repairs are free for as long as you rent, and there’s one plan: "
             "a 6-month lock-in, then month to month.</p>"
             f"<ol><li><b>Book</b> <a href=\"{c.order('ro')}\">online</a> or on WhatsApp. You don’t pay anything to book.</li>"
             "<li><b>Complete KYC:</b> share a photo ID and address proof before delivery.</li>"
             "<li><b>We deliver and install it free,</b> and check that it gives clean water.</li>"
             "<li><b>Pay the first month’s rent and the refundable deposit</b> only once it’s working.</li></ol>"
             f"<p>For prices, what’s included and renting versus buying, see our guide to the {c.gl('ro-water-purifier-on-rent-delhi', 'RO water purifier on rent in Delhi')}.</p>"),
            ("areas", "Where we deliver", areas(c, "RO purifier")),
        ],
        faqs=[
            ("Is RO water necessary in Delhi?",
             "If your home uses borewell, tanker or mixed supply, or your water’s TDS is over 500 mg/L, yes. In CGWB’s 2024 tests, almost a quarter of Delhi’s groundwater "
             "samples were too salty and a fifth had too much nitrate, and boiling removes neither. If you get only treated piped water with low TDS, you may not need RO."),
            ("Is RO water good for health?",
             "RO water is safe to drink, and it removes dissolved contaminants that boiling can’t. Because RO also removes some minerals, our purifier has a mineral cartridge "
             "and a TDS controller to keep the water from tasting flat."),
            ("What TDS is good for drinking water?",
             "India’s standard, IS 10500, sets 500 mg/L as the acceptable limit and allows up to 2,000 mg/L only when there’s no other source. On the WHO’s taste scale, "
             "water under 300 mg/L is excellent."),
            ("What are the 10 stages in Rentilla’s RO purifier?",
             "They do four jobs: pre-filtration (sediment and carbon), reverse osmosis, UV and UF disinfection, and a mineral cartridge with a TDS controller for taste. "
             "The purifier also has a storage tank and a water-level indicator."),
            ("How much does it cost to rent Rentilla’s 10-stage RO?",
             f"{c.R('ro')} a month, with free installation, servicing and repairs. The deposit is two months’ rent ({c.D('ro')}) and is refundable, and the plan has a 6-month lock-in."),
        ])

# ---------------------------------------------------------------------------------------------
# Appliance explainers: one per appliance type, on why it matters and how to get the most from the one we rent.
# They target informational searches; each links to (and from) the matching "<appliance> on rent" guide.
# ---------------------------------------------------------------------------------------------
SRC.update({
    # fridge
    "fda_storage": "https://www.fda.gov/consumers/consumer-updates/are-you-storing-food-safely",
    "danger_zone": "https://www.betterhealth.vic.gov.au/health/HealthyLiving/food-safety-and-storage",
    "frost_survey": "https://foodstandards.gov.scot/consumers/food-safety/at-home/chilling",
    "outage": "https://www.foodsafety.gov/blog/avoid-foodborne-illness-during-temporary-power-outages",
    "leftovers": "https://www.fsis.usda.gov/es/node/3288",
    "fssai_fridge": "https://fssai.gov.in/faqs/?p=2462",
    # washing machine
    "wm_steps": "https://www.bajajfinserv.in/bmall/washing-machines/semi-automatic-washing-machine",
    "wm_fill": "https://croma.com/unboxed/how-to-use-semi-automatic-washing-machines",
    "wm_twin": "https://www.croma.com/unboxed/twin-tub-washing-machine-explained",
    "wm_manual": "https://manuals.online/lifelong/washer/llswm70d/user-manual/ujv0",
    "wm_care": "https://www.intex.in/blogs/post/how-to-clean-semi-automatic-washing-machine-step-by-step-guide",
    "wm_spin": "https://www.intex.in/blogs/post/semi-automatic-washing-machine-buying-guide-everything-you-need-to-know-before-you-buy",
    "wm_load": "https://www.vijaysales.com/blog-listing/how-to-use-semi-automatic-washing-machine",
    # electricity in Delhi
    "delhi_tariff": "https://housing.com/news/electricity-rates-in-delhi/",
    "standing_loss": "https://consumeraffairs.nic.in/sites/default/files/file-uploads/ctocpas/Geysers_13.pdf",
    # LPG
    "pcra_pressure": "https://supergas.com/blog/nine-useful-tips-to-save-fuel-while-cooking",
    "ioc_cooker": "https://www.freepressjournal.in/mumbai/attention-mumbaikars-heres-how-you-can-reduce-your-lpg-consumption-at-home-amid-reports-of-shortage",
    "flame_size": "https://www.freepressjournal.in/india/how-to-make-your-lpg-cylinders-last-longer-amid-coronavirus-lockdown",
    "blue_flame": "https://energy.gov.lk/knowledge/resources/your-home/cooking",
    "yellow_flame": "https://deshgujarat.com/2026/03/13/13-smart-kitchen-tips-to-cut-your-lpg-consumption-by-nearly-50/",
    # microwave
    "epa_mw": "https://www.epa.gov/radtown/non-ionizing-radiation-used-microwave-ovens",
    "fda_mw": "https://www.fda.gov/Radiation-EmittingProducts/ResourcesforYouRadiationEmittingProducts/ucm252762.htm",
    "hc_mw": "https://www.canada.ca/en/health-canada/services/general-food-safety-tips/microwaves.html",
    "clemson_mw": "https://hgic.clemson.edu/factsheet/microwave-food-safety/",
    "ucsf_mw": "https://cchp.ucsf.edu/resources/fact-sheets-families/microwave-ovens-and-your-health",
    # cooler
    "doe_evap": "https://www.energy.gov/energysaver/evaporative-coolers",
    "aedes": "https://ncvbdc.mohfw.gov.in/Doc/Guidelines/Operational-Guidelines-Hospitals-to-Conrol-Aedes-Breeding-2022.pdf",
    "dry_day": "https://cdnbbsr.s3waas.gov.in/s31177967c7957072da3dc1db4ceb30e7a/uploads/2024/04/202404021774673990.pdf",
    # fans
    "doe_fans": "https://www.energy.gov/energysaver/fans-cooling",
    "fan_speeds": "https://www.crompton.co.in/blogs/fans/5-star-rated-fans-vs-normal-fans-power-consumption-save-big-on-your-electricity-bills",
    "fan_ceew": "https://www.ceew.in/blogs/how-mandatory-standard-and-labelling-programme-affects-indian-fan-market",
    "fan_bldc": "https://www.bajajfinserv.in/5-star-rated-fan-vs-normal-fan-power-consumption",
    "fan_regulator": "https://consumeraffairs.nic.in/sites/default/files/file-uploads/ctocpas/BLDC_Ceiling_Fans_Choosing_Efficiency.pdf",
})

DELHI_SLABS = [("0–200", 3.00), ("201–400", 4.50), ("401–800", 6.50), ("801–1,200", 7.00), ("Above 1,200", 8.00)]
EX_RATES = (3.00, 4.50, 6.50)

def inr(x): return f"₹{round(x):,}"

def kwh_heat(litres, t_in, t_out):
    """Electricity to heat water: 4.186 kJ per litre per °C, 3,600 kJ to a kWh."""
    return litres * (t_out - t_in) * 4.186 / 3600

def live(c, keys): return [k for k in keys if c.has(k)]

def price_from(c, keys):
    ks = live(c, keys)
    return rs(min(c.p(k) for k in ks)) if ks else ""

def ex_rent(c, keys, noun, setup, guide_slug, guide_text):
    """The 'renting it from Rentilla' section of an explainer."""
    ks = live(c, keys)
    if len(ks) == 1:
        price = f"{noun} costs {c.R(ks[0])} a month, with a refundable deposit of two months’ rent ({c.D(ks[0])})"
    else:
        price = f"{noun} start at {price_from(c, ks)} a month, with a refundable deposit of two months’ rent"
    return (f"<p>{price}. {setup} Servicing and repairs are free for as long as you rent, and there’s one plan: a 6-month lock-in, then month to month.</p>"
            f"<ol><li><b>Book</b> <a href=\"{c.order(ks[0])}\">online</a> or on WhatsApp. You don’t pay anything to book.</li>"
            "<li><b>Complete KYC:</b> share a photo ID and address proof before delivery.</li>"
            "<li><b>We deliver and install it free,</b> and check that it works.</li>"
            "<li><b>Pay the first month’s rent and the refundable deposit</b> only once it’s working.</li></ol>"
            f"<p>For prices, what’s included and renting versus buying, see our guide to {c.gl(guide_slug, guide_text)}.</p>")

def price_faq(c, keys, thing):
    ks = live(c, keys)
    lead = f"{c.R(ks[0])} a month" if len(ks) == 1 else f"From {price_from(c, ks)} a month"
    return (f"How much does it cost to rent {thing} from Rentilla?",
            f"{lead}, with free delivery, installation and repairs. The deposit is two months’ rent and is refundable, and the plan has a 6-month lock-in.")

# --------------------------------------------------------------------------------------------- fridge
def g_fridge_temp(c):
    temps = table(["Where", "Keep it at", "Why"], [
        ["Fridge", "4°C or colder", "Slows the bacteria that cause food poisoning"],
        ["Freezer", "−18°C", "Stops bacteria growing, so food keeps for months"],
        ["Kitchen counter", "No more than 2 hours for cooked or perishable food (1 hour above 32°C)", "Bacteria multiply fastest between 5°C and 60°C"]])
    shelves = table(["Part of the fridge", "What to keep there"], [
        ["Top and middle shelves", "Leftovers, cooked food, milk, curd, paneer and anything ready to eat, in covered containers"],
        ["Bottom shelf", "Raw meat, chicken and fish, sealed, so nothing drips onto other food"],
        ["Vegetable crisper", "Vegetables and fruit"],
        ["Door", "Water, drinks, sauces and pickles: the door is the warmest part of the fridge"],
        ["Freezer", "Frozen food, ice, and anything you won’t use within a few days"]])
    both = c.has("f1") and c.has("f2")
    return dict(
        answer=("A fridge is essential because the bacteria that cause food poisoning multiply fastest between 5°C and 60°C, and an Indian kitchen sits in that "
                "range all year. Keep your fridge at <strong>4°C or colder</strong> and the freezer at <strong>−18°C</strong>, put cooked food away within two hours "
                "(one hour on a day above 32°C), and eat leftovers within three to four days. "
                f"Rentilla’s fridges are on rent from <strong>{price_from(c, ['f1', 'f2'])} a month</strong>, delivered and installed free."),
        sections=[
            ("why", "Why a fridge is essential in an Indian kitchen",
             f"<p>Food poisoning bacteria grow and multiply fastest between 5°C and 60°C, a range known as the danger zone ({ext(SRC['danger_zone'], 'Better Health Channel')}). "
             "Room temperature in an Indian kitchen is inside that range all year, and in summer it’s well inside it.</p>"
             "<p>That’s why the US Food and Drug Administration says food that needs refrigeration shouldn’t sit at room temperature for more than two hours, "
             f"or one hour when it’s above 32°C ({ext(SRC['fda_storage'], 'FDA')}). On a Delhi summer afternoon, that means an hour.</p>"
             "<p>A fridge buys you time. Milk, curd, cooked dal, sabzi, rice and cut fruit keep for days instead of hours, so you cook less often and throw away less.</p>"),
            ("temperature", "The right fridge temperature", temps
             + f"<p>Fridge and freezer temperatures from the {ext(SRC['fda_storage'], 'FDA')}; the danger zone from {ext(SRC['danger_zone'], 'Victoria’s Better Health Channel')}.</p>"
               "<p>Fridges often run warmer than people think. When Food Standards Scotland monitored home fridges, more than half averaged between 5°C and 11°C "
               f"({ext(SRC['frost_survey'], 'Food Standards Scotland')}). A cheap fridge thermometer on the middle shelf tells you where yours stands.</p>"
               "<p><b>Setting the dial:</b> single door fridges have a thermostat dial inside, and on most of them a higher number means colder. Start in the middle, "
               "check the thermometer the next day, and turn it up a step in peak summer if the fridge reads above 4°C.</p>"),
            ("where", "What to keep where", shelves
             + f"<p>Keep raw food below cooked and ready-to-eat food, and keep everything covered ({ext(SRC['danger_zone'], 'Better Health Channel')}). "
               f"Don’t pack the fridge so tightly that air can’t move around the food ({ext(SRC['fda_storage'], 'FDA')}).</p>"),
            ("leftovers", "How long leftovers keep",
             "<ul><li><b>Cool it fast.</b> Don’t leave cooked food out for more than two hours. Split big batches of dal, rice or sabzi into smaller, shallow containers "
             "so they cool quickly, then refrigerate them.</li>"
             f"<li><b>Eat leftovers within three to four days,</b> and freeze anything you won’t finish by then ({ext(SRC['leftovers'], 'USDA')}).</li>"
             f"<li><b>Reheat until steaming hot,</b> and reheat only what you’ll eat. Our {c.gl('is-microwave-cooking-safe', 'microwave guide')} explains how.</li>"
             "<li><b>When in doubt, throw it out.</b> Smell and looks don’t tell you whether food is safe.</li></ul>"),
            ("power-cut", "Power cuts: what’s still safe",
             "<p>Keep the doors shut. A closed fridge keeps food safe for about four hours without power; a full freezer holds for about 48 hours and a half-full one "
             f"for about 24 ({ext(SRC['outage'], 'FoodSafety.gov')}). After four hours without power, throw away perishable food from the fridge, such as cooked food, "
             "milk, meat and eggs.</p>"),
            ("rentilla-fridges", "Rentilla’s fridges: single door or double door",
             cards(c, ["f1", "f2"], {"f1": "About 190 litres, glass shelves: for 1–2 people", "f2": "Separate freezer: for families"})
             + "<p>A single door fridge suits one or two people who mostly keep milk, curd, vegetables and leftovers. Choose a double door if you’re a family, "
               f"freeze a lot or store meat. Our {c.gl('fridge-on-rent-delhi', 'fridge rental guide')} compares them in detail.</p>"),
            ("using", "Getting the most from a rented fridge",
             "<ul><li>Leave a few inches of space behind and beside it so it can release heat.</li>"
             f"<li>Keep the door seals (gaskets), shelves and trays clean ({ext(SRC['fssai_fridge'], 'FSSAI')}), and check that the door shuts firmly.</li>"
             "<li>Defrost a single door fridge when the ice in the freezer gets thick: switch it off, empty it and let the ice melt.</li>"
             "<li>Open the door only as long as you need to, especially in summer.</li>"
             "<li>If it stops cooling, leaks or makes an unusual noise, message us. Repairs are free while you rent.</li></ul>"),
            ("rent", "Renting a fridge from Rentilla",
             ex_rent(c, ["f1", "f2"], "Rentilla’s fridges", "We deliver it, set it up and check that it’s cooling.", "fridge-on-rent-delhi", "renting a fridge in Delhi")),
            ("areas", "Where we deliver", areas(c, "fridges")),
        ],
        faqs=[
            ("What temperature should my fridge be?",
             "4°C or colder, with the freezer at −18°C. Food poisoning bacteria multiply fastest between 5°C and 60°C, so a fridge running warmer than 5°C isn’t keeping food safe for long."),
            ("How long can cooked food stay in the fridge?",
             "Three to four days for most leftovers. Refrigerate cooked food within two hours, or one hour on a day above 32°C, and freeze what you won’t eat in time."),
            ("Is food in the fridge safe after a power cut?",
             "If the door stayed shut, food in the fridge stays safe for about four hours. A full freezer holds for about 48 hours and a half-full one for about 24. "
             "After four hours without power, throw away perishable food from the fridge."),
            ("Should I rent a single door or double door fridge?",
             (f"A single door (about 190 litres, {c.R('f1')} a month) suits one or two people. A double door ({c.R('f2')} a month) has a separate freezer and suits families."
              if both else "A single door suits one or two people; a double door, with a separate freezer, suits families.")),
            price_faq(c, ["f1", "f2"], "a fridge"),
        ])

# --------------------------------------------------------------------------------------------- washing machine
def g_wm_howto(c):
    wm2 = f" A fully automatic one is {c.R('wm2')} a month." if c.has("wm2") else ""
    return dict(
        answer=("To use a semi-automatic washing machine, fill the wash tub about two-thirds with water, add detergent, load the clothes and set the wash timer. "
                "Drain, rinse in clean water, then move the clothes to the spin tub, close the lid and set the spin timer. "
                f"Rentilla’s 6 kg semi-automatic machine is on rent for <strong>{c.R('wm1')} a month</strong>, delivered and installed free.{wm2}"),
        sections=[
            ("why", "Why a washing machine is worth having",
             "<p>Washing by hand takes time and effort every few days, and hand-wrung clothes take a long time to dry in the monsoon. A machine’s spin tub squeezes out much "
             f"more water; in humid months a weak spin leaves clothes damp and slow to dry ({ext(SRC['wm_spin'], 'Intex')}).</p>"
             "<p>A semi-automatic machine also works where water pressure is low or supply is irregular, because you can fill it with a hose or a bucket "
             f"({ext(SRC['wm_steps'], 'Bajaj Finserv')}).</p>"),
            ("before", "Before you start",
             "<ul><li><b>Sort the clothes:</b> whites, colours and delicates separately, and check the care labels.</li>"
             "<li><b>Empty the pockets</b> and close zips and hooks.</li>"
             "<li><b>Don’t overload.</b> A 6 kg machine takes 6 kg of dry clothes, and clothes need room to move around to get clean "
             f"({ext(SRC['wm_load'], 'Vijay Sales')}).</li>"
             "<li><b>Place it near a tap and a drain,</b> on a level floor, plugged into an earthed socket, with the drain hose hanging into the drain.</li></ul>"),
            ("steps", "How to use a semi-automatic washing machine, step by step",
             "<ol><li><b>Set the knob to wash.</b> Turn the drain selector to ‘wash’ so the water stays in the tub.</li>"
             f"<li><b>Fill the wash tub about two-thirds</b> with water, through the inlet hose or with a bucket ({ext(SRC['wm_fill'], 'Croma')}).</li>"
             f"<li><b>Add detergent</b> straight into the water in the wash tub ({ext(SRC['wm_steps'], 'Bajaj Finserv')}), in the amount on the pack.</li>"
             "<li><b>Add the clothes</b> and choose a wash program, such as gentle, normal or strong.</li>"
             "<li><b>Set the wash timer.</b> Timers usually run up to about 15 minutes; use less for lightly soiled clothes and more for dirty ones "
             f"({ext(SRC['wm_manual'], 'a typical user manual')}).</li>"
             "<li><b>Drain.</b> Turn the knob to ‘drain’ and let the dirty water out.</li>"
             "<li><b>Rinse.</b> Set it back to wash, refill with clean water, run the wash for a few minutes and drain again. Repeat if the water still looks soapy.</li>"
             "<li><b>Spin.</b> Move the clothes into the spin tub and spread them evenly so the machine doesn’t shake "
             f"({ext(SRC['wm_twin'], 'Croma')}). Put the inner cover on, close the lid and set the spin timer for a few minutes.</li>"
             f"<li><b>Wait for the spin tub to stop</b> completely before you open it or reach in ({ext(SRC['wm_care'], 'Intex')}).</li>"
             "<li><b>Finish up.</b> Hang the clothes, switch off and unplug, and leave both lids open for a while so the tubs dry and don’t smell.</li></ol>"),
            ("fully-automatic", "If you have a fully automatic machine",
             "<p>A fully automatic machine does all of this by itself. Load the clothes, add detergent to the dispenser, choose a program and press start: it fills, washes, "
             "rinses and spins without you moving anything. It needs a tap connection and a drain where it stands, and a detergent made for automatic machines.</p>"
             f"<p>Not sure which suits you? Our {c.gl('washing-machine-on-rent-delhi', 'washing machine rental guide')} compares semi and fully automatic machines.</p>"),
            ("care", "Cleaner clothes and a fresher machine",
             f"<ul><li><b>Clean the lint filter</b> every few washes ({ext(SRC['wm_care'], 'Intex')}).</li>"
             "<li><b>Use the right amount of detergent.</b> More doesn’t clean better; it leaves residue that needs extra rinsing.</li>"
             "<li><b>Go gently with delicates</b> and follow the care label.</li>"
             "<li><b>Leave the lids open</b> after each wash so the tubs dry out.</li>"
             "<li><b>If it leaks, won’t drain or won’t spin,</b> stop and message us. Repairs are free while you rent.</li></ul>"),
            ("rentilla-machines", "Rentilla’s washing machines",
             cards(c, ["wm1", "wm2"], {"wm1": "6 kg, on wheels, multiple wash programs", "wm2": "Fully automatic: load it and go"})),
            ("rent", "Renting a washing machine from Rentilla",
             ex_rent(c, ["wm1", "wm2"], "Rentilla’s washing machines", "We deliver it, connect it and check that it fills, washes and drains.",
                     "washing-machine-on-rent-delhi", "renting a washing machine in Delhi")),
            ("areas", "Where we deliver", areas(c, "washing machines")),
        ],
        faqs=[
            ("How much water should I fill in a semi-automatic washing machine?",
             "About two-thirds of the wash tub, or the level your machine’s manual recommends for the size of the load."),
            ("How long should I set the wash timer?",
             "Most semi-automatic timers go up to about 15 minutes. Use a shorter wash for lightly soiled clothes and the full time for heavily soiled ones, then spin for a few minutes."),
            ("Can I fill a semi-automatic machine with a bucket?",
             "Yes. You can fill the wash tub with a hose or a bucket, which is why semi-automatic machines work well where water pressure is low."),
            ("Why does my washing machine shake during the spin?",
             "Usually because the clothes are bunched on one side of the spin tub. Stop it, spread the clothes evenly and start the spin again."),
            price_faq(c, ["wm1", "wm2"], "a washing machine"),
        ])

# --------------------------------------------------------------------------------------------- geyser
def g_geyser_power(c):
    k15, k25 = kwh_heat(15, 15, 45), kwh_heat(25, 15, 45)
    mins = round(k15 / 2 * 60)
    u1 = k15 * 30
    rows = [[label, f"about {k15 * n * 30:.0f}"] + [inr(k15 * n * 30 * r) for r in EX_RATES]
            for n, label in ((1, "1 tankful"), (2, "2 tankfuls"), (3, "3 tankfuls"))]
    cost = ("<p>For a 15-litre tank heated from 15°C to 45°C, at three of Delhi’s slab rates:</p>"
            + table(["Hot water a day", "Units a month", "At ₹3", "At ₹4.50", "At ₹6.50"], rows))
    slabs = table(["Units used in the month", "Energy charge per unit"], [[a, f"₹{r:.2f}"] for a, r in DELHI_SLABS])
    return dict(
        answer=(f"Heating a 15-litre geyser tank from 15°C to 45°C takes about {k15:.1f} kWh, which is half a unit of electricity. One tankful a day comes to about "
                f"<strong>{u1:.0f} units a month</strong>: roughly {inr(u1 * 3)} to {inr(u1 * 6.5)} at Delhi’s slab rates, before fixed charges and surcharges. "
                "Colder water, a hotter setting or leaving it on all day push that up. "
                f"Rentilla’s wall-mount geyser is on rent for <strong>{c.R('gy')} a month</strong>, installed free."),
        sections=[
            ("why", "Why a geyser is essential in a Delhi winter",
             "<p>From December to February, the water in rooftop tanks and pipes gets cold, and a cold bath at 7 a.m. is nobody’s idea of fun. A storage geyser heats "
             "a tankful in minutes and keeps it hot for hours, so a family can bathe one after another in the morning.</p>"
             "<p>It’s also often the biggest addition to a winter electricity bill, so it’s worth knowing what it uses.</p>"),
            ("units", "How much electricity a geyser uses",
             "<p>The energy depends on how much water you heat and by how many degrees, not on the brand. Heating a litre of water by 1°C takes about 4.2 kilojoules, so:</p>"
             f"<ul><li>A <b>15-litre tank</b> heated from 15°C to 45°C needs about <b>{k15:.2f} kWh</b>, about half a unit.</li>"
             f"<li>A <b>25-litre tank</b> needs about {k25:.2f} kWh for the same job.</li>"
             f"<li>With a 2,000-watt heating element, common on 15-litre geysers, a full 15-litre tank heats in about {mins} minutes.</li></ul>"
             "<p>Two things add to that. Colder winter water needs more heat, and a geyser left switched on keeps replacing the heat its tank loses. "
             "In a test of 25-litre storage geysers published by India’s Department of Consumer Affairs, every model lost less than about 0.7 kWh over 24 hours while standing "
             f"({ext(SRC['standing_loss'], 'Department of Consumer Affairs')}).</p>"),
            ("cost", "What a geyser costs to run in Delhi", cost
             + "<p>Which column applies depends on your home’s total use for the month, not just the geyser: Delhi charges by slab, so the geyser’s units cost "
               "whatever your top slab costs.</p>" + slabs
             + f"<p>Energy charges for Delhi homes ({ext(SRC['delhi_tariff'], 'Housing.com')}). Your bill also adds fixed charges, a power purchase adjustment charge (PPAC) "
               "and taxes. Delhi’s power subsidy has made the first 200 units free for households that opt in, with half off for homes using 201–400 units, so check "
               "what your bill shows. In winter, a geyser can be what pushes a home over 200 units.</p>"),
            ("save", "How to cut your geyser’s bill",
             "<ul><li><b>Switch it on 15–20 minutes before you need hot water</b> and off when you’re done, instead of leaving it on all day.</li>"
             "<li><b>Heat it only as hot as you need.</b> If your geyser has a temperature knob, a lower setting uses less power and is safer.</li>"
             "<li><b>Bathe one after another</b> so one heating serves the whole family before the tank cools.</li>"
             "<li><b>Use a bucket:</b> a bucket bath uses less hot water than a long shower.</li>"
             "<li><b>Fix dripping hot taps:</b> every drip is water you paid to heat.</li>"
             f"<li><b>Look for the BEE star label:</b> electric storage geysers sold in India carry one, and more stars mean less heat lost ({ext(SRC['bee'], 'BEE')}).</li></ul>"),
            ("safety", "Use it safely",
             "<p>Make sure the geyser’s power point is earthed and protected by an MCB, and switch it off if you see a leak or the water comes out far too hot. "
             f"Our {c.gl('geyser-on-rent-delhi', 'geyser rental guide')} covers installation and safety in more detail.</p>"),
            ("rentilla-geyser", "Rentilla’s wall-mount geyser",
             cards(c, ["gy"], {"gy": "Wall-mounted, fast heating, installed free"})
             + "<p>Our 6-month plan covers a whole winter: rent it in October and it runs to March, then keep it month to month or return it.</p>"),
            ("rent", "Renting a geyser from Rentilla",
             ex_rent(c, ["gy"], "Rentilla’s wall-mount geyser", "We mount it, connect it to your water lines and check that it heats.",
                     "geyser-on-rent-delhi", "renting a geyser in Delhi")),
            ("areas", "Where we deliver", areas(c, "geysers")),
        ],
        faqs=[
            ("How many units does a geyser use in a day?",
             f"Heating a 15-litre tank from 15°C to 45°C takes about {k15:.1f} kWh, about half a unit. A home that heats one to three tankfuls a day uses about half a unit "
             "to one and a half units a day, plus some heat lost if the geyser is left on."),
            ("How long does a geyser take to heat water?",
             f"A 15-litre geyser with a 2,000-watt element takes about {mins} minutes to heat a full tank from 15°C to 45°C. Colder water takes longer."),
            ("Should I leave the geyser on all day?",
             "No. A switched-on geyser keeps reheating to replace the heat its tank loses. Switch it on 15–20 minutes before you need hot water and off afterwards."),
            ("How much does a geyser add to an electricity bill in Delhi?",
             f"About {u1:.0f} units a month for one tankful a day: roughly {inr(u1 * 3)} at ₹3 a unit to {inr(u1 * 6.5)} at ₹6.50, before fixed charges, PPAC and taxes."),
            price_faq(c, ["gy"], "a geyser"),
        ])

# --------------------------------------------------------------------------------------------- gas stove
def g_lpg_save(c):
    return dict(
        answer=("You can make an LPG cylinder last longer by cooking in a pressure cooker, soaking dal and rice first, covering your pans, turning the flame down once "
                "food boils, matching the burner to the vessel and keeping the burners clean so the flame burns blue. Pressure cooking alone saves about 20% of the gas "
                "for rice and about half for soaked pulses and vegetables, according to Petroleum Conservation Research Association figures. "
                f"Rentilla’s 2 and 3 burner stoves come with a safety pipe and regulator, on rent from <strong>{price_from(c, ['g2', 'g3'])} a month</strong>."),
        sections=[
            ("why", "Why saving LPG is worth the effort",
             "<p>The gas stove is the one appliance an Indian kitchen uses every day, so small habits add up over a cylinder. The same habits cut cooking time, "
             "and a well-kept stove with clean burners is safer to use.</p>"),
            ("tips", "10 ways to save LPG gas",
             "<ol><li><b>Use a pressure cooker.</b> Pressure cooking saves about 20% of the gas on rice, 46% on soaked pulses and 50–70% on vegetables "
             f"({ext(SRC['pcra_pressure'], 'PCRA figures, via SuperGas')}). Indian Oil suggests separators so rice, dal and vegetables cook together "
             f"({ext(SRC['ioc_cooker'], 'Free Press Journal')}).</li>"
             "<li><b>Soak first.</b> Soaked dal, rajma, chana and rice cook faster.</li>"
             "<li><b>Cover the pan.</b> A lid keeps the heat in and food cooks sooner.</li>"
             "<li><b>Turn the flame down once it boils.</b> A rolling boil doesn’t cook food faster than a steady simmer.</li>"
             "<li><b>Keep the flame under the vessel.</b> Flames licking up the sides mean the flame is too high "
             f"({ext(SRC['flame_size'], 'Free Press Journal')}). Use the small burner for small pans.</li>"
             "<li><b>Use wide, flat-bottomed vessels,</b> which sit over more of the flame.</li>"
             f"<li><b>Keep burners clean</b> so you get a blue flame ({ext(SRC['blue_flame'], 'Sri Lanka Sustainable Energy Authority')}).</li>"
             "<li><b>Get everything ready before you light the stove:</b> chopped, measured and within reach.</li>"
             "<li><b>Use only as much water as you need.</b> Extra water is extra gas to boil it.</li>"
             "<li><b>Switch off a minute early</b> and let the heat in the vessel finish the job.</li></ol>"),
            ("flame", "What your flame colour tells you",
             "<p>A healthy LPG flame is blue. A yellow or orange flame means the gas isn’t burning completely, usually because food or grease is blocking the burner holes "
             f"({ext(SRC['yellow_flame'], 'DeshGujarat')}). You waste gas, blacken your pans with soot and get less heat, and gas that burns poorly gives off more "
             "carbon monoxide, so keep the kitchen ventilated.</p>"),
            ("clean", "How to clean gas stove burners",
             "<ol><li>Turn off the burners and the regulator, and let everything cool.</li>"
             "<li>Lift off the pan supports and the burner caps.</li>"
             "<li>Soak the caps in warm soapy water for 15–20 minutes.</li>"
             "<li>Scrub them with an old toothbrush, and clear any blocked holes with a pin.</li>"
             "<li>Rinse and dry them completely before you put them back: a wet burner won’t light evenly.</li>"
             "<li>Wipe the stove top, without letting water run into the burner openings.</li>"
             "<li>Light each burner and check for an even blue flame. If it stays yellow or uneven, message us.</li></ol>"),
            ("safety", "Gas safety in brief",
             "<p>Use the safety pipe that comes with the stove, keep it away from the flame, and turn the regulator off after cooking and at night. If you smell gas, "
             "don’t touch any electrical switch: turn off the regulator, open the doors and windows, and call the LPG emergency helpline, 1906 "
             f"({ext(SRC['lpg'], 'PMUY consumer guidance')}). There’s more in our {c.gl('gas-stove-on-rent-delhi', 'gas stove rental guide')}.</p>"),
            ("rentilla-stoves", "Rentilla’s 2 and 3 burner stoves",
             cards(c, ["g2", "g3"], {"g2": "With safety pipe and regulator", "g3": "With safety pipe and regulator: for family cooking"})
             + "<p>You’ll need your own LPG connection: the cylinder comes from your gas distributor. If your flat has piped natural gas (PNG), tell us before delivery, "
               "because stoves made for LPG need different burner jets to run on PNG.</p>"),
            ("rent", "Renting a gas stove from Rentilla",
             ex_rent(c, ["g2", "g3"], "Rentilla’s gas stoves", "Each comes with a safety pipe and regulator.", "gas-stove-on-rent-delhi", "renting a gas stove in Delhi")),
            ("areas", "Where we deliver", areas(c, "gas stoves")),
        ],
        faqs=[
            ("How can I make my LPG cylinder last longer?",
             "Cook in a pressure cooker, soak dal and rice, cover your pans, turn the flame down once food boils, match the burner to the vessel and keep the burners clean."),
            ("Why is my gas stove flame yellow?",
             "Usually because the burner holes are blocked and the gas isn’t burning completely. Clean the burner caps; if the flame stays yellow, get the stove checked."),
            ("How much gas does a pressure cooker save?",
             "According to PCRA figures, about 20% on rice, 46% on soaked pulses and 50–70% on vegetables, compared with cooking in an open pan."),
            ("Does Rentilla’s stove come with an LPG cylinder?",
             "No. You need your own LPG connection from a gas distributor. The stove comes with a safety pipe and regulator."),
            price_faq(c, ["g2", "g3"], "a gas stove"),
        ])

# --------------------------------------------------------------------------------------------- microwave
def g_mw_safe(c):
    myths = table(["Myth", "Fact"], [
        ["Microwaved food becomes radioactive", f"It doesn’t. The microwaves are absorbed by the food and turned into heat ({ext(SRC['epa_mw'], 'US EPA')})."],
        ["Microwaves leak out while it runs", "Ovens are built to keep the microwaves inside, and safety interlocks switch them off when the door opens. "
         f"Only a damaged door, hinge or seal is a concern ({ext(SRC['fda_mw'], 'FDA')})."],
        ["Microwaves cook food from the inside out", "They heat the outer layer first, and the heat then spreads to the centre. That’s why stirring and standing time matter."],
        ["Any bowl will do", "Use glass, ceramic or plastic marked microwave-safe. Never steel, foil or plates with metallic rims."]])
    return dict(
        answer=("Yes, microwave cooking is safe. A microwave oven heats food with non-ionising radiation that doesn’t make food radioactive, and safety interlocks stop "
                "the microwaves the moment the door opens. The real risks are burns from overheated food or liquids and food that’s heated unevenly, which you avoid by "
                "stirring, letting it stand and checking it’s steaming hot. "
                f"Rentilla’s microwave oven is on rent for <strong>{c.R('mw')} a month</strong>."),
        sections=[
            ("why", "Why a microwave earns its place in the kitchen",
             "<p>A microwave reheats last night’s dal in a couple of minutes, defrosts frozen food and steams vegetables with no pan to wash. For students and working "
             "people, it turns a fridge full of leftovers into quick meals, and it saves gas for the cooking that needs a flame.</p>"),
            ("myths", "Microwave myths and facts", myths
             + f"<p>Most injuries from microwave ovens are burns from overheated food or liquids ({ext(SRC['epa_mw'], 'US EPA')}), which is where the care below comes in.</p>"),
            ("reheat", "How to reheat food safely in a microwave",
             f"<ul><li><b>Cover the dish loosely</b> so steam can escape, and don’t let plastic wrap touch the food ({ext(SRC['ucsf_mw'], 'UCSF')}).</li>"
             "<li><b>Stir or turn the food halfway through:</b> microwaves heat unevenly.</li>"
             f"<li><b>Let it stand for a few minutes</b> after the beep, because cooking carries on while it stands ({ext(SRC['clemson_mw'], 'Clemson University')}).</li>"
             "<li><b>Reheat leftovers until steaming hot</b> all the way through, 74°C if you have a food thermometer, and reheat them only once "
             f"({ext(SRC['hc_mw'], 'Health Canada')}).</li>"
             f"<li><b>Don’t overheat water or milk</b> in a smooth cup: superheated liquid can erupt and scald ({ext(SRC['fda_mw'], 'FDA')}).</li>"
             f"<li><b>Don’t warm baby bottles or baby food</b> in a microwave ({ext(SRC['ucsf_mw'], 'UCSF')}).</li></ul>"
             f"<p>Storing the food right matters as much as reheating it: our {c.gl('fridge-temperature-food-safety', 'fridge and food safety guide')} covers how long leftovers keep.</p>"),
            ("what-to-make", "What you can make in a solo microwave",
             "<p>A solo microwave heats, reheats, defrosts and cooks simple dishes. Everyday uses:</p>"
             "<ul><li>Reheating dal, sabzi, rice and rotis (sprinkle a little water on rice and cover it)</li>"
             "<li>Steaming vegetables or boiling potatoes in a covered bowl with a little water</li>"
             "<li>Quick poha, upma or instant noodles in a deep microwave-safe bowl</li>"
             "<li>Scrambled eggs, stirred every 30 seconds (never microwave an egg in its shell: it can burst)</li>"
             "<li>Defrosting frozen food, which you then cook straight away</li></ul>"
             "<p>For baking or grilling you need a convection or grill model; ours is a solo microwave for heating and quick cooking.</p>"),
            ("care", "Keeping your microwave safe and clean",
             "<ul><li>Never run it empty.</li>"
             "<li>No steel utensils, foil or plates with metallic rims.</li>"
             "<li>Wipe spills after each use. To loosen dried splashes, heat a bowl of water with a slice of lemon for two or three minutes, then wipe.</li>"
             "<li>Keep the vents clear and plug it into an earthed socket.</li>"
             "<li>If the door doesn’t close properly, it sparks or it stops heating, stop using it and message us. Repairs are free while you rent.</li></ul>"),
            ("rentilla-microwave", "Rentilla’s microwave oven",
             cards(c, ["mw"], {"mw": "Solo microwave: heating, reheating and quick cooking"})
             + f"<p>More on what’s included in our {c.gl('microwave-on-rent-delhi', 'microwave rental guide')}.</p>"),
            ("rent", "Renting a microwave from Rentilla",
             ex_rent(c, ["mw"], "Rentilla’s microwave oven", "We deliver it and check that it heats.", "microwave-on-rent-delhi", "renting a microwave in Delhi")),
            ("areas", "Where we deliver", areas(c, "microwaves")),
        ],
        faqs=[
            ("Is microwave food bad for health?",
             "No. Microwaves don’t make food radioactive or toxic; they just heat it. Heat food evenly, use microwave-safe dishes and reheat leftovers until steaming hot."),
            ("Is it safe to stand near a microwave while it runs?",
             "A microwave in good condition keeps the microwaves inside. Don’t use one with a damaged door, hinge or seal, and avoid standing pressed up against it while it runs."),
            ("Can I put steel utensils in a microwave?",
             "No. Metal reflects microwaves and can spark. Use glass, ceramic or plastic marked microwave-safe."),
            ("How do I reheat rice and dal in a microwave?",
             "Cover them, add a splash of water to the rice, stir halfway and heat until steaming hot all the way through. Let them stand for a minute or two before eating."),
            price_faq(c, ["mw"], "a microwave"),
        ])

# --------------------------------------------------------------------------------------------- air cooler
def g_cooler_dengue(c):
    return dict(
        answer=("Empty, scrub and dry your air cooler’s tank once a week before you refill it. Dengue mosquitoes breed in clean standing water, and Delhi’s dengue "
                "advisories ask every household to clean coolers weekly. Looked after like this, a cooler is one of the cheapest ways to cool a room in dry heat: evaporative "
                "coolers use about a quarter of the energy of central air conditioning. "
                f"Rentilla’s portable air cooler is on rent for <strong>{c.R('co')} a month</strong>."),
        sections=[
            ("why", "Why a cooler is essential in a dry Delhi summer",
             "<p>A cooler cools air by evaporating water, which works best when the air is dry, like Delhi’s April-to-June heat. It also pulls in fresh outside air "
             "instead of recirculating the same air. The US Department of Energy puts evaporative coolers at about a quarter of the energy use of central air "
             f"conditioning ({ext(SRC['doe_evap'], 'US Department of Energy')}).</p>"
             "<p>The catch: in humid weather they cool less and add moisture to the room, and their tanks need weekly care.</p>"),
            ("dengue", "Coolers and dengue: why weekly cleaning matters",
             "<p>The Aedes mosquito that spreads dengue breeds in clean, stagnant water, and an uncleaned cooler tank is an ideal spot. Aedes bites during the day and "
             f"can fly up to about 400 metres ({ext(SRC['aedes'], 'NCVBDC, Government of India')}), so one neglected cooler can affect a whole building.</p>"
             "<p>That’s why Delhi’s dengue advisories ask everyone to empty, scrub and dry coolers every week before refilling them, and to paint the inside of coolers "
             f"before summer ({ext(SRC['dengue'], 'Delhi government advisory')}). Health departments often suggest one ‘dry day’ a week, usually Sunday, for the job "
             f"({ext(SRC['dry_day'], 'district advisory')}).</p>"),
            ("clean", "How to clean an air cooler, step by step",
             "<ol><li>Switch off and unplug the cooler.</li>"
             "<li>Drain the tank completely through the drain plug, or empty it.</li>"
             "<li>Scrub the walls, base and corners of the tank with a brush and mild detergent: mosquito eggs stick to the sides.</li>"
             "<li>Rinse with clean water and drain again.</li>"
             "<li>Dry the tank completely with a cloth before refilling.</li>"
             "<li>Rinse the cooling pads with water to wash off dust, and let them dry.</li>"
             "<li>Check that the pump’s filter isn’t clogged.</li>"
             "<li>Refill with fresh water, then switch on the fan and the pump.</li></ol>"),
            ("use", "Getting more cooling from your cooler",
             "<ul><li>Put it at or near an open window so it draws in fresh outside air, and keep a door or window open on the other side so humid air can escape.</li>"
             f"<li>Run a ceiling fan with it to spread the cool air; our {c.gl('ceiling-fan-power-consumption', 'ceiling fan guide')} shows what a fan costs to run.</li>"
             "<li>On humid monsoon days, use fan mode without water: wet pads only add moisture.</li>"
             "<li>Keep the tank topped up, and switch off the pump when it runs low.</li></ul>"
             f"<p>More tips, and when a cooler beats an AC, in our {c.gl('air-cooler-on-rent-delhi', 'air cooler rental guide')}.</p>"),
            ("season-end", "At the end of summer",
             "<p>When you stop using the cooler, drain it, scrub it and leave it completely dry. A cooler left with water in it can breed mosquitoes right through the "
             "post-monsoon dengue season.</p>"),
            ("rentilla-cooler", "Rentilla’s portable air cooler",
             cards(c, ["co"], {"co": "Portable, no installation"})
             + "<p>It needs no installation: plug it in and fill the tank. On our 6-month plan, a cooler rented in April covers the summer and the monsoon, to September.</p>"),
            ("rent", "Renting an air cooler from Rentilla",
             ex_rent(c, ["co"], "Rentilla’s portable air cooler", "We deliver it and check that the fan and pump work.", "air-cooler-on-rent-delhi", "renting an air cooler in Delhi")),
            ("areas", "Where we deliver", areas(c, "coolers")),
        ],
        faqs=[
            ("How often should I clean my air cooler?",
             "Once a week: empty it, scrub the tank, dry it and refill it with fresh water. Delhi’s dengue advisories ask for this every week."),
            ("Can dengue mosquitoes breed in a cooler?",
             "Yes. The Aedes mosquito breeds in clean, stagnant water, and a cooler tank that isn’t emptied is an ideal spot."),
            ("Does an air cooler work in the monsoon?",
             "Less well. Coolers work by evaporation, which slows when the air is humid, and they add moisture to the room. On humid days, use fan mode without water."),
            ("Does Rentilla’s cooler need installation?",
             "No. It’s portable: plug it in, fill the tank and switch it on."),
            price_faq(c, ["co"], "an air cooler"),
        ])

# --------------------------------------------------------------------------------------------- ceiling fans
def g_fan_power(c):
    w = 75
    u10 = w * 10 * 30 / 1000
    speeds = table(["Speed", "Regular fan", "BEE 5-star fan"], [
        ["1", "14 W", "12 W"], ["2", "26 W", "24 W"], ["3", "39 W", "30 W"], ["4", "48 W", "40 W"], ["5 (top)", "76 W", "55 W"]])
    rows = [[f"{h} hours", f"about {w * h * 30 / 1000:.0f}"] + [inr(w * h * 30 / 1000 * r) for r in EX_RATES] for h in (6, 10, 14)]
    cost = (f"<p>For one {w} W fan at top speed, at three of Delhi’s slab rates:</p>"
            + table(["Use a day", "Units a month", "At ₹3", "At ₹4.50", "At ₹6.50"], rows))
    return dict(
        answer=(f"A regular ceiling fan draws about {w} watts at top speed, so running one for 10 hours a day uses about <strong>{u10:.0f} units a month</strong>: "
                f"roughly {inr(u10 * 3)}–{inr(u10 * 6.5)} at Delhi’s slab rates. At a lower speed it uses much less, and because fans cool people, not rooms, switching "
                "them off in empty rooms is the easiest saving. "
                f"Rentilla’s ceiling fans come as a set of two for <strong>{c.R('fan')} a month</strong>, installed free."),
        sections=[
            ("why", "Why ceiling fans are essential",
             "<p>A ceiling fan doesn’t lower the room’s temperature. It moves air across your skin, which makes you feel cooler, and that makes it the cheapest cooling "
             "there is. With a fan running, people with air conditioning can set the thermostat about 2°C (4°F) higher with no loss of comfort "
             f"({ext(SRC['doe_fans'], 'US Department of Energy')}). With a cooler, a fan spreads the cool air around the room.</p>"),
            ("watts", "How much power a ceiling fan uses", speeds
             + f"<p>Typical figures for a 1200 mm fan, from a fan maker ({ext(SRC['fan_speeds'], 'Crompton')}). An older induction fan typically uses about 75 W at top "
               f"speed, and improved designs bring that down to around 53 W ({ext(SRC['fan_ceew'], 'CEEW')}). BLDC fans can run on about 28–35 W "
               f"({ext(SRC['fan_bldc'], 'Bajaj Finserv')}). Since January 2023, every ceiling fan sold in India must carry a BEE star label.</p>"),
            ("cost", "What a fan costs to run in Delhi", cost
             + f"<p>Delhi charges by slab, so a fan’s units cost whatever your top slab costs; our {c.gl('geyser-electricity-consumption', 'geyser electricity guide')} "
               f"lists the slab rates and the power subsidy. Two fans running 10 hours a day use about {2 * u10:.0f} units a month.</p>"),
            ("save", "How to save power with ceiling fans",
             f"<ul><li><b>Switch fans off when you leave a room:</b> they cool people, not rooms ({ext(SRC['doe_fans'], 'US Department of Energy')}).</li>"
             "<li><b>Use a lower speed when it’s enough.</b> At speed 3, a regular fan uses about half its top-speed power.</li>"
             "<li><b>Mind the regulator.</b> Conventional fans control speed through capacitor or resistor-based regulators, which lose some power in the regulator "
             f"itself ({ext(SRC['fan_regulator'], 'Department of Consumer Affairs')}).</li>"
             "<li><b>Wipe the blades</b> every few weeks in dusty months; dust makes a fan work harder and wobble.</li>"
             "<li><b>With an AC,</b> run the fan and set the AC about 2°C higher.</li>"
             f"<li><b>With a cooler,</b> run the fan to spread the cool air. Keep the cooler clean, too: see our {c.gl('air-cooler-cleaning-dengue', 'cooler cleaning guide')}.</li></ul>"),
            ("rentilla-fans", "Rentilla’s ceiling fans",
             cards(c, ["fan"], {"fan": "A set of two, installed free"})
             + f"<p>Our {c.gl('ceiling-fan-on-rent-delhi', 'ceiling fan rental guide')} explains what installation needs.</p>"),
            ("rent", "Renting ceiling fans from Rentilla",
             ex_rent(c, ["fan"], "A set of two Rentilla ceiling fans", "We install both and check that they run smoothly.", "ceiling-fan-on-rent-delhi",
                     "renting ceiling fans in Delhi")),
            ("areas", "Where we deliver", areas(c, "ceiling fans")),
        ],
        faqs=[
            ("How many units does a ceiling fan use per day?",
             f"A regular {w} W fan running 10 hours at top speed uses {w * 10 / 1000:.2f} units a day, about {u10:.0f} a month. A 5-star or BLDC fan uses less."),
            ("Does a fan use less electricity at low speed?",
             "Yes. A regular fan that draws about 76 W at top speed draws about 39 W at speed 3 and 14 W at speed 1."),
            ("Should I leave the fan on when I leave the room?",
             "No. Fans cool people, not rooms, so a fan in an empty room only adds to your bill."),
            ("What is a BLDC fan?",
             "A fan with a brushless DC motor and electronic speed control. BLDC fans can run on about 28–35 W at top speed, against about 75 W for an older induction fan."),
            price_faq(c, ["fan"], "ceiling fans"),
        ])

# ---------------------------------------------------------------------------------------------
# City guides: Haridwar. Local, informational posts that link to the city page (/rent/haridwar/), which
# targets "furniture & appliances on rent in Haridwar" itself, so the two don't compete.
# Facts are checked against the sources linked in each post (state and district sites where possible).
# ---------------------------------------------------------------------------------------------
HW = "haridwar"
SRC.update({
    "iie": "https://siidcul.com/integrated-industrial-estate-haridwar",
    "bhel": "https://haridwar.nic.in/?p=23417",
    "nigam": "https://nnharidwar.uk.gov.in/?p=6618",
    "shivalik": "https://en.wikipedia.org/wiki/Shivalik_Nagar",
    "ranipur": "https://en.wikipedia.org/wiki/Ranipur,_Uttarakhand",
    "kankhal": "https://www.incredibleindia.gov.in/en/uttarakhand/haridwar/daksh-mahadev-temple-and-sati-kund",
    "uop": "https://universityofpatanjali.com/Campus-Overview.php",
    "kumbh": "https://deccanchronicle.com/nation/haridwar-kumbh-2027-to-be-held-from-january-14-to-april-20-1920343",
    "kumbh_dates": "https://oneindia.com/india/kumbh-mela-2027-preparations-haridwar-012-7929357.html",
    "kanwar": "https://www.businesstoday.in/india/story/kanwar-yatra-2026-delhi-haridwar-highway-reserved-for-kanwariyas-check-list-of-traffic-restrictions-here-545692-2026-07-29",
    "tenant_act": "https://newsable.asianetnews.com/india/uttarakhand-police-to-enforce-strict-tenant-verification-boost-safety-articleshow-lid8dwe",
    "tenant_portal": "https://policecitizenportal.uk.gov.in/Citizen/AboutCitizen.aspx",
    "homestay_rules": "https://www.gktoday.in/uttarakhand-notifies-revised-homestay-rules/",
    "utdb": "https://uttarakhandtourism.gov.in/",
    "climate": "https://www.weather-atlas.com/en/india/haridwar-climate",
    "imd": "https://city.imd.gov.in/citywx/city_weather.php?id=99918",
})
KUMBH = "14 January to 20 April 2027"
HW_LOCKIN = ("How long do I have to rent for?",
             "Six months is the minimum. After that you can keep the items month to month for as long as you like, or return them.")

def hw_terms(c):
    return (f"<p>In Haridwar the minimum order is {c.min_order} a month in rent, and a complete 1 BHK package from {c.package_from} a month already covers it. "
            "Delivery, assembly and installation are free, repairs are free for as long as you rent, and you pay the first month’s rent and the refundable "
            "deposit (two months’ rent) only once everything is installed and working. There is one plan: a 6-month lock-in, then month to month.</p>")

def g_hw_areas(c):
    k_html, k_total = kit(c, [("db66", 1), ("m63", 2), (("w2", "w1", "a1"), 1), ("s3", 1), ("f1", 1), ("wm1", 1), ("g2", 1), ("fan", 1)], HW)
    return dict(
        answer=("The best area to live in Haridwar depends on where you work. <strong>Shivalik Nagar</strong> and the colonies around "
                "<strong>BHEL Ranipur</strong> suit people working at SIDCUL or BHEL. <strong>Jwalapur</strong> puts the city’s busiest market on your doorstep, "
                "<strong>Kankhal</strong> is older and more residential, and <strong>Bahadrabad</strong> works if you travel towards Roorkee. "
                f"Wherever you settle, you can furnish the flat on rent, with complete packages from {c.package_from} a month."),
        sections=[
            ("how-to-choose", "How to choose an area in Haridwar",
             f"<p>Haridwar is several towns grown into one. The municipality was formed in 1868 by merging Haridwar, Kankhal and Jwalapur "
             f"({ext(SRC['nigam'], 'Nagar Nigam Haridwar')}). The BHEL township at Ranipur came up in the early 1960s, and the SIDCUL industrial estate next to it in the early 2000s, "
             "about 10 km from the old city and its ghats. So the right area comes down to three questions:</p>"
             "<ul><li><b>Where will you work?</b> If it’s SIDCUL or BHEL, living near Shivalik Nagar saves you a daily drive across the city. "
             "If it’s in the old town, near the station or the ghats, look at Jwalapur, Kankhal or the city centre.</li>"
             f"<li><b>How much crowd can you live with?</b> The lanes near Har Ki Pauri and the ghats fill up on bathing days and festivals, and the Kumbh Mela runs from {KUMBH}.</li>"
             "<li><b>What do you need nearby?</b> Markets, schools, hospitals and a railway station. Around BHEL Ranipur, the nearest railway stations are Jwalapur and Haridwar.</li></ul>"),
            ("shivalik-nagar", "Shivalik Nagar: closest to SIDCUL and BHEL",
             f"<p>Shivalik Nagar was developed in the 1980s by the state housing board as a residential colony for BHEL employees. It sits right next to the SIDCUL "
             f"Integrated Industrial Estate, about 10 km from Haridwar city ({ext(SRC['shivalik'], 'Wikipedia')}), and is laid out in residential clusters. "
             "Being right next to the industrial estate, it is the most convenient base for people who work in its factories and offices.</p>"
             "<ul><li><b>Good for:</b> SIDCUL and BHEL staff, shift workers, and families who want a planned colony.</li>"
             "<li><b>Keep in mind:</b> you’re about 10 km from the station and the ghats, so trips into the old city take planning, especially on festival days.</li></ul>"
             f"<p>Starting a job at the industrial estate? Read our guide to <a href=\"{c.guide('living-near-sidcul-haridwar')}\">living near SIDCUL Haridwar</a>.</p>"),
            ("bhel-ranipur", "BHEL Ranipur: the township and around it",
             f"<p>BHEL’s township at Ranipur was built around the company’s Haridwar works, which today has two plants: the Heavy Electrical Equipment Plant and "
             f"the Central Foundry Forge Plant ({ext(SRC['bhel'], 'Haridwar district administration')}). The area has schools including Kendriya Vidyalaya BHEL and "
             f"Delhi Public School Ranipur, and its nearest railway stations are Jwalapur and Haridwar ({ext(SRC['ranipur'], 'Wikipedia')}).</p>"
             "<ul><li><b>Good for:</b> BHEL employees, and families who want schools close by.</li>"
             "<li><b>Keep in mind:</b> housing inside public-sector townships is usually allotted to employees. If you don’t work for BHEL, look at the private colonies around it, such as Shivalik Nagar.</li></ul>"),
            ("jwalapur", "Jwalapur: the busiest market",
             "<p>Jwalapur is one of the three old towns that make up Haridwar, and it is the city’s main shopping and trading area. It has its own railway station "
             "and is about 5 km from Shivalik Nagar, so it also works for people who are employed at SIDCUL but want shops, banks and services within walking distance.</p>"
             "<ul><li><b>Good for:</b> everyday convenience: markets, banks and services nearby.</li>"
             "<li><b>Keep in mind:</b> it’s busy. Look at the lane outside your building before you sign: a narrow lane makes moving in, and every delivery after that, harder.</li></ul>"),
            ("kankhal", "Kankhal and Jagjeetpur: older and more residential",
             f"<p>Kankhal, about 4 km from central Haridwar, is one of the city’s oldest neighbourhoods. It is known for the Daksh Mahadev temple and Sati Kund "
             f"({ext(SRC['kankhal'], 'Incredible India')}), and for its ashrams and old havelis. Jagjeetpur is about 2 km from Kankhal.</p>"
             "<ul><li><b>Good for:</b> families and long-stay residents who want a settled, residential feel close to the river.</li>"
             "<li><b>Keep in mind:</b> the temple area gets very busy in Sawan and on Mahashivratri, and Mahashivratri on 6 March 2027 is also one of the Kumbh Mela’s three Amrit Snan days.</li></ul>"),
            ("bahadrabad", "Bahadrabad and the Roorkee road",
             f"<p>Bahadrabad sits on the Delhi–Haridwar highway between Haridwar and Roorkee. Patanjali Yogpeeth and the University of Patanjali are here, "
             f"about 18 km from Haridwar and 12 km from Roorkee ({ext(SRC['uop'], 'University of Patanjali')}).</p>"
             f"<ul><li><b>Good for:</b> people working or studying at Patanjali, and anyone who travels to <a href=\"{c.city('roorkee')}\">Roorkee</a> often.</li>"
             "<li><b>Keep in mind:</b> it’s a highway location, so you’ll drive or take a bus for most errands, and the highway is crowded during the Kanwar Yatra every Sawan.</li></ul>"),
            ("city-centre", "Near Har Ki Pauri and the station",
             "<p>The old city between Haridwar Junction and Har Ki Pauri, around Upper Road, Moti Bazar and Bada Bazar, is the heart of Haridwar’s pilgrim trade. "
             "Living here puts the station, the ghats and the old markets on your doorstep.</p>"
             "<ul><li><b>Good for:</b> people working in hotels, ashrams, shops or travel, and anyone who wants to live close to the Ganga.</li>"
             f"<li><b>Keep in mind:</b> it’s the most crowded part of the city on bathing days. If you’re moving in early 2027, plan the day around the "
             f"{ext(SRC['kumbh_dates'], 'Kumbh Mela bathing dates')}.</li></ul>"),
            ("compare", "Haridwar areas compared",
             table(["Area", "Best for", "Keep in mind"], [
                 ["Shivalik Nagar", "SIDCUL and BHEL staff, families", "About 10 km from the station and the ghats"],
                 ["BHEL Ranipur", "BHEL employees, schools nearby", "Township housing is mostly for employees"],
                 ["Jwalapur", "Markets and everyday services", "Busy streets: check the lane outside"],
                 ["Kankhal and Jagjeetpur", "A settled, residential feel", "Temple crowds in Sawan and on Mahashivratri"],
                 ["Bahadrabad", "Patanjali, trips to Roorkee", "Highway location; Kanwar Yatra traffic"],
                 ["Old city", "The station, the ghats, the pilgrim trade", "Crowds on bathing days and during the Kumbh"]])),
            ("furnish", "Furnishing your flat, wherever you live",
             "<p>If your flat comes unfurnished, you don’t have to buy everything: rent it. We deliver and install "
             "across Haridwar, including every area above. Here is what a furnished 1 BHK for a couple could look like:</p>"
             + k_html
             + hw_terms(c)
             + f"<p>See the full catalogue and prices on our <a href=\"{c.city(HW)}\">furniture and appliances on rent in Haridwar</a> page, and before you shift, "
               f"go through our <a href=\"{c.guide('moving-to-haridwar-checklist')}\">moving to Haridwar checklist</a>.</p>"),
        ],
        faqs=[
            ("Which is the best area in Haridwar for SIDCUL employees?",
             "Shivalik Nagar, which borders the SIDCUL Integrated Industrial Estate, is the most convenient. BHEL Ranipur is next door, and Jwalapur is about 5 km from Shivalik Nagar."),
            ("Which areas of Haridwar are good for families?",
             "Shivalik Nagar is a planned residential colony, the BHEL Ranipur area has schools such as Kendriya Vidyalaya BHEL, and Kankhal and Jagjeetpur have an older, residential feel."),
            ("Is Haridwar crowded during the 2027 Kumbh?",
             f"The Kumbh Mela runs from {KUMBH}, with ten main bathing days. The old city near Har Ki Pauri and the ghats is the most crowded; Shivalik Nagar and BHEL Ranipur are about 10 km away."),
            ("Do you deliver furniture in Shivalik Nagar, Jwalapur and Kankhal?",
             f"Yes. We deliver and install across Haridwar, free. The minimum order is {c.min_order} a month in rent, and you pay only after everything is installed."),
            HW_LOCKIN,
        ])

def g_hw_sidcul(c):
    solo_rows = [("sb64", 1), ("m64", 1), (("w1", "w2", "a1"), 1), ("st2", 1), ("ch1", 1), ("f1", 1), ("wm1", 1), (("ind", "g2"), 1)]
    solo_html, solo = kit(c, solo_rows, HW)
    WORD = {"sb64": "a bed", "m64": "a mattress", "w1": "a wardrobe", "w2": "a wardrobe", "a1": "an almirah", "st2": "a study table", "ch1": "a chair",
            "f1": "a fridge", "wm1": "a washing machine", "ind": "an induction cooktop", "g2": "a gas stove"}
    got = [WORD[x] for x in (pick(c, k) for k, _ in solo_rows) if x]
    solo_list = (", ".join(got[:-1]) + " and " + got[-1]) if len(got) > 1 else "".join(got)
    share = sum(c.p(pick(c, k)) * q for k, q in [("sb64", 2), ("m64", 2), (("w1", "w2", "a1"), 2), ("f1", 1), ("wm1", 1), ("g2", 1)] if pick(c, k))
    return dict(
        answer=("If you work at <strong>SIDCUL Haridwar</strong>, the most convenient place to live is <strong>Shivalik Nagar</strong>, which borders "
                "the industrial estate; <strong>BHEL Ranipur</strong>, <strong>Jwalapur</strong> and <strong>Bahadrabad</strong> are the other options nearby. "
                f"A one-person flat there can be furnished on rent for about <strong>{rs(solo)} a month</strong>, delivered and installed free, and you pay only after it’s set up."),
        sections=[
            ("sidcul", "SIDCUL Haridwar in brief",
             "<p>SIDCUL Haridwar is the Integrated Industrial Estate (IIE) developed by the state’s industrial development corporation, now SIIDCUL and still "
             "widely called SIDCUL. It opened in the early 2000s at Roshanabad, next to Shivalik Nagar and BHEL Ranipur. The corporation lists Mahindra, Hero MotoCorp, "
             f"ITC, Hindustan Unilever, Akums Drugs &amp; Pharmaceuticals, Hamilton Houseware and Lotus Beauty Care among the brands there ({ext(SRC['iie'], 'SIIDCUL')}).</p>"
             "<p>With automobile, consumer goods and pharma plants side by side, many people move to Haridwar to work at the estate "
             "and need a flat set up quickly.</p>"),
            ("where-to-live", "Where to live if you work at SIDCUL",
             "<ul><li><b>Shivalik Nagar</b> borders the industrial estate, so many plants are a short ride away. It was planned as a residential colony, laid out in clusters.</li>"
             "<li><b>BHEL Ranipur</b> and the colonies around it are next door, with schools such as Kendriya Vidyalaya BHEL.</li>"
             "<li><b>Jwalapur</b>, about 5 km from Shivalik Nagar, has the city’s biggest market.</li>"
             f"<li><b>Bahadrabad</b>, on the highway towards Roorkee, suits people who also travel to <a href=\"{c.city('roorkee')}\">Roorkee</a>.</li></ul>"
             f"<p>For a closer look at each, read our guide to the <a href=\"{c.guide('best-areas-to-live-in-haridwar')}\">best areas to live in Haridwar</a>.</p>"),
            ("shift-work", "Setting up a flat for shift work",
             "<p>Factory jobs often run in shifts. A few things make a rented flat work better when your hours change from week to week:</p>"
             "<ul><li><b>A proper bed and mattress.</b> Sleeping in the day is hard enough without a thin mattress on the floor. A 6×4 single bed gives you more room than a 6×3.</li>"
             f"<li><b>A fridge,</b> so you can cook in batches and eat at odd hours. A single door is enough for one or two people: see our {c.gl('fridge-on-rent-delhi', 'fridge guide')}.</li>"
             f"<li><b>A washing machine,</b> because there’s rarely a good time to wash clothes by hand after a night shift. Our {c.gl('washing-machine-on-rent-delhi', 'washing machine guide')} compares semi and fully automatic.</li>"
             f"<li><b>Quick cooking:</b> an induction cooktop or a {c.gl('gas-stove-on-rent-delhi', 'two-burner gas stove')}.</li>"
             f"<li><b>Hot water in winter.</b> January nights in Haridwar are cold, and a geyser makes early shifts easier. Our <a href=\"{c.guide('haridwar-weather-home-guide')}\">Haridwar weather guide</a> explains what each season needs.</li></ul>"),
            ("costs", "What a one-person flat costs to furnish on rent",
             "<p>Here is a typical set-up for one person near SIDCUL, at our current prices:</p>"
             + solo_html
             + f"<p>That’s {rs(solo)} a month, with a refundable deposit of two months’ rent ({rs(2 * solo)}). Delivery and installation are free, and repairs are included for as long as you rent.</p>"
             + f"<p><b>Sharing a 2 BHK?</b> Two colleagues, each with their own bed, mattress and wardrobe, sharing a fridge, a semi-automatic washing machine and a gas stove, "
               f"come to {rs(share)} a month, or about {rs(share // 2)} each. One of you books and completes the KYC, and you can split the rent however you like.</p>"),
            ("first-week", "Moving in: your first week",
             f"<ol><li><b>Sign the rent agreement.</b> Tenant verification by the police is mandatory in Uttarakhand under the Uttarakhand Police Act, 2007 "
             f"({ext(SRC['tenant_act'], 'report')}). Your landlord can apply on the {ext(SRC['tenant_portal'], 'Uttarakhand Police citizen portal')}; keep a copy of your ID ready.</li>"
             f"<li><b>Book your furniture</b> <a href=\"{c.order_in(HW)}\">online</a> or on WhatsApp and tell us your moving date. You don’t pay anything to book.</li>"
             "<li><b>Complete KYC:</b> a photo ID and address proof.</li>"
             "<li><b>We deliver and install everything,</b> and check that it works. Then you pay the first month’s rent and the deposit.</li>"
             f"<li><b>Set up the rest:</b> electricity, gas and internet. Our <a href=\"{c.guide('moving-to-haridwar-checklist')}\">moving to Haridwar checklist</a> covers it.</li></ol>"),
            ("companies", "For companies: staff flats and guest houses",
             "<p>If you’re in HR or admin and need to house new joiners or trainees, renting is a simple way to furnish several flats or a company guest house at once: "
             "one monthly plan, repairs included, and items you can return when the posting ends. Call or WhatsApp us with the number of rooms and we’ll put the package together. "
             f"Our guide to <a href=\"{c.guide('furnish-guest-house-haridwar')}\">furnishing a guest house in Haridwar</a> shows what a room costs.</p>"
             + hw_terms(c)),
        ],
        faqs=[
            ("Where should I live if I work at SIDCUL Haridwar?",
             "Shivalik Nagar, which borders the industrial estate, is the closest. BHEL Ranipur is next door, Jwalapur is about 5 km from Shivalik Nagar, "
             "and Bahadrabad suits people who travel towards Roorkee."),
            ("How much does it cost to furnish a flat near SIDCUL on rent?",
             f"A one-person set-up with {solo_list} costs about {rs(solo)} a month at Rentilla, "
             "with free delivery, installation and repairs. The deposit is two months’ rent and is refundable."),
            ("Can two flatmates share one rental order?",
             "Yes. One person books and completes the KYC, and you can split the monthly rent between you however you like."),
            ("Is there a minimum order in Haridwar?",
             f"Yes, {c.min_order} a month in rent. The one-person set-up above comes to {rs(solo)}"
             + (", which meets it." if solo >= c.cfg["min_order"] else "; add an item or two to reach it.")),
            HW_LOCKIN,
        ])

def g_hw_moving(c):
    k_html, k_total = kit(c, [("sb64", 1), ("m64", 1), (("w2", "w1", "a1"), 1), ("s2", 1), ("f1", 1), ("wm1", 1), ("g2", 1), ("fan", 1)], HW)
    return dict(
        answer=("Moving to Haridwar goes smoothly if you do four things in order: <strong>pick your area</strong>, <strong>plan the date</strong> around the "
                f"Kumbh Mela ({KUMBH}) and the Kanwar Yatra in Sawan, <strong>get the rent agreement and police tenant verification done</strong>, and "
                "<strong>set up the flat</strong>: utilities first, then furniture, which you can rent and pay for only after it’s installed."),
        sections=[
            ("area", "1. Pick your area",
             "<p>Start with where you’ll work or study. SIDCUL and BHEL are around Shivalik Nagar and Ranipur, about 10 km from the old city; the station, the ghats and the old "
             f"markets are in the city centre, Jwalapur and Kankhal. Our guide to the <a href=\"{c.guide('best-areas-to-live-in-haridwar')}\">best areas to live in Haridwar</a> "
             f"compares them, and if your job is at the industrial estate, read <a href=\"{c.guide('living-near-sidcul-haridwar')}\">living near SIDCUL Haridwar</a>.</p>"),
            ("dates", "2. Plan your moving date",
             "<p>Two events shape the calendar in Haridwar:</p>"
             f"<ul><li><b>The Kumbh Mela, {KUMBH}.</b> It has ten main bathing days, including the three Amrit Snans on 6 March (Mahashivratri), 8 March "
             f"(Phalgun Amavasya) and 14 April (Mesh Sankranti) ({ext(SRC['kumbh_dates'], 'full list')}). Keep those days, and the day before and after, clear of your move.</li>"
             "<li><b>The Kanwar Yatra, every Sawan.</b> In 2026 it ran from 30 July to 11 August. Heavy vehicles were restricted on the Delhi–Haridwar highway from 30 July, "
             f"and from 4 to 12 August all vehicles were barred from the highway and the Ganga canal road in Muzaffarnagar district ({ext(SRC['kanwar'], 'Business Today')}). Expect something similar around July and August 2027, "
             "and don’t plan to bring a truck from Delhi in those weeks.</li></ul>"
             f"<p>Outside those periods, October and November are usually the easiest months to move: the monsoon is over and the weather is dry and pleasant. "
             f"Our <a href=\"{c.guide('haridwar-weather-home-guide')}\">Haridwar weather guide</a> goes season by season.</p>"),
            ("paperwork", "3. Rent agreement and tenant verification",
             "<ul><li><b>Get a written rent agreement</b> that states the rent, the deposit, the notice period and who pays for electricity and water.</li>"
             f"<li><b>Tenant verification is mandatory in Uttarakhand.</b> The Uttarakhand Police Act, 2007 requires tenants and domestic help to be verified by the police "
             f"({ext(SRC['tenant_act'], 'report')}). Your landlord can apply online through the Tenant/PG Verification Request service on the "
             f"{ext(SRC['tenant_portal'], 'Uttarakhand Police citizen portal')}, or at the local police station.</li>"
             "<li><b>Keep copies ready</b> of your photo ID and permanent address proof. A copy of the agreement helps with everything else you set up.</li></ul>"),
            ("utilities", "4. Electricity, water, gas and internet",
             "<ul><li><b>Electricity</b> comes from UPCL (Uttarakhand Power Corporation Ltd). In a rented flat the connection usually stays in the owner’s name, so agree in writing how "
             "you’ll pay the bill, and photograph the meter reading on the day you move in.</li>"
             "<li><b>Water:</b> ask whether your taps are fed by the municipal supply or a borewell. It tells you whether a water purifier is worth it: "
             f"our {c.gl('ro-water-purifier-on-rent-delhi', 'RO purifier guide')} explains TDS, and {c.gl('why-ro-water-is-essential', 'why RO water is essential')} covers what boiling can’t remove.</li>"
             "<li><b>Cooking gas:</b> transfer your LPG connection to a distributor in Haridwar, or apply for a new one; the distributor will tell you which address proof they accept. "
             "Until it arrives, an induction cooktop gets you cooking from day one.</li>"
             "<li><b>Internet:</b> check which broadband providers serve your building before you sign, and ask the neighbours which one works best.</li></ul>"),
            ("furnish", "5. Furnish the flat without buying everything",
             "<p>Buying a fridge, a washing machine, beds and a sofa for a flat you may leave in a year or two costs a lot upfront, and moving it all again costs more. "
             "Renting turns it into one monthly payment. A first flat for one or two people could look like this:</p>"
             + k_html
             + hw_terms(c)
             + f"<p>See everything we rent on our <a href=\"{c.city(HW)}\">Haridwar catalogue</a>, or ask us to <a href=\"{c.city(HW)}#packages\">build a 1, 2 or 3 BHK package</a> for you. "
               f"Setting up rooms for guests rather than a home? Read our guide to <a href=\"{c.guide('furnish-guest-house-haridwar')}\">furnishing a guest house in Haridwar</a>.</p>"),
            ("checklist", "Your first-week checklist",
             "<ul><li>Rent agreement signed, with a copy for you</li>"
             "<li>Tenant verification applied for by your landlord</li>"
             "<li>Meter reading photographed, and the electricity bill arrangement agreed</li>"
             "<li>Water source checked: municipal supply or borewell</li>"
             "<li>LPG transfer or new connection applied for</li>"
             "<li>Broadband booked</li>"
             "<li>Furniture and appliances booked, delivered and installed</li>"
             "<li>New address updated with your bank and employer</li></ul>"),
        ],
        faqs=[
            ("When is the Kumbh Mela in Haridwar?",
             f"From {KUMBH}, with ten main bathing days. The three Amrit Snans are on 6 March, 8 March and 14 April 2027."),
            ("Is police verification of tenants mandatory in Haridwar?",
             "Yes. Under the Uttarakhand Police Act, 2007, tenants must be verified by the police. Landlords can apply online on the Uttarakhand Police citizen portal or at the local police station."),
            ("When is the best time to move to Haridwar?",
             "October and November are usually the easiest: dry, pleasant weather and no Kanwar Yatra. Avoid the Kumbh Mela bathing days in early 2027 and the Kanwar Yatra weeks around July and August."),
            ("Do I pay for rented furniture before it’s delivered?",
             "No. You pay the first month’s rent and the refundable deposit only after everything is delivered, installed and working."),
            ("Is there a minimum order for furniture rental in Haridwar?",
             f"Yes, {c.min_order} a month in rent. A 1 BHK package from {c.package_from} a month already covers it."),
        ])

def g_hw_weather(c):
    six = lambda *ks: rs(6 * sum(c.p(k) for k in ks if c.has(k)))
    s6 = []
    if c.has("co"): s6.append(f"six months of a cooler costs {six('co')} in rent")
    if c.has("gy") and c.has("ht"): s6.append(f"a geyser and a room heater for the winter, {six('gy', 'ht')}")
    elif c.has("gy"): s6.append(f"a geyser for the winter, {six('gy')}")
    s6 = ("<p>" + "; ".join(s6)[:1].upper() + "; ".join(s6)[1:] + ". ") if s6 else "<p>"
    return dict(
        answer=("Haridwar has hot summers, a wet monsoon and cool winters. <strong>April to June</strong> is hot and mostly dry, so a cooler and fans do the most work; "
                "<strong>July and August</strong> are the wettest months, when laundry and damp are the problems; and in <strong>December and January</strong> nights fall to "
                "around 7°C, so you’ll want a geyser and a room heater."),
        sections=[
            ("seasons", "Haridwar’s seasons at a glance",
             table(["Season", "Months", "What it’s like", "What helps at home"], [
                 ["Summer", "April–June", "Hot and mostly dry; average highs in the mid to high 30s °C in May and June", "Air cooler, ceiling fans, a fridge"],
                 ["Monsoon", "July–September", "July and August are the wettest months, with rain on most days", "A washing machine, somewhere dry for clothes"],
                 ["Autumn", "October–November", "Dry and pleasant; October has only a couple of rainy days", "The easiest time to move in"],
                 ["Winter", "December–February", "Mild days and cold nights, around 7°C in January", "Geyser, room heater"]])
             + f"<p>These are long-term averages ({ext(SRC['climate'], 'Weather Atlas')}); for this week’s forecast, see the {ext(SRC['imd'], 'IMD’s Haridwar weather page')}.</p>"),
            ("summer", "Summer: coolers, fans and a cold fridge",
             "<p>From April the heat builds quickly, and until the monsoon arrives the air is mostly dry. That’s when an air cooler works best: it cools by evaporating water, "
             "which works well in dry heat and less well in humid weather. It’s also portable, so there’s nothing to drill or fix in a rented flat. "
             f"Our {c.gl('air-cooler-on-rent-delhi', 'air cooler guide')} explains when a cooler beats an AC.</p>"
             f"<p>Run {c.gl('ceiling-fan-on-rent-delhi', 'ceiling fans')} with the cooler to spread the cool air around the room, and keep the fridge out of direct sun with a little space behind it.</p>"
             + cards(c, ["co", "fan", "f1"], {"co": "Portable, no installation", "fan": "A set of two, installed", "f1": "For 1–2 people"}, city=HW, where="Haridwar")),
            ("monsoon", "Monsoon: laundry, damp and mosquitoes",
             "<p>In July and August it rains on most days, and clothes dried indoors can take a long time. A washing machine with a spin dryer gets clothes much drier than wringing them by hand "
             f"(see our {c.gl('washing-machine-on-rent-delhi', 'washing machine guide')}).</p>"
             "<ul><li>Keep wardrobes a few centimetres away from outside walls, which can turn damp in a long wet spell.</li>"
             "<li>Empty, scrub and dry the cooler’s tank every week, and don’t leave water standing in it once the summer is over: mosquitoes breed in clean standing water.</li>"
             "<li>Unplug sensitive appliances during thunderstorms if your building has no surge protection.</li></ul>"),
            ("winter", "Winter: hot water and a warm room",
             "<p>Winter days in Haridwar are pleasant, but nights in December and January are cold, and the coldest can drop to about 5°C. Two things make the biggest difference:</p>"
             f"<ul><li><b>A geyser.</b> Bathing in tap water in January is hard. Our {c.gl('geyser-on-rent-delhi', 'geyser guide')} covers what installation needs and how to use one safely.</li>"
             "<li><b>A room heater</b> for the evenings. Keep it at least a metre from curtains, bedding and clothes, never cover it, and switch it off before you sleep.</li></ul>"
             + cards(c, ["gy", "ht"], {"gy": "Wall-mounted, installed free", "ht": "For bedrooms and small rooms"}, city=HW, where="Haridwar")),
            ("seasonal-plan", "Renting by season with a 6-month plan",
             "<p>Our plan has a 6-month lock-in, which lines up neatly with Haridwar’s seasons:</p>"
             "<ul><li><b>Rent a cooler in April</b> and your six months run through the summer and the monsoon to September.</li>"
             + ("<li><b>Rent a geyser and a heater in October</b> and they cover the whole winter, to March.</li>" if c.has("ht") else
                "<li><b>Rent a geyser in October</b> and it covers the whole winter, to March.</li>")
             + 
             "<li><b>Keep the fridge, washing machine and fans</b> all year, and add or return seasonal items as the weather turns.</li></ul>"
             f"<p>Running a guest house? Every room needs hot water in winter and air in summer: our guide to <a href=\"{c.guide('furnish-guest-house-haridwar')}\">furnishing a guest house in Haridwar</a> shows what a room costs.</p>"
             + s6 + "The refundable deposit is two months’ rent, and delivery, installation and repairs are free.</p>"
             + f"<p>Seasonal items usually go with the rest of your order: in Haridwar the minimum order is {c.min_order} a month in rent.</p>"),
            ("all-year", "Year-round basics",
             f"<p>A fridge and a washing machine earn their keep in every season, and a water purifier is worth it if your water comes from a borewell: ask your landlord, "
             f"and read our {c.gl('ro-water-purifier-on-rent-delhi', 'RO purifier guide')} on TDS. For everything else, from beds to sofas, see our "
             f"<a href=\"{c.city(HW)}\">furniture and appliances on rent in Haridwar</a>. Still deciding where to live? Read our guide to the "
             f"<a href=\"{c.guide('best-areas-to-live-in-haridwar')}\">best areas to live in Haridwar</a>, or, if you’re starting a job at the industrial estate, "
             f"<a href=\"{c.guide('living-near-sidcul-haridwar')}\">living near SIDCUL Haridwar</a>.</p>"),
        ],
        faqs=[
            ("What is the hottest month in Haridwar?",
             "May and June, with average highs in the mid to high 30s °C and hotter days in heatwaves."),
            ("When does it rain most in Haridwar?",
             "July and August are the wettest months, with rain on most days. The monsoon eases through September, and October is usually dry."),
            ("How cold does Haridwar get in winter?",
             "January nights average around 7°C, and the coldest nights can drop to about 5°C. Days are milder."),
            ("Can I rent a cooler just for the summer?",
             "Our plan has a 6-month lock-in, so a cooler rented in April runs to September. After that you can return it or keep it month to month."),
            ("Do you deliver coolers and geysers in Haridwar?",
             f"Yes, with free delivery and installation. The minimum order in Haridwar is {c.min_order} a month in rent, so seasonal items usually go with the rest of your order."),
        ])

def g_hw_guesthouse(c):
    room_html, room = kit(c, [("db66", 1), ("m63", 2), (("w1", "w2", "a1"), 1), ("gy", 1)], HW)
    fan = c.p("fan") if c.has("fan") else 0
    four = 4 * room + 2 * fan
    adds = ([f"a cooler ({c.R('co')} a month) for summer"] if c.has("co") else []) + ([f"a room heater ({c.R('ht')}) for winter"] if c.has("ht") else [])
    adds = ("Add " + " or ".join(adds) + " where needed, and a") if adds else "Add a"
    return dict(
        answer=("To furnish a guest house, homestay or PG in Haridwar without buying everything, rent it room by room. A double room with a bed, two mattresses, "
                f"a wardrobe and a geyser costs about <strong>{rs(room)} a month</strong> at Rentilla, delivered and installed free. Before you open, check the registration "
                "rules, which Uttarakhand revised in June 2026."),
        sections=[
            ("why-rent", "Why rent instead of buy",
             f"<p>Demand in Haridwar comes in waves: the Kumbh Mela from {KUMBH}, the Kanwar Yatra every Sawan, and pilgrims and travellers through the year. "
             "Buying beds, wardrobes and appliances for every room ties up money before your first guest arrives. Renting turns it into one monthly payment, "
             "with repairs included, and lets you add rooms when demand rises.</p>"
             "<p>The 6-month lock-in fits the season: furnish extra rooms in January and they’re covered right through the Kumbh and on to June. After six months, "
             "keep them month to month or return them.</p>"),
            ("room", "What each guest room needs",
             "<ul><li><b>A good bed and mattress.</b> Guests judge a room by its bed. A 6×6 double bed with two single mattresses works for couples and families.</li>"
             "<li><b>Storage:</b> a wardrobe or almirah, so guests can unpack for a longer stay.</li>"
             f"<li><b>Air:</b> {c.gl('ceiling-fan-on-rent-delhi', 'ceiling fans')}, and a cooler for April to June.</li>"
             f"<li><b>Hot water:</b> a {c.gl('geyser-on-rent-delhi', 'geyser')} in each bathroom, essential from November to February.</li>"
             "<li><b>Warmth:</b> a room heater for winter nights.</li>"
             + ("<li><b>Light:</b> tube lights and bulbs, if the rooms have none.</li>" if c.has("tl") or c.has("bl") else "") + "</ul>"
             f"<p>Our <a href=\"{c.guide('haridwar-weather-home-guide')}\">Haridwar weather guide</a> explains which months need what.</p>"),
            ("cost", "What it costs per room on rent",
             "<p>One double room, at our current prices:</p>"
             + room_html
             + (f"<p>Fans come in sets of two ({c.R('fan')} a month), so one set covers two rooms. Four such rooms with two sets of fans come to about {rs(four)} a month, "
                if fan else f"<p>Four such rooms come to about {rs(four)} a month, ")
             + f"plus a refundable deposit of two months’ rent. {adds} fridge, a water purifier and a dining table if you run a shared kitchen.</p>"),
            ("rules", "Registration and rules to check before you open",
             "<p>We rent furniture; we’re not lawyers, so confirm the current rules with the authorities before you open. As of December 2026:</p>"
             f"<ul><li><b>Uttarakhand revised its homestay rules in 2026.</b> The Uttarakhand Tourism and Travel Business Registration Rules, 2026 were notified "
             f"on 5 June 2026 ({ext(SRC['homestay_rules'], 'GKToday')}). They restrict homestay registration to rural and nagar panchayat areas, allow 1 to 8 rooms "
             "and up to 24 beds, and require a homestay to run in the building where its owner, a permanent resident of Uttarakhand, or the owner’s family lives.</li>"
             "<li><b>Inside Haridwar city?</b> The city is governed by a municipal corporation (Nagar Nigam), so a property inside city limits may not qualify as a homestay. "
             f"Ask {ext(SRC['utdb'], 'Uttarakhand Tourism')} which registration applies to you, for example as a guest house.</li>"
             "<li><b>PGs and long-stay tenants</b> must be verified by the police under the Uttarakhand Police Act, 2007, and the "
             f"{ext(SRC['tenant_portal'], 'Uttarakhand Police citizen portal')} has a Tenant/PG Verification Request service.</li></ul>"),
            ("how-it-works", "How renting for a guest house works",
             "<ol><li><b>Tell us how many rooms</b> you have and what each needs, on WhatsApp or by phone. We’ll put the package together.</li>"
             f"<li><b>Book</b> <a href=\"{c.order_in(HW)}\">online</a> or on WhatsApp. You don’t pay anything to book.</li>"
             "<li><b>Complete KYC:</b> a photo ID and address proof.</li>"
             "<li><b>We deliver and install everything free,</b> and check that it works.</li>"
             "<li><b>Pay the first month’s rent and the refundable deposit</b> only once it’s all installed.</li>"
             "<li><b>Repairs are free while you rent.</b> After six months, keep items month to month, return some, or add more for the next season.</li></ol>"
             f"<p>Moving to Haridwar to run it yourself? Our <a href=\"{c.guide('moving-to-haridwar-checklist')}\">moving to Haridwar checklist</a> covers the paperwork and utilities. "
             f"Housing staff rather than guests? See our guide to <a href=\"{c.guide('living-near-sidcul-haridwar')}\">living near SIDCUL Haridwar</a>, "
             f"and browse the full range on our <a href=\"{c.city(HW)}\">Haridwar catalogue</a>.</p>"),
        ],
        faqs=[
            ("How much does it cost to furnish a guest room in Haridwar on rent?",
             f"A double room with a 6×6 bed, two mattresses, a wardrobe and a geyser costs about {rs(room)} a month at Rentilla, with free delivery, installation and repairs."),
            ("Can I register a homestay in Haridwar city?",
             "The Uttarakhand Tourism and Travel Business Registration Rules, 2026 limit homestay registration to rural and nagar panchayat areas. Haridwar city has a "
             "municipal corporation, so if your property is inside city limits, ask Uttarakhand Tourism which registration applies to you, such as a guest house."),
            ("Can I rent furniture just for the Kumbh?",
             f"The plan has a 6-month lock-in. Rooms furnished in January are covered through the Kumbh Mela ({KUMBH}) and on to June, after which you can return the items."),
            ("Is there a minimum order in Haridwar?",
             f"Yes, {c.min_order} a month in rent. The double room above comes to {rs(room)}"
             + (", which meets it." if room >= c.cfg["min_order"] else "; furnish two rooms, or add a few items, to reach it.")),
            ("Who repairs the furniture and appliances during the rental?",
             "We do, free, for as long as you rent. Message us on WhatsApp or call, and we arrange the repair."),
        ])

# slug = target keyword. title = title tag and H1 (keep it under 60 characters).
GUIDES = [
    dict(slug="fridge-on-rent-delhi", kw="fridge on rent in Delhi", short="Fridge on rent", label="Fridge",
         title="Fridge on Rent in Delhi: Prices, Sizes & What’s Included", main="f1", items=["f1", "f2"],
         desc=lambda c: (f"Rent a single door fridge for {c.R('f1')}/month or a double door for {c.R('f2')} in Delhi NCR. "
                         "Free delivery, installation and repairs. Pay after installation."),
         hero=("fridge-on-rent-delhi", "Rex, Rentilla’s mascot, wheeling a new double door fridge into a Delhi kitchen on a hand trolley", "Our mascot Rex, wheeling a double door fridge into place."),
         related=["washing-machine-on-rent-delhi", "ro-water-purifier-on-rent-delhi", "microwave-on-rent-delhi"], body=g_fridge),
    dict(slug="washing-machine-on-rent-delhi", kw="washing machine on rent in Delhi", short="Washing machine on rent", label="Washing machine",
         title="Washing Machine on Rent in Delhi: Semi vs Fully Automatic", main="wm1", items=["wm1", "wm2"],
         desc=lambda c: (f"Semi-automatic washing machine on rent for {c.R('wm1')}/month, fully automatic {c.R('wm2')}, in Delhi NCR. "
                         "Free delivery, installation and repairs."),
         hero=("washing-machine-on-rent-delhi", "Rex, Rentilla’s mascot, connecting the inlet hose of a new front-loading washing machine", "Our mascot Rex, connecting a washing machine’s inlet hose."),
         related=["fridge-on-rent-delhi", "geyser-on-rent-delhi", "ro-water-purifier-on-rent-delhi"], body=g_washing),
    dict(slug="ro-water-purifier-on-rent-delhi", kw="RO water purifier on rent in Delhi", short="RO purifier on rent", label="RO purifier",
         title="RO Water Purifier on Rent in Delhi: Price & Servicing", main="ro", items=["ro"], a_thing="an RO purifier",
         desc=lambda c: (f"RO water purifier on rent in Delhi NCR for {c.R('ro')}/month, with free installation and servicing. "
                         "TDS basics, what’s included and how renting works."),
         hero=("ro-water-purifier-on-rent-delhi", "Rex, Rentilla’s mascot, fitting a wall-mounted RO water purifier in a Delhi kitchen", "Our mascot Rex, fitting an RO water purifier."),
         related=["why-ro-water-is-essential", "fridge-on-rent-delhi", "washing-machine-on-rent-delhi"], body=g_ro),
    dict(slug="why-ro-water-is-essential", kind="explainer", kw="why RO water is essential", short="Why RO water is essential", label="RO water",
         title="Why RO Water Is Essential: Inside Rentilla’s 10-Stage RO", main="ro", items=["ro"], a_thing="the 10-stage RO water purifier",
         desc=lambda c: (f"Why RO water is essential in Delhi NCR, what boiling can’t remove, and how Rentilla’s 10-stage RO + UV + UF purifier works. "
                         f"On rent for {c.R('ro')}/month."),
         photo=("ro-uv-water-purifier", "Rentilla’s 10-stage RO + UV + UF water purifier, sealed before delivery",
                "An actual photo from our stock: our RO + UV + UF purifier, sealed before delivery."),
         keywords=["why RO water is essential", "is RO water necessary", "10 stage RO water purifier", "RO water purifier on rent", "Delhi groundwater quality"],
         faq_h="RO water: FAQs", cta="Get 10-stage RO water at home", published="2026-12-22", modified="2026-12-22",
         related=["ro-water-purifier-on-rent-delhi", "fridge-temperature-food-safety", "moving-to-haridwar-checklist"], body=g_ro_essential),
    dict(slug="geyser-on-rent-delhi", kw="geyser on rent in Delhi", short="Geyser on rent", label="Geyser",
         title="Geyser on Rent in Delhi: Price, Installation & Safety", main="gy", items=["gy"],
         desc=lambda c: (f"Wall-mount geyser on rent in Delhi NCR for {c.R('gy')}/month, installed free, with free repairs. "
                         "What installation needs and how to use it safely."),
         hero=None, related=["washing-machine-on-rent-delhi", "ro-water-purifier-on-rent-delhi", "fridge-on-rent-delhi"], body=g_geyser),
    dict(slug="gas-stove-on-rent-delhi", kw="gas stove on rent in Delhi", short="Gas stove on rent", label="Gas stove",
         title="Gas Stove on Rent in Delhi: 2 vs 3 Burner & Safety Tips", main="g2", items=["g2", "g3"],
         desc=lambda c: (f"Rent a 2 burner gas stove for {c.R('g2')}/month or a 3 burner for {c.R('g3')} in Delhi NCR, "
                         "with safety pipe and regulator. Free delivery and repairs."),
         hero=None, related=["microwave-on-rent-delhi", "fridge-on-rent-delhi", "ro-water-purifier-on-rent-delhi"], body=g_stove),
    dict(slug="microwave-on-rent-delhi", kw="microwave on rent in Delhi", short="Microwave on rent", label="Microwave",
         title="Microwave on Rent in Delhi: Price & What’s Included", main="mw", items=["mw"],
         desc=lambda c: (f"Microwave oven on rent in Delhi NCR for {c.R('mw')}/month, with free delivery and repairs. "
                         "Pay after it’s delivered. Who it suits and safe-use tips."),
         hero=None, related=["gas-stove-on-rent-delhi", "fridge-on-rent-delhi", "ro-water-purifier-on-rent-delhi"], body=g_microwave),
    dict(slug="air-cooler-on-rent-delhi", kw="air cooler on rent in Delhi", short="Air cooler on rent", label="Air cooler",
         title="Air Cooler on Rent in Delhi: Price & When It Beats an AC", main="co", items=["co"],
         desc=lambda c: (f"Portable air cooler on rent in Delhi NCR for {c.R('co')}/month, with free delivery and repairs. "
                         "When a cooler works best and how to use it safely."),
         hero=None, related=["ceiling-fan-on-rent-delhi", "fridge-on-rent-delhi", "ro-water-purifier-on-rent-delhi"], body=g_cooler),
    dict(slug="ceiling-fan-on-rent-delhi", kw="ceiling fan on rent in Delhi", short="Ceiling fans on rent", label="Ceiling fans", a_thing="ceiling fans",
         title="Ceiling Fans on Rent in Delhi: Price, Installation & Tips", main="fan", items=["fan"],
         desc=lambda c: (f"Two ceiling fans on rent for {c.R('fan')}/month in Delhi NCR, installed free, with free repairs. "
                         "What installation needs and tips for your rented fans."),
         hero=None, related=["air-cooler-on-rent-delhi", "geyser-on-rent-delhi", "fridge-on-rent-delhi"], body=g_fans),
]
# Appliance explainers ("why it matters + how to use ours"). `pair` is the rental guide each one links with, both ways.
EX_DATE = "2026-12-23"
GUIDES += [
    dict(slug="fridge-temperature-food-safety", kind="explainer", pair="fridge-on-rent-delhi", kw="fridge temperature for food safety",
         short="Fridge temperature and food safety", label="Fridge temperature", main="f1", items=["f1", "f2"], a_thing="a fridge",
         title="Fridge Temperature & Food Safety: Why a Fridge Is Essential",
         desc=lambda c: "The right fridge temperature, how long leftovers keep, what’s safe after a power cut and why a fridge is essential in an Indian summer.",
         photo=("lg-single-door-fridge-wine", "Single door LG fridge from Rentilla’s rental stock", "An actual photo from our stock: one of our single door fridges."),
         keywords=["fridge temperature", "fridge temperature for food safety", "how long leftovers last in fridge", "fridge on rent Delhi"],
         faq_h="Fridge temperature and food safety: FAQs", cta="Keep your food fresh: rent a fridge", published=EX_DATE, modified=EX_DATE,
         related=["fridge-on-rent-delhi", "is-microwave-cooking-safe", "why-ro-water-is-essential"], body=g_fridge_temp),
    dict(slug="how-to-use-semi-automatic-washing-machine", kind="explainer", pair="washing-machine-on-rent-delhi", kw="how to use semi automatic washing machine",
         short="How to use a semi-automatic washing machine", label="Using a washing machine", main="wm1", items=["wm1", "wm2"], a_thing="a washing machine",
         title="How to Use a Semi-Automatic Washing Machine: Step by Step",
         desc=lambda c: "How to use a semi-automatic washing machine step by step: how much water, wash and spin times, rinsing and care, plus fully automatic basics.",
         keywords=["how to use semi automatic washing machine", "semi automatic washing machine steps", "spin tub", "washing machine on rent Delhi"],
         faq_h="Using a washing machine: FAQs", cta="Ready for easier laundry?", published=EX_DATE, modified=EX_DATE,
         related=["washing-machine-on-rent-delhi", "fridge-temperature-food-safety", "why-ro-water-is-essential"], body=g_wm_howto),
    dict(slug="geyser-electricity-consumption", kind="explainer", pair="geyser-on-rent-delhi", kw="geyser electricity consumption",
         short="Geyser electricity consumption", label="Geyser electricity", main="gy", items=["gy"], a_thing="a geyser",
         title="Geyser Electricity Consumption: Units & Monthly Cost",
         desc=lambda c: (f"How many units a geyser uses, what it costs on Delhi’s slab rates, and simple ways to cut your winter bill. "
                         f"Rentilla’s geyser on rent for {c.R('gy')}/month."),
         keywords=["geyser electricity consumption", "geyser units per day", "geyser electricity bill Delhi", "geyser on rent Delhi"],
         faq_h="Geyser electricity: FAQs", cta="Hot water all winter", published=EX_DATE, modified=EX_DATE,
         related=["geyser-on-rent-delhi", "ceiling-fan-power-consumption", "haridwar-weather-home-guide"], body=g_geyser_power),
    dict(slug="how-to-save-lpg-gas", kind="explainer", pair="gas-stove-on-rent-delhi", kw="how to save LPG gas",
         short="How to save LPG gas", label="Saving LPG", main="g2", items=["g2", "g3"], a_thing="a gas stove",
         title="How to Save LPG Gas: Cooking Tips & Burner Care",
         desc=lambda c: "How to save LPG gas: pressure cooking, soaking, the right flame and clean burners. What a yellow flame means and how to clean gas stove burners.",
         keywords=["how to save LPG gas", "save cooking gas tips", "gas stove yellow flame", "clean gas stove burner", "gas stove on rent Delhi"],
         faq_h="Saving LPG: FAQs", cta="Need a gas stove?", published=EX_DATE, modified=EX_DATE,
         related=["gas-stove-on-rent-delhi", "is-microwave-cooking-safe", "fridge-temperature-food-safety"], body=g_lpg_save),
    dict(slug="is-microwave-cooking-safe", kind="explainer", pair="microwave-on-rent-delhi", kw="is microwave cooking safe",
         short="Is microwave cooking safe?", label="Microwave safety", main="mw", items=["mw"], a_thing="a microwave",
         title="Is Microwave Cooking Safe? Facts, Myths & How to Use One",
         desc=lambda c: "Is microwave cooking safe? Myths vs facts from health agencies, how to reheat food safely, what you can cook, and Rentilla’s microwave on rent.",
         keywords=["is microwave cooking safe", "microwave myths", "how to reheat food in microwave", "microwave on rent Delhi"],
         faq_h="Microwave safety: FAQs", cta="Quick, safe reheating at home", published=EX_DATE, modified=EX_DATE,
         related=["microwave-on-rent-delhi", "fridge-temperature-food-safety", "how-to-save-lpg-gas"], body=g_mw_safe),
    dict(slug="air-cooler-cleaning-dengue", kind="explainer", pair="air-cooler-on-rent-delhi", kw="how to clean air cooler",
         short="Air cooler cleaning and dengue", label="Cooler cleaning", main="co", items=["co"], a_thing="an air cooler",
         title="Air Cooler Cleaning & Dengue: Keep Your Cooler Safe",
         desc=lambda c: "How to clean an air cooler step by step, why weekly cleaning stops dengue mosquitoes, and how to get more cooling from a cooler in a Delhi summer.",
         keywords=["how to clean air cooler", "cooler dengue mosquito", "air cooler cleaning", "air cooler on rent Delhi"],
         faq_h="Cooler cleaning: FAQs", cta="Beat the heat for less", published=EX_DATE, modified=EX_DATE,
         related=["air-cooler-on-rent-delhi", "ceiling-fan-power-consumption", "haridwar-weather-home-guide"], body=g_cooler_dengue),
    dict(slug="ceiling-fan-power-consumption", kind="explainer", pair="ceiling-fan-on-rent-delhi", kw="ceiling fan power consumption",
         short="Ceiling fan power consumption", label="Fan electricity", main="fan", items=["fan"], a_thing="ceiling fans",
         title="Ceiling Fan Power Consumption: Units, Cost & Tips",
         desc=lambda c: "How many units a ceiling fan uses at each speed, what it costs to run in Delhi, and easy ways to save power, from regulators to BLDC fans.",
         keywords=["ceiling fan power consumption", "fan units per day", "ceiling fan electricity cost", "BLDC fan", "ceiling fan on rent Delhi"],
         faq_h="Ceiling fan electricity: FAQs", cta="Ceiling fans, installed free", published=EX_DATE, modified=EX_DATE,
         related=["ceiling-fan-on-rent-delhi", "air-cooler-cleaning-dengue", "geyser-electricity-consumption"], body=g_fan_power),
]
# each rental guide links back to its explainer first
for _x in GUIDES:
    _r = next((g for g in GUIDES if g["slug"] == _x.get("pair")), None)
    if _r and _x["slug"] not in _r["related"]:
        _r["related"] = [_x["slug"]] + _r["related"][:2]

# City guides: not tied to one product, so they're always published. `photo` is a real stock photo in img/real/ (1200×900).
HW_DATE = "2026-12-22"
GUIDES += [
    dict(slug="best-areas-to-live-in-haridwar", city=HW, city_name="Haridwar", kw="best areas to live in Haridwar",
         short="Best areas to live in Haridwar", label="Haridwar areas", main=None, items=[],
         title="Best Areas to Live in Haridwar: A Renter’s Guide",
         desc=lambda c: ("Shivalik Nagar, BHEL Ranipur, Jwalapur, Kankhal or Bahadrabad? Where to live in Haridwar for work, family or calm, "
                         "and how to furnish your flat on rent."),
         photo=("double-bed-with-storage-wood", "Double bed with storage in a wood finish, from Rentilla’s rental stock",
                "An actual photo from our stock: a double bed with storage."),
         keywords=["best areas to live in Haridwar", "where to live in Haridwar", "Shivalik Nagar Haridwar", "Jwalapur", "Kankhal", "flat on rent in Haridwar"],
         faq_h="Living in Haridwar: FAQs", cta="Furnishing a flat in Haridwar?",
         related=["living-near-sidcul-haridwar", "moving-to-haridwar-checklist", "haridwar-weather-home-guide", "furnish-guest-house-haridwar"],
         body=g_hw_areas, published=HW_DATE, modified=HW_DATE),
    dict(slug="living-near-sidcul-haridwar", city=HW, city_name="Haridwar", kw="SIDCUL Haridwar",
         short="Living near SIDCUL Haridwar", label="Living near SIDCUL", main=None, items=[],
         title="Living Near SIDCUL Haridwar: Where to Stay & Set Up",
         desc=lambda c: ("New job at SIDCUL Haridwar? Where to live near the industrial estate, how to set up a flat for shift work "
                         "and what furnishing it on rent costs."),
         photo=("single-bed-study-table-room", "Single bed, study table and office chair set up in a room, from Rentilla’s rental stock",
                "An actual set-up from our stock: a single bed, a study table and a chair."),
         keywords=["SIDCUL Haridwar", "flat near SIDCUL Haridwar", "room near SIDCUL", "Shivalik Nagar", "BHEL Ranipur", "furniture on rent Haridwar"],
         faq_h="Living near SIDCUL: FAQs", cta="Starting at SIDCUL? Furnish your flat on rent",
         related=["best-areas-to-live-in-haridwar", "moving-to-haridwar-checklist", "fridge-on-rent-delhi", "washing-machine-on-rent-delhi"],
         body=g_hw_sidcul, published=HW_DATE, modified=HW_DATE),
    dict(slug="moving-to-haridwar-checklist", city=HW, city_name="Haridwar", kw="moving to Haridwar",
         short="Moving to Haridwar checklist", label="Moving to Haridwar", main=None, items=[],
         title="Moving to Haridwar: A Checklist for Your First Month",
         desc=lambda c: ("Shifting to Haridwar? Plan around the 2027 Kumbh and the Kanwar Yatra, get tenant verification done, "
                         "set up utilities and furnish your flat on rent."),
         photo=("whirlpool-single-door-fridge", "Whirlpool single door refrigerator from Rentilla’s rental stock",
                "An actual photo from our stock: a single door fridge."),
         keywords=["moving to Haridwar", "shifting to Haridwar", "tenant verification Uttarakhand", "Haridwar Kumbh 2027", "furniture on rent Haridwar"],
         faq_h="Moving to Haridwar: FAQs", cta="Moving to Haridwar? Furnish your flat on rent",
         related=["best-areas-to-live-in-haridwar", "living-near-sidcul-haridwar", "haridwar-weather-home-guide"],
         body=g_hw_moving, published=HW_DATE, modified=HW_DATE),
    dict(slug="haridwar-weather-home-guide", city=HW, city_name="Haridwar", kw="Haridwar weather",
         short="Haridwar weather and your home", label="Haridwar weather", main=None, items=[],
         title="Haridwar Weather by Season: What Your Home Needs",
         desc=lambda c: ("Hot summers, heavy monsoon rain and cold winter nights: what each season in Haridwar means for your flat, "
                         "from coolers and fans to geysers and heaters."),
         photo=("lg-double-door-fridge", "LG double door refrigerator from Rentilla’s rental stock",
                "An actual photo from our stock: a double door fridge."),
         keywords=["Haridwar weather", "Haridwar summer temperature", "Haridwar winter", "cooler on rent Haridwar", "geyser on rent Haridwar"],
         faq_h="Haridwar weather and your home: FAQs", cta="Get your Haridwar home ready for the season",
         related=["air-cooler-on-rent-delhi", "geyser-on-rent-delhi", "moving-to-haridwar-checklist", "best-areas-to-live-in-haridwar"],
         body=g_hw_weather, published=HW_DATE, modified=HW_DATE),
    dict(slug="furnish-guest-house-haridwar", city=HW, city_name="Haridwar", kw="guest house furniture in Haridwar",
         short="Furnishing a guest house in Haridwar", label="Guest house furnishing", main=None, items=[],
         title="Furnishing a Guest House in Haridwar on Rent",
         desc=lambda c: (f"Opening a guest house, homestay or PG in Haridwar before Kumbh 2027? What each room needs, what renting costs "
                         "per room, and the rules to check."),
         photo=("double-bed-with-storage-velvet-1", "Double bed with two single mattresses, from Rentilla’s rental stock",
                "An actual photo from our stock: a double bed with two single mattresses.", (1200, 899)),
         keywords=["guest house furniture Haridwar", "homestay Haridwar", "PG furniture Haridwar", "Uttarakhand homestay rules 2026", "Haridwar Kumbh 2027"],
         faq_h="Guest houses in Haridwar: FAQs", cta="Furnishing rooms in Haridwar?",
         related=["best-areas-to-live-in-haridwar", "haridwar-weather-home-guide", "living-near-sidcul-haridwar", "geyser-on-rent-delhi"],
         body=g_hw_guesthouse, published=HW_DATE, modified=HW_DATE),
]
for _g in GUIDES:
    _g.setdefault("published", PUBLISHED)
    _g.setdefault("modified", PUBLISHED)

def published(items):
    """Guides whose main product is in the catalogue right now, plus every city guide (not tied to one product)."""
    keys = {i["key"] for i in items}
    return [g for g in GUIDES if g.get("city") or g["main"] in keys]

def cat_of(g, items):
    for i in items:
        if i["key"] == g["main"]: return i["cat"]
    return ""

# Links from the rest of the site ------------------------------------------------------------
CHIPS_CSS = (".chips{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 4px;padding:0!important;list-style:none}.chips li{margin:0!important}"
             ".chips a{display:inline-block;padding:7px 12px;border:1px solid var(--line);border-radius:999px;background:#fff;color:var(--green);"
             "font-weight:600;font-size:14px;line-height:1.3;text-decoration:none;white-space:normal}.chips a:hover{border-color:var(--green)}")
SITE_CSS = CHIPS_CSS + (".sguide{font-size:14px;color:var(--mut);margin:-6px 0 16px}.sguide a{color:var(--green);font-weight:600;white-space:nowrap}"
            ".cgh{font-size:20px;margin:22px 0 6px}.cguide{margin:0 0 6px;padding-left:1.2em}.cguide li{margin:.35em 0}.cguide a{color:var(--green);font-weight:600}")

def section_links(cat, pre, items):
    gs = [g for g in published(items) if cat_of(g, items) == cat and g.get("kind") != "explainer"]
    if not gs: return ""
    return ('<p class="sguide">Renting guides: ' + " · ".join(f'<a href="{pre}blog/{g["slug"]}/">{E(g["label"])}</a>' for g in gs) + "</p>")

def city_block(slug, pre):
    """Links from a city page (/rent/<slug>/) to that city's guides."""
    gs = [g for g in GUIDES if g.get("city") == slug]
    if not gs: return ""
    li = "".join(f'<li><a href="{pre}blog/{g["slug"]}/">{E(g["title"])}</a></li>' for g in gs)
    return f'<h3 class="cgh">{E(gs[0]["city_name"])} guides</h3><ul class="cguide">{li}</ul>'

def footer_nav(pre, items):
    # the site-wide footer lists the appliance guides; city guides are linked from their city page and the guides hub
    gs = [g for g in published(items) if not g.get("city") and g.get("kind") != "explainer"]
    if not gs: return ""
    return ('<nav class="fcity" aria-label="Renting guides"><a href="' + pre + 'blog/">Renting guides</a>'
            + "".join(f'<a href="{pre}blog/{g["slug"]}/">{E(g["short"])}</a>' for g in gs) + "</nav>")

# ---------------------------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------------------------
BLOG_CSS = """
.hero .wrap.one{grid-template-columns:minmax(0,1fr)}.hero h1{max-width:22ch}
.byline{display:flex;flex-wrap:wrap;gap:4px 16px;font-size:15px;color:#c4d1c8;margin:6px 0 0}.byline a{color:#fff;font-weight:600}
.post{max-width:760px;margin:0 auto}
.post p,.post li{font-size:17px;line-height:1.7}.post p{max-width:none}
.post h2{font-size:clamp(26px,3vw,32px);margin:1.8em 0 .5em;scroll-margin-top:90px}
.post h3{font:600 18px/1.35 Inter,system-ui,sans-serif;margin:1.4em 0 .4em}
.post a{color:var(--green);font-weight:600}.post .btn{color:#fff}.post .btn.amber{color:#1b1407}
.post ul,.post ol{padding-left:1.3em;margin:0 0 1em}.post li{margin:.45em 0}
.lead{margin:0 0 24px}.lead img{display:block;width:100%;height:auto;border-radius:18px}
.lead figcaption,.duo figcaption{font-size:14px;color:var(--mut);margin-top:8px;grid-column:1/-1}
.lead.small{max-width:420px;margin:18px 0}.lead.small img{background:#fff;border:1px solid var(--line)}
.answer{background:var(--mint);border-radius:16px;padding:18px 20px;margin:0 0 22px}.answer p{margin:0;font-size:18px}
.readnext{background:var(--mint);border-left:4px solid var(--green);border-radius:10px;padding:12px 16px;margin:6px 0 18px}
.toc{background:#fff;border:1px solid var(--line);border-radius:16px;padding:16px 20px;margin:0 0 8px}
.toc b{display:block;margin-bottom:6px;font-size:15px}.toc ol{margin:0;padding-left:1.2em;columns:2 230px;column-gap:28px}.toc li{margin:.2em 0;font-size:15px;line-height:1.5}
.pcards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:14px;margin:18px 0}
.pc{background:#fff;border:1px solid var(--line);border-top:3px solid var(--green);border-radius:16px;padding:14px 16px 16px;display:flex;flex-direction:column;gap:4px}
.pc img{width:100%;height:160px;object-fit:contain;margin-bottom:6px}.pc h3{margin:0;font:600 16px/1.35 Inter,system-ui,sans-serif}
.pc p{margin:0;font-size:14px;line-height:1.5}.pc .pcb{color:var(--mut)}.pc .pcp{font-size:15px}.pc .pcp b{font:700 24px/1.2 "Playfair Display",Georgia,serif;color:var(--green)}
.pc .pcd{color:var(--mut);font-size:13px}.pc .btn{margin-top:10px;align-self:start;min-height:42px;font-size:15px}
.tbl{overflow-x:auto;margin:16px 0 18px;border:1px solid var(--line);border-radius:14px;background:#fff}
.tbl table{border-collapse:collapse;width:100%;min-width:520px}.tbl th,.tbl td{padding:11px 14px;border-bottom:1px solid var(--line);text-align:left;font-size:15px;line-height:1.5;vertical-align:top}
.tbl thead th{background:#f0f5f1;font-weight:700}.tbl tbody th{font-weight:600;width:24%}.tbl tr:last-child th,.tbl tr:last-child td{border-bottom:0}
.duo{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:18px 0}.duo img{width:100%;height:auto;aspect-ratio:4/3;object-fit:contain;background:#fff;border:1px solid var(--line);border-radius:14px}
.faqs h3{font:600 18px/1.4 Inter,system-ui,sans-serif;margin:1.3em 0 .35em}
.rel{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,210px),1fr));gap:12px;margin:14px 0 0}
.rel a{display:block;background:#fff;border:1px solid var(--line);border-radius:14px;padding:14px 16px;text-decoration:none;color:var(--ink);font-weight:600;line-height:1.4}
.rel a small{display:block;color:var(--mut);font-weight:500;font-size:13px;margin-top:4px}
.cta{background:var(--forest);color:#f4f1ea;border-radius:20px;padding:24px;margin:34px 0 8px}.cta h2{color:#fff;margin:0 0 .4em}.cta p{color:#c4d1c8}
.cta .row{display:flex;gap:10px;flex-wrap:wrap}.cta .btn.line{color:#fff}
.post .author{max-width:none;margin-top:30px}
.hubgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:18px;margin-top:8px}
.hcard{background:#fff;border:1px solid var(--line);border-radius:18px;overflow:hidden;display:flex;flex-direction:column;text-decoration:none;color:var(--ink)}
.hcard img{display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:cover;background:#f0f5f1}.hcard img.fit{object-fit:contain;padding:14px}
.hcard div{padding:16px 18px 18px;display:flex;flex-direction:column;gap:6px;flex:1}.hcard h2,.hcard h3{font-size:22px;margin:0;line-height:1.2}
.hubh{margin:34px 0 6px}.hub-intro + .hubh{margin-top:18px}
.hcard p{font-size:15px;color:var(--mut);margin:0}.hcard span{margin-top:auto;padding-top:6px;color:var(--green);font-weight:700;font-size:15px}
.hub-intro{max-width:760px}
@media(max-width:520px){.duo{grid-template-columns:1fr}.toc ol{columns:1}.post p,.post li{font-size:16.5px}}
"""

def _date(d):
    dt = datetime.date.fromisoformat(d)
    return f"{dt.day} {dt.strftime('%B %Y')}"

def _rfc822(d):
    dt = datetime.datetime.fromisoformat(d + "T09:00:00+05:30")
    return dt.strftime("%a, %d %b %Y %H:%M:%S +0530")

def _words(htm):
    return len(re.sub(r"<[^>]+>", " ", htm).split())

def _shell(cfg, pre, title, desc, url, og_img, og_alt, head_extra, ld, body, hero, css, font_preload, track_js, wa_svg, foot_guides, og_type="article", here=""):
    C = cfg; D = C["domain"]; ph1, ph2 = C["phones"]
    logo = f'<a class="logo" href="{pre}"><img src="{pre}img/logo-96.webp" alt="" width="46" height="46"><span><b>RENTILLA</b><small>RENT FURNITURE &amp; APPLIANCES</small></span></a>'
    ldj = "\n".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld)
    return f"""<!DOCTYPE html>
<html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}"><link rel="canonical" href="{url}">
<meta name="robots" content="index,follow,max-image-preview:large"><meta name="theme-color" content="#0d2518">
<link rel="icon" type="image/png" href="{pre}img/favicon.png"><link rel="apple-touch-icon" href="{pre}img/logo.png">
<link rel="alternate" type="application/rss+xml" title="Rentilla renting guides" href="{D}/blog/feed.xml">
<meta property="og:type" content="{og_type}"><meta property="og:site_name" content="Rentilla"><meta property="og:locale" content="en_IN">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{url}">
<meta property="og:image" content="{og_img}"><meta property="og:image:alt" content="{E(og_alt)}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{E(title)}"><meta name="twitter:description" content="{E(desc)}"><meta name="twitter:image" content="{og_img}">
{head_extra}{font_preload}
{ldj}
<style>{css}{BLOG_CSS}{CHIPS_CSS}</style></head><body>
<header class="top"><div class="c"><a href="tel:+91{ph1}">Call&nbsp;{ph1}</a><a href="tel:+91{ph2}">{ph2}</a><a href="mailto:{C["email"]}">{C["email"]}</a></div><span>Free delivery · Free maintenance · No hidden charges</span></header>
<nav class="main" aria-label="Main"><div class="wrap">{logo}
<div class="links"><a href="{pre}#catalogue">Catalogue</a><a href="{pre}#packages">Packages</a><a href="{pre}blog/"{here}>Guides</a><a href="{pre}about/">About</a><a href="{pre}contact/">Contact</a></div>
<a class="btn" href="{pre}order/">Book now</a></div></nav>
<main><section class="hero band" style="padding-block:clamp(34px,5vw,60px)"><div class="wrap one"><div>{hero}</div></div></section>
<section class="band light"><div class="wrap">{body}</div></section></main>
<footer class="band" style="padding-block:28px"><div class="wrap"><div class="frow">{logo.replace('class="logo"', 'class="logo" style="color:#fff"')}<span>Just Move In, We’ve Got You Covered.</span></div>
<nav class="fcity" aria-label="Company"><a href="{pre}about/">About us</a><a href="{pre}contact/">Contact</a><a href="{pre}complaints/">Complaints</a><a href="{pre}track/">Track your order</a><a href="{pre}profile/">My profile</a><a href="{pre}terms/">Terms &amp; conditions</a><a href="{pre}privacy/">Privacy policy</a><a href="{pre}refund-cancellation/">Cancellation &amp; refunds</a><a href="{pre}shipping-delivery/">Delivery &amp; installation</a><a href="{pre}autopay/">Rent autopay</a></nav>
{foot_guides}
{paybadge.footer_row(pre)}
<div class="frow"><span>© {datetime.date.today().year} Rentilla. All rights reserved.</span><span><a href="tel:+91{ph1}">{ph1}</a> · <a href="tel:+91{ph2}">{ph2}</a> · <a href="mailto:{C["email"]}">{C["email"]}</a> · <a href="{C["instagram"]}">{C["insta_handle"]}</a></span></div></div></footer>
<aside aria-label="WhatsApp chat"><a class="wa" href="https://wa.me/{C["whatsapp"]}?text={_q("Hi Rentilla, I have a question about renting.")}" aria-label="Chat on WhatsApp">{wa_svg}</a></aside>
<script src="{pre}config.js"></script><script>{track_js}</script></body></html>"""

def _author(cfg, pre):
    n = cfg["founder_name"]; first = n.split()[0]
    initials = "".join(w[0] for w in n.split()[:2]).upper()
    return (f'<aside class="author" aria-label="About the author"><span class="mono" aria-hidden="true">{initials}</span>'
            f'<p><small>Written by</small><b>{E(n)}</b>, founder of Rentilla, based in {E(cfg["founder_city"])}. '
            f'{E(first)} still does much of the hands-on work himself: driving the delivery truck, installing appliances and setting up customers’ homes. '
            f'<a href="{pre}about/#founder">More about {E(first)}</a></p></aside>')

def article(g, c, cfg, items, cities, css, font_preload, track_js, wa_svg):
    D = cfg["domain"]; pre = c.pre
    url = f"{D}/blog/{g['slug']}/"
    b = g["body"](c)
    desc = g["desc"](c)
    title = g["title"]
    # the lead image: a real stock photo for city guides, a Rex scene for some appliance guides, otherwise the price-card photo is enough
    if g.get("photo"):
        stem, alt, cap = g["photo"][:3]
        pw, ph = g["photo"][3] if len(g["photo"]) > 3 else (1200, 900)
        sset = f'{pre}img/real/t/{stem}.webp 640w, {pre}img/real/{stem}.webp {pw}w'
        sizes = "(max-width: 800px) 100vw, 760px"
        lead = (f'<figure class="lead"><img src="{pre}img/real/{stem}.webp" srcset="{sset}" sizes="{sizes}" alt="{E(alt)}" width="{pw}" height="{ph}" '
                f'fetchpriority="high" decoding="async"><figcaption>{E(cap)}</figcaption></figure>')
        og_img, og_alt = f"{D}/img/real/{stem}.jpg", alt
        preload = f'<link rel="preload" as="image" href="{pre}img/real/{stem}.webp" imagesrcset="{sset}" imagesizes="{sizes}" fetchpriority="high">'
    elif g.get("hero"):
        stem, alt, cap = g["hero"]
        lead = (f'<figure class="lead"><img src="{pre}img/blog/{stem}.webp" alt="{E(alt)}" width="1024" height="576" fetchpriority="high" decoding="async">'
                f'<figcaption>{E(cap)}</figcaption></figure>')
        og_img, og_alt = f"{D}/img/blog/{stem}.jpg", alt
        preload = f'<link rel="preload" as="image" href="{pre}img/blog/{stem}.webp" fetchpriority="high">'
    else:
        lead = ""
        og_img, og_alt = f"{D}/img/og.jpg", "Rentilla: furniture and appliances on rent in Delhi NCR"
        preload = ""
    toc = "".join(f'<li><a href="#{sid}">{E(h)}</a></li>' for sid, h, _ in b["sections"]) + '<li><a href="#faq">FAQs</a></li>'
    blocks = [f'<h2 id="{sid}">{E(h)}</h2>\n{content}\n' for sid, h, content in b["sections"]]
    ex = next((x for x in published(items) if x.get("pair") == g["slug"]), None)
    if ex and blocks:
        blocks.insert(1, f'<p class="readnext">Read next: <a href="{c.guide(ex["slug"])}">{E(ex["title"])}</a></p>\n')
    secs = "".join(blocks)
    if not g.get("city") and g.get("kind") != "explainer":
        import citypages
        bc = citypages.guide_section(g["slug"], items, cities, pre)
        if bc:
            secs += bc + "\n"
            toc = toc.replace('<li><a href="#faq">FAQs</a></li>', '<li><a href="#by-city">By city</a></li><li><a href="#faq">FAQs</a></li>')
    faqs = "".join(f"<h3>{E(q)}</h3><p>{E(a)}</p>" for q, a in b["faqs"])
    rel_g = [x for x in published(items) if x["slug"] in g["related"]]
    rel = "".join(f'<a href="{c.guide(x["slug"])}">{E(x["title"])}<small>{E(x["city_name"]) + " guide" if x.get("city") else ("How-to guide" if x.get("kind") == "explainer" else "Renting guide")}</small></a>' for x in rel_g)
    if g.get("city"):
        cn = g["city_name"]
        cta = (f'<div class="cta"><h2>{E(g["cta"])}</h2><p>We deliver and install across {E(cn)}, free. No prepayment: you pay after everything is installed and working.</p>'
               f'<div class="row"><a class="btn amber" href="{c.order_in(g["city"])}">Book now</a>'
               f'<a class="btn line" href="{c.city(g["city"])}">See {E(cn)} prices</a>'
               f'<a class="btn line" href="{c.wa("Hi Rentilla, I want to rent furniture and appliances in " + cn + ".")}">Chat on WhatsApp</a></div></div>')
    else:
        thing = g.get("thing") or g["label"].lower()
        a_thing = g.get("a_thing") or ("an " if thing[:1] in "aeiou" else "a ") + thing
        cta = (f'<div class="cta"><h2>{E(g.get("cta") or "Ready to rent " + a_thing + "?")}</h2><p>Book online or on WhatsApp. No prepayment: you pay after it’s installed and working.</p>'
               f'<div class="row"><a class="btn amber" href="{c.order(g["main"])}">Book now</a>'
               f'<a class="btn line" href="{c.wa("Hi Rentilla, I want to rent " + a_thing + ".")}">Chat on WhatsApp</a></div></div>')
    faq_h = g.get("faq_h") or f'{g["label"]} on rent: FAQs'
    content_html = (f'<article class="post">{lead}<div class="answer"><p>{b["answer"]}</p></div>'
                    f'<nav class="toc" aria-label="On this page"><b>On this page</b><ol>{toc}</ol></nav>'
                    f'{secs}<h2 id="faq">{E(faq_h)}</h2><div class="faqs">{faqs}</div>'
                    f'{cta}{_author(cfg, pre)}'
                    + (f'<h2 id="related">Related guides</h2><div class="rel">{rel}</div>' if rel else "") + '</article>')
    words = _words(b["answer"] + secs + faqs)
    mins = max(1, round(words / 200))
    n = cfg["founder_name"]
    hero = (f'<div class="crumb"><a href="{pre}">Home</a> / <a href="{pre}blog/">Guides</a> / {E(g["short"])}</div>'
            f'<h1 style="font-size:clamp(32px,4.6vw,52px)">{E(title)}</h1>'
            f'<p class="byline"><span>By <a href="{pre}about/#founder">{E(n)}</a>, founder</span>'
            f'<span>Updated <time datetime="{g["modified"]}">{_date(g["modified"])}</time></span><span>{mins} min read</span></p>')
    section = f'{g["city_name"]} guides' if g.get("city") else "Renting guides"
    person = {"@type": "Person", "@id": D + "/about/#founder", "name": n, "url": D + "/about/#founder", "jobTitle": "Founder"}
    org = {"@type": "Organization", "@id": D + "/#business", "name": cfg["brand"], "url": D + "/", "logo": {"@type": "ImageObject", "url": D + "/img/logo.png"}}
    ld = [
        {"@context": "https://schema.org", "@type": "BlogPosting", "@id": url + "#article", "mainEntityOfPage": url, "url": url,
         "headline": title, "description": desc, "image": [og_img], "datePublished": g["published"], "dateModified": g["modified"],
         "author": person, "publisher": org, "inLanguage": "en-IN", "articleSection": section,
         "keywords": g.get("keywords") or [g["kw"], g["short"].lower(), "rent in Delhi NCR"], "wordCount": words,
         "isPartOf": {"@type": "Blog", "@id": D + "/blog/#blog", "name": "Rentilla renting guides", "url": D + "/blog/"},
         **({"about": {"@type": "City", "name": g["city_name"], "containedInPlace": {"@type": "State", "name": "Uttarakhand"}},
             "spatialCoverage": {"@type": "Place", "name": g["city_name"] + ", Uttarakhand"}} if g.get("city") else {})},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": D + "/"},
            {"@type": "ListItem", "position": 2, "name": "Guides", "item": D + "/blog/"},
            {"@type": "ListItem", "position": 3, "name": g["short"], "item": url}]},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in b["faqs"]]},
    ]
    head = (f'<meta property="article:published_time" content="{g["published"]}"><meta property="article:modified_time" content="{g["modified"]}">'
            f'<meta property="article:author" content="{D}/about/#founder"><meta property="article:section" content="{E(section)}">{preload}')
    return _shell(cfg, pre, title, desc, url, og_img, og_alt, head, ld, content_html, hero, css, font_preload, track_js, wa_svg,
                  footer_nav(pre, items)), words

def hub(cfg, items, ctxs, css, font_preload, track_js, wa_svg):
    D = cfg["domain"]; pre = "../"; url = f"{D}/blog/"
    gs = published(items)
    cityg = [g for g in gs if g.get("city")]
    expg = [g for g in gs if g.get("kind") == "explainer"]
    appg = [g for g in gs if not g.get("city") and g.get("kind") != "explainer"]
    title = "Renting Guides for Delhi NCR & Haridwar | Rentilla" if cityg else "Appliance Rental Guides for Delhi NCR | Rentilla"
    desc = ("Plain-English guides to renting and using a fridge, washing machine, RO purifier, geyser and more in Delhi NCR, plus guides to living "
            "in Haridwar." if cityg else
            "Plain-English guides to renting a fridge, washing machine, RO purifier, geyser and more in Delhi NCR: "
            "prices, what’s included and how to choose.")
    def hcard(g):
        c = ctxs[g["slug"]]
        if g.get("photo"):
            img = f'<img src="{pre}img/real/t/{g["photo"][0]}.webp" alt="{E(g["photo"][1])}" width="640" height="480" loading="lazy" decoding="async">'
            eyebrow = f'{E(g["city_name"])} guide' if g.get("city") else ("How-to guide" if g.get("kind") == "explainer" else f"From {c.R(g['main'])}/month")
        elif g.get("hero"):
            img = f'<img src="{pre}img/blog/{g["hero"][0]}.webp" alt="{E(g["hero"][1])}" width="1024" height="576" loading="lazy" decoding="async">'
            eyebrow = f"From {c.R(g['main'])}/month"
        else:
            it = c.item(g["main"])
            src = c._img(it, pre)
            img = f'<img class="fit" src="{src}" alt="{E(it["name"])} on rent" width="300" height="225" loading="lazy" decoding="async">'
            eyebrow = "How-to guide" if g.get("kind") == "explainer" else f"From {c.R(g['main'])}/month"
        return (f'<a class="hcard" href="{g["slug"]}/">{img}<div><span class="eyebrow" style="align-self:start;margin:0">{eyebrow}</span>'
                f'<h3>{E(g["title"])}</h3><p>{E(g["desc"](c))}</p><span>Read the guide →</span></div></a>')
    n = cfg["founder_name"]
    city_html = ""
    if cityg:
        cn = cityg[0]["city_name"]
        city_html = (f'<h2 id="{cityg[0]["city"]}" class="hubh">{E(cn)} guides</h2>'
                     f'<p class="mut">Where to live, what each season needs and how to set up a flat or a guest house in {E(cn)}, with links to our '
                     f'<a href="{pre}rent/{cityg[0]["city"]}/">{E(cn)} prices</a>.</p>'
                     f'<div class="hubgrid">{"".join(hcard(g) for g in cityg)}</div>'
                     '<h2 id="appliances" class="hubh">Appliance rental guides</h2>')
    body = (f'<div class="hub-intro"><p class="mut" style="font-size:18px">Practical guides to renting furniture and appliances, written by {E(n)}, '
            f'who delivers and installs them himself. Each one uses our real terms: one monthly plan, a refundable deposit of two months’ rent, '
            f'and payment only after installation.</p></div>'
            f'{city_html}<div class="hubgrid">{"".join(hcard(g) for g in appg)}</div>'
            + (f'<h2 id="how-to" class="hubh">Using your appliances</h2><p class="mut">Why each appliance matters, what it costs to run and how to get the most from it.</p>'
               f'<div class="hubgrid">{"".join(hcard(g) for g in expg)}</div>' if expg else "")
            + __import__("cityguides").hub_section(next(iter(ctxs.values())).cities, pre))
    h1 = "Renting <em>guides</em>" if cityg else "Appliance rental <em>guides</em>"
    hero = (f'<div class="crumb"><a href="{pre}">Home</a> / Guides</div><h1 style="font-size:clamp(34px,5vw,56px)">{h1}</h1>'
            f'<p class="byline"><span>By <a href="{pre}about/#founder">{E(n)}</a>, founder</span><span>{len(gs)} guides</span></p>')
    ld = [
        {"@context": "https://schema.org", "@type": "Blog", "@id": url + "#blog", "url": url, "name": "Rentilla renting guides", "description": desc,
         "inLanguage": "en-IN", "publisher": {"@type": "Organization", "@id": D + "/#business", "name": cfg["brand"], "url": D + "/"},
         "blogPost": [{"@type": "BlogPosting", "@id": f"{D}/blog/{g['slug']}/#article", "url": f"{D}/blog/{g['slug']}/", "headline": g["title"],
                       "datePublished": g["published"], "dateModified": g["modified"]} for g in gs]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": D + "/"},
            {"@type": "ListItem", "position": 2, "name": "Guides", "item": url}]},
    ]
    return _shell(cfg, pre, title, desc, url, f"{D}/img/og.jpg", "Rentilla: furniture and appliances on rent in Delhi NCR", "", ld, body, hero,
                  css, font_preload, track_js, wa_svg, footer_nav(pre, items), og_type="website", here=' aria-current="page"')

def feed(cfg, items, ctxs):
    D = cfg["domain"]
    gs = sorted(published(items), key=lambda g: g["modified"], reverse=True)
    it = "".join(f"<item><title>{E(g['title'])}</title><link>{D}/blog/{g['slug']}/</link><guid isPermaLink=\"true\">{D}/blog/{g['slug']}/</guid>"
                 f"<pubDate>{_rfc822(g['published'])}</pubDate><description>{E(g['desc'](ctxs[g['slug']]))}</description></item>\n" for g in gs)
    last = _rfc822(max((g["modified"] for g in gs), default=PUBLISHED))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel>\n'
            f"<title>Rentilla renting guides</title><link>{D}/blog/</link><description>Guides to renting furniture and appliances in Delhi NCR and Haridwar.</description>"
            f'<language>en-in</language><lastBuildDate>{last}</lastBuildDate><atom:link href="{D}/blog/feed.xml" rel="self" type="application/rss+xml"/>\n'
            + it + "</channel></rss>\n")

def write_all(out, cfg, items, static_items, cities, css, font_preload, track_js, wa_svg, img):
    """Write /blog/ and every guide. Returns sitemap entries [(url, lastmod)]."""
    D = cfg["domain"]
    gs = published(items)
    ctxs = {g["slug"]: Ctx(items, static_items, cfg, cities, "../../", img) for g in gs}
    os.makedirs(f"{out}/blog", exist_ok=True)
    urls = []
    for g in gs:
        d = f"{out}/blog/{g['slug']}"; os.makedirs(d, exist_ok=True)
        htm, _ = article(g, ctxs[g["slug"]], cfg, items, cities, css, font_preload, track_js, wa_svg)
        open(f"{d}/index.html", "w").write(htm)
        urls.append((f"{D}/blog/{g['slug']}/", g["modified"]))
    hub_ctx = {g["slug"]: Ctx(items, static_items, cfg, cities, "../", img) for g in gs}
    open(f"{out}/blog/index.html", "w").write(hub(cfg, items, hub_ctx, css, font_preload, track_js, wa_svg))
    open(f"{out}/blog/feed.xml", "w").write(feed(cfg, items, hub_ctx))
    if gs:
        urls.insert(0, (f"{D}/blog/", max(g["modified"] for g in gs)))
    return urls
