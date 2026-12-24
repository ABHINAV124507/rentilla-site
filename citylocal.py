"""Local content for the college-town city pages (Dec 2026): Meerut, Dehradun, Aligarh, Rohtak and Mathura.

Each of these pages gets its own meta description, a local line in the hero, a section on renting there as a student
(the campuses, a typical room set and "<item> on rent in <city>" paragraphs) and a few local FAQs, so the page is
more than the shared catalogue with the city name swapped.
Only facts we can stand behind: campus names come from public university listings, and every price comes from the
live catalogue at build time, so the nightly rebuild keeps them current. Items missing from the catalogue are skipped.
"""
import html

E = html.escape
rs = lambda n: f"₹{n:,}"
cap = lambda s: s[:1].upper() + s[1:]

LOCAL = {
    "meerut": dict(
        campuses=["Chaudhary Charan Singh University (CCSU)", "Swami Vivekanand Subharti University", "Shobhit University",
                  "IIMT University", "Sardar Vallabhbhai Patel University of Agriculture & Technology",
                  "Meerut Institute of Engineering & Technology (MIET)", "LLRM Medical College"],
        short=["CCS University", "Subharti", "IIMT"],
        intro=("Meerut is one of the biggest student cities in western Uttar Pradesh, with two state universities, "
               "private universities like Subharti, Shobhit and IIMT, and medical colleges including LLRM."),
        season="cooler"),
    "dehradun": dict(
        campuses=["UPES", "Graphic Era (Deemed to be University)", "Graphic Era Hill University", "DIT University",
                  "Uttaranchal University", "Doon University", "Forest Research Institute (FRI)"],
        short=["UPES", "Graphic Era", "DIT"],
        intro=("Dehradun is Uttarakhand’s main education hub. UPES, Graphic Era, Graphic Era Hill University, DIT, "
               "Uttaranchal University and Doon University draw students from across India."),
        season="geyser"),
    "aligarh": dict(
        campuses=["Aligarh Muslim University (AMU)", "Mangalayatan University", "Raja Mahendra Pratap Singh State University",
                  "Shri Varshney College", "Tika Ram Kanya Mahavidyalaya", "Braj Institute of Management & Technology",
                  "Shivdan Singh Institute of Technology & Management"],
        short=["AMU", "Mangalayatan University"],
        intro=("Aligarh is home to Aligarh Muslim University, with more than 37,000 students, as well as Mangalayatan "
               "University, Raja Mahendra Pratap Singh State University and colleges like Shri Varshney College."),
        season="cooler"),
    "rohtak": dict(
        campuses=["Maharshi Dayanand University (MDU)", "PGIMS Rohtak", "Pt. B.D. Sharma University of Health Sciences",
                  "IIM Rohtak", "Baba Mastnath University", "State Institution of Film & Television",
                  "All India Jat Heroes’ Memorial College"],
        short=["MDU", "PGIMS", "IIM Rohtak"],
        intro=("Rohtak has some of Haryana’s biggest campuses: Maharshi Dayanand University, PGIMS and the health "
               "sciences university, IIM Rohtak and Baba Mastnath University."),
        season="cooler"),
    # Dec 2026: the other student cities. keep_desc: the hub keeps its broader search description and hero line
    # (these pages already earn clicks for "furniture on rent in <city>"); only the campus section and FAQs are added.
    "greater-noida": dict(
        campuses=["Sharda University", "Galgotias University", "Bennett University", "Gautam Buddha University",
                  "Shiv Nadar University", "GL Bajaj Institute of Technology & Management",
                  "Noida Institute of Engineering & Technology (NIET)"],
        short=["Sharda University", "Galgotias", "Knowledge Park"],
        intro=("Greater Noida is one of NCR’s biggest student hubs. Knowledge Park is lined with colleges like GL Bajaj and "
               "NIET, and Sharda, Galgotias, Bennett, Gautam Buddha and Shiv Nadar universities are all close by."),
        season="cooler", keep_desc=True),
    "sonipat": dict(
        campuses=["Ashoka University", "O.P. Jindal Global University", "SRM University Delhi-NCR",
                  "Deenbandhu Chhotu Ram University of Science & Technology (DCRUST), Murthal",
                  "NIFTEM, Kundli", "Bhagat Phool Singh Mahila Vishwavidyalaya, Khanpur Kalan"],
        short=["Ashoka University", "Jindal Global University", "DCRUST"],
        intro=("Sonipat has become a university town, with Ashoka University and SRM University in Rajiv Gandhi Education "
               "City, O.P. Jindal Global University, DCRUST at Murthal and NIFTEM at Kundli."),
        season="cooler", keep_desc=True),
    "roorkee": dict(
        campuses=["IIT Roorkee", "Quantum University", "COER University", "Roorkee College of Engineering",
                  "Roorkee Institute of Technology"],
        short=["IIT Roorkee", "Quantum University", "COER"],
        intro=("Roorkee is built around IIT Roorkee, one of India’s oldest engineering institutions, with private "
               "universities like Quantum University and COER University nearby."),
        season="cooler", keep_desc=True),
    "kurukshetra": dict(
        campuses=["Kurukshetra University", "NIT Kurukshetra", "Shri Krishna AYUSH University",
                  "University Institute of Engineering & Technology (UIET)"],
        short=["Kurukshetra University", "NIT Kurukshetra"],
        intro=("Kurukshetra is a university town: Kurukshetra University and NIT Kurukshetra sit side by side, and "
               "Shri Krishna AYUSH University is close by."),
        season="cooler", keep_desc=True),
    "moradabad": dict(
        campuses=["Teerthanker Mahaveer University (TMU)", "IFTM University", "Moradabad Institute of Technology",
                  "Hindu College", "KGK PG College"],
        short=["TMU", "IFTM University"],
        intro=("Moradabad’s students are spread across Teerthanker Mahaveer University and IFTM University, and colleges "
               "like Hindu College and KGK PG College."),
        season="cooler", keep_desc=True),
    "hisar": dict(
        campuses=["Guru Jambheshwar University of Science & Technology (GJUST)", "CCS Haryana Agricultural University (HAU)",
                  "Lala Lajpat Rai University of Veterinary & Animal Sciences (LUVAS)",
                  "Maharaja Agrasen Medical College, Agroha", "Dayanand College"],
        short=["GJUST", "HAU", "LUVAS"],
        intro=("Hisar is one of Haryana’s education centres, with Guru Jambheshwar University, CCS Haryana Agricultural "
               "University and LUVAS, the veterinary university, all in the city."),
        season="cooler", keep_desc=True),
    "agra": dict(
        campuses=["Dr. Bhimrao Ambedkar University", "Dayalbagh Educational Institute", "S.N. Medical College",
                  "Agra College", "St. John’s College"],
        short=["Dr. Bhimrao Ambedkar University", "Dayalbagh Educational Institute"],
        intro=("Agra draws students to Dr. Bhimrao Ambedkar University, Dayalbagh Educational Institute and S.N. Medical "
               "College, as well as long-established colleges like Agra College and St. John’s College."),
        season="cooler", keep_desc=True),
    "patiala": dict(
        campuses=["Punjabi University", "Thapar Institute of Engineering & Technology",
                  "Rajiv Gandhi National University of Law (RGNUL)", "Government Medical College, Patiala",
                  "Mohindra College", "Multani Mal Modi College"],
        short=["Punjabi University", "Thapar", "RGNUL"],
        intro=("Patiala is a big college city, home to Punjabi University, Thapar Institute of Engineering & Technology, "
               "Rajiv Gandhi National University of Law and Government Medical College."),
        season="cooler", keep_desc=True),
    "bareilly": dict(
        campuses=["Mahatma Jyotiba Phule Rohilkhand University (MJPRU)", "Indian Veterinary Research Institute (IVRI), Izatnagar",
                  "Invertis University", "SRMS colleges", "Bareilly College"],
        short=["Rohilkhand University", "IVRI", "Invertis University"],
        intro=("Bareilly is a regional education hub, with Mahatma Jyotiba Phule Rohilkhand University, the Indian "
               "Veterinary Research Institute at Izatnagar, Invertis University and the SRMS group of colleges."),
        season="cooler", keep_desc=True),
    "jaipur": dict(
        campuses=["University of Rajasthan", "Malaviya National Institute of Technology (MNIT)", "Manipal University Jaipur",
                  "LNM Institute of Information Technology (LNMIIT)", "JECRC University", "Amity University Rajasthan",
                  "SMS Medical College"],
        short=["University of Rajasthan", "MNIT", "Manipal University Jaipur"],
        intro=("Jaipur is one of Rajasthan’s main education centres, with the University of Rajasthan, MNIT, Manipal "
               "University Jaipur, LNMIIT, JECRC and Amity, plus SMS Medical College."),
        season="cooler", keep_desc=True),
    "mohali": dict(
        campuses=["Chandigarh University, Gharuan", "IISER Mohali", "NIPER Mohali", "Indian School of Business (ISB), Mohali campus",
                  "Rayat Bahra University"],
        short=["Chandigarh University", "IISER Mohali"],
        intro=("Mohali district is home to Chandigarh University at Gharuan, a large private university, as well as IISER "
               "Mohali, NIPER and the Mohali campus of ISB."),
        season="cooler", keep_desc=True),
    "chandigarh": dict(
        campuses=["Panjab University", "PGIMER", "Punjab Engineering College (PEC)", "Government Medical College & Hospital, Sector 32",
                  "Chandigarh College of Architecture", "DAV College, Sector 10"],
        short=["Panjab University", "PGIMER", "PEC"],
        intro=("Chandigarh is home to Panjab University and PGIMER, side by side in the north of the city, along with PEC, "
               "Government Medical College in Sector 32 and well-known colleges like DAV College."),
        season="cooler", keep_desc=True),
    "mathura": dict(
        campuses=["GLA University", "Sanskriti University", "DUVASU (veterinary university)",
                  "BSA College of Engineering & Technology", "Hindustan College of Science & Technology",
                  "Rajiv Academy for Technology & Management", "K.D. Dental College"],
        short=["GLA University", "Sanskriti University"],
        intro=("Mathura is known for its temples, but it’s also a college town, with GLA University, Sanskriti University, "
               "the veterinary university (DUVASU) and engineering, dental and management colleges."),
        season="cooler"),
}

# Friendlier names for the room set and the paragraphs (catalogue names stay on the product cards)
LABEL = {"sb63": "single bed", "m63": "mattress", "st2": "study table with drawers", "ch1": "office chair",
         "a1": "small almirah", "f1": "single-door fridge", "co": "air cooler", "gy": "geyser"}
GUIDES = {"f": "fridge-on-rent-delhi", "wm": "washing-machine-on-rent-delhi", "ro": "ro-water-purifier-on-rent-delhi",
          "co": "air-cooler-on-rent-delhi", "gy": "geyser-on-rent-delhi"}

CSS = (".local{max-width:860px}.local h3{font-size:20px;margin:26px 0 8px}"
       ".local ul.camp{columns:2 240px;column-gap:28px;padding-left:20px;margin:8px 0}"
       ".local ul.camp li{break-inside:avoid;margin:3px 0}.local .btn{margin-top:4px}")


def is_local(city):
    return bool(city) and city["slug"] in LOCAL


def _by(items):
    return {i["key"]: i for i in items}


def _join(xs):
    xs = list(xs)
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def room_set(city, items):
    L, by = LOCAL[city["slug"]], _by(items)
    keys = ["sb63", "m63", "st2", "ch1", "a1", "f1", "co" if L["season"] == "cooler" else "gy"]
    picked = [by[k] for k in keys if k in by]
    return picked, sum(i["price"] for i in picked)


def desc(city):
    L, c = LOCAL[city["slug"]], city["name"]
    extra = "coolers" if L["season"] == "cooler" else "geysers"
    for n in (3, 2, 1):
        d = (f"Rent beds, study tables, fridges & {extra} in {c}, near {_join(L['short'][:n])}. "
             f"Free delivery & installation. Pay after it’s installed.")
        if len(d) <= 160:
            return d
    return d


def lede(city):
    L, c = LOCAL[city["slug"]], city["name"]
    return (f"Beds, study tables, fridges and more, delivered and installed at PGs, hostels and flats near "
            f"{_join(L['short'])} and across {c}. One simple monthly payment.")


def mentions(city):
    return [{"@type": "CollegeOrUniversity", "name": n} for n in LOCAL[city["slug"]]["campuses"]]


def faqs(city, items, min_order):
    L, c, by = LOCAL[city["slug"]], city["name"], _by(items)
    picked, total = room_set(city, items)
    out = [(f"Do you deliver to PGs and hostels near {L['short'][0]}?",
            f"Yes. We deliver to any address in {c}, including PGs, hostels and rented flats near {_join(L['short'])} "
            "and the other campuses. Hostel rules on furniture and appliances vary, so check with your warden before "
            "ordering for a hostel room.")]
    if picked:
        out.append((f"What does it cost to rent a student room in {c}?",
                    f"A typical room set ({_join(LABEL.get(i['key'], i['name']) for i in picked)}) comes to {rs(total)} a month, "
                    f"plus a refundable deposit of two months’ rent. "
                    + (f"There’s no minimum order in {c}." if not min_order else
                       f"That meets the {rs(min_order)} minimum order for {c} on its own."
                       if total >= min_order else
                       f"Orders below the {rs(min_order)} minimum for {c} can be sent as a special request.")))
    if L["season"] == "cooler" and "co" in by:
        out.append((f"Do you rent air coolers in {c}?",
                    f"Yes. A portable air cooler is {rs(by['co']['price'])} a month, delivered free and repaired free if "
                    "anything goes wrong. Like everything we rent, it has a 6-month lock-in, so it’s best booked along "
                    "with the rest of your room."))
    if L["season"] == "geyser" and "gy" in by:
        out.append((f"Do you rent geysers in {c}?",
                    f"Yes. A wall-mount geyser is {rs(by['gy']['price'])} a month, fitted free by our team, with free "
                    f"repairs while you rent. Winters in {c} get cold, so it’s one of the most useful things to add."))
    if city["slug"] == "mathura":
        out.append(("Do you deliver in Vrindavan too?",
                    "Yes. We deliver across Mathura and Vrindavan, including guest houses and long-stay homes, with the "
                    "same free delivery and installation."))
    return out


def section(city, items, pre, min_order, guide_slugs):
    """The local block shown above the general 'Renting in <city>' text."""
    L, c, by = LOCAL[city["slug"]], E(city["name"]), _by(items)
    p = lambda k: rs(by[k]["price"])
    g = lambda k, text: (f' <a href="{pre}blog/{GUIDES[k]}/">{text}</a>' if GUIDES[k] in guide_slugs else "")
    picked, total = room_set(city, items)
    h = [f'<h2>Furniture &amp; appliances on rent in {c} <em>for students</em></h2>',
         f"<p>{E(L['intro'])} If you’ve moved here for college or a job, rent your room instead of buying furniture "
         "you’ll have to sell when you leave, and hand it all back when you move on.</p>",
         "<h3>Near your campus</h3>",
         f"<p>We deliver to PGs, hostels and rented flats around every campus in {c}, including:</p>",
         '<ul class="camp">' + "".join(f"<li>{E(x)}</li>" for x in L["campuses"]) + "</ul>",
         '<p class="mut">Hostel rules on furniture and appliances vary, so check with your warden before ordering '
         "for a hostel room.</p>"]
    if picked:
        meets = (f"There’s no minimum order in {c}." if not min_order else
                 f"It meets the {rs(min_order)} minimum order for {c} on its own." if total >= min_order else
                 f"That’s below the {rs(min_order)} minimum for {c}: add an item, or send it as a special request.")
        h += [f"<h3>A typical student room: {rs(total)} a month</h3>",
              "<p>" + cap(E(", ".join(f"{LABEL.get(i['key'], i['name'])} {rs(i['price'])}" for i in picked)))
              + f". {meets} The refundable deposit is two months’ rent ({rs(total * 2)}), and you pay only after "
              "everything is installed.</p>",
              f'<p><a class="btn" href="{pre}order/?items={",".join(i["key"] for i in picked)}&amp;city={city["slug"]}">'
              "Book this room set</a></p>"]
    furn = []
    if "st1" in by: furn.append(f"study tables start at {p('st1')}")
    if "ch1" in by: furn.append(f"an office chair is {p('ch1')}")
    if "a1" in by: furn.append(f"a small almirah is {p('a1')}")
    bed = (f"A single bed is {p('sb63')} a month and a mattress {p('m63')}. " if "sb63" in by and "m63" in by else "")
    if bed or furn:
        share = (f" Sharing a flat? Add a sofa from {p('s1')} or a dining table for four at {p('dt4')}."
                 if "s1" in by and "dt4" in by else "")
        h += [f"<h3>Furniture on rent in {c}</h3>",
              f"<p>{bed}{cap(_join(furn)) + '.' if furn else ''}{share} Everything is delivered and assembled free.</p>"]
    if "f1" in by:
        dd = f" and a double-door {p('f2')}" if "f2" in by else ""
        h += [f"<h3>Fridge on rent in {c}</h3>",
              f"<p>A single-door fridge is {p('f1')} a month{dd}, delivered, installed and repaired free.{g('f', 'How fridge rental works')}</p>"]
    if "wm1" in by or "wm2" in by:
        parts = ([f"semi-automatic {p('wm1')}"] if "wm1" in by else []) + ([f"fully automatic {p('wm2')}"] if "wm2" in by else [])
        h += [f"<h3>Washing machine on rent in {c}</h3>",
              f"<p>{cap(_join(parts))} a month, with installation and repairs free.{g('wm', 'Semi vs fully automatic')}</p>"]
    if "ro" in by:
        h += [f"<h3>RO water purifier on rent in {c}</h3>",
              f"<p>An RO water purifier is {p('ro')} a month, installed free, with servicing and repairs free while you rent.{g('ro', 'RO rental guide')}</p>"]
    if L["season"] == "cooler" and "co" in by:
        h += [f"<h3>Air cooler on rent in {c}</h3>",
              f"<p>Summers in {c} are hot. A portable air cooler is {p('co')} a month, and it’s easiest to book along with the rest of your room.{g('co', 'Cooler or AC?')}</p>"]
    if L["season"] == "geyser" and "gy" in by:
        h += [f"<h3>Geyser on rent in {c}</h3>",
              f"<p>Winters in {c} get cold. A wall-mount geyser is {p('gy')} a month, fitted free by our team.{g('gy', 'Geyser safety and installation')}</p>"]
    return "\n".join(h)
