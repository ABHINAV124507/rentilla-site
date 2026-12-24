"""Five cost-comparison pages for every indexed city (Dec 2026): /rent/<city>/<page>/

  total-cost-of-furnishing           every cost of furnishing a home, option by option: renting, buying new with cash,
                                     on EMI, or second-hand (transport, installation, repairs, moving, dismantling, selling)
  rent-vs-emi                        what EMI and "no-cost EMI" really cost, against renting
  rent-vs-second-hand                buying used: the price, and the costs on top
  installation-and-dismantling-cost  assembly, installation, uninstallation and transport, every time you move
  rent-vs-buy-calculator             an interactive calculator, with every default sourced and editable

Outside figures come from the linked pages (bank EMI terms, Urban Company and NoBroker Delhi NCR rate cards, Porter fares,
NoBroker moving estimates, OLX's resale guide, online prices) and are shown as examples. Rentilla's prices are live; what's said
about Rentilla comes from its published terms. The pages say where another option costs less, so the comparison holds up.
"""
import datetime, html, json, os, re
import blog, citypages as cp, cityadvice as ca, furnituredata as fd
from citypages import choose, sent, who, climate, NOTE, nearby, pick_desc, pick_title, _plain

E = html.escape
rs = lambda n: f"₹{int(round(n)):,}"
ext = blog.ext
r100 = ca.r100
r10 = lambda n: int(round(n / 10.0)) * 10          # EMI extras: to the nearest ₹10
PUBLISHED = datetime.date(2026, 12, 24)

S = dict(
    hdfc_easy="https://www.hdfc.bank.in/easyemi/credit-card",
    hdfc_smart="https://www.hdfc.bank.in/smartemi?icid=website_ps_nav",
    hdfc_limit="https://www.hdfcbank.com/personal/products/loans/consumer-durable-loan",
    axis="https://www.axis.bank.in/docs/default-source/default-document-library/charges-applicable-on-credit-card-emi-transactions.pdf",
    jupiter="https://jupiter.money/blog/no-cost-emi-explained/",
    bt="https://www.businesstoday.in/amp/personal-finance/banking/story/festive-shopping-is-no-cost-emi-really-cost-free-heres-hidden-math-behind-free-money-deals-496769-2025-10-03",
    porter_delhi="https://porter.in/rent-mini-trucks-in-delhi",
    porter_3w="https://porter.in/trucks/eeco-in-delhi",
    porter_jaipur="https://porter.in/trucks/tata-ace-in-jaipur",
    porter_canter="https://porter.in/rent-mini-trucks-in-delhi/canter-14ft",
    uc_assembly="https://www.urbancompany.com/delhi-ncr-furniture-assembly",
    uc_chair="https://www.urbancompany.com/delhi-ncr-carpenters-gtb-enclave-dilshad-garden-new-delhi",
    uc_wm="https://urbancompany.com/delhi-ncr-washing-machine-repair-siri-fort-institutional-area-siri-fort-new-delhi",
    uc_ro="https://www.urbancompany.com/delhi-ncr-ro-repair-main-sagarpur-sagar-pur-new-delhi",
    uc_ro_un="https://www.urbancompany.com/ar/delhi-ncr-ro-repair-punjabi-bagh-apartment-punjabi-bagh-new-delhi",
)
L = lambda k, label: ext(S[k], label)

# --- figures (examples from the sources) ------------------------------------------------------
EMI_RATE, EMI_FEE, GST = 16.0, 299, 0.18          # Axis Bank merchant EMI: 16% a year, ₹299 + GST processing fee
ASSEMBLY = [("Single bed assembly", "from ₹449"), ("Double bed assembly", "from ₹599"), ("Hydraulic bed assembly", "from ₹1,299"),
            ("Single-door wardrobe assembly", "₹599"), ("Double-door wardrobe assembly", "₹849"), ("Three-door wardrobe assembly", "₹949")]
APPL = [("Washing machine installation", "from ₹399", "uc_wm"), ("Washing machine uninstallation", "from ₹399", "uc_wm"),
        ("Wall-mounted RO installation", "₹499", "uc_ro"), ("Under-the-counter RO installation", "₹649", "uc_ro"), ("RO uninstallation", "₹449", "uc_ro_un")]
PORTER_ACE, PORTER_3W, PORTER_CANTER, PORTER_JAIPUR = 350, 250, 1120, 220
LOCAL_MOVE_1BHK = (2000, 8000)

# the setup priced on these pages: (label, buy price, buy source, rent rows, set-up cost when you arrange it, uninstall cost)
SETUP = [
    ("Queen bed, engineered wood (Wakefit Cosmo)", 10499, fd.L("bed_queen", "Flipkart"), [("db66", 1)], 599, 0),
    ("Queen mattress, 3-inch foam (Wakefit DreamPod)", 5199, fd.L("mat_3in", "Flipkart"), [("m63", 2)], 0, 0),
    ("2-door wardrobe (Wakefit Twill)", 9819, fd.L("wardrobe", "Flipkart"), [(cp.WARDROBE, 1)], 849, 0),
    ("190 L single-door fridge (LG, from)", 15000, ext(ca.SRC["fridge"], "Bajaj Finserv"), [("f1", 1)], 0, 0),
    ("7 kg semi-automatic washing machine (from)", 9990, ext(ca.SRC["washer"], "Bajaj Finserv"), [("wm1", 1)], 399, 399),
]
BUY = sum(s[1] for s in SETUP)
SETUP_FIT = sum(s[4] for s in SETUP)       # ₹1,847: bed and wardrobe assembly, washing machine installation (Urban Company, Delhi NCR)

def emi_cost(P, rate=EMI_RATE, n=12, fee=EMI_FEE):
    r = rate / 1200.0
    m = P * r * (1 + r) ** n / ((1 + r) ** n - 1)
    interest = m * n - P
    return dict(monthly=m, interest=interest, fee=fee, gst=GST * (interest + fee), extra=interest + fee + GST * (interest + fee))

def show(e):
    """The same figures, rounded to ₹10 for the page."""
    return {k: (r10(v) if k in ("interest", "gst", "extra") else v) for k, v in e.items()}

def v(cs, key, *opts):
    """One of several phrasings, the same one every build for a city."""
    return choose(list(opts), cs, key)

def compare(a, lo, hi, what):
    """How a rent total compares with the cost range of another option."""
    if a < lo * 0.97: return "cheaper"
    if a > hi * 1.03: return "more expensive"
    return f"in the same range, depending on what you get back when you sell"

USED_CHECK = {
    "plains": "<li><b>Monsoon damage:</b> furniture kept in a damp room in {cn} can swell at the edges and grow mould at the back; check both.</li>",
    "dry": "<li><b>Heat and dust:</b> in {cn}, look for cracked, sun-faded finishes, and check that the fridge’s door seals are still soft.</li>",
    "foothills": "<li><b>Damp:</b> after {cn}’s long monsoon, check the underside and back panels for fungus, swelling and rust.</li>",
    "hills": "<li><b>Damp:</b> in {cn}, check the backs of wardrobes and the mattress for mould.</li>",
}

def rent_month(c):
    return sum(c.p(blog.pick(c, k)) * q for _, _, _, rows, _, _ in SETUP for k, q in rows if blog.pick(c, k))

GUIDES = [
    dict(slug="total-cost-of-furnishing", chip="Cost of furnishing a home", name="Cost of furnishing a home"),
    dict(slug="rent-vs-emi", chip="Renting vs EMI", name="Renting vs buying on EMI"),
    dict(slug="rent-vs-second-hand", chip="Renting vs second-hand", name="Renting vs buying second-hand"),
    dict(slug="installation-and-dismantling-cost", chip="Installation and dismantling costs", name="Installation and dismantling costs"),
    dict(slug="rent-vs-buy-calculator", chip="Rent vs buy calculator", name="Rent vs buy calculator"),
]

def porter_line(city):
    cn = E(city["name"])
    if city["slug"] == "jaipur":
        return f"In Jaipur, Porter’s Tata Ace mini truck has a base fare of ₹{PORTER_JAIPUR} ({L('porter_jaipur', 'Porter')}), before distance."
    return (f"Hiring a mini truck is the usual way: in Delhi, Porter’s Tata Ace has a base fare of ₹{PORTER_ACE} ({L('porter_delhi', 'Porter')}) "
            f"and a three-wheeler ₹{PORTER_3W} ({L('porter_3w', 'Porter')}), before distance" + ("" if city["slug"] == "delhi" else f"; local rates in {cn} differ") + ".")

def setup_table(c):
    rows = []
    for lab, p, src, rr, fit, _ in SETUP:
        rent = sum(c.p(blog.pick(c, k)) * q for k, q in rr if blog.pick(c, k))
        names = ", ".join((f"{q} × " if q > 1 else "") + c.name(blog.pick(c, k)) for k, q in rr if blog.pick(c, k))
        rows.append([E(lab), rs(p), src, f"{E(names)}: {rs(rent)}/month"])
    rows.append(["<b>Total</b>", f"<b>{rs(BUY)}</b>", "", f"<b>{rs(rent_month(c))}/month</b>"])
    return blog.table(["Item", "Price new", "Example from", "Rentilla"], rows)

def more_chips(city, here, pre):
    cs = city["slug"]
    li = [f'<li><a href="{pre}rent/{cs}/{g["slug"]}/">{E(g["chip"])}</a></li>' for g in GUIDES if g["slug"] != here]
    li += [f'<li><a href="{pre}rent/{cs}/{g["slug"]}/">{E(g["chip"])}</a></li>' for g in ca.GUIDES]
    li.append(f'<li><a href="{pre}rent/{cs}/guides/">All guides for {E(city["name"])}</a></li>')
    return f'<ul class="chips">{"".join(li)}</ul>'

def near_chips(city, slug, label, live, pre):
    return '<ul class="chips">' + "".join(f'<li><a href="{pre}rent/{x["slug"]}/{slug}/">{E(label)} in {E(x["name"])}</a></li>'
                                          for x in nearby(city, live)) + "</ul>"

def renting(c, city, zone, key, live, pre):
    cs = city["slug"]
    return (f"<p>{E(NOTE.get(cs, ''))}</p>" + cp.zone_terms(c, city, zone) + cp.terms_list("items", True, cs, key)
            + ca.near_line(city, live, pre, key) + (blog.city_block(cs, pre) if cs == "haridwar" else ""))

# ---------------------------------------------------------------------------------------------
# A. Every cost of furnishing a home
# ---------------------------------------------------------------------------------------------
def g_total(c, city, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    rent = rent_month(c); months, stay_txt = ca.STAY[aud]; m = max(months, 6)
    e = show(emi_cost(BUY))
    used = (r100(BUY * 0.4), r100(BUY * 0.6))
    net_new = (r100(BUY * 0.4), r100(BUY * 0.6))
    used_net = (r100(used[0] * 0.5 + SETUP_FIT + PORTER_ACE * len(SETUP)), r100(used[1] * 0.5 + SETUP_FIT + PORTER_ACE * len(SETUP)))
    rows = [
        ["Paid before or on day one", f"{rs(3 * rent)} (first month + deposit), after installation", rs(BUY), f"First EMI of {rs(e['monthly'])}, plus a {rs(EMI_FEE)} fee + GST", f"{rs(used[0])} to {rs(used[1])}"],
        ["Getting it home", "Free delivery", "Usually included online", "Usually included online", f"You arrange it: mini truck from ₹{PORTER_ACE} a trip (Delhi)"],
        ["Assembly and installation", "Free", "Often included online", "Often included online", f"About {rs(SETUP_FIT)} (bed, wardrobe, washing machine)"],
        ["Interest, fees and GST", "Nothing extra", "Nothing extra", f"About {rs(e['extra'])} over 12 months at {EMI_RATE:g}%", "Nothing extra"],
        ["Repairs", "Free while you rent", "Warranty, then yours", "Warranty, then yours", "Yours from day one"],
        ["Moving flats in the city", "Tell us first", f"₹{LOCAL_MOVE_1BHK[0]:,} to ₹{LOCAL_MOVE_1BHK[1]:,} (1 BHK)", f"₹{LOCAL_MOVE_1BHK[0]:,} to ₹{LOCAL_MOVE_1BHK[1]:,} (1 BHK)", f"₹{LOCAL_MOVE_1BHK[0]:,} to ₹{LOCAL_MOVE_1BHK[1]:,} (1 BHK)"],
        ["When you leave", "Free pickup; deposit refunded", "Sell for 40–60% back, or move it", "Sell for 40–60% back, or move it", "Sell it again, or move it"],
    ]
    table = blog.table(["", "Rent from Rentilla", "Buy new, cash", "Buy new, EMI", "Buy second-hand"], rows)
    tot = blog.table(["Option", f"Over {stay_txt}", "What you have at the end"], [
        ["Rent from Rentilla", rs(rent * m) + (" (6-month minimum)" if months < 6 else ""), "Nothing to sell or move; deposit refunded"],
        ["Buy new, cash", f"{rs(net_new[0])} to {rs(net_new[1])} after selling, plus any moves and repairs", "Selling to do, or furniture to move"],
        ["Buy new, EMI", f"{rs(net_new[0] + e['extra'])} to {rs(net_new[1] + e['extra'])} after selling", "The same, plus an EMI to finish if the term runs on"],
        ["Buy second-hand", f"About {rs(used_net[0])} to {rs(used_net[1])} if you resell at half what you paid", "Selling to do, or furniture to move"],
    ])
    answer = choose([
        f"Furnishing a basic home in {cn} (bed, mattress, wardrobe, fridge and washing machine) costs about <strong>{rs(BUY)}</strong> new, or <strong>{rs(rent)} a month</strong> to rent from Rentilla. "
        f"The price tag isn’t the whole cost: buying also means transport, assembly, repairs, moving and selling, and EMI adds about {rs(e['extra'])} in interest, fees and GST over a year.",
        f"In {cn}, renting a basic setup costs {rs(rent)} a month with delivery, installation and repairs included. Buying it costs about {rs(BUY)} new, {rs(BUY + e['extra'])} on a 12-month EMI, "
        f"or {rs(used[0])} to {rs(used[1])} second-hand, before transport, assembly, repairs and the work of selling it when you leave.",
        f"The cheapest option on paper isn’t always the cheapest in practice. A basic setup in {cn} costs {rs(rent)} a month to rent, about {rs(BUY)} to buy new and {rs(used[0])} to {rs(used[1])} second-hand; "
        "here’s every cost on top, option by option.",
    ], cs, "tot", "ans")
    sections = [
        ("setup", choose(["The setup we priced", "What’s in a basic setup", "A basic home, priced"], cs, "tot", "h-set"),
         v(cs, "tot-set", "<p>A bed, a mattress, a wardrobe, a fridge and a washing machine: enough for one or two people. Online prices change often, so treat them as examples:</p>",
           "<p>We priced the basics one or two people need: a bed and mattress, a wardrobe, a fridge and a washing machine. Online prices move often; these are examples:</p>",
           "<p>Here’s a simple setup for one or two people, with example prices from online stores (they change often):</p>") + setup_table(c)),
        ("costs", choose(["Every cost, option by option", "What each option really costs", "The full list of costs"], cs, "tot", "h-cost"),
         table + "<p>Sources: assembly and installation are Urban Company’s Delhi NCR rates "
         f"({L('uc_assembly', 'furniture')}, {L('uc_wm', 'washing machine')}); EMI at Axis Bank’s merchant EMI terms ({L('axis', 'Axis Bank')}); moving within a city from "
         f"{ext(ca.SRC['nb_local'], 'NoBroker')}; resale from {ext(ca.SRC['olx'], 'OLX’s pricing guide')}; online delivery and installation from a {fd.L('ct_leonis', 'Flipkart listing')}.</p>"),
        ("totals", choose([f"Over {stay_txt}", "The totals", "Adding it up"], cs, "tot", "h-tot"),
         f"<p>{ca.aud_line(aud, cn, 'tot')} For {stay_txt}, after selling what you bought:</p>" + tot
         + f"<p>Over {stay_txt}, renting costs {rs(rent * m)}. Buying new and selling it on comes to {rs(net_new[0])} to {rs(net_new[1])}, so renting is "
           f"{compare(rent * m, net_new[0], net_new[1], 'new')}; second-hand comes to about {rs(used_net[0])} to {rs(used_net[1])}, so renting is "
           f"{compare(rent * m, used_net[0], used_net[1], 'used')}. "
           + v(cs, "tot-used", "Second-hand can cost the least on paper, if you find good pieces, move and assemble them yourself, and nothing breaks.",
               "On paper, second-hand often comes out cheapest, as long as the pieces are sound, you handle transport and assembly, and nothing breaks.")
           + " Renting is the only option with nothing to arrange, fix, move or sell.</p>"),
        ("left-out", choose(["What the totals leave out", "Costs that don’t show up in rupees", "The hidden costs"], cs, "tot", "h-left"),
         "<ul>" + v(cs, "tot-l1", "<li><b>Time.</b> Shopping, waiting for deliveries, finding a carpenter, and selling it all at the end.</li>",
                    "<li><b>Your time.</b> Comparing prices, waiting in for deliveries, booking a carpenter, then listing and selling everything when you leave.</li>",
                    "<li><b>Hours, not rupees.</b> Each purchase means choosing, waiting for delivery and getting it assembled; each exit means finding buyers.</li>")
         + v(cs, "tot-l2", "<li><b>Risk.</b> A breakdown after the warranty, or a second-hand fridge that stops cooling, is your bill.</li>",
             "<li><b>Breakdowns.</b> Once a warranty ends, or with second-hand pieces from day one, every repair is paid by you.</li>",
             "<li><b>Surprises.</b> When you own it, a washing machine that stops spinning or a fridge that stops cooling means a repair visit and parts.</li>")
         + v(cs, "tot-l3", f"<li><b>Cash flow.</b> {rs(BUY)} on day one, or an EMI that blocks your card limit, against a monthly rent.</li>",
             f"<li><b>Money tied up.</b> Buying puts {rs(BUY)} into furniture on day one; an EMI blocks that much of your card limit instead.</li>")
         + "<li><b>Upkeep.</b> " + fd.CLIMATE["wood"][climate(city)].format(cn=cn) + "</li>"
         f"<li><b>Moving out of {cn}.</b> Owning means selling at a loss or paying to move it; see <a href=\"{pre}rent/{cs}/furniture-moving-cost/\">moving costs</a>.</li></ul>"),
        ("which", choose(["Which option fits you", "Choosing an option", f"What makes sense in {cn}"], cs, "tot", "h-which"),
         "<p>" + {"students": "For a course of a year or two, renting or second-hand make the most sense; renting is the one with nothing to fix or sell at the end.",
                  "work": "If your posting could end or move, renting keeps you free to go; buying makes sense once you know you’re staying for years.",
                  "pilgrim": "For a season, buying anything big rarely pays; renting, then a free pickup, is simpler.",
                  "family": "A family staying for years may well buy; for a year or two, renting avoids the big upfront spend and the selling at the end."}[aud]
         + f" Try your own numbers in the <a href=\"{pre}rent/{cs}/rent-vs-buy-calculator/\">rent vs buy calculator for {cn}</a>.</p>"),
        ("local", f"Renting in {cn}", renting(c, city, zone, "tot", live, pre)),
    ]
    faqs = ca.pick_faqs([
        (f"How much does it cost to furnish a home in {city['name']}?", f"About {rs(BUY)} to buy a basic setup new, {rs(used[0])} to {rs(used[1])} second-hand, or {rs(rent)} a month to rent from Rentilla."),
        ("Is renting cheaper than buying?", "For short stays, usually yes. Over two years or more, buying new usually costs less, and second-hand can cost less still if nothing breaks."),
        ("What does EMI add to the cost?", f"On {rs(BUY)} over 12 months at {EMI_RATE:g}%, about {rs(e['extra'])} in interest, the processing fee and 18% GST on both."),
        ("What extra costs come with buying?", "Transport, assembly and installation, repairs after the warranty, moving, and the loss when you sell."),
        ("What do I pay upfront to rent?", f"For this setup, {rs(3 * rent)}: the first month’s rent and a refundable deposit of two months’ rent, after installation."),
        ("Can I work out my own numbers?", "Yes. The rent vs buy calculator lets you pick items, the length of your stay and your own prices."),
    ], 4, cs, "tot")
    return dict(answer=answer, sections=sections, faqs=faqs,
                title=[f"Cost of Furnishing a Home in {city['name']}: Rent vs Buy | Rentilla", f"Cost of Furnishing a Home in {city['name']} | Rentilla",
                       f"Cost of Furnishing a Home in {city['name']}", f"Furnishing Costs in {city['name']} | Rentilla"],
                h1=f"What it really costs to furnish a home in {city['name']}",
                desc=[f"Furnishing a home in {city['name']}: buying new costs about {rs(BUY)}, second-hand {rs(used[0])}+, renting {rs(rent)}/month. Every cost compared, from EMI to moving.",
                      f"Every cost of furnishing a home in {city['name']}, compared: renting, buying new with cash or EMI, and second-hand, with transport, repairs and selling.",
                      f"Furnishing a home in {city['name']}: rent, buy new, EMI or second-hand? Every cost compared."])

# ---------------------------------------------------------------------------------------------
# B. Renting vs EMI
# ---------------------------------------------------------------------------------------------
def g_emi(c, city, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    rent = rent_month(c); months, stay_txt = ca.STAY[aud]
    e0 = emi_cost(BUY); e = show(e0)
    nc_extra = r10(EMI_FEE + GST * (e0["interest"] + EMI_FEE))
    sched = blog.table(["", "Buying on a 12-month EMI", "Renting from Rentilla"], [
        ["Day one", f"{rs(EMI_FEE)} fee + GST; first EMI follows", f"{rs(3 * rent)} after installation (first month + refundable deposit)"],
        ["Each month", f"About {rs(e['monthly'])}, plus GST on that month’s interest", f"{rs(rent)}"],
        ["After 12 months", f"Paid about {rs(BUY + e['extra'])}; you own furniture that sells for about {rs(r100(BUY * 0.4))} to {rs(r100(BUY * 0.6))}",
         f"Paid {rs(12 * rent)}; deposit of {rs(2 * rent)} refunded when you return the items"],
    ])
    answer = choose([
        f"An EMI spreads the price but adds to it. Buying a basic setup in {cn} for {rs(BUY)} on a 12-month EMI at {EMI_RATE:g}% costs about {rs(e['extra'])} extra in interest, "
        f"fees and GST, or about {rs(e['monthly'])} a month. Renting the same setup from Rentilla costs {rs(rent)} a month, with nothing to sell or move at the end.",
        f"Even “no-cost” EMI isn’t free: you still pay 18% GST on the interest the bank charges, plus a processing fee. On a {rs(BUY)} setup over 12 months, a regular EMI at "
        f"{EMI_RATE:g}% adds about {rs(e['extra'])}, and a no-cost EMI about {rs(nc_extra)}. Renting in {cn} costs {rs(rent)} a month with no interest at all.",
        f"In {cn}, an EMI of about {rs(e['monthly'])} a month for 12 months buys a basic setup; renting it costs {rs(rent)} a month. The EMI buyer owns the furniture at the end, "
        f"worth about 40–60% of the price if sold; the renter has nothing to sell, move or repair.",
    ], cs, "emi", "ans")
    sections = [
        ("how", choose(["How EMI works", "The kinds of EMI", "EMI, explained"], cs, "emi", "h-how"),
         "<ul>" + v(cs, "emi-h1", "<li><b>Merchant EMI on a credit card:</b> the shop or website converts the price into monthly instalments with interest and a processing fee.</li>",
                    "<li><b>Credit card EMI at checkout:</b> you pick an EMI option when you pay, and the bank splits the price into monthly instalments, adding interest and a processing fee.</li>")
         + v(cs, "emi-h2", "<li><b>No-cost EMI:</b> the seller gives a discount equal to the interest, so the instalments add up to the price, but GST and the fee still apply.</li>",
             "<li><b>No-cost EMI:</b> a discount from the seller or brand offsets the interest, so your instalments total the price; GST on that interest, and any fee, are still charged.</li>")
         + v(cs, "emi-h3", "<li><b>Converting a card purchase later:</b> banks let you turn a purchase into EMIs after the fact, usually at a higher rate.</li>",
             "<li><b>EMI after you buy:</b> many banks let you convert a card purchase into instalments later, often at a higher rate than checkout EMI.</li>") + "</ul>"),
        ("cost", choose(["What EMI really costs", "Interest, fees and GST", "The real price of an EMI"], cs, "emi", "h-cost"),
         f"<p>Rates vary by bank and offer. Some published examples:</p><ul>"
         f"<li>HDFC Bank’s EasyEMI lists a processing fee of ₹99 to ₹699 plus GST, tenures of 3 to 48 months, and interest rates from 11.56% to 21% a year for July to September 2026 ({L('hdfc_easy', 'HDFC Bank')}).</li>"
         f"<li>Axis Bank’s merchant EMI lists a ₹299 + GST processing fee, 16% interest, and a 3% charge on the outstanding principal if you close it early ({L('axis', 'Axis Bank')}).</li>"
         f"<li>Converting a purchase later can cost more: HDFC Bank’s SmartEMI showed an APR of 23.53% for July to September 2026 ({L('hdfc_smart', 'HDFC Bank')}).</li>"
         f"<li>GST at 18% applies to the interest in each instalment ({L('hdfc_easy', 'HDFC Bank')}).</li></ul>"
         f"<p>On a {rs(BUY)} setup over 12 months at {EMI_RATE:g}% with a {rs(EMI_FEE)} fee, that’s about {rs(e['interest'])} in interest, {rs(EMI_FEE)} in fees and "
         f"{rs(e['gst'])} in GST: <b>{rs(e['extra'])} on top of the price</b>.</p>"),
        ("no-cost", choose(["No-cost EMI isn’t free", "The catch in no-cost EMI", "What no-cost EMI costs"], cs, "emi", "h-nc"),
         f"<p>With a no-cost EMI the interest is absorbed as a discount, but 18% GST on that interest is still charged, a processing fee may apply, and you may give up a cash "
         f"discount or cashback you’d have got by paying upfront ({L('jupiter', 'Jupiter')}). Processing fees of ₹100 to ₹1,000 are common ({L('bt', 'Business Today')}). "
         f"On the same {rs(BUY)} setup over 12 months, with interest at {EMI_RATE:g}% and a {rs(EMI_FEE)} fee, that’s still about {rs(nc_extra)}.</p>"),
        ("compare", choose(["EMI or rent, month by month", "Renting vs EMI, side by side", "What you pay, and what you’re left with"], cs, "emi", "h-cmp"),
         sched + f"<p>{ca.aud_line(aud, cn, 'emi')} "
         + (f"For {stay_txt}, a 12-month EMI would still have {12 - months} instalments to run when you leave, on furniture you then have to sell or move.</p>" if months < 12 else
            f"Over {stay_txt} the EMI is paid off by the time you leave, and the question becomes whether to sell the furniture or move it.</p>")),
        ("check", choose(["Before you sign up for an EMI", "Read the fine print", "Things to check"], cs, "emi", "h-chk"),
         "<ul>" + v(cs, "emi-c1", f"<li>The bank blocks your credit limit for the full price, releasing it as you pay the EMIs ({L('hdfc_limit', 'HDFC Bank')}).</li>",
                    f"<li>Your credit limit is blocked for the whole amount and freed up as the EMIs are paid ({L('hdfc_limit', 'HDFC Bank')}).</li>")
         + v(cs, "emi-c2", f"<li>Reward points earned on a purchase can be reversed when it’s converted to EMI ({L('hdfc_smart', 'HDFC Bank')}).</li>",
             f"<li>Converting a purchase to EMI can mean losing the reward points it earned ({L('hdfc_smart', 'HDFC Bank')}).</li>")
         + v(cs, "emi-c3", "<li>Closing an EMI early can carry a foreclosure charge, and a missed EMI brings late fees and interest.</li>",
             "<li>Paying off early may cost a foreclosure charge; missing an instalment adds late fees and interest.</li>")
         + v(cs, "emi-c4", "<li>Ask for the total payable, including GST, before you agree.</li>", "<li>Before you agree, ask for the total you’ll pay, GST included.</li>") + "</ul>"),
        ("local", f"Renting in {cn}", renting(c, city, zone, "emi", live, pre)),
    ]
    faqs = ca.pick_faqs([
        ("Is no-cost EMI really free?", "No. You still pay 18% GST on the interest, usually a processing fee, and you may lose a cash discount or cashback."),
        ("How much does EMI add to the price?", f"On {rs(BUY)} over 12 months at {EMI_RATE:g}% with a {rs(EMI_FEE)} fee, about {rs(e['extra'])} including GST."),
        ("Is GST charged on EMI interest?", "Yes. GST at 18% is charged on the interest part of credit card EMIs and on the processing fee."),
        ("Is renting cheaper than buying on EMI?", "For a short stay, usually yes: there’s no interest, and nothing to sell or move at the end. Over several years, buying usually costs less."),
        (f"How much does a basic setup cost to rent in {city['name']}?", f"{rs(rent)} a month for a bed, mattress, wardrobe, fridge and washing machine, with a refundable deposit of {rs(2 * rent)}."),
        ("Does an EMI block my credit card limit?", "Yes: the full price is blocked and released as you pay the instalments."),
    ], 4, cs, "emi")
    return dict(answer=answer, sections=sections, faqs=faqs,
                title=[f"Renting vs Buying Furniture on EMI in {city['name']} | Rentilla", f"Renting vs Buying on EMI in {city['name']} | Rentilla",
                       f"Rent vs EMI in {city['name']} | Rentilla", f"Renting vs EMI in {city['name']}"],
                h1=f"Renting vs buying furniture on EMI in {city['name']}",
                desc=[f"Buying furniture on EMI in {city['name']}? Interest, fees and 18% GST add about {rs(e['extra'])} to a {rs(BUY)} setup. See how renting compares.",
                      f"What EMI and no-cost EMI really cost when furnishing a home in {city['name']}, with bank rates and GST, against renting from Rentilla.",
                      f"Renting vs EMI in {city['name']}: interest, fees and GST, compared with renting."])

# ---------------------------------------------------------------------------------------------
# C. Renting vs second-hand
# ---------------------------------------------------------------------------------------------
def g_used(c, city, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    rent = rent_month(c)
    used = (r100(BUY * 0.4), r100(BUY * 0.6))
    rows = [[E(l), rs(p), f"{rs(r100(p * 0.4))} to {rs(r100(p * 0.6))}"] for l, p, _, _, _, _ in SETUP]
    rows.append(["<b>Total</b>", f"<b>{rs(BUY)}</b>", f"<b>{rs(used[0])} to {rs(used[1])}</b>"])
    vs = blog.table(["", "Buy second-hand", "Rent from Rentilla"], [
        ["Price", f"{rs(used[0])} to {rs(used[1])} for the setup", f"{rs(rent)} a month; deposit refunded"],
        ["Getting it home", "Your job: a mini truck per seller", "Free delivery"],
        ["Assembly and installation", f"About {rs(SETUP_FIT)}", "Free"],
        ["Warranty and repairs", "Usually none; repairs are yours", "Free repairs while you rent"],
        ["Condition", "As seen; hidden faults show up later", "Checked at delivery; refuse anything damaged"],
        ["When you leave", "Sell it again, or move it", "Free pickup"],
    ])
    answer = choose([
        f"Second-hand furniture costs less upfront: good-condition used furniture sells for about 40–60% of its original price, so a basic setup might cost {rs(used[0])} to {rs(used[1])} in {cn}. "
        f"On top, you arrange the transport, the assembly (about {rs(SETUP_FIT)}) and any repairs, with no warranty. Renting costs {rs(rent)} a month with all of that included.",
        f"Buying used in {cn} can be the cheapest way to furnish a home, if you find good pieces and nothing breaks. Expect to pay 40–60% of the new price, plus a mini truck, a carpenter and "
        f"your own repairs. Renting from Rentilla costs {rs(rent)} a month for a basic setup, delivered, installed and repaired free.",
        f"A second-hand setup in {cn} costs roughly {rs(used[0])} to {rs(used[1])}, plus transport and about {rs(SETUP_FIT)} to assemble and install. It’s cheaper than new, but it comes as seen, "
        f"with no warranty. Renting costs {rs(rent)} a month, and anything that breaks is fixed free.",
    ], cs, "used", "ans")
    sections = [
        ("price", choose(["What used furniture costs", "Second-hand prices", "The price of buying used"], cs, "used", "h-price"),
         f"<p>OLX’s guide to pricing second-hand items puts good-condition used furniture at 40–60% of its original price ({ext(ca.SRC['olx'], 'OLX')}). For a basic setup:</p>"
         + blog.table(["Item", "New", "Used at 40–60%"], rows)),
        ("on-top", choose(["The costs on top", "What you pay besides the price", "Extra costs of buying used"], cs, "used", "h-top"),
         f"<ul><li><b>Transport.</b> {porter_line(city)} " + v(cs, "used-t", "Each seller usually means a separate trip.", "Buying from several sellers means several trips.") + "</li>"
         f"<li><b>Assembly and installation.</b> On Urban Company’s Delhi NCR rates, a double bed costs from ₹599 and a double-door wardrobe ₹849 to assemble "
         f"({L('uc_assembly', 'furniture rates')}), and a washing machine from ₹399 to install ({L('uc_wm', 'appliance rates')}).</li>"
         f"<li><b>Repairs.</b> With no warranty, faults are yours: a fridge gas refill is ₹1,400 on one Delhi rate card ({ext(ca.SRC['nb_fridge'], 'NoBroker')}).</li>"
         + v(cs, "used-cl", "<li><b>Cleaning.</b> Used mattresses and sofas usually need a deep clean, or replacing.</li>",
             "<li><b>Cleaning.</b> A used mattress or sofa usually needs a professional clean before you use it, if it’s worth keeping at all.</li>") + "</ul>"),
        ("check", choose(["What to check before you buy used", "Inspect before you pay", "A used-furniture checklist"], cs, "used", "h-chk"),
         "<ul>" + v(cs, "used-c1", "<li><b>Wood:</b> look for termite trails and powder, swollen edges and loose joints.</li>",
                    "<li><b>Wooden pieces:</b> check for termite mud trails or fine powder, edges that have swollen, and joints that wobble.</li>")
         + v(cs, "used-c2", "<li><b>Beds and sofas:</b> check seams and corners for bed bugs, and press the cushions for sagging foam.</li>",
             "<li><b>Beds and sofas:</b> look along seams and corners for bed bugs, and sit down to feel for sagging foam or springs.</li>")
         + v(cs, "used-c3", "<li><b>Wardrobes:</b> open every door and drawer, and check that the back panel isn’t bowing.</li>",
             "<li><b>Wardrobes:</b> try every hinge, lock and drawer, and check the back panel is flat and firmly fixed.</li>")
         + v(cs, "used-c4", "<li><b>Fridges:</b> ask to see it running cold, and listen for a noisy compressor.</li>",
             "<li><b>Fridges:</b> see it switched on and cooling, check the door seals, and listen to the compressor.</li>")
         + v(cs, "used-c5", "<li><b>Washing machines:</b> run a short cycle, including the spin and the drain.</li>",
             "<li><b>Washing machines:</b> ask for a short wash, and watch it fill, spin and drain.</li>")
         + USED_CHECK[climate(city)].format(cn=cn) + "</ul>"),
        ("vs", choose(["Used vs rented, side by side", "Second-hand or rent?", "How they compare"], cs, "used", "h-vs"), vs),
        ("when", choose(["When second-hand makes sense", "When buying used is the better deal", "Is second-hand ever better?"], cs, "used", "h-when"),
         "<p>" + {"students": f"If you’re handy, have friends to help and don’t mind a gamble, second-hand can be the cheapest way through a course in {cn}. If you’d rather not spend weekends fixing and selling furniture, renting is simpler.",
                  "work": "Second-hand suits you if you have the time to hunt, inspect and arrange transport. If your days go to work, renting saves the weekends.",
                  "pilgrim": "For a season’s stay, the work of buying used, then selling it again, rarely pays off. Renting, then a free pickup, is simpler.",
                  "family": "For a long stay, good second-hand pieces can be a bargain. For a year or two, the effort and the risk often outweigh the savings."}[aud] + "</p>"),
        ("local", f"Renting in {cn}", renting(c, city, zone, "used", live, pre)),
    ]
    faqs = ca.pick_faqs([
        ("How much does second-hand furniture cost?", "Good-condition used furniture sells for about 40–60% of its original price, according to OLX’s pricing guide."),
        ("Is second-hand cheaper than renting?", "Upfront, often yes. Add transport, assembly, repairs with no warranty, and selling it again, and for a short stay renting is often simpler and close in cost."),
        ("What should I check before buying a used fridge?", "See it running cold, listen to the compressor, and check the door seals."),
        ("How do I spot termites in used furniture?", "Look for mud trails, fine wood powder and hollow-sounding spots, and check the joints and the back panels."),
        ("Does rented furniture come with a warranty?", "Repairs and maintenance are free for as long as you rent from Rentilla, and you can refuse anything damaged at delivery."),
        (f"How much does it cost to rent a basic setup in {city['name']}?", f"{rs(rent)} a month for a bed, mattress, wardrobe, fridge and washing machine."),
    ], 4, cs, "used")
    return dict(answer=answer, sections=sections, faqs=faqs,
                title=[f"Renting vs Second-Hand Furniture in {city['name']} | Rentilla", f"Rent vs Second-Hand Furniture in {city['name']} | Rentilla",
                       f"Second-Hand Furniture vs Renting in {city['name']}", f"Rent vs Used Furniture in {city['name']}"],
                h1=f"Renting vs buying second-hand furniture in {city['name']}",
                desc=[f"Buying second-hand furniture in {city['name']}? It costs 40–60% of the new price, plus transport, assembly and repairs. See how renting compares.",
                      f"Second-hand furniture vs renting in {city['name']}: used prices, the costs on top, what to check, and when renting from Rentilla makes more sense.",
                      f"Renting vs buying second-hand furniture in {city['name']}: prices and hidden costs."])

# ---------------------------------------------------------------------------------------------
# D. Installation and dismantling
# ---------------------------------------------------------------------------------------------
def g_install(c, city, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    rent = rent_month(c)
    asm = blog.table(["Job", "Urban Company, Delhi NCR"], [[a, b] for a, b in ASSEMBLY] + [["Office chair assembly", "from ₹249"]])
    app = blog.table(["Job", "Urban Company, Delhi NCR"], [[a, b] for a, b, _ in APPL])
    cycle = 399 + 399 + 449 + 499
    answer = choose([
        f"Owning furniture means paying to put it together, and to take it apart every time you move. On Urban Company’s Delhi NCR rates, a double bed costs from ₹599 to assemble, a double-door "
        f"wardrobe ₹849 and a washing machine from ₹399 to install. When you rent from Rentilla in {cn}, delivery and installation are free.",
        f"Assembly and installation add up: from ₹599 for a double bed, ₹849 for a double-door wardrobe, from ₹399 to install a washing machine and ₹499 for a wall-mounted RO, on Urban Company’s "
        f"Delhi NCR rates. Every move repeats much of it. Renting from Rentilla in {cn}, delivery and installation are free, and so is the pickup when you leave.",
        f"In {cn}, the cost of owning furniture includes the carpenter and the plumber: a double bed from ₹599 to assemble, a washing machine from ₹399 to install and the same again to uninstall, "
        "on Urban Company’s Delhi NCR rates. Rentilla delivers and installs free.",
    ], cs, "ins", "ans")
    sections = [
        ("assembly", choose(["Furniture assembly", "Putting furniture together", "Carpenter charges for assembly"], cs, "ins", "h-asm"),
         v(cs, "ins-i1", "<p>Most furniture bought online arrives flat-packed. Some sellers include installation; if not, or if you buy locally or second-hand, you pay for it. ",
           "<p>Flat-packed furniture has to be put together. Many online sellers include that, but local and second-hand purchases usually don’t. ") +
         f"Urban Company’s Delhi NCR prices ({L('uc_assembly', 'beds and wardrobes')}, {L('uc_chair', 'office chair')}):</p>" + asm
         + v(cs, "ins-d", "<p>Taking furniture apart for a move is a separate job; ask for that price too.</p>",
             "<p>Dismantling furniture before a move is charged separately; get a quote for it along with the assembly.</p>")),
        ("appliances", choose(["Appliance installation and uninstallation", "Fitting and removing appliances", "Plumbing in the appliances"], cs, "ins", "h-app"),
         f"<p>Washing machines and RO purifiers need connecting to water and drains, and a geyser has to be mounted on the wall and connected to water and power; ask for a quote for that. Urban Company’s Delhi NCR rates "
         f"({L('uc_wm', 'washing machine')}, {L('uc_ro', 'RO')}, {L('uc_ro_un', 'RO uninstallation')}):</p>" + app
         + v(cs, "ins-f", "<p>A fridge needs no fitting, but after a move it should stand upright for a while before you switch it on.</p>",
             "<p>A fridge just needs a power point, though after a move it should stand upright for a while before it’s switched on.</p>")),
        ("moving", choose(["Every move, twice over", "What a move costs you in fitting", "Moving means doing it again"], cs, "ins", "h-move"),
         f"<p>Each move means uninstalling and reinstalling: for a washing machine and an RO purifier alone, at least {rs(cycle)} on the rates above, before the furniture and the transport. "
         f"{porter_line(city)} A bigger truck costs more: Porter’s Canter 14 ft starts at ₹{PORTER_CANTER:,} in Delhi, including 3 km ({L('porter_canter', 'Porter')}). "
         f"Packers charge ₹{LOCAL_MOVE_1BHK[0]:,} to ₹{LOCAL_MOVE_1BHK[1]:,} for a 1 BHK within a city ({ext(ca.SRC['nb_local'], 'NoBroker')}).</p>"
         + "<p>" + {"students": "Students who change flats between years pay this every time.",
                    "work": "If your office or your flat changes, you pay it again.",
                    "pilgrim": "Moving between a guest house and a flat means paying it too.",
                    "family": "A family moving to a bigger flat pays it on every bed, wardrobe and appliance."}[aud] + "</p>"),
        ("rentilla", choose(["With Rentilla, it’s free", "Renting: nothing to fit or remove", "Let us do the fitting"], cs, "ins", "h-rent"),
         "<ul>" + v(cs, "ins-r1", "<li><b>Free delivery and installation</b> by Rentilla’s own team, including connecting appliances.</li>",
                    "<li><b>Free delivery and installation:</b> our own team brings everything, assembles the furniture and connects the appliances.</li>")
         + v(cs, "ins-r2", "<li><b>Free pickup</b> when you return the items: tell us at least 7 days before your next due date.</li>",
             "<li><b>Free pickup</b> at the end: give us at least 7 days’ notice before your next due date.</li>") +
         "<li><b>Moving home?</b> Tell us before you move the items.</li></ul>"
         f"<p>A basic setup (bed, mattress, wardrobe, fridge and washing machine) costs {rs(rent)} a month in {cn}.</p>"),
        ("local", f"Renting in {cn}", renting(c, city, zone, "ins", live, pre)),
    ]
    faqs = ca.pick_faqs([
        ("How much does it cost to assemble a bed?", "On Urban Company’s Delhi NCR rates, from ₹449 for a single bed, ₹599 for a double and ₹1,299 for a hydraulic bed."),
        ("How much does washing machine installation cost?", "From ₹399 on Urban Company’s Delhi NCR rates, and the same to uninstall it."),
        ("How much does RO installation cost?", "₹499 for a wall-mounted RO and ₹649 under the counter on Urban Company’s Delhi NCR rates; uninstalling costs ₹449."),
        ("Does Rentilla charge for installation?", "No. Delivery and installation are free, and so is the pickup when you return the items."),
        ("How much does a mini truck cost?", "In Delhi, Porter’s Tata Ace has a base fare of ₹350 and a three-wheeler ₹250, before distance."),
        ("Who dismantles rented furniture when I leave?", "Our team picks the items up from your address, free."),
    ], 4, cs, "ins")
    return dict(answer=answer, sections=sections, faqs=faqs,
                title=[f"Furniture Installation & Dismantling Costs in {city['name']} | Rentilla", f"Installation & Dismantling Costs in {city['name']} | Rentilla",
                       f"Installation and Dismantling Costs in {city['name']}", f"Installation Costs in {city['name']} | Rentilla"],
                h1=f"Installation and dismantling costs in {city['name']}",
                desc=[f"What it costs to assemble, install, uninstall and move furniture and appliances in {city['name']}, with carpenter and Porter rates. With Rentilla, it’s free.",
                      f"Bed and wardrobe assembly, washing machine and RO installation, uninstalling for a move: the costs of owning in {city['name']}, against renting.",
                      f"Installation and dismantling costs in {city['name']}, and why renting avoids them."])

# ---------------------------------------------------------------------------------------------
# E. Calculator
# ---------------------------------------------------------------------------------------------
CALC_ITEMS = [  # (id, label, buy, source label, source url, rent rows, set-up, uninstall, default on)
    ("bed", "Double bed", 10499, "Wakefit Cosmo, Flipkart", fd.U["bed_queen"], [("db66", 1)], 599, 0, True),
    ("mattress", "Mattress for the double bed", 5199, "Wakefit DreamPod, Flipkart", fd.U["mat_3in"], [("m63", 2)], 0, 0, True),
    ("wardrobe", "Wardrobe", 9819, "Wakefit Twill, Flipkart", fd.U["wardrobe"], [(cp.WARDROBE, 1)], 849, 0, True),
    ("fridge", "Fridge, single door", 15000, "LG 190 L, Bajaj Finserv", ca.SRC["fridge"], [("f1", 1)], 0, 0, True),
    ("washer", "Washing machine, semi-automatic", 9990, "7 kg, Bajaj Finserv", ca.SRC["washer"], [("wm1", 1)], 399, 399, True),
    ("sofa", "Sofa, 3 seater", 13921, "Wakefit, Flipkart", fd.U["sofa_wf"], [("s3", 1)], 0, 0, False),
    ("dining", "Dining table, 4 seater", 22208, "Wakefit, from", fd.U["dining_list"], [("dt4", 1)], 0, 0, False),
    ("study", "Study table", 7723, "Wakefit Sage, Flipkart", fd.U["study_list"], [("st2", 1)], 0, 0, False),
    ("chair", "Office chair", 3390, "Green Soul Seoul X, HouseGyan", fd.U["chair_list"], [("ch1", 1)], 249, 0, False),
]

def calc_data(c, city, zone):
    items = []
    for iid, lab, buy, sl, su, rows, fit, un, on in CALC_ITEMS:
        ks = [(blog.pick(c, k), q) for k, q in rows]
        if not all(k for k, _ in ks): continue
        items.append(dict(id=iid, label=lab, buy=buy, src=sl, url=su, rent=sum(c.p(k) * q for k, q in ks), fit=fit, un=un, on=on))
    months = ca.STAY[who(city)][0]
    return dict(items=items, months=max(6, months), emiRate=EMI_RATE, emiFee=EMI_FEE, emiMonths=12, resale=50, usedPct=50, moves=0,
                leave="sell", outMove=15000, localMove=5000, trip=PORTER_JAIPUR if city["slug"] == "jaipur" else PORTER_ACE, minOrder=c.cfg["min_order"], near=zone == "near")

def calc_static(d):
    """The same sums the calculator does, for the default choices (shown before JavaScript runs, and to search engines)."""
    on = [i for i in d["items"] if i["on"]]
    m = d["months"]; rent = sum(i["rent"] for i in on) * max(6, m)
    buy = sum(i["buy"] for i in on); fit = sum(i["fit"] for i in on)
    resale = d["resale"] / 100.0
    e = emi_cost(buy, d["emiRate"], d["emiMonths"], d["emiFee"])
    cash = buy - buy * resale
    used_buy = buy * d["usedPct"] / 100.0
    used = used_buy + fit + d["trip"] * len(on) - used_buy * resale
    return dict(rent=rent, cash=cash, emi=cash + e["extra"], used=used)

CALC_JS = r"""
(function(){
var D=JSON.parse(document.getElementById('calc-data').textContent);
var f=function(n){return '₹'+Math.round(n).toLocaleString('en-US');};
var box=document.getElementById('calc-items'), q=function(id){return document.getElementById(id);};
D.items.forEach(function(it){
  var row=document.createElement('label'); row.className='crow';
  row.innerHTML='<input type="checkbox" data-id="'+it.id+'"'+(it.on?' checked':'')+'> <span class="cl">'+it.label+'</span>'+
    '<span class="cr">Rent '+f(it.rent)+'/mo</span><span class="cb">Buy <input type="number" min="0" step="100" value="'+it.buy+'" data-buy="'+it.id+'" aria-label="Price new for '+it.label+'"></span>';
  box.appendChild(row);
});
function emi(P,rate,n,fee){if(P<=0)return 0;var r=rate/1200, m=r?P*r*Math.pow(1+r,n)/(Math.pow(1+r,n)-1):P/n, i=m*n-P;return i+fee+0.18*(i+fee);}
function calc(){
  var on=D.items.filter(function(it){return box.querySelector('[data-id="'+it.id+'"]').checked;});
  var m=+q('c-months').value||6, rate=+q('c-rate').value, fee=+q('c-fee').value, n=+q('c-emin').value||12, res=(+q('c-resale').value)/100,
      used=(+q('c-used').value)/100, moves=+q('c-moves').value, leave=q('c-leave').value, trip=+q('c-trip').value, lm=+q('c-local').value, om=+q('c-out').value;
  var buy=0, fit=0, un=0, rent=0;
  on.forEach(function(it){var b=+box.querySelector('[data-buy="'+it.id+'"]').value||0; buy+=b; fit+=it.fit; un+=it.un; rent+=it.rent;});
  var rentTotal=rent*Math.max(6,m), moveCost=moves*(lm+fit+un);
  var exitNew=leave==='sell'? -buy*res : om, usedBuy=buy*used, exitUsed=leave==='sell'? -usedBuy*res : om;
  var cash=buy+moveCost+exitNew, e=emi(buy,rate,n,fee), em=cash+e, us=usedBuy+fit+trip*on.length+moveCost+exitUsed;
  var rows=[['Rent from Rentilla',rentTotal,'Deposit of '+f(2*rent)+' refunded at the end'+(m<6?'; 6-month minimum':'')],
            ['Buy new, cash',cash,leave==='sell'?'After selling for '+Math.round(res*100)+'% back':'After moving it out'],
            ['Buy new, EMI',em,'Includes '+f(e)+' interest, fee and GST'],
            ['Buy second-hand',us,'Includes transport and '+f(fit)+' for assembly and installation']];
  var max=Math.max.apply(null,rows.map(function(r){return Math.max(r[1],0);}))||1;
  q('calc-out').innerHTML=rows.map(function(r){return '<div class="cres"><div class="crl"><b>'+r[0]+'</b><span>'+f(r[1])+'</span></div>'+
    '<div class="cbar"><i style="width:'+Math.max(2,100*Math.max(r[1],0)/max)+'%"></i></div><small>'+r[2]+'</small></div>';}).join('')+
    (!D.near&&rent<D.minOrder&&on.length?'<p class="cwarn">Outside Delhi NCR the minimum order is '+f(D.minOrder)+' a month in rent; add an item or two.</p>':'')+
    '<p class="cnote">Over '+m+' months. Rent covers '+f(rent)+' a month.</p>';
}
document.getElementById('calc').addEventListener('input',calc);
calc();
})();
"""
CALC_CSS = (".calc{border:1px solid var(--line);border-radius:16px;padding:16px;background:#fff;margin:14px 0}.calc h3{margin:4px 0 8px;font-size:18px}"
            ".crow{display:grid;grid-template-columns:auto 1fr;gap:4px 8px;align-items:center;padding:8px 0;border-bottom:1px solid var(--line);font-size:15px}"
            ".crow .cr,.crow .cb{grid-column:2;font-size:13px;color:var(--mut)}.crow input[type=checkbox]{width:18px;height:18px;accent-color:var(--green)}"
            ".crow .cb input{width:120px;margin-left:6px;font:inherit;font-size:15px;padding:6px 8px;border:1px solid var(--line);border-radius:10px;background:#fff;color:var(--ink)}"
            ".cgrid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:12px 0}.cgrid2 label{font-size:13px;color:var(--mut);display:flex;flex-direction:column;gap:4px}"
            ".cgrid2 input,.cgrid2 select{font:inherit;padding:8px;border:1px solid var(--line);border-radius:10px;background:#fff;color:var(--ink)}"
            ".cres{margin:10px 0}.crl{display:flex;justify-content:space-between;gap:8px}.cbar{height:10px;background:#eef3ef;border-radius:99px;overflow:hidden;margin:4px 0}"
            ".cbar i{display:block;height:100%;background:var(--green)}.cres small{color:var(--mut)}.cwarn{color:#9a5b00;font-size:14px}.cnote{font-size:13px;color:var(--mut)}")

def g_calc(c, city, zone, live, pre):
    cn, cs, aud = E(city["name"]), city["slug"], who(city)
    d = calc_data(c, city, zone); st = calc_static(d)
    srcs = "".join(f"<li>{E(i['label'])}: {rs(i['buy'])} ({ext(i['url'], i['src'])})</li>" for i in d["items"])
    widget = (f'<div class="calc" id="calc"><h3>1. Choose what you need</h3><div id="calc-items"></div>'
              '<h3>2. Your stay and your terms</h3><div class="cgrid2">'
              f'<label>Months you’ll stay<input id="c-months" type="number" min="1" max="60" value="{d["months"]}"></label>'
              f'<label>EMI interest, % a year<input id="c-rate" type="number" min="0" max="40" step="0.5" value="{d["emiRate"]:g}"></label>'
              f'<label>EMI processing fee, ₹<input id="c-fee" type="number" min="0" step="50" value="{d["emiFee"]}"></label>'
              f'<label>EMI months<input id="c-emin" type="number" min="3" max="48" value="{d["emiMonths"]}"></label>'
              f'<label>Resale value, % of price<input id="c-resale" type="number" min="0" max="80" value="{d["resale"]}"></label>'
              f'<label>Second-hand price, % of new<input id="c-used" type="number" min="10" max="90" value="{d["usedPct"]}"></label>'
              f'<label>Moves within the city<input id="c-moves" type="number" min="0" max="5" value="{d["moves"]}"></label>'
              f'<label>Cost of a local move, ₹<input id="c-local" type="number" min="0" step="500" value="{d["localMove"]}"></label>'
              f'<label>Mini truck per item (second-hand), ₹<input id="c-trip" type="number" min="0" step="50" value="{d["trip"]}"></label>'
              '<label>When you leave<select id="c-leave"><option value="sell" selected>Sell what you bought</option><option value="move">Move it to another city</option></select></label>'
              f'<label>Cost of moving it out, ₹<input id="c-out" type="number" min="0" step="1000" value="{d["outMove"]}"></label></div>'
              '<h3>3. What each option costs you</h3><div id="calc-out" aria-live="polite">'
              + "".join(f'<div class="cres"><div class="crl"><b>{n}</b><span>{rs(v)}</span></div></div>'
                        for n, v in (("Rent from Rentilla", st["rent"]), ("Buy new, cash", st["cash"]), ("Buy new, EMI", st["emi"]), ("Buy second-hand", st["used"])))
              + "</div></div>"
              f'<script type="application/json" id="calc-data">{json.dumps(d, ensure_ascii=False)}</script><script>{CALC_JS}</script>')
    answer = choose([
        f"Pick what you need, how long you’ll stay in {cn} and your own prices, and see what renting, buying new with cash or EMI, and buying second-hand would cost you. "
        f"For a basic setup over {d['months']} months, renting comes to {rs(st['rent'])}, buying new and selling at half price about {rs(r100(st['cash']))}, and second-hand about {rs(r100(st['used']))}.",
        f"This calculator compares renting from Rentilla with buying new (cash or EMI) and second-hand, for your stay in {cn}. Every default comes from a linked source; change any of them to your own quotes.",
        f"How much would you really spend? For {d['months']} months in {cn}, a basic setup costs {rs(st['rent'])} to rent, about {rs(r100(st['cash']))} to buy new and sell on, or about {rs(r100(st['emi']))} on EMI. "
        "Change the items, the months or the prices below.",
    ], cs, "calc", "ans")
    sections = [
        ("calculator", f"Rent vs buy calculator for {cn}", widget),
        ("how", choose(["How the calculator works", "What it adds up", "The sums behind it"], cs, "calc", "h-how"),
         "<ul>" + v(cs, "calc-h1", "<li><b>Renting:</b> the monthly rent for your items times your months (six at least). The deposit, two months’ rent, comes back at the end.</li>",
                    "<li><b>Renting:</b> your items’ monthly rent multiplied by your months, with six as the minimum. The deposit isn’t counted: it’s two months’ rent, refunded at the end.</li>")
         + v(cs, "calc-h2", "<li><b>Buying new:</b> the price, plus moves, minus what you sell it for at the end (or plus the cost of moving it out). Online sellers often include delivery and installation, so the calculator doesn’t add them.</li>",
             "<li><b>Buying new:</b> the price, plus any moves, less what you get when you sell (or plus the cost of taking it with you). Delivery and installation are often free online, so they aren’t added.</li>")
         + v(cs, "calc-h3", "<li><b>EMI:</b> the same, plus interest, the processing fee and 18% GST on both.</li>",
             "<li><b>EMI:</b> buying new, plus the interest, the processing fee, and 18% GST on the two.</li>")
         + v(cs, "calc-h4", "<li><b>Second-hand:</b> the used price, plus a mini truck per item and the cost of assembly and installation, plus moves, minus what you sell it for.</li>",
             "<li><b>Second-hand:</b> the used price, a mini truck for each item, assembly and installation, and any moves, less what you sell it for at the end.</li>") + "</ul>"),
        ("defaults", choose(["Where the defaults come from", "Sources for the numbers", "The default figures"], cs, "calc", "h-def"),
         v(cs, "calc-d", "<p>Prices new (examples; they change often):</p>", "<p>Example prices for new items, which change often:</p>") + f"<ul>{srcs}</ul>"
         f"<p>EMI at Axis Bank’s merchant EMI terms ({L('axis', 'Axis Bank')}); resale from {ext(ca.SRC['olx'], 'OLX’s pricing guide')}; assembly and installation from "
         f"Urban Company’s Delhi NCR rates ({L('uc_assembly', 'furniture')}, {L('uc_wm', 'washing machine')}); a local move from {ext(ca.SRC['nb_local'], 'NoBroker')} "
         f"(₹2,000 to ₹8,000 for a 1 BHK); moving out from {ext(ca.SRC['nb_delhi'], 'NoBroker')}. {porter_line(city)}</p>"),
        ("local", f"Renting in {cn}", renting(c, city, zone, "calc", live, pre)),
    ]
    faqs = ca.pick_faqs([
        ("Is the calculator accurate?", "It adds up the figures you choose. The defaults are examples from the linked sources; use your own quotes for the most accurate answer."),
        ("Does it include the deposit?", "Not as a cost: the deposit is two months’ rent and is refunded when you return the items."),
        ("Why is there a 6-month minimum?", "Rentilla’s plan has a 6-month lock-in, then runs month to month."),
        ("What resale value should I use?", "OLX’s pricing guide puts good-condition used furniture at 40–60% of its original price; the calculator starts at 50%."),
        ("Does EMI include GST?", "Yes: the calculator adds 18% GST on the interest and on the processing fee."),
        (f"How much does a basic setup cost to rent in {city['name']}?", f"{rs(rent_month(c))} a month for a bed, mattress, wardrobe, fridge and washing machine."),
    ], 4, cs, "calc")
    return dict(answer=answer, sections=sections, faqs=faqs, css=CALC_CSS,
                title=[f"Rent vs Buy Furniture Calculator for {city['name']} | Rentilla", f"Rent vs Buy Calculator for {city['name']} | Rentilla",
                       f"Rent vs Buy Calculator: {city['name']}", f"Rent or Buy Calculator: {city['name']}"],
                h1=f"Rent vs buy calculator for {city['name']}",
                desc=[f"Rent vs buy calculator for {city['name']}: compare renting with buying new, on EMI or second-hand, including resale, moving and installation. Sourced defaults.",
                      f"Work out whether renting or buying costs less in {city['name']}: pick your items and months, and compare cash, EMI and second-hand with renting.",
                      f"Rent vs buy calculator for {city['name']}: renting, buying new, EMI or second-hand."])

BUILD = {"total-cost-of-furnishing": g_total, "rent-vs-emi": g_emi, "rent-vs-second-hand": g_used,
         "installation-and-dismantling-cost": g_install, "rent-vs-buy-calculator": g_calc}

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
    secs.append(("more", choose([f"More cost guides for {E(cn)}", f"Other guides for {E(cn)}", f"Keep reading: {E(cn)}"], cs, g["slug"], "h-more"),
                 more_chips(city, g["slug"], pre)))
    secs.append(("nearby", f"{E(g['name'])} near {E(cn)}", near_chips(city, g["slug"], g["name"], live, pre)))
    body = "".join(f'<h2 id="{sid}">{h}</h2>\n{content}\n' for sid, h, content in secs)
    toc = "".join(f'<li><a href="#{sid}">{_plain(h)}</a></li>' for sid, h, _ in secs) + '<li><a href="#faq">FAQs</a></li>'
    faqs = "".join(f"<h3>{E(q)}</h3><p>{E(a)}</p>" for q, a in b["faqs"])
    cta_h = choose([f"Rent instead in {cn}", f"Furnish your home in {cn} without buying", f"Set up your home in {cn} the easy way"], cs, g["slug"], "cta")
    wa_text = "Hi Rentilla, I want to rent furniture in " + cn + "."
    cta = (f'<div class="cta"><h2>{E(cta_h)}</h2><p>Free delivery, installation and repairs. No prepayment: you pay after installation.</p>'
           f'<div class="row"><a class="btn amber" href="{c.order_in(cs)}">Book now</a>'
           f'<a class="btn line" href="{c.wa(wa_text)}">Chat on WhatsApp</a></div></div>')
    content = (f'<article class="post"><div class="answer"><p>{b["answer"]}</p></div>'
               '<p class="lead-note">Rentilla’s prices are live from our catalogue. Outside prices and rates are examples from the linked sources and change often.</p>'
               f'<nav class="toc" aria-label="On this page"><b>On this page</b><ol>{toc}</ol></nav>'
               f'{body}<h2 id="faq">{E(g["name"])} in {E(cn)}: FAQs</h2><div class="faqs">{faqs}</div>{cta}</article>')
    hero = (f'<div class="crumb"><a href="{pre}">Home</a> / <a href="{pre}rent/{cs}/">Rent in {E(cn)}</a> / <a href="{pre}rent/{cs}/guides/">Guides</a> / {E(g["name"])}</div>'
            f'<h1 style="font-size:clamp(30px,4.4vw,48px)">{E(b["h1"])}</h1>'
            f'<p class="byline"><span>{E(cn)}, {E(city["state"])}</span><span>Updated {PUBLISHED.strftime("%B %Y")}</span></p>')
    ld = [
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": D + "/"},
            {"@type": "ListItem", "position": 2, "name": f"Rent in {cn}", "item": f"{D}/rent/{cs}/"},
            {"@type": "ListItem", "position": 3, "name": "Guides", "item": f"{D}/rent/{cs}/guides/"},
            {"@type": "ListItem", "position": 4, "name": g["name"], "item": url}]},
        {"@context": "https://schema.org", "@type": "Article", "@id": url + "#main",
         "headline": b["h1"], "description": desc, "url": url, "mainEntityOfPage": url, "inLanguage": "en-IN", "datePublished": PUBLISHED.isoformat(),
         "dateModified": PUBLISHED.isoformat(), "author": {"@id": D + "/#business"}, "publisher": {"@id": D + "/#business"}, "image": f"{D}/img/og.jpg",
         "about": {"@type": "City", "name": cn, "containedInPlace": {"@type": "State", "name": city["state"]}}},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in b["faqs"]]},
    ]
    return blog._shell(cfg, pre, title, desc, url, f"{D}/img/og.jpg", "Rentilla: furniture and appliances on rent", "", ld, content, hero,
                       css + cp.CSS + b.get("css", ""), font_preload, track_js, wa_svg, blog.footer_nav(pre, items), og_type="article")

def write_all(out, cfg, items, static_items, all_cities, css, font_preload, track_js, wa_svg, img, zone_of, indexed):
    D = cfg["domain"]
    live = cp.order(all_cities, indexed)
    urls = []
    for city in live:
        c = blog.Ctx(items, static_items, cfg, all_cities, "../../../", img)
        if not all(blog.pick(c, k) for _, _, _, rows, _, _ in SETUP for k, _ in rows): continue
        for g in GUIDES:
            d = f"{out}/rent/{city['slug']}/{g['slug']}"; os.makedirs(d, exist_ok=True)
            open(f"{d}/index.html", "w").write(render(g, city, c, cfg, items, live, zone_of(city), css, font_preload, track_js, wa_svg))
            urls.append((f"{D}/rent/{city['slug']}/{g['slug']}/", PUBLISHED.isoformat()))
    return urls
