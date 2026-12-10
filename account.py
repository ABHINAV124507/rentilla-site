"""Customer profile page (/profile/), imported by build.py.

Customers log in with their mobile number and a 6-digit code: on WhatsApp once the founder switches that on, until then
read out by the founder from the dashboard. For each order they then see the rent and deposit the founder set, fill in their details,
upload their documents, give their address, exact location and landlord, and start rent autopay.
The team sends the link at delivery: rentilla.in/profile/?o=RNT-XXXXXX (dashboard: order > Customer profile).
Database: src/account.sql (my_* functions). Script: src/account.js. Sample data: /profile/?demo
"""
import json, os, re
import orders, paybadge

PROFILE_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "account.js"), encoding="utf-8").read()

PROFILE_CSS = """
.oh{padding-bottom:26px}.oh h1 em{color:#9fe0b4}
.mob{display:flex;align-items:stretch;border:1px solid #cdd6cf;border-radius:12px;background:#fff;overflow:hidden}.mob>span{display:flex;align-items:center;padding:0 14px;background:#eef3ef;color:var(--mut);font-weight:600;font-size:17px}
.fm .mob input{border:0;border-radius:0;min-height:54px;font-size:19px;letter-spacing:.04em}
.fm #otp{font:600 26px Inter,sans-serif;letter-spacing:.45em;text-align:center;min-height:58px}
.row2{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}
.who{display:flex;justify-content:space-between;align-items:center;gap:10px;margin:18px 0 6px}.who b{display:block;font:700 26px "Playfair Display",Georgia,serif}.who span{color:var(--mut);font-size:14px}
.pick{display:flex;gap:8px;overflow-x:auto;padding:4px 0 8px;align-items:center;scrollbar-width:none}.pick:empty{display:none}
.pick button{flex:none;display:grid;text-align:left;padding:8px 14px;border-radius:14px;border:1px solid var(--line);background:#fff;font:600 14px Inter,sans-serif;color:var(--ink);cursor:pointer}
.pick button small{font-weight:400;color:var(--mut);font-size:12px}.pick button[aria-pressed=true]{border-color:var(--green);background:#f1f7f2;box-shadow:inset 0 0 0 1px var(--green)}
.prog{background:#fff;border:1px solid var(--line);border-radius:16px;padding:14px 16px;margin:8px 0 4px;display:grid;gap:2px}.prog:empty{display:none}.prog b{font-size:16px}
.pbar{height:8px;background:#e6ece7;border-radius:99px;overflow:hidden;margin-top:8px}.pbar i{display:block;height:100%;background:var(--green);border-radius:99px;transition:width .4s}
.pc{background:#fff;border:1px solid var(--line);border-radius:16px;margin:10px 0;overflow:hidden}.pc.open{box-shadow:0 6px 24px #0d25180f}
.ph2{all:unset;box-sizing:border-box;width:100%;display:flex;align-items:center;gap:12px;padding:14px 16px;cursor:pointer;min-height:60px}.ph2:focus-visible{outline:3px solid var(--amber);outline-offset:-3px}
.pc .n{width:30px;height:30px;border-radius:50%;display:grid;place-items:center;background:#eef3ef;font-weight:700;color:var(--green);flex:none;font-size:14px}.pc.fin .n{background:var(--green);color:#fff}
.pc .tt{flex:1;font-weight:600;font-size:16.5px;line-height:1.3}
.tag2{font-size:12.5px;font-weight:600;padding:4px 10px;border-radius:99px;white-space:nowrap}.tag2.ok{background:#e3f1e7;color:#145c33}.tag2.wait{background:#fff1cc;color:#6b4a00}.tag2.bad{background:#fde6e4;color:#a3221b}.tag2.todo{background:#eef0ee;color:var(--mut)}
.pc .pb{padding:4px 16px 18px;border-top:1px solid var(--line)}.pc:not(.open) .pb{display:none}
.pb .fm{display:grid;gap:14px;margin-top:12px}.pb .lbl{display:grid;gap:6px;font-weight:600;font-size:14px}
.pb input,.pb textarea,.pb select{font:16px Inter,sans-serif;padding:12px 14px;border:1px solid #cdd6cf;border-radius:12px;background:#fff;color:var(--ink);min-height:48px;width:100%;box-sizing:border-box}.pb textarea{min-height:80px}
.sub{font-weight:700;font-size:15px;margin:6px 0 -4px}.pb .hint{font-weight:400}.pb .lbl+.lbl{margin-top:12px}
.note{background:#eef6f0;border-radius:12px;padding:10px 14px;font-size:14.5px;margin:12px 0}.note.wait{background:#fff4d6;color:#5c4100}.note.bad{background:#fde8e6;color:#8c1d18}
.opts{border:0;padding:0;margin:12px 0 0;display:grid;gap:8px;min-width:0}.opts legend{font-weight:700;font-size:15px;margin-bottom:8px;padding:0}
.opt{display:flex;gap:12px;align-items:flex-start;border:1px solid var(--line);border-radius:12px;padding:12px 14px;cursor:pointer}.pb .opt input{width:20px;min-height:20px;height:20px;margin-top:2px;flex:none;padding:0}
.opt b{display:block;font-size:15px}.opt b i{font-style:normal;color:var(--green)}.opt small{color:var(--mut);font-size:13px;font-weight:400}.opt:has(input:checked){border-color:var(--green);background:#f3f8f4}
.pct{display:flex;align-items:center;gap:8px;max-width:180px}.pct span{font-weight:700}
.doc{display:flex;align-items:center;gap:10px;padding:12px 0;border-bottom:1px dashed var(--line)}.doc:last-child{border-bottom:0}
.doc .di{width:26px;height:26px;border-radius:50%;border:2px solid #cdd6cf;display:grid;place-items:center;flex:none;font-size:13px;color:#fff;box-sizing:border-box}.doc.has .di{background:var(--green);border-color:var(--green)}
.doc .dt{flex:1;min-width:0}.doc b{display:block;font-size:15px;line-height:1.3}.doc small{color:var(--mut);font-size:13px}.doc small.red{color:#b3261e}.doc small.okc{color:var(--green)}
.pb .up{position:relative;overflow:hidden;width:auto;min-height:40px;padding:0 14px;font-size:14px;flex:none;margin:0}.pb .up input{position:absolute;inset:0;opacity:0;cursor:pointer;min-height:0;padding:0}.up.busy{opacity:.6;pointer-events:none}
.lnk{background:none;border:0;color:var(--green);font:600 14px Inter,sans-serif;cursor:pointer;text-decoration:underline;padding:8px 4px;min-height:40px}
.acts2{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}.acts2 .btn{width:auto;margin:0}
.pb .chk{display:flex;gap:10px;align-items:flex-start;font-weight:400;font-size:15px}.pb .chk input{width:22px;min-height:22px;height:22px;flex:none;margin-top:1px;padding:0}
.calc{font-size:14px;color:var(--ink);background:#f6f8f6;border-radius:10px;padding:8px 12px;margin:0}.calc:empty{display:none}
.pb>.btn,.pb .fm>.btn,.pb>p+.btn{width:100%;margin-top:12px}
.toast{position:fixed;left:50%;bottom:18px;transform:translateX(-50%);background:var(--forest);color:#fff;padding:12px 18px;border-radius:12px;z-index:99;font-size:15px;box-shadow:0 8px 24px #0005;max-width:92vw;text-align:center}
.red{color:#b3261e}.mut{color:var(--mut)}.tot dd.okc{color:var(--green);font-weight:700}#shop h2{margin:28px 0 4px}#newBtn{width:100%;margin:14px 0 6px}
"""


def profile_page(CONFIG, ITEMS, CATS, css):
    C = CONFIG; pre = "../"; ph1, ph2 = C["phones"]
    items = {i["key"]: {"n": i["name"], "p": i["price"], "c": i["cat"],
                        "i": i["thumb"] if i["thumb"].startswith("https://") else pre + re.sub(r"\.(?:jpe?g|png)$", ".webp", i["thumb"])} for i in ITEMS}
    cats = [[c[0], (c[1].rstrip(" &") + " & " + c[2]) if "&" in c[1] else c[1] + " " + c[2]] for c in CATS]
    cfg = {"url": C.get("supabase_url", ""), "key": C.get("supabase_anon_key", ""), "wa": C["whatsapp"]}
    rzp = paybadge.line(pre, "Autopay runs on Razorpay’s secure page: Rentilla never sees your UPI PIN, card or bank details.")
    js = (PROFILE_JS.replace("__CFG__", json.dumps(cfg)).replace("__ITEMS__", json.dumps(items, ensure_ascii=False))
          .replace("__CATS__", json.dumps(cats, ensure_ascii=False)).replace("__OK__", orders.pin_regex(C["pin_prefixes"]))
          .replace("__NEAR__", orders.pin_regex(C["near_pin_prefixes"])).replace("__MIN__", str(int(C["min_order"])))
          .replace("__RZP__", json.dumps(rzp, ensure_ascii=False)))
    logo = f'<a class="logo" href="{pre}"><img src="{pre}img/logo-96.webp" alt="" width="46" height="46"><span><b>RENTILLA</b><small>RENT FURNITURE &amp; APPLIANCES</small></span></a>'
    return orders.secure(orders.head("My profile | Rentilla", "Log in with your mobile number to see your Rentilla order, add your details and documents, and set up rent autopay.",
                                     pre, css, orders.ORDER_CSS + orders.PIN_CSS + PROFILE_CSS, noindex=True) + f"""
<header class="oh">{logo}<h1>My <em>profile</em></h1><p id="hsub">Log in with your mobile number to see your order, add your details and set up rent autopay.</p></header>
<main class="box" id="top"><div class="demo" id="demoBar" hidden>Sample data: nothing you change here is saved.</div>
<section class="card2" id="login"><h2>Log in</h2>
<form class="fm" id="f1" novalidate><label>Your mobile number<span class="mob"><span>+91</span><input id="ph" type="tel" inputmode="numeric" autocomplete="tel-national" maxlength="14" placeholder="98765 43210" required></span></label>
<button class="btn" id="b1" type="submit">Send code on WhatsApp</button><p class="hint" id="h1" style="margin:0">We send a 6-digit code to this number on WhatsApp. Use the number you gave for your order.</p><p class="err" id="e1" role="alert"></p></form>
<form class="fm" id="f2" hidden novalidate><p id="sentTo" style="margin:0"></p><label>6-digit code<input id="otp" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="6" placeholder="••••••" required></label>
<button class="btn" id="b2" type="submit">Log in</button><div class="row2"><button type="button" class="back" id="chg">← Change number</button><button type="button" class="back" id="resend" disabled>Send again</button></div>
<p class="err" id="e2" role="alert"></p><p class="hint" id="h2" style="margin:0">No code? Check that WhatsApp is on this number, or <a href="https://wa.me/{C['whatsapp']}">WhatsApp us</a>.</p></form></section>
<section id="acct" hidden><div class="who"><div><b id="hi"></b><span id="myPh"></span></div><button type="button" class="back" id="out">Log out</button></div>
<div class="pick" id="pick"></div><div class="prog" id="prog" aria-live="polite"></div><div id="cards"></div><button type="button" class="btn line" id="newBtn" hidden>Rent more items</button></section>
<section id="shop" hidden><h2>Choose what you’d like to <em style="color:var(--green)">rent</em></h2>
<div id="s1"><div class="cats2" id="cats" role="group" aria-label="Category"></div><div id="list"></div>
<div class="sbar" id="sbar" hidden><div><b id="sMo"></b><small id="sN"></small></div><button class="btn amber" id="next" type="button">Continue</button></div></div>
<div id="s2" hidden><button class="back" id="back2" type="button">← Change items</button>
<div class="card2 fm"><h2>Delivery details</h2><div class="two"><label>Full name<input id="oName" autocomplete="name"></label><label>Email <span class="hint">(optional)</span><input id="oEmail" type="email" autocomplete="email"></label></div>
<label>Full delivery address<textarea id="oAddr" autocomplete="street-address" placeholder="House / flat, building, street, area"></textarea></label>
<div class="two"><label>Pincode<input id="oPin" inputmode="numeric" maxlength="6" autocomplete="postal-code"><span class="hint" id="oPinNote"></span></label><label>City<input id="oCity" autocomplete="address-level2"></label></div>
<label>Preferred delivery date <span class="hint">(optional)</span><input id="oDate" type="date"></label>
<label>Anything else? <span class="hint">(optional)</span><textarea id="oNotes" maxlength="900" placeholder="Floor, lift, timing, special requests"></textarea></label>
<label class="chk"><input type="checkbox" id="oOk"><span>I agree to Rentilla’s <a href="{pre}terms/">rental terms</a>: one monthly plan with a 6-month lock-in, a refundable deposit, and payment after installation.</span></label>
<div class="err" id="oErr" role="alert"></div><button class="btn amber" id="oGo" type="button" style="min-height:52px;font-size:17px">Place order</button>
<p class="hint" style="margin:0">No online payment now. You pay only after delivery, inspection and installation.</p></div></div></section>
<p class="hint" style="text-align:center;padding:24px 0 40px">Questions? Call <a href="tel:+91{ph1}">{ph1}</a> / <a href="tel:+91{ph2}">{ph2}</a> · <a href="https://wa.me/{C['whatsapp']}">WhatsApp us</a></p></main>
<script src="{pre}config.js"></script><script src="{pre}js/supabase.js"></script>
<script>{js}</script></body></html>""")
