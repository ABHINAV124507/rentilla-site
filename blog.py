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
    def at(self, k): return f"{self.pre}#item-{k}"
    def guide(self, slug): return f"{self.pre}blog/{slug}/"
    def city(self, slug): return f"{self.pre}rent/{slug}/"
    def wa(self, text): return f"https://wa.me/{self.cfg['whatsapp']}?text=" + _q(text)
    @property
    def min_order(self): return rs(self.cfg["min_order"])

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

def cards(c, keys, best=None):
    """Price cards: photo, name, monthly rent, deposit and a booking link."""
    best = best or {}
    out = []
    for k in keys:
        if not c.has(k): continue
        i = c.item(k)
        out.append(
            f'<div class="pc"><img src="{c.img(k)}" alt="{E(i["name"])} on rent" width="300" height="225" loading="lazy" decoding="async">'
            f'<h3>{E(i["name"])}</h3>'
            + (f'<p class="pcb">{E(best[k])}</p>' if k in best else "")
            + f'<p class="pcp"><b>{c.R(k)}</b> / month</p><p class="pcd">Refundable deposit {c.D(k)} · 6-month lock-in</p>'
            f'<a class="btn" href="{c.order(k)}">Book this</a></div>')
    return f'<div class="pcards">{"".join(out)}</div>'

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
             "A TDS meter tells you in seconds; if you’re not sure, ask us when you book.</p>"),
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
         title="RO Water Purifier on Rent in Delhi: Price & Servicing", main="ro", items=["ro"],
         desc=lambda c: (f"RO water purifier on rent in Delhi NCR for {c.R('ro')}/month, with free installation and servicing. "
                         "TDS basics, what’s included and how renting works."),
         hero=("ro-water-purifier-on-rent-delhi", "Rex, Rentilla’s mascot, fitting a wall-mounted RO water purifier in a Delhi kitchen", "Our mascot Rex, fitting an RO water purifier."),
         related=["fridge-on-rent-delhi", "washing-machine-on-rent-delhi", "gas-stove-on-rent-delhi"], body=g_ro),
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
    dict(slug="ceiling-fan-on-rent-delhi", kw="ceiling fan on rent in Delhi", short="Ceiling fans on rent", label="Ceiling fans",
         title="Ceiling Fans on Rent in Delhi: Price, Installation & Tips", main="fan", items=["fan"],
         desc=lambda c: (f"Two ceiling fans on rent for {c.R('fan')}/month in Delhi NCR, installed free, with free repairs. "
                         "What installation needs and tips for your rented fans."),
         hero=None, related=["air-cooler-on-rent-delhi", "geyser-on-rent-delhi", "fridge-on-rent-delhi"], body=g_fans),
]
for _g in GUIDES:
    _g.setdefault("published", PUBLISHED)
    _g.setdefault("modified", PUBLISHED)

def published(items):
    """Guides whose main product is in the catalogue right now."""
    keys = {i["key"] for i in items}
    return [g for g in GUIDES if g["main"] in keys]

def cat_of(g, items):
    for i in items:
        if i["key"] == g["main"]: return i["cat"]
    return ""

# Links from the rest of the site ------------------------------------------------------------
SITE_CSS = (".sguide{font-size:14px;color:var(--mut);margin:-6px 0 16px}.sguide a{color:var(--green);font-weight:600;white-space:nowrap}")

def section_links(cat, pre, items):
    gs = [g for g in published(items) if cat_of(g, items) == cat]
    if not gs: return ""
    return ('<p class="sguide">Renting guides: ' + " · ".join(f'<a href="{pre}blog/{g["slug"]}/">{E(g["label"])}</a>' for g in gs) + "</p>")

def footer_nav(pre, items):
    gs = published(items)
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
.hcard div{padding:16px 18px 18px;display:flex;flex-direction:column;gap:6px;flex:1}.hcard h2{font-size:22px;margin:0;line-height:1.2}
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
<style>{css}{BLOG_CSS}</style></head><body>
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
    # the lead image: a Rex scene for some guides, otherwise the product photo in the price card is enough
    if g["hero"]:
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
    secs = "".join(f'<h2 id="{sid}">{E(h)}</h2>\n{content}\n' for sid, h, content in b["sections"])
    faqs = "".join(f"<h3>{E(q)}</h3><p>{E(a)}</p>" for q, a in b["faqs"])
    rel_g = [x for x in published(items) if x["slug"] in g["related"]]
    rel = "".join(f'<a href="{c.guide(x["slug"])}">{E(x["title"])}<small>Renting guide</small></a>' for x in rel_g)
    thing = g["label"].lower()
    cta = (f'<div class="cta"><h2>Ready to rent a {E(thing)}?</h2><p>Book online or on WhatsApp. No prepayment: you pay after it’s installed and working.</p>'
           f'<div class="row"><a class="btn amber" href="{c.order(g["main"])}">Book now</a>'
           f'<a class="btn line" href="{c.wa("Hi Rentilla, I want to rent a " + thing + ".")}">Chat on WhatsApp</a></div></div>')
    content_html = (f'<article class="post">{lead}<div class="answer"><p>{b["answer"]}</p></div>'
                    f'<nav class="toc" aria-label="On this page"><b>On this page</b><ol>{toc}</ol></nav>'
                    f'{secs}<h2 id="faq">{E(g["label"])} on rent: FAQs</h2><div class="faqs">{faqs}</div>'
                    f'{cta}{_author(cfg, pre)}'
                    + (f'<h2 id="related">Related guides</h2><div class="rel">{rel}</div>' if rel else "") + '</article>')
    words = _words(b["answer"] + secs + faqs)
    mins = max(1, round(words / 200))
    n = cfg["founder_name"]
    hero = (f'<div class="crumb"><a href="{pre}">Home</a> / <a href="{pre}blog/">Guides</a> / {E(g["short"])}</div>'
            f'<h1 style="font-size:clamp(32px,4.6vw,52px)">{E(title)}</h1>'
            f'<p class="byline"><span>By <a href="{pre}about/#founder">{E(n)}</a>, founder</span>'
            f'<span>Updated <time datetime="{g["modified"]}">{_date(g["modified"])}</time></span><span>{mins} min read</span></p>')
    person = {"@type": "Person", "@id": D + "/about/#founder", "name": n, "url": D + "/about/#founder", "jobTitle": "Founder"}
    org = {"@type": "Organization", "@id": D + "/#business", "name": cfg["brand"], "url": D + "/", "logo": {"@type": "ImageObject", "url": D + "/img/logo.png"}}
    ld = [
        {"@context": "https://schema.org", "@type": "BlogPosting", "@id": url + "#article", "mainEntityOfPage": url, "url": url,
         "headline": title, "description": desc, "image": [og_img], "datePublished": g["published"], "dateModified": g["modified"],
         "author": person, "publisher": org, "inLanguage": "en-IN", "articleSection": "Renting guides",
         "keywords": [g["kw"], g["short"].lower(), "rent in Delhi NCR"], "wordCount": words,
         "isPartOf": {"@type": "Blog", "@id": D + "/blog/#blog", "name": "Rentilla renting guides", "url": D + "/blog/"}},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": D + "/"},
            {"@type": "ListItem", "position": 2, "name": "Guides", "item": D + "/blog/"},
            {"@type": "ListItem", "position": 3, "name": g["short"], "item": url}]},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in b["faqs"]]},
    ]
    head = (f'<meta property="article:published_time" content="{g["published"]}"><meta property="article:modified_time" content="{g["modified"]}">'
            f'<meta property="article:author" content="{D}/about/#founder"><meta property="article:section" content="Renting guides">{preload}')
    return _shell(cfg, pre, title, desc, url, og_img, og_alt, head, ld, content_html, hero, css, font_preload, track_js, wa_svg,
                  footer_nav(pre, items)), words

def hub(cfg, items, ctxs, css, font_preload, track_js, wa_svg):
    D = cfg["domain"]; pre = "../"; url = f"{D}/blog/"
    gs = published(items)
    title = "Appliance Rental Guides for Delhi NCR | Rentilla"
    desc = ("Plain-English guides to renting a fridge, washing machine, RO purifier, geyser and more in Delhi NCR: "
            "prices, what’s included and how to choose.")
    cardh = []
    for g in gs:
        c = ctxs[g["slug"]]
        if g["hero"]:
            img = f'<img src="{pre}img/blog/{g["hero"][0]}.webp" alt="{E(g["hero"][1])}" width="1024" height="576" loading="lazy" decoding="async">'
        else:
            it = c.item(g["main"])
            src = c._img(it, pre)
            img = f'<img class="fit" src="{src}" alt="{E(it["name"])} on rent" width="300" height="225" loading="lazy" decoding="async">'
        cardh.append(f'<a class="hcard" href="{g["slug"]}/">{img}<div><span class="eyebrow" style="align-self:start;margin:0">From {c.R(g["main"])}/month</span>'
                     f'<h2>{E(g["title"])}</h2><p>{E(g["desc"](c))}</p><span>Read the guide →</span></div></a>')
    n = cfg["founder_name"]
    body = (f'<div class="hub-intro"><p class="mut" style="font-size:18px">Practical guides to renting appliances in Delhi NCR, written by {E(n)}, '
            f'who delivers and installs them himself. Each one covers prices, what’s included, how to choose and how renting works, '
            f'with our real terms: one monthly plan, a refundable deposit of two months’ rent, and payment only after installation.</p></div>'
            f'<div class="hubgrid">{"".join(cardh)}</div>')
    hero = (f'<div class="crumb"><a href="{pre}">Home</a> / Guides</div><h1 style="font-size:clamp(34px,5vw,56px)">Appliance rental <em>guides</em></h1>'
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
            f"<title>Rentilla renting guides</title><link>{D}/blog/</link><description>Guides to renting appliances in Delhi NCR.</description>"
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
