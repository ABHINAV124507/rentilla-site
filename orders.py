"""Order landing page (/order/), admin dashboard (/admin/) and Supabase SQL for Rentilla.
Imported by build.py. Uses CONFIG["supabase_url"] and CONFIG["supabase_anon_key"]; while those
are empty, both pages run in demo mode (orders kept only in this browser).
"""
import json, html, hashlib, base64, re
E = html.escape
# every font used above the fold is preloaded so it is ready before the first paint (no text jumping as fonts arrive)
FONT_PRELOAD = "".join(f'<link rel="preload" href="/fonts/{f}.woff2" as="font" type="font/woff2" crossorigin>'
                       for f in ("inter", "playfair", "playfair-italic", "krona-one"))

def pin_regex(prefixes):
    """JavaScript test for pincodes inside the delivery zone (first 3 digits of the pincode)."""
    return "/^(" + "|".join(sorted(set(prefixes))) + ")/"

def secure(doc):
    """Admin pages only: refuse to show inside another site's frame (clickjacking) and allow only
    this page's own scripts, our own files and Supabase (Content Security Policy)."""
    guard = ('<style id="fb">html{display:none!important}</style>'
             '<script>if(self===top){document.getElementById("fb").remove()}else{top.location=self.location}</script>')
    doc = doc.replace('<meta charset="utf-8">', '<meta charset="utf-8">__CSP__' + guard, 1)
    hashes = sorted({"'sha256-" + base64.b64encode(hashlib.sha256(s.encode()).digest()).decode() + "'"
                     for s in re.findall(r"<script>(.*?)</script>", doc, re.S)})
    csp = ("default-src 'self'; script-src 'self' " + " ".join(hashes) + "; style-src 'self' 'unsafe-inline'; "
           "img-src 'self' data: blob: https://*.supabase.co; connect-src 'self' https://*.supabase.co wss://*.supabase.co; "
           "font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'")
    return doc.replace("__CSP__", f'<meta http-equiv="Content-Security-Policy" content="{csp}">', 1)
SB_JS = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/dist/umd/supabase.js"
STATUSES = ["New", "KYC pending", "KYC verified", "Order in process", "Out for delivery", "Delivered", "Cancelled"]

def head(title, desc, pre, css, extra_css, noindex=False, canonical=""):
    return f"""<!DOCTYPE html>
<html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}">{'<meta name="robots" content="noindex,nofollow">' if noindex else f'<link rel="canonical" href="{canonical}"><meta name="robots" content="index,follow">'}
<meta name="theme-color" content="#0d2518"><link rel="icon" type="image/png" href="{pre}img/favicon.png">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:image" content="https://rentilla.in/img/og.jpg">
{FONT_PRELOAD}
<style>{css}{extra_css}</style></head><body>"""

ORDER_CSS = """
.oh{background:radial-gradient(120% 120% at 90% 0,#1c4a2e,var(--forest) 60%,var(--forest2));color:#eef2ec;padding:18px max(5vw,16px) 30px}
.oh .logo{color:#fff}.oh h1{font-size:clamp(30px,6vw,46px);margin:22px 0 8px}.oh p{color:#c4d1c8;margin:0}
.trust{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}.trust span{font-size:13px;border:1px solid #ffffff30;border-radius:999px;padding:5px 12px;color:#d6e2d9}
.box{max-width:760px;margin:auto;padding:0 max(4vw,14px)}
.steps2{display:flex;gap:8px;margin:20px 0 6px;font-size:13px;font-weight:600;color:var(--mut)}.steps2 span{flex:1;border-top:3px solid var(--line);padding-top:6px}.steps2 .on{border-color:var(--green);color:var(--green)}
.cats2{display:flex;gap:8px;overflow-x:auto;padding:12px 0;position:sticky;top:0;background:var(--bg);z-index:5;scrollbar-width:none}
.cats2 button{flex:none;min-height:40px;padding:0 14px;border-radius:999px;border:1px solid var(--line);background:#fff;font:500 14px Inter;color:var(--ink);cursor:pointer}.cats2 button[aria-pressed=true]{background:var(--green);color:#fff;border-color:var(--green)}
.it{display:flex;gap:12px;align-items:center;background:#fff;border:1px solid var(--line);border-radius:14px;padding:10px;margin-bottom:10px}
.it img{width:74px;height:74px;object-fit:contain;flex:none;border-radius:10px;background:#fff}.it div.t{flex:1}.it b{display:block;font-size:15px;font-weight:600;line-height:1.3}
.it .pr{color:var(--green);font:700 18px "Playfair Display",Georgia,serif}.it .pr small{font:400 12px Inter;color:var(--mut)}
.it .add{min-height:40px;padding:0 16px;font-size:14px}.it .step{width:112px;flex:none}
.sbar{position:sticky;bottom:0;z-index:9;background:var(--forest);color:#fff;padding:12px max(4vw,14px);display:flex;justify-content:space-between;align-items:center;gap:12px;margin-top:16px}
.sbar b{font:700 22px "Playfair Display",serif}.sbar small{display:block;color:#a9bbad;font-size:12px}
.card2{background:#fff;border:1px solid var(--line);border-radius:18px;padding:20px;margin:16px 0}
.card2 h2{font-size:24px}.lines{font-size:15px}.lines div{display:flex;justify-content:space-between;gap:10px;padding:6px 0;border-bottom:1px dashed var(--line)}
.tot{display:grid;grid-template-columns:1fr auto;gap:6px 10px;margin-top:12px;font-size:15px}.tot dd{margin:0;text-align:right;font-weight:700;white-space:nowrap}.tot .big{font:700 20px "Playfair Display",serif;color:var(--green)}
.fm{display:grid;gap:14px}.fm label{display:grid;gap:6px;font-weight:600;font-size:14px}.fm .hint{font-weight:400;color:var(--mut);font-size:13px}
.fm input,.fm textarea,.fm select{font:16px Inter,sans-serif;padding:12px 14px;border:1px solid #cdd6cf;border-radius:12px;background:#fff;color:var(--ink);min-height:48px;width:100%}
.fm textarea{min-height:90px}.mininfo{font-size:13px;color:var(--mut);margin:2px 0 0}
.minbox{background:#fff4d6;border:1px solid #e9a32466;border-radius:14px;padding:12px 14px;font-size:14.5px;color:#5c4100}.minbox p{margin:0 0 10px}.minbox .btn{min-height:40px;font-size:14px}.two{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,200px),1fr));gap:14px}
.fm .chk{display:flex;gap:10px;align-items:flex-start;font-weight:400}.fm .chk input{width:22px;min-height:22px;height:22px;flex:none;margin-top:2px}
.err{color:#b3261e;font-size:14px;font-weight:600;min-height:1.2em}.ok{color:var(--green)}
.done{text-align:center;padding:30px 20px}.done .code{font:700 34px "Playfair Display",serif;color:var(--green);letter-spacing:.04em}
.demo{background:#fff4d6;color:#5c4100;font-size:13px;padding:8px 14px;text-align:center}
.back{background:none;border:0;color:var(--green);font:600 15px Inter;cursor:pointer;padding:8px 0;min-height:44px}
[hidden]{display:none!important}
"""

ORDER_JS = r"""
{
const RC=window.RENTILLA_CONFIG||{};
const CFG=Object.assign(__CFG__, RC.supabaseUrl&&RC.supabaseAnonKey?{url:RC.supabaseUrl,key:RC.supabaseAnonKey}:{}), P=__ITEMS__, CATS=__CATS__;
/* delivery zones: near = Delhi NCR (no minimum), far = usual area (minimum order), out = special request */
const MIN=__MIN__,NEAR=__NEAR__,OK=__OK__,CITYZ=__CITYZ__;
const zone=p=>!/^[1-9][0-9]{5}$/.test(p)?"":NEAR.test(p)?"near":OK.test(p)?"far":"out";
const $=id=>document.getElementById(id), fmt=n=>"₹"+Math.round(n).toLocaleString("en-IN");
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";");
const live=!!(CFG.url&&CFG.key);
/* the database library loads in the background so the page appears instantly; retried if the network drops */
let sb=null,sbP=null;
const getSb=()=>sbP||(sbP=new Promise((ok,no)=>{const s=document.createElement("script");s.src="../js/supabase.js";
 s.onload=()=>window.supabase?ok(window.supabase.createClient(CFG.url,CFG.key)):no(new Error("database library missing"));
 s.onerror=()=>{s.remove();no(new Error("connection problem"))};document.head.appendChild(s)}).catch(e=>{sbP=null;throw e}));
if(live)getSb().catch(()=>{});
if(!live)$("demo").hidden=false;
const qs=new URLSearchParams(location.search), src={};
for(const k of ["utm_source","utm_medium","utm_campaign","utm_content","fbclid"])if(qs.get(k))src[k]=qs.get(k).slice(0,200);
const q={};
// preselect items: /order/?items=s3,f1
(qs.get("items")||"").split(",").forEach(k=>{if(P[k])q[k]=(q[k]||0)+1});
let cat="all";
function totals(){let mo=0,n=0;for(const k in q){mo+=P[k].p*q[k];n+=q[k]}return{mo,n,dep:mo*2,due:mo*3}}
function stepper(k){return '<div class="step"><button type="button" data-k="'+k+'" data-d="-1" aria-label="Remove one">−</button><output>'+q[k]+'</output><button type="button" data-k="'+k+'" data-d="1" aria-label="Add one">+</button></div>'}
function renderList(){
 $("cats").innerHTML=[["all","All"],...CATS].map(([k,n])=>'<button type="button" data-c="'+k+'" aria-pressed="'+(k===cat)+'">'+esc(n)+'</button>').join("");
 $("list").innerHTML=Object.entries(P).filter(([k,it])=>cat==="all"||it.c===cat).map(([k,it])=>
  '<div class="it"><img src="'+it.i+'" alt="" loading="lazy"><div class="t"><b>'+esc(it.n)+'</b><span class="pr">'+fmt(it.p)+' <small>/month</small></span></div>'+
  (q[k]?stepper(k):'<button class="btn add" type="button" data-k="'+k+'" data-d="1">Add</button>')+'</div>').join("");
 const t=totals();$("sbar").hidden=!t.n;$("sMo").textContent=fmt(t.mo)+"/mo";$("sN").textContent=t.n+" item"+(t.n>1?"s":"")+" · deposit "+fmt(t.dep)+(curZone()==="far"&&t.mo<MIN?" · min "+fmt(MIN):"");
 minUI();
}
function summaryHTML(){const t=totals();return '<div class="lines">'+Object.keys(q).map(k=>'<div><span>'+q[k]+' × '+esc(P[k].n)+'</span><span>'+fmt(P[k].p*q[k])+'</span></div>').join("")+'</div>'+
 '<dl class="tot"><dt>Monthly rent <span class="mut">(6-month lock-in)</span></dt><dd class="big">'+fmt(t.mo)+'</dd><dt>Refundable deposit (2 months)</dt><dd>'+fmt(t.dep)+'</dd><dt>Pay after installation</dt><dd>'+fmt(t.due)+'</dd></dl>'}
function show(step){for(const s of ["s1","s2","s3"])$(s).hidden=s!==step;
 document.querySelectorAll(".steps2 span").forEach((e,i)=>e.classList.toggle("on",i<=["s1","s2","s3"].indexOf(step)));
 if(step==="s2")$("sum").innerHTML=summaryHTML();scrollTo({top:$("top").offsetTop,behavior:"smooth"})}
document.addEventListener("click",e=>{const b=e.target.closest("button[data-d]");if(b){const k=b.dataset.k;q[k]=Math.max(0,(q[k]||0)+ +b.dataset.d);if(!q[k])delete q[k];renderList();return}
 const c=e.target.closest("button[data-c]");if(c){cat=c.dataset.c;renderList()}});
$("next").addEventListener("click",()=>show("s2"));$("back").addEventListener("click",()=>show("s1"));
const d=new Date();d.setDate(d.getDate()+1);$("f_date").min=d.toISOString().slice(0,10);
const qcity=CITYZ[qs.get("city")||""]||null;
let qpin=(qs.get("pin")||"").trim();if(!/^[1-9][0-9]{5}$/.test(qpin)&&!qcity){try{qpin=localStorage.getItem("rentilla-pin")||""}catch(x){qpin=""}}
const curZone=()=>zone($("f_pin").value.trim())||(qcity?qcity[1]:"");
function minUI(){const z=curZone(),t=totals(),short=Math.max(0,MIN-t.mo),special=(z==="far"&&t.mo<MIN)||z==="out";
 $("minInfo").textContent=z==="near"?"No minimum order in Delhi NCR.":z==="far"?"Minimum order for your area: "+fmt(MIN)+"/month"+(t.n&&short?" (add "+fmt(short)+" more)":"")+".":z==="out"?"Outside our usual delivery area: we’ll confirm delivery.":"No minimum order in Delhi NCR · "+fmt(MIN)+"/month minimum for other cities.";
 $("minBox").hidden=!special;
 $("minTxt").textContent=z==="out"?"We don’t usually deliver to this pincode, so this will go as a special request. Our team will call you to confirm.":
  "Orders outside Delhi NCR start at "+fmt(MIN)+" a month. Yours is "+fmt(t.mo)+": add "+fmt(short)+" more to place it right away, or send it as a special request and our team will call you to confirm.";
 if(!$("submit").disabled)$("submit").textContent=special?"Request special order":"Place order";
 return special}
$("f_pin").addEventListener("input",e=>{const v=e.target.value.trim(),z=zone(v);
 $("pinNote").textContent=z==="near"?"✓ Delhi NCR: no minimum order":z==="far"?"✓ We deliver here. Minimum order "+fmt(MIN)+"/month.":z==="out"?"Outside our usual delivery area, but for larger orders we can often still deliver. We'll confirm.":"";
 if(z){try{localStorage.setItem("rentilla-pin",v)}catch(x){}}minUI()});
$("addMore").addEventListener("click",()=>show("s1"));
if(/^[1-9][0-9]{5}$/.test(qpin)){$("f_pin").value=qpin;$("f_pin").dispatchEvent(new Event("input"))}
if(qcity&&!$("f_city").value)$("f_city").value=qcity[0];
function code(){const a="ABCDEFGHJKLMNPQRSTUVWXYZ23456789";let s="RNT-";const r=crypto.getRandomValues(new Uint8Array(6));for(const x of r)s+=a[x%a.length];return s}
async function up(file,path){if(!file)return null;if(file.size>8*1024*1024)throw new Error("Each document must be under 8 MB.");
 const ext=(file.name.split(".").pop()||"jpg").toLowerCase().replace(/[^a-z0-9]/g,"").slice(0,5);const p=path+"."+ext;
 const {error}=await sb.storage.from("kyc").upload(p,file,{upsert:false,contentType:file.type||undefined});if(error)throw error;return p}
$("form").addEventListener("submit",async e=>{e.preventDefault();const err=$("err");err.textContent="";
 const v=id=>$(id).value.trim(),t=totals();
 const phone=v("f_phone").replace(/\D/g,"").replace(/^(?:91|0)(?=\d{10}$)/,"");
 if(!t.n){err.textContent="Please add at least one item.";return}
 if(v("f_name").length<2){err.textContent="Please enter your full name.";return}
 if(!/^[6-9]\d{9}$/.test(phone)){err.textContent="Please enter a valid 10-digit mobile number.";return}
 if(v("f_email")&&!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v("f_email"))){err.textContent="Please check your email address.";return}
 if(v("f_addr").length<8){err.textContent="Please enter your full delivery address.";return}
 if(!/^[1-9][0-9]{5}$/.test(v("f_pin"))){err.textContent="Please enter a valid 6-digit pincode.";return}
 if(!$("f_ok").checked){err.textContent="Please accept the rental terms to continue.";return}
 const special=minUI(),z=curZone(),note=v("f_notes");
 const notes=special?("SPECIAL REQUEST: "+(z==="out"?"pincode outside the usual delivery area":"below the "+fmt(MIN)+"/month minimum outside Delhi NCR")+"."+(note?" Customer note: "+note:"")).slice(0,1000):(note.slice(0,1000)||null);
 const btn=$("submit");btn.disabled=true;btn.textContent=special?"Sending request…":"Placing order…";
 const c=code();
 const row={code:c,name:v("f_name"),phone,email:v("f_email")||null,address:v("f_addr"),pincode:v("f_pin"),city:v("f_city")||null,
  delivery_date:v("f_date")||null,items:Object.keys(q).map(k=>({key:k,name:P[k].n,price:P[k].p,qty:q[k]})),
  monthly_rent:t.mo,deposit:t.dep,due_on_delivery:t.due,notes,consent:true,page:location.pathname,...src};
 try{
  if(live){sb=await getSb();row.kyc_id_path=await up($("f_id").files[0],c+"/id");row.kyc_address_path=await up($("f_ap").files[0],c+"/address");
   const {error}=await sb.from("orders").insert(row);if(error)throw error}
  else{row.created_at=new Date().toISOString();row.status="New";row.kyc_id_path=$("f_id").files[0]?.name||null;row.kyc_address_path=$("f_ap").files[0]?.name||null;
   try{const a=JSON.parse(localStorage.getItem("rentilla-demo-orders")||"[]");a.unshift(row);localStorage.setItem("rentilla-demo-orders",JSON.stringify(a))}catch(x){}}
  $("dCode").textContent=c;$("dSum").innerHTML=summaryHTML();
  $("dH").innerHTML=special?'Request <em style="color:var(--green)">sent!</em>':'Order <em style="color:var(--green)">placed!</em>';
  $("dP").textContent=special?"Our team will call you shortly to confirm whether we can deliver this order.":"Our team will call you shortly to confirm delivery and KYC.";
  const msg="Hi Rentilla, I just "+(special?"sent special order request ":"placed order ")+c+" for "+t.n+" item(s), "+fmt(t.mo)+"/month. Name: "+row.name+", pincode "+row.pincode+".";
  $("dWa").href="https://wa.me/"+CFG.wa+"?text="+encodeURIComponent(msg);show("s3");
 }catch(x){err.textContent="Sorry, we couldn't place the order ("+(x.message||"network error")+"). Please try again or WhatsApp us.";}
 finally{btn.disabled=false;minUI()}});
renderList();
/* live products, prices and photos from /admin/products/ */
(async()=>{if(!(CFG.url&&CFG.key))return;
 const okUrl=u=>typeof u==="string"&&(/^https:\/\/[^\s"'<>]+$/.test(u)||/^img\/[\w\/.-]+$/.test(u));
 const thumb=u=>/^img\/real\/(?!t\/)/.test(u)?u.replace("img/real/","img/real/t/"):(/\/storage\/v1\/object\/public\/products\/.+\.jpg$/.test(u)&&!/-t\.jpg$/.test(u)?u.replace(/\.jpg$/,"-t.jpg"):u);
 const src=u=>/^https:/.test(u)?u:"../"+u.replace(/\.(?:jpe?g|png)$/i,".webp");
 try{const r=await fetch(CFG.url.replace(/\/$/,"")+"/rest/v1/products?select=key,name,category,price,images,sort&active=eq.true&order=sort.asc",{headers:{apikey:CFG.key}});
  if(!r.ok)return;const rows=(await r.json()).filter(x=>x&&x.key&&x.name&&Number.isFinite(+x.price));if(!rows.length)return;
  for(const k in P)delete P[k];
  rows.forEach(x=>{const im=(x.images||[]).filter(okUrl);P[x.key]={n:x.name,p:+x.price,c:x.category,i:im[0]?src(thumb(im[0])):"../img/logo.png"}});
  const used=[...new Set(rows.map(x=>x.category))],known=CATS.filter(c=>used.includes(c[0])),extra=used.filter(k=>!CATS.some(c=>c[0]===k)).map(k=>[k,k]);
  CATS.splice(0,CATS.length,...known,...extra);if(cat!=="all"&&!used.includes(cat))cat="all";
  for(const k in q)if(!P[k])delete q[k];renderList()}catch(e){}})();
}
"""

def order_page(CONFIG, ITEMS, CATS, css, cities=()):
    C = CONFIG; pre = "../"; ph1, ph2 = C["phones"]
    items = {i["key"]: {"n": i["name"], "p": i["price"], "c": i["cat"], "i": pre + re.sub(r"\.(?:jpe?g|png)$", ".webp", i['thumb'])} for i in ITEMS}
    cats = [[c[0], (c[1].rstrip(" &") + " & " + c[2]) if "&" in c[1] else c[1] + " " + c[2]] for c in CATS]
    cfg = {"url": C.get("supabase_url", ""), "key": C.get("supabase_anon_key", ""), "wa": C["whatsapp"]}
    js = (ORDER_JS.replace("__CFG__", json.dumps(cfg)).replace("__ITEMS__", json.dumps(items, ensure_ascii=False))
          .replace("__CATS__", json.dumps(cats, ensure_ascii=False)).replace("__OK__", pin_regex(C["pin_prefixes"]))
          .replace("__NEAR__", pin_regex(C["near_pin_prefixes"])).replace("__MIN__", str(int(C["min_order"])))
          .replace("__CITYZ__", json.dumps({s: [n, z] for s, n, z in cities}, ensure_ascii=False)))
    logo = f'<a class="logo" href="{pre}"><img src="{pre}img/logo-96.webp" alt="" width="46" height="46"><span><b>RENTILLA</b><small>RENT FURNITURE &amp; APPLIANCES</small></span></a>'
    return head("Book Furniture & Appliances on Rent | Rentilla", "Pick your furniture and appliances, see your monthly rent, and book in 2 minutes. Free delivery. Pay after installation.",
                pre, css, ORDER_CSS, canonical=C["domain"] + "/order/") + f"""
<div class="demo" id="demo" hidden>Demo mode: not connected to the database yet. Orders are kept in this browser only.</div>
<header class="oh" id="top">{logo}<h1>Book your rental in <em>2 minutes</em></h1>
<p>Pick what you need, see your monthly rent, and we’ll deliver and install it free.</p>
<div class="trust"><span>✓ Pay after installation</span><span>✓ Free delivery &amp; maintenance</span><span>✓ One monthly plan (6-month lock-in)</span></div></header>
<main class="box"><div class="steps2"><span class="on">1. Choose items</span><span>2. Your details</span><span>3. Done</span></div><p class="mininfo" id="minInfo"></p>
<section id="s1"><div class="cats2" id="cats" role="group" aria-label="Category"></div><div id="list"></div>
<div class="sbar" id="sbar" hidden><div><b id="sMo"></b><small id="sN"></small></div><button class="btn amber" id="next" type="button">Continue</button></div></section>
<section id="s2" hidden><button class="back" id="back" type="button">← Change items</button>
<div class="card2"><h2>Your <em style="color:var(--green)">order</em></h2><div id="sum"></div></div>
<form class="card2 fm" id="form" novalidate><h2>Delivery details</h2>
<div class="two"><label>Full name<input id="f_name" type="text" autocomplete="name" required></label><label>Mobile number<input id="f_phone" type="tel" inputmode="tel" autocomplete="tel" placeholder="10-digit mobile" required></label></div>
<label>Email <span class="hint">(optional)</span><input id="f_email" type="email" autocomplete="email"></label>
<label>Full delivery address<textarea id="f_addr" autocomplete="street-address" placeholder="House / flat, building, street, area" required></textarea></label>
<div class="two"><label>Pincode<input id="f_pin" type="text" inputmode="numeric" maxlength="6" autocomplete="postal-code" required><span class="hint" id="pinNote"></span></label>
<label>City<input id="f_city" type="text" autocomplete="address-level2"></label></div>
<label>Preferred delivery date <span class="hint">(optional)</span><input id="f_date" type="date"></label>
<div class="two"><label>ID proof <span class="hint">(Aadhaar, PAN, licence; optional now)</span><input id="f_id" type="file" accept="image/*,.pdf"></label>
<label>Address proof <span class="hint">(optional now)</span><input id="f_ap" type="file" accept="image/*,.pdf"></label></div>
<p class="hint" style="margin:0">You can also share KYC documents later on WhatsApp. They are stored privately and seen only by the Rentilla team.</p>
<label>Anything else? <span class="hint">(optional)</span><textarea id="f_notes" maxlength="900" placeholder="Floor, lift, timing, special requests"></textarea></label>
<label class="chk"><input type="checkbox" id="f_ok"><span>I agree to Rentilla’s <a href="{pre}terms/">rental terms</a>: one monthly plan with a 6-month lock-in, a refundable deposit of 2 months’ rent, and payment after installation.</span></label>
<div class="minbox" id="minBox" hidden><p id="minTxt"></p><button class="btn line" id="addMore" type="button">Add more items</button></div>
<div class="err" id="err" role="alert"></div><button class="btn amber" id="submit" type="submit" style="min-height:52px;font-size:17px">Place order</button>
<p class="hint" style="margin:0">No online payment now. You pay only after delivery, inspection and installation.</p></form></section>
<section id="s3" hidden><div class="card2 done"><h2 id="dH">Order <em style="color:var(--green)">placed!</em></h2><p class="mut" style="margin:auto">Your order number</p><div class="code" id="dCode"></div>
<p id="dP" style="margin:12px auto">Our team will call you shortly to confirm delivery and KYC.</p><a class="btn" id="dWa" href="https://wa.me/{C['whatsapp']}">Send order to WhatsApp</a></div>
<div class="card2"><div id="dSum"></div></div></section>
<p class="hint" style="text-align:center;padding:20px 0 40px">Questions? Call <a href="tel:+91{ph1}">{ph1}</a> / <a href="tel:+91{ph2}">{ph2}</a> · <a href="mailto:{C['email']}">{C['email']}</a></p></main>
<script src="{pre}config.js"></script>
<script>{js}</script><script>{TRACK_JS}</script></body></html>"""

ADMIN_CSS = """
body{background:#eef2ee}.ah{background:var(--forest);color:#fff;padding:12px max(4vw,14px);display:flex;align-items:center;gap:12px;flex-wrap:wrap;position:sticky;top:0;z-index:9}
.ah .logo{color:#fff}.ah .logo small{color:#7fd6a0}
.tabs{display:flex;gap:6px;flex-wrap:wrap}.tabs a{color:#cfe0d4;text-decoration:none;font-weight:600;padding:9px 14px;border-radius:999px;min-height:40px;display:inline-flex;align-items:center}
.tabs a.on{background:#ffffff1f;color:#fff}.tabs a:hover{color:#fff}.ah .sp{margin-left:auto;display:flex;gap:8px;align-items:center;flex-wrap:wrap}.ah .btn{min-height:40px;font-size:14px;padding:0 14px}
.aw{max-width:1240px;margin:auto;padding:18px max(4vw,14px) 60px}.login h1{font-size:clamp(28px,3.6vw,42px)}
.vh{position:absolute!important;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
.login{max-width:400px;margin:60px auto;background:#fff;border:1px solid var(--line);border-radius:18px;padding:24px;display:grid;gap:12px}
.login input,.tool input,.tool select,.oc select,.oc textarea{font:16px Inter;padding:10px 12px;border:1px solid #cdd6cf;border-radius:10px;min-height:44px;background:#fff;color:var(--ink);width:100%}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,160px),1fr));gap:10px}.stats div{background:#fff;border:1px solid var(--line);border-radius:14px;padding:14px}
.stats b{display:block;font:700 28px "Playfair Display",serif;color:var(--green)}.stats span{font-size:13px;color:var(--mut)}
.tool{display:flex;gap:10px;flex-wrap:wrap;margin:16px 0}.tool input{flex:1 1 220px;width:auto}.tool select{flex:0 1 200px;width:auto}
.chips2{display:flex;gap:6px;overflow-x:auto;padding-bottom:6px}.chips2 button{flex:none;min-height:36px;border-radius:999px;border:1px solid var(--line);background:#fff;padding:0 12px;font:500 13px Inter;cursor:pointer;color:var(--ink)}
.chips2 button[aria-pressed=true]{background:var(--ink);color:#fff}
.ol{display:grid;gap:12px;margin-top:10px}.oc{background:#fff;border:1px solid var(--line);border-left:5px solid var(--green);border-radius:14px;padding:14px 16px;display:grid;grid-template-columns:minmax(0,1.3fr) minmax(0,1fr) minmax(0,.9fr);gap:14px}
.oc.s-New{border-left-color:#e9a324}.oc.s-Cancelled{border-left-color:#9aa39c;opacity:.75}.oc.s-Delivered{border-left-color:#1d7a45}
.oc h3{font:700 18px Inter;margin:0}.oc .meta{font-size:13px;color:var(--mut)}.oc .acts{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}.oc .acts a,.oc .acts button{min-height:36px;font-size:13px;padding:0 12px}
.oc ul{margin:0;padding-left:18px;font-size:14px}.oc .money{font-size:14px}.oc .money b{color:var(--green);font-size:17px}
.oc textarea{min-height:60px;font-size:14px;margin-top:6px}.new{animation:flash 2s}@keyframes flash{from{background:#fff4d6}}
.toast{position:fixed;bottom:16px;left:50%;transform:translateX(-50%);background:var(--forest);color:#fff;padding:12px 18px;border-radius:12px;z-index:20;box-shadow:0 8px 24px #0004}
.demo{background:#fff4d6;color:#5c4100;font-size:13px;padding:8px 14px;text-align:center}
[hidden]{display:none!important}
@media(max-width:860px){.oc{grid-template-columns:minmax(0,1fr)}}
.live{background:var(--forest);color:#eef2ec;border-radius:18px;padding:16px 18px;margin-bottom:14px}
.lv-top{display:flex;align-items:center;gap:10px;flex-wrap:wrap}.lv-top b{font:700 40px "Playfair Display",Georgia,serif;line-height:1}.lv-top small{margin-left:auto;color:#a9bbad;font-size:12px}
.dot{width:12px;height:12px;border-radius:50%;background:#3bd16f;box-shadow:0 0 0 0 #3bd16f99;animation:pulse 2s infinite}
@keyframes pulse{70%{box-shadow:0 0 0 10px #3bd16f00}100%{box-shadow:0 0 0 0 #3bd16f00}}@media(prefers-reduced-motion:reduce){.dot{animation:none}}
.lv-nums{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:14px}.lv-nums div{background:#ffffff12;border-radius:12px;padding:10px 12px}
.lv-nums b{display:block;font:700 22px "Playfair Display",Georgia,serif}.lv-nums span{display:block;font-size:12.5px;line-height:1.3;color:#c4d1c8}
.lv-lists{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,220px),1fr));gap:12px;margin-top:12px}.lv-lists small{color:#a9bbad;font-size:12.5px}
.lv-lists ul{list-style:none;margin:6px 0 0;padding:0;font-size:14px}.lv-lists li{display:flex;justify-content:space-between;gap:10px;padding:5px 0;border-bottom:1px solid #ffffff14}
.live p.meta{color:#f0cf7a;margin:10px 0 0}
.bds{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px}.bd{font:600 12px Inter,sans-serif;border-radius:999px;padding:2px 10px;background:#e6f2ea;color:#14532d}
.bd.sp{background:#fff4d6;color:#5c4100}.bd.z-far{background:#eef0ff;color:#2b3990}.bd.z-out{background:#fde8e6;color:#8a1c12}
"""

ADMIN_JS = r"""
{
const RC=window.RENTILLA_CONFIG||{};
const CFG=Object.assign(__CFG__, RC.supabaseUrl&&RC.supabaseAnonKey?{url:RC.supabaseUrl,key:RC.supabaseAnonKey}:{}), ST=__ST__;
const $=id=>document.getElementById(id),fmt=n=>"₹"+Math.round(n||0).toLocaleString("en-IN");
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";");
const live=!!(CFG.url&&CFG.key&&window.supabase);const sb=live?window.supabase.createClient(CFG.url,CFG.key):null;
let orders=[],filt="All",seen=new Set(),timer=null;
const NEAR=__NEAR__,OK=__OK__,ZL={near:"Delhi NCR",far:"Outstation",out:"Outside usual area"};
const zone=p=>!/^[1-9][0-9]{5}$/.test(p||"")?"":NEAR.test(p)?"near":OK.test(p)?"far":"out",isSp=o=>/^SPECIAL REQUEST/.test(o.notes||"");
/* live visitors: numbers from the visitor_stats() database function, refreshed every 15 seconds */
const pn=p=>!p||p==="/"?"Home":/^\/rent\/[\w-]+\/?$/.test(p)?"Rent in "+p.split("/")[2].replace(/-/g," ").replace(/\b\w/g,c=>c.toUpperCase()):p==="/order/"?"Order page":p.replace(/^\/|\/$/g,"").replace(/^\w/,c=>c.toUpperCase());
let lvT=null;
function lvShow(d){$("lvNow").textContent=d.now??0;$("lvToday").textContent=d.today??0;$("lvViews").textContent=d.views??0;$("lvWeek").textContent=d.week??0;
 $("lvPages").innerHTML=(d.pages||[]).map(x=>"<li><span>"+esc(pn(x.page))+"</span><b>"+esc(x.n)+"</b></li>").join("")||"<li><span>Nobody on the website right now</span></li>";
 $("lvSrc").innerHTML=(d.sources||[]).map(x=>"<li><span>"+esc(x.source)+"</span><b>"+esc(x.n)+"</b></li>").join("")||"<li><span>No visits yet today</span></li>";
 $("lvAt").textContent="updated "+new Date().toLocaleTimeString("en-IN",{hour:"numeric",minute:"2-digit",second:"2-digit"})}
async function liveVisitors(){if(document.visibilityState==="hidden"||$("app").hidden)return;
 if(!live){lvShow({now:2,today:14,views:37,week:96,pages:[{page:"/",n:1},{page:"/order/",n:1}],sources:[{source:"instagram",n:8},{source:"direct",n:6}]});
  $("lvNote").hidden=false;$("lvNote").textContent="Sample numbers (demo mode).";return}
 let r;try{r=await sb.rpc("visitor_stats")}catch(e){r={error:e}}
 if(r.error){$("lvNote").hidden=false;$("lvNote").textContent=/visitor_stats|function|schema cache/i.test(r.error.message||"")?
  "The visitor counter needs a one-time database update: run supabase/visitors.sql in Supabase → SQL Editor.":"Couldn't load visitor numbers right now.";return}
 $("lvNote").hidden=true;lvShow(r.data||{})}
document.addEventListener("visibilitychange",liveVisitors);
const SAMPLE=[{code:"RNT-DEMO1",created_at:new Date(Date.now()-36e5).toISOString(),name:"Sample customer",phone:"9876543210",email:null,address:"Flat 12, Sample Apartments, Sector 45",pincode:"122003",city:"Gurugram",delivery_date:null,items:[{name:"3 Seater Sofa",price:600,qty:1},{name:"Refrigerator — Single Door",price:500,qty:1}],monthly_rent:1100,deposit:2200,due_on_delivery:3300,status:"New",utm_source:"whatsapp",utm_campaign:"sample-ad",notes:"Sample order for the demo",kyc_id_path:null,kyc_address_path:null,admin_note:""}];
function demoLoad(){let a=[];try{a=JSON.parse(localStorage.getItem("rentilla-demo-orders")||"[]")}catch(e){}return a.concat(SAMPLE)}
function demoSave(){try{localStorage.setItem("rentilla-demo-orders",JSON.stringify(orders.filter(o=>o.code!=="RNT-DEMO1")))}catch(e){}}
async function load(){if(!live){orders=demoLoad();render();return}
 const {data,error}=await sb.from("orders").select("*").order("created_at",{ascending:false}).limit(1000);
 if(error){toast("Couldn't load orders: "+error.message);return}
 const fresh=data.filter(o=>seen.size&&!seen.has(o.code));orders=data;render(fresh.map(o=>o.code));
 if(fresh.length)toast(fresh.length+" new order"+(fresh.length>1?"s":"")+"!");data.forEach(o=>seen.add(o.code))}
function toast(t){const d=document.createElement("div");d.className="toast";d.textContent=t;document.body.append(d);setTimeout(()=>d.remove(),3500)}
function stats(){const today=new Date().toDateString();const act=orders.filter(o=>!["Cancelled"].includes(o.status));
 const s=[[orders.filter(o=>new Date(o.created_at).toDateString()===today).length,"Orders today"],[orders.filter(o=>o.status==="New").length,"New, to call"],
 [orders.filter(o=>o.status==="KYC pending").length,"KYC pending"],[orders.filter(o=>["Order in process","Out for delivery"].includes(o.status)).length,"In process"],
 [orders.filter(o=>o.status==="Delivered").length,"Delivered"],[orders.filter(o=>isSp(o)&&!["Cancelled","Delivered"].includes(o.status)).length,"Special requests open"],[fmt(orders.filter(o=>o.status==="Delivered").reduce((a,o)=>a+(o.monthly_rent||0),0)),"Monthly rent, delivered"]];
 $("stats").innerHTML=s.map(([b,t])=>"<div><b>"+esc(b)+"</b><span>"+esc(t)+"</span></div>").join("")}
function render(fresh=[]){stats();const q=$("q").value.trim().toLowerCase();
 $("chips").innerHTML=["All",...ST,"Special requests"].map(s=>'<button type="button" data-f="'+esc(s)+'" aria-pressed="'+(s===filt)+'">'+esc(s)+" ("+(s==="All"?orders.length:s==="Special requests"?orders.filter(isSp).length:orders.filter(o=>o.status===s).length)+")</button>").join("");
 const list=orders.filter(o=>(filt==="All"||(filt==="Special requests"?isSp(o):o.status===filt))&&(!q||[o.code,o.name,o.phone,o.pincode,o.city,o.email].join(" ").toLowerCase().includes(q)));
 $("list").innerHTML=list.map(o=>{const its=(o.items||[]).map(i=>"<li>"+esc(i.qty)+" × "+esc(i.name)+" <span class='meta'>"+fmt(i.price*i.qty)+"</span></li>").join("");
  const wa="https://wa.me/91"+esc(o.phone)+"?text="+encodeURIComponent("Hi "+o.name+", this is Rentilla about your order "+o.code+".");
  const src=[o.utm_source,o.utm_campaign,o.utm_content].filter(Boolean).map(esc).join(" / ")||"direct";
  return '<article class="oc s-'+esc(o.status).replace(/ /g,"-")+(fresh.includes(o.code)?" new":"")+'"><div><h3>'+esc(o.name)+' <span class="meta">'+esc(o.code)+'</span></h3>'+
  '<div class="bds">'+(zone(o.pincode)?'<span class="bd z-'+zone(o.pincode)+'">'+ZL[zone(o.pincode)]+'</span>':"")+(isSp(o)?'<span class="bd sp">Special request</span>':"")+'</div>'+
  '<div class="meta">'+new Date(o.created_at).toLocaleString("en-IN",{dateStyle:"medium",timeStyle:"short"})+' · source: '+src+'</div>'+
  '<p style="margin:8px 0 0;font-size:14px">'+esc(o.address)+', '+esc(o.city||"")+' <b>'+esc(o.pincode)+'</b></p>'+
  (o.delivery_date?'<div class="meta">Preferred delivery: '+esc(o.delivery_date)+'</div>':"")+(o.notes?'<div class="meta">Customer note: '+esc(o.notes)+'</div>':"")+
  '<div class="acts"><a class="btn" href="tel:+91'+esc(o.phone)+'">Call '+esc(o.phone)+'</a><a class="btn line" href="'+wa+'">WhatsApp</a>'+(o.email?'<a class="btn line" href="mailto:'+esc(o.email)+'">Email</a>':"")+'</div></div>'+
  '<div><ul>'+its+'</ul><div class="money" style="margin-top:8px">Rent <b>'+fmt(o.monthly_rent)+'/mo</b> · deposit '+fmt(o.deposit)+'<br>Due after installation: '+fmt(o.due_on_delivery)+'</div>'+
  '<div class="acts">'+(o.kyc_id_path?'<button class="btn line" data-kyc="'+esc(o.kyc_id_path)+'">ID proof</button>':'<span class="meta">No ID proof yet</span>')+(o.kyc_address_path?'<button class="btn line" data-kyc="'+esc(o.kyc_address_path)+'">Address proof</button>':"")+'</div></div>'+
  '<div><label class="meta">Status<select data-st="'+esc(o.code)+'">'+ST.map(s=>'<option'+(s===o.status?" selected":"")+'>'+esc(s)+'</option>').join("")+'</select></label>'+
  '<label class="meta">Team note<textarea data-note="'+esc(o.code)+'" placeholder="Visible only to the team">'+esc(o.admin_note||"")+'</textarea></label></div></article>'}).join("")||'<p class="meta" style="padding:30px;text-align:center">No orders here yet.</p>'}
async function patch(code,ch){const o=orders.find(x=>x.code===code);Object.assign(o,ch);
 if(live){const {error}=await sb.from("orders").update({...ch,updated_at:new Date().toISOString()}).eq("code",code);if(error){toast("Save failed: "+error.message);return load()}}else demoSave();
 toast("Saved");render()}
document.addEventListener("change",e=>{const s=e.target.closest("[data-st]");if(s)patch(s.dataset.st,{status:s.value})});
document.addEventListener("focusout",e=>{const n=e.target.closest("[data-note]");if(n){const o=orders.find(x=>x.code===n.dataset.note);if(o&&(o.admin_note||"")!==n.value)patch(n.dataset.note,{admin_note:n.value})}});
document.addEventListener("click",async e=>{const f=e.target.closest("[data-f]");if(f){filt=f.dataset.f;render();return}
 const k=e.target.closest("[data-kyc]");if(k){if(!live){toast("Documents open once the database is connected");return}
  const {data,error}=await sb.storage.from("kyc").createSignedUrl(k.dataset.kyc,300);if(error){toast(error.message);return}
  const a=document.createElement("a");a.href=data.signedUrl;a.target="_blank";a.rel="noopener";a.click()}});
$("q").addEventListener("input",()=>render());$("refresh").addEventListener("click",load);
$("csv").addEventListener("click",()=>{const cols=["code","created_at","status","name","phone","email","address","city","pincode","monthly_rent","deposit","due_on_delivery","utm_source","utm_campaign"];
 const rows=[cols.join(",")].concat(orders.map(o=>cols.map(c=>'"'+String(o[c]??"").replace(/"/g,'""')+'"').concat('"'+(o.items||[]).map(i=>i.qty+"x "+i.name).join("; ")+'"').join(",")));
 rows[0]+=",items";const b=new Blob([rows.join("\n")],{type:"text/csv"});const a=document.createElement("a");a.href=URL.createObjectURL(b);a.download="rentilla-orders.csv";a.click()});
function start(){$("lf").hidden=true;$("app").hidden=false;$("sp").hidden=false;load();clearInterval(timer);timer=setInterval(load,30000);
 liveVisitors();clearInterval(lvT);lvT=setInterval(liveVisitors,15000);
 if(live)sb.channel("orders").on("postgres_changes",{event:"INSERT",schema:"public",table:"orders"},()=>load()).subscribe()}
if(!live){$("demo").hidden=false;$("logout").hidden=true;start()}
else{sb.auth.getSession().then(({data})=>{if(data.session)start();else $("lf").hidden=false});
 $("lf").addEventListener("submit",async e=>{e.preventDefault();$("lerr").textContent="";
  const {error}=await sb.auth.signInWithPassword({email:$("le").value.trim(),password:$("lp").value});if(error)$("lerr").textContent=error.message;else start()});
 $("logout").addEventListener("click",async()=>{await sb.auth.signOut();location.reload()})}
}
"""

def admin_page(CONFIG, css):
    C = CONFIG; pre = "../"
    cfg = {"url": C.get("supabase_url", ""), "key": C.get("supabase_anon_key", "")}
    js = (ADMIN_JS.replace("__CFG__", json.dumps(cfg)).replace("__ST__", json.dumps(STATUSES))
          .replace("__NEAR__", pin_regex(C["near_pin_prefixes"])).replace("__OK__", pin_regex(C["pin_prefixes"])))
    return secure(head("Orders | Rentilla admin", "Rentilla order dashboard", pre, css, ADMIN_CSS, noindex=True) + f"""
<header class="ah"><a class="logo" href="{pre}"><img src="{pre}img/logo-96.png" alt="" width="40" height="40"><span><b>RENTILLA</b><small>ORDERS DASHBOARD</small></span></a>
<nav class="tabs" aria-label="Admin sections"><a class="on" href="./" aria-current="page">Orders</a><a href="products/">Products</a><a href="../" target="_blank" rel="noopener">View website</a></nav>
<div class="sp" id="sp" hidden><button class="btn line" id="refresh" type="button" style="color:#fff">Refresh</button><button class="btn line" id="csv" type="button" style="color:#fff">Export CSV</button><button class="btn line" id="logout" type="button" style="color:#fff">Log out</button></div></header>
<main id="main"><div class="demo" id="demo" hidden>Demo mode: showing a sample order plus any orders placed from the order page in this browser. Connect Supabase to see real orders.</div>
<form class="login" id="lf" hidden><h1>Team <em style="color:var(--green)">login</em></h1>
<input id="le" type="email" placeholder="Email" aria-label="Email" autocomplete="username" required><input id="lp" type="password" placeholder="Password" aria-label="Password" autocomplete="current-password" required>
<button class="btn" type="submit">Log in</button><div class="err" id="lerr" role="alert" style="color:#b3261e;font-weight:600"></div></form>
<div class="aw" id="app" hidden><h1 class="vh">Orders</h1>
<section class="live" id="live" aria-label="Website visitors"><div class="lv-top"><span class="dot" aria-hidden="true"></span><b id="lvNow">–</b><span>on the website now</span><small id="lvAt"></small></div>
<div class="lv-nums"><div><b id="lvToday">–</b><span>visits today</span></div><div><b id="lvViews">–</b><span>pages viewed today</span></div><div><b id="lvWeek">–</b><span>visits in 7 days</span></div></div>
<div class="lv-lists"><div><small>Pages open right now</small><ul id="lvPages"></ul></div><div><small>Where today’s visits came from</small><ul id="lvSrc"></ul></div></div>
<p class="meta" id="lvNote" role="status" hidden></p></section>
<div class="stats" id="stats"></div>
<div class="tool"><input id="q" type="search" placeholder="Search name, phone, order no., pincode" aria-label="Search orders"></div>
<div class="chips2" id="chips" role="group" aria-label="Filter by status"></div><div class="ol" id="list"></div></div></main>
<script src="{pre}config.js"></script><script src="{pre}js/supabase.js"></script>
<script>{js}</script></body></html>""")

VISITORS_SQL = """
-- ============ Live visitor counter: anonymous visits, readable only by the Rentilla team ============
create table if not exists public.site_sessions (
  id uuid primary key,
  first_seen timestamptz not null default now(),
  last_seen timestamptz not null default now(),
  page text, source text, device text,
  views integer not null default 1
);
create index if not exists site_sessions_seen_idx on public.site_sessions (last_seen desc);
alter table public.site_sessions enable row level security;
do $$ begin
  if not exists (select 1 from pg_policies where schemaname = 'public' and tablename = 'site_sessions' and policyname = 'admins read visits') then
    create policy "admins read visits" on public.site_sessions for select to authenticated using (public.is_admin());
  end if;
end $$;

-- the website calls this once per page and every 30 seconds while the page is open
create or replace function public.track_visit(sid uuid, path text, src text default null, dev text default null, is_view boolean default true)
returns void language sql security definer set search_path = public as $$
  insert into public.site_sessions (id, page, source, device)
  values (sid, left(coalesce(path, '/'), 200), left(src, 60), left(dev, 10))
  on conflict (id) do update set last_seen = now(), page = excluded.page,
    views = public.site_sessions.views + case when is_view then 1 else 0 end;
$$;
grant execute on function public.track_visit(uuid, text, text, text, boolean) to anon, authenticated;

-- numbers for the dashboard (admins only)
create or replace function public.visitor_stats() returns json language plpgsql stable security definer set search_path = public as $$
declare day0 timestamptz := date_trunc('day', now() at time zone 'Asia/Kolkata') at time zone 'Asia/Kolkata';
begin
  if not public.is_admin() then raise exception 'Only the Rentilla team can see visitor numbers'; end if;
  return json_build_object(
    'now', (select count(*) from public.site_sessions where last_seen > now() - interval '75 seconds'),
    'today', (select count(*) from public.site_sessions where last_seen >= day0),
    'views', (select coalesce(sum(views), 0) from public.site_sessions where first_seen >= day0),
    'week', (select count(*) from public.site_sessions where last_seen >= day0 - interval '6 days'),
    'pages', (select coalesce(json_agg(x), '[]'::json) from (select page, count(*) as n from public.site_sessions
              where last_seen > now() - interval '75 seconds' group by page order by n desc limit 6) x),
    'sources', (select coalesce(json_agg(y), '[]'::json) from (select coalesce(source, 'direct') as source, count(*) as n
              from public.site_sessions where last_seen >= day0 group by 1 order by n desc limit 6) y));
end $$;
grant execute on function public.visitor_stats() to authenticated;
"""

# Anonymous visit counter for public pages: a random id kept in the browser, the page, where the visit came
# from and phone/desktop. Skips bots and the Rentilla team when they are signed in to the admin.
TRACK_JS = r"""(()=>{try{const RC=window.RENTILLA_CONFIG||{};
 if(!RC.supabaseUrl||!RC.supabaseAnonKey||navigator.webdriver||/bot|crawl|spider|lighthouse|headless/i.test(navigator.userAgent))return;
 if(Object.keys(localStorage).some(k=>/^sb-.*-auth-token$/.test(k)))return;
 let s={};try{s=JSON.parse(localStorage.getItem("rentilla-visit")||"{}")}catch(e){}
 if(!s.id||Date.now()-(s.t||0)>18e5)s={id:crypto.randomUUID?crypto.randomUUID():([1e7]+-1e3+-4e3+-8e3+-1e11).replace(/[018]/g,c=>(c^crypto.getRandomValues(new Uint8Array(1))[0]&15>>c/4).toString(16))};
 let src=new URLSearchParams(location.search).get("utm_source")||"";
 if(!src&&document.referrer){try{const h=new URL(document.referrer).hostname;if(h!==location.hostname)src=h.replace(/^www\./,"")}catch(e){}}
 const dev=matchMedia("(max-width:760px)").matches?"phone":"desktop",url=RC.supabaseUrl.replace(/\/$/,"")+"/rest/v1/rpc/track_visit";
 const ping=v=>{s.t=Date.now();try{localStorage.setItem("rentilla-visit",JSON.stringify(s))}catch(e){}
  fetch(url,{method:"POST",keepalive:true,headers:{apikey:RC.supabaseAnonKey,"Content-Type":"application/json"},
   body:JSON.stringify({sid:s.id,path:location.pathname,src:src?src.slice(0,60):null,dev,is_view:v})}).catch(()=>{})};
 ping(true);setInterval(()=>{if(document.visibilityState==="visible")ping(false)},3e4);
 document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="visible")ping(false)});
}catch(e){}})();"""

SQL = """-- Rentilla orders: run once in Supabase > SQL Editor
create extension if not exists pgcrypto;

create table if not exists public.orders (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  code text unique not null check (code ~ '^RNT-[A-Z0-9]{6}$'),
  name text not null check (char_length(name) between 2 and 100),
  phone text not null check (phone ~ '^[6-9][0-9]{9}$'),
  email text check (email is null or char_length(email) <= 200),
  address text not null check (char_length(address) between 8 and 500),
  pincode text not null check (pincode ~ '^[1-9][0-9]{5}$'),
  city text check (city is null or char_length(city) <= 80),
  delivery_date date,
  items jsonb not null check (jsonb_typeof(items) = 'array' and jsonb_array_length(items) between 1 and 60),
  monthly_rent integer not null check (monthly_rent between 0 and 500000),
  deposit integer not null check (deposit >= 0),
  due_on_delivery integer not null check (due_on_delivery >= 0),
  kyc_id_path text, kyc_address_path text,
  notes text check (notes is null or char_length(notes) <= 1000),
  consent boolean not null default false,
  status text not null default 'New' check (status in ('New','KYC pending','KYC verified','Order in process','Out for delivery','Delivered','Cancelled')),
  admin_note text,
  utm_source text, utm_medium text, utm_campaign text, utm_content text, fbclid text, page text
);
create index if not exists orders_created_idx on public.orders (created_at desc);

-- Team members allowed into the dashboard
create table if not exists public.admins (email text primary key);
insert into public.admins (email) values ('founder@rentilla.in'), ('sales@rentilla.in') on conflict do nothing;
alter table public.admins enable row level security;  -- no policies: not readable from the browser

create or replace function public.is_admin() returns boolean language sql stable security definer set search_path = public as $$
  select exists (select 1 from public.admins where email = lower(auth.jwt() ->> 'email'));
$$;

alter table public.orders enable row level security;
drop policy if exists "anyone can place an order" on public.orders;
create policy "anyone can place an order" on public.orders for insert to anon, authenticated
  with check (status = 'New' and admin_note is null and consent = true);
drop policy if exists "admins read orders" on public.orders;
create policy "admins read orders" on public.orders for select to authenticated using (public.is_admin());
drop policy if exists "admins update orders" on public.orders;
create policy "admins update orders" on public.orders for update to authenticated using (public.is_admin()) with check (public.is_admin());

-- Private bucket for KYC documents
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('kyc', 'kyc', false, 8388608, array['image/jpeg','image/png','image/webp','image/heic','image/heif','application/pdf']) on conflict (id) do nothing;
drop policy if exists "anyone can upload kyc" on storage.objects;
create policy "anyone can upload kyc" on storage.objects for insert to anon, authenticated
  with check (bucket_id = 'kyc' and name ~ '^RNT-[A-Z0-9]{6}/(id|address)\\.[a-z0-9]{1,5}$');
drop policy if exists "admins read kyc" on storage.objects;
create policy "admins read kyc" on storage.objects for select to authenticated using (bucket_id = 'kyc' and public.is_admin());

-- Live updates in the dashboard
do $$ begin
  alter publication supabase_realtime add table public.orders;
exception when duplicate_object then null; end $$;
"""
