"""Order landing page (/order/), admin dashboard (/admin/) and Supabase SQL for Rentilla.
Imported by build.py. Uses CONFIG["supabase_url"] and CONFIG["supabase_anon_key"]; while those
are empty, both pages run in demo mode (orders kept only in this browser).
"""
import json, html, hashlib, base64, re, os
import paybadge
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
           "img-src 'self' data: blob: https://*.supabase.co https://tile.openstreetmap.org; connect-src 'self' https://*.supabase.co wss://*.supabase.co; "
           "font-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'")
    return doc.replace("__CSP__", f'<meta http-equiv="Content-Security-Policy" content="{csp}">', 1)
SB_JS = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/dist/umd/supabase.js"
STATUSES = ["New", "KYC pending", "KYC verified", "Order in process", "Out for delivery", "Delivered", "Returned", "Cancelled"]

def head(title, desc, pre, css, extra_css, noindex=False, canonical="", robots=""):
    return f"""<!DOCTYPE html>
<html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(title)}</title><meta name="description" content="{E(desc)}">{f'<meta name="robots" content="{robots}">' if robots else '<meta name="robots" content="noindex,nofollow">' if noindex else f'<link rel="canonical" href="{canonical}"><meta name="robots" content="index,follow">'}
<meta name="theme-color" content="#0d2518"><link rel="icon" type="image/png" href="{pre}img/favicon.png">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:image" content="https://rentilla.in/img/og.jpg">
{FONT_PRELOAD}
<style>{css}{extra_css}</style></head><body>"""

PIN_CSS = """
.locbox{display:grid;gap:8px}.locbox .btn{justify-self:start;min-height:44px}.pinmap{height:300px;border-radius:14px;overflow:hidden;position:relative;background:#e8ece8}
.pinmap .leaflet-tile-pane{filter:saturate(.6)}.cross{position:absolute;left:50%;top:50%;z-index:500;pointer-events:none;transform:translate(-50%,-100%)}.cross svg{filter:drop-shadow(0 2px 2px #0006)}
"""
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
if(!live){const d=document.createElement("div");d.className="demo";d.textContent="Demo mode: not connected to the database yet. Orders are kept in this browser only.";document.body.prepend(d)}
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
/* optional exact location: the customer drags the map under a fixed pin, or uses the phone's GPS */
let pinLL=null,pmap=null,pmapP=null,PINC=null;
const loadPinMap=()=>pmapP||(pmapP=new Promise((ok,no)=>{const l=document.createElement("link");l.rel="stylesheet";l.href="../vendor/leaflet/leaflet.css";document.head.append(l);
 const s=document.createElement("script");s.src="../vendor/leaflet/leaflet.js";s.onload=()=>fetch("../js/pincodes.json").then(r=>r.json()).then(p=>{PINC=p;ok()}).catch(()=>ok());
 s.onerror=()=>{s.remove();pmapP=null;no(new Error("map"))};document.head.append(s)}));
function setPin(ll,how){pinLL=ll;$("pinTxt").textContent=ll?"📍 Location pinned ("+how+"): "+ll[0].toFixed(5)+", "+ll[1].toFixed(5)+". Our driver will use this.":"";$("pinClear").hidden=!ll}
$("pinBtn").addEventListener("click",async()=>{$("pinBtn").disabled=true;$("pinTxt").textContent="Loading the map…";
 try{await loadPinMap()}catch(e){$("pinTxt").textContent="The map couldn’t load. You can skip this step.";$("pinBtn").disabled=false;return}
 $("pinTxt").textContent="";$("pinWrap").hidden=false;$("pinBtn").hidden=true;
 const pc=PINC&&PINC[$("f_pin").value.trim()],c=pc?[pc[0],pc[1]]:[28.6139,77.209];
 pmap=L.map("pinMap",{scrollWheelZoom:false}).setView(c,pc?15:11);
 L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'}).addTo(pmap);
 const x=document.createElement("div");x.className="cross";x.innerHTML='<svg width="34" height="46" viewBox="0 0 30 40" aria-hidden="true"><path d="M15 38.5S27.5 24.6 27.5 14.2A12.5 12.5 0 0 0 2.5 14.2C2.5 24.6 15 38.5 15 38.5Z" fill="#e9a324" stroke="#fff" stroke-width="2"/><circle cx="15" cy="14" r="4.5" fill="#fff"/></svg>';$("pinMap").append(x)});
$("pinUse").addEventListener("click",()=>{if(pmap){const c=pmap.getCenter();setPin([c.lat,c.lng],"on the map")}});
$("gpsBtn").addEventListener("click",()=>{if(!navigator.geolocation){$("pinTxt").textContent="Your browser can’t share location: drag the map instead.";return}
 $("pinTxt").textContent="Finding you…";navigator.geolocation.getCurrentPosition(p=>{const ll=[p.coords.latitude,p.coords.longitude];if(pmap)pmap.setView(ll,17);setPin(ll,"from your phone")},
  ()=>{$("pinTxt").textContent="Couldn’t get your location: drag the map to your building instead."},{enableHighAccuracy:true,timeout:15000})});
$("pinClear").addEventListener("click",()=>setPin(null));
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
 if(crypto.randomUUID)row.track_id=crypto.randomUUID();
 if(pinLL){row.lat=+pinLL[0].toFixed(6);row.lng=+pinLL[1].toFixed(6);row.loc_source="customer"}
 try{
  if(live){sb=await getSb();row.kyc_id_path=await up($("f_id").files[0],c+"/id");row.kyc_address_path=await up($("f_ap").files[0],c+"/address");
   let {error}=await sb.from("orders").insert(row);
   /* before the one-time database upgrade the new columns don't exist yet: place the order without them */
   if(error&&/track_id|lat|lng|loc_source|schema cache/i.test(error.message||"")){delete row.track_id;delete row.lat;delete row.lng;delete row.loc_source;({error}=await sb.from("orders").insert(row))}
   if(error)throw error}
  else{row.created_at=new Date().toISOString();row.status="New";row.kyc_id_path=$("f_id").files[0]?.name||null;row.kyc_address_path=$("f_ap").files[0]?.name||null;
   try{const a=JSON.parse(localStorage.getItem("rentilla-demo-orders")||"[]");a.unshift(row);localStorage.setItem("rentilla-demo-orders",JSON.stringify(a))}catch(x){}}
  $("dCode").textContent=c;$("dSum").innerHTML=summaryHTML();$("dProf").href="../profile/?o="+encodeURIComponent(c);
  $("dH").innerHTML=special?'Request <em style="color:var(--green)">sent!</em>':'Order <em style="color:var(--green)">placed!</em>';
  if(live)try{window.rentillaTrackBooking&&window.rentillaTrackBooking(t.mo,c)}catch(x){} /* Google Ads booking conversion (config.js) */
  $("dP").textContent=special?"Our team will call you shortly to confirm whether we can deliver this order.":"Our team will call you shortly to confirm delivery and KYC.";
  const msg="Hi Rentilla, I just "+(special?"sent special order request ":"placed order ")+c+" for "+t.n+" item(s), "+fmt(t.mo)+"/month. Name: "+row.name+", pincode "+row.pincode+".";
  $("dWa").href="https://wa.me/"+CFG.wa+"?text="+encodeURIComponent(msg);
  const tid=live?row.track_id:"demo";if(tid){$("dTrack").href="../track/?t="+encodeURIComponent(tid);$("dTrack").hidden=false;try{localStorage.setItem("rentilla-track",tid)}catch(x){}}
  show("s3");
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
    items = {i["key"]: {"n": i["name"], "p": i["price"], "c": i["cat"], "i": i['thumb'] if i['thumb'].startswith("https://") else pre + re.sub(r"\.(?:jpe?g|png)$", ".webp", i['thumb'])} for i in ITEMS}
    cats = [[c[0], (c[1].rstrip(" &") + " & " + c[2]) if "&" in c[1] else c[1] + " " + c[2]] for c in CATS]
    cfg = {"url": C.get("supabase_url", ""), "key": C.get("supabase_anon_key", ""), "wa": C["whatsapp"]}
    js = (ORDER_JS.replace("__CFG__", json.dumps(cfg)).replace("__ITEMS__", json.dumps(items, ensure_ascii=False))
          .replace("__CATS__", json.dumps(cats, ensure_ascii=False)).replace("__OK__", pin_regex(C["pin_prefixes"]))
          .replace("__NEAR__", pin_regex(C["near_pin_prefixes"])).replace("__MIN__", str(int(C["min_order"])))
          .replace("__CITYZ__", json.dumps({s: [n, z] for s, n, z in cities}, ensure_ascii=False)))
    logo = f'<a class="logo" href="{pre}"><img src="{pre}img/logo-96.webp" alt="" width="46" height="46"><span><b>RENTILLA</b><small>RENT FURNITURE &amp; APPLIANCES</small></span></a>'
    return head("Book Furniture & Appliances on Rent | Rentilla", "Pick your furniture and appliances, see your monthly rent, and book in 2 minutes. Free delivery. Pay after installation.",
                pre, css, ORDER_CSS + PIN_CSS, robots="noindex,follow") + f"""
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
<div class="locbox"><span style="font-weight:600;font-size:14px">Exact location <span class="hint">(optional: helps our van find you)</span></span>
<button class="btn line" id="pinBtn" type="button">📍 Pin my location on a map</button>
<div id="pinWrap" hidden><p class="hint" style="margin:0 0 6px">Drag the map until the pin is on your building, then tap “Use this spot”.</p><div class="pinmap" id="pinMap"></div>
<div class="acts2" style="display:flex;gap:8px;flex-wrap:wrap;margin-top:8px"><button class="btn" id="pinUse" type="button">Use this spot</button><button class="btn line" id="gpsBtn" type="button">Use my current location</button><button class="btn line" id="pinClear" type="button" hidden>Remove pin</button></div></div>
<p class="hint" id="pinTxt" role="status" style="margin:0"></p></div>
<label>Preferred delivery date <span class="hint">(optional)</span><input id="f_date" type="date"></label>
<div class="two"><label>ID proof <span class="hint">(Aadhaar, PAN, licence; optional now)</span><input id="f_id" type="file" accept="image/*,.pdf"></label>
<label>Address proof <span class="hint">(optional now)</span><input id="f_ap" type="file" accept="image/*,.pdf"></label></div>
<p class="hint" style="margin:0">You can also share KYC documents later on WhatsApp. They are stored privately and seen only by the Rentilla team.</p>
<label>Anything else? <span class="hint">(optional)</span><textarea id="f_notes" maxlength="900" placeholder="Floor, lift, timing, special requests"></textarea></label>
<label class="chk"><input type="checkbox" id="f_ok"><span>I agree to Rentilla’s <a href="{pre}terms/">rental terms</a>: one monthly plan with a 6-month lock-in, a refundable deposit of 2 months’ rent, and payment after installation.</span></label>
<div class="minbox" id="minBox" hidden><p id="minTxt"></p><button class="btn line" id="addMore" type="button">Add more items</button></div>
<div class="err" id="err" role="alert"></div><button class="btn amber" id="submit" type="submit" style="min-height:52px;font-size:17px">Place order</button>
<p class="hint" style="margin:0">No online payment now. You pay only after delivery, inspection and installation.</p>{paybadge.line(pre, "After installation, pay by UPI each month, or set up autopay (UPI, card or net banking) on Razorpay’s secure page.")}</form></section>
<section id="s3" hidden><div class="card2 done"><h2 id="dH">Order <em style="color:var(--green)">placed!</em></h2><p class="mut" style="margin:auto">Your order number</p><div class="code" id="dCode"></div>
<p id="dP" style="margin:12px auto">Our team will call you shortly to confirm delivery and KYC.</p><a class="btn" id="dWa" href="https://wa.me/{C['whatsapp']}">Send order to WhatsApp</a> <a class="btn line" id="dTrack" href="../track/" hidden>Track your order</a><p class="hint" style="margin:14px auto 6px">Save time on delivery day: add your details and documents now.</p><a class="btn line" id="dProf" href="../profile/">Add your details &amp; documents</a></div>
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
.oc.s-New{border-left-color:#e9a324}.oc.s-Cancelled{border-left-color:#9aa39c;background:#f3f4f3}.oc.s-Delivered{border-left-color:#1d7a45}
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
.upg{background:#fff4d6;border:1px solid #e9a32466;color:#5c4100;border-radius:14px;padding:12px 16px;margin-bottom:12px;font-size:14.5px}.upg b{color:#3d2b00}
.vsw{display:flex;gap:6px;margin:14px 0 4px;background:#fff;border:1px solid var(--line);border-radius:999px;padding:4px;width:max-content;max-width:100%}
.vsw button{border:0;background:none;border-radius:999px;min-height:40px;padding:0 18px;font:600 14.5px Inter;color:var(--ink);cursor:pointer}.vsw button[aria-selected=true]{background:var(--forest);color:#fff}
.stats .sk b{color:color-mix(in srgb,var(--c) 70%,#000)}.stats .sk{border-top:4px solid var(--c)}
.bd.st{background:color-mix(in srgb,var(--c) 14%,#fff);color:color-mix(in srgb,var(--c) 52%,#000)}.bd.disc{background:#f3e8ff;color:#5b21b6}.bd.loc{background:#eef2ee;color:#33423a}.bd.prof{background:#e8f3ec;color:#1d5c38}.lcode{margin:4px 0}.lcode b,b.lcode{font-size:26px;letter-spacing:.12em;font-variant-numeric:tabular-nums}.kv{display:grid;grid-template-columns:max-content 1fr;gap:4px 14px;font-size:14px;margin:6px 0 10px}.kv div{display:contents}.kv dt{color:var(--mut)}.kv dd{margin:0;overflow-wrap:anywhere}.pan h5{margin:16px 0 4px;font:700 15px Inter,sans-serif}
.oc .ops{margin-top:10px}.oc .ops .btn{min-height:34px;font-size:12.5px;padding:0 10px}.oc .ops .fd{border-color:#7b4bb7;color:#5b21b6}.oc .ops [aria-expanded=true]{background:var(--ink);color:#fff}
.pick{display:flex!important;gap:8px;align-items:center;font-size:13.5px;font-weight:600;margin-top:10px;cursor:pointer}.pick input{width:20px!important;min-height:20px!important;height:20px}
.pan{grid-column:1/-1;border-top:1px dashed var(--line);padding-top:12px;display:grid;gap:10px}.pan h4{margin:0;font:700 16px Inter}.pan h4 .meta{font-weight:400;margin-left:6px}
.pan .row{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,170px),1fr));gap:10px}.pan label{display:grid;gap:4px;font-size:13px;font-weight:600}
.pan input,.pan select{font:16px Inter;padding:9px 11px;border:1px solid #cdd6cf;border-radius:10px;min-height:44px;background:#fff;color:var(--ink);width:100%}
.rch{display:flex;gap:8px;flex-wrap:wrap}.rnd{border:1.5px solid #cdd6cf;background:#fff;border-radius:12px;padding:8px 14px;cursor:pointer;font:700 18px Inter;color:var(--ink);display:grid;text-align:left;min-height:52px}
.rnd small{font:500 12px Inter;color:var(--mut)}.rnd[aria-pressed=true]{border-color:#7b4bb7;background:#f6f0ff}
.calc{margin:0;font-size:14px;color:#33423a}.hist{list-style:none;margin:0;padding:0;font-size:13.5px}.hist li{display:flex;justify-content:space-between;align-items:center;gap:10px;flex-wrap:wrap;padding:7px 0;border-bottom:1px solid var(--line)}
.lnk{background:none;border:0;color:#b3261e;font:600 13px Inter;cursor:pointer;min-height:36px}.red{color:#b3261e}.res{display:flex;gap:6px;flex:1 1 260px}.res input{flex:1;min-height:38px;font-size:14px}
.lnkbox{font-size:13px!important}.fix summary{cursor:pointer;font-size:13.5px;font-weight:600;color:var(--green);min-height:36px;display:flex;align-items:center}
.selbar{position:fixed;left:50%;transform:translateX(-50%);bottom:14px;z-index:15;background:var(--forest);color:#fff;border-radius:16px;padding:10px 14px;display:grid;gap:10px;width:min(640px,calc(100% - 24px));box-shadow:0 10px 30px #0005}
.selbar .top{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.selbar .top b{margin-right:auto}.selbar .btn{min-height:40px;font-size:14px}
.selbar .row{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr));gap:8px}.selbar input{font:16px Inter;padding:9px 11px;border-radius:10px;border:0;min-height:42px;width:100%}
.mlg{display:flex;gap:6px;flex-wrap:wrap;margin:12px 0 8px}.mlg button{display:inline-flex;align-items:center;gap:7px;border:1px solid var(--line);background:#fff;border-radius:999px;min-height:38px;padding:0 12px;font:500 13.5px Inter;cursor:pointer;color:var(--ink)}
.mlg button i{width:12px;height:12px;border-radius:50%;background:var(--c)}.mlg button[aria-pressed=false]{opacity:.45;text-decoration:line-through}
.mtools{display:flex;gap:14px;align-items:center;flex-wrap:wrap;font-size:13.5px;margin-bottom:8px}.mtools label{display:flex;gap:6px;align-items:center;font-weight:600;cursor:pointer}
.omap{height:max(380px,62vh);border-radius:16px;border:1px solid var(--line);overflow:hidden;background:#e8ece8}.omap.picking{cursor:crosshair}.omap .leaflet-tile-pane{filter:saturate(.45) brightness(1.03)}
.pickbar{background:#1a73e8;color:#fff;border-radius:12px;padding:10px 14px;margin-bottom:8px;display:flex;gap:10px;align-items:center;flex-wrap:wrap}.pickbar .btn{min-height:36px;font-size:13px;background:#fff;color:#1a73e8;border:0}
.rpin svg{filter:drop-shadow(0 2px 2px #0006);transition:transform .15s}.rpin:hover svg,.rpin:focus svg{transform:translateY(-3px) scale(1.12)}.rclu svg{filter:drop-shadow(0 2px 3px #0005)}
.rtipw{padding:0;border-radius:12px;border:0;box-shadow:0 8px 24px #0003}.rtip{padding:10px 12px;font:13px/1.45 Inter,sans-serif;color:#13201a;max-width:270px;white-space:normal}
.rtip strong{display:block;font-size:13.5px;margin-bottom:2px}.rtip .t-w{color:#b3261e;font-weight:600}.rtip .t-m{color:#6b7a70;font-size:12px}.rtip i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:6px}
.racts{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}.racts button,.racts a{font:600 12.5px Inter;border:1px solid #cdd6cf;background:#fff;border-radius:999px;padding:6px 10px;cursor:pointer;color:#13201a;text-decoration:none}
.leaflet-popup-content{margin:4px}.leaflet-container{font-family:Inter,sans-serif}
.areas{display:grid;gap:6px;margin-top:8px}.arow{display:grid;grid-template-columns:minmax(110px,190px) 1fr 40px;gap:10px;align-items:center;border:0;background:#fff;border-radius:10px;padding:8px 12px;cursor:pointer;text-align:left;font:14px Inter;color:var(--ink)}
.arow:hover{background:#f4f8f5}.abar{display:flex;height:14px;border-radius:7px;overflow:hidden;min-width:8px}.abar i{display:block;height:100%}.arow b{text-align:right}
.rcard{background:#fff;border:1px solid var(--line);border-radius:14px;padding:14px 16px;margin-bottom:10px}.rcard.live2{border-left:5px solid #1a73e8}.rcard h3{margin:0;font:700 18px Inter}.rcard ul{margin:8px 0;padding-left:18px;font-size:14px}
.old summary{cursor:pointer;font-weight:600;margin:10px 0;min-height:40px;display:flex;align-items:center}.empty{background:#fff;border-radius:14px;padding:16px}
.vsw{overflow-x:auto}@media(max-width:480px){.vsw button{padding:0 12px;font-size:14px}}.oc.s-Returned{border-left-color:#9aa39c}
.chk{list-style:none;margin:10px 0;padding:0;display:grid;gap:8px}.chk li{display:flex;gap:10px;align-items:flex-start;font-size:14.5px}
.chk li>span{flex:none;width:24px;height:24px;border-radius:50%;display:grid;place-items:center;font-weight:800;font-size:13px}.chk li.y>span{background:#1e8e3e;color:#fff}.chk li.n>span{background:#fff4d6;color:#7a5600;border:1px solid #e9a32499}
.rcard h4{margin:16px 0 6px;font:700 15px Inter}.rcard h4 .meta{font-weight:400;margin-left:6px}.rcard .row{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,200px),1fr));gap:10px}
.rcard label{display:grid;gap:4px;font-size:13px;font-weight:600}.rcard input:not([type=checkbox]){font:16px Inter;padding:9px 11px;border:1px solid #cdd6cf;border-radius:10px;min-height:44px;background:#fff;color:var(--ink);width:100%}
.rcard .hist .btn{min-height:36px;font-size:13px;padding:0 12px}.rs{font:600 12px Inter;border-radius:999px;padding:3px 10px;white-space:nowrap}.rs.ok{background:#e6f2ea;color:#14532d}.rs.wait{background:#eef2ee;color:#33423a}
.rs.warn{background:#fff4d6;color:#5c4100}.rs.bad{background:#fde8e6;color:#8a1c12}
"""

ADMIN_JS = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "admin.js"), encoding="utf-8").read()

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
<div class="upg" id="upg" hidden><b>One more step switches on discounts, rent payments, complaints, the orders map and live van tracking:</b> open Supabase → SQL Editor, paste everything from <b>supabase/upgrade.sql</b> and press Run. It takes a minute and is safe to run again.</div>
<div class="stats" id="stats"></div>
<div class="vsw" role="tablist" aria-label="Views"><button type="button" role="tab" data-view="list" aria-selected="true">Orders</button><button type="button" role="tab" data-view="map" aria-selected="false">Map</button><button type="button" role="tab" data-view="runs" aria-selected="false">Vans <span id="runN"></span></button><button type="button" role="tab" data-view="rem" aria-selected="false">Reminders</button></div>
<section id="v-list"><div class="tool"><input id="q" type="search" placeholder="Search name, phone, order no., pincode" aria-label="Search orders"></div>
<div class="chips2" id="chips" role="group" aria-label="Filter by status"></div><h2 class="vh">Order list</h2><div class="ol" id="list"></div></section>
<section id="v-map" hidden aria-label="Map of active orders"><div class="mlg" id="legend" role="group" aria-label="Show or hide by status"></div>
<div class="mtools"><label><input type="checkbox" id="grp" checked> Group nearby pins into area rings</label><span class="meta" id="mapNote"></span></div>
<div class="pickbar" id="pickbar" hidden><span id="pickTxt"></span><button type="button" class="btn" data-pickx>Cancel</button></div>
<div id="map" class="omap"></div><h2 style="font-size:22px;margin:18px 0 4px">Where your orders are</h2><p class="meta" style="margin:0">Active orders by area, coloured by status. Tap an area to zoom to it.</p><div class="areas" id="areas"></div></section>
<section id="v-runs" hidden aria-label="Delivery vans"><div id="runs"></div></section>
<section id="v-rem" hidden aria-label="Payment reminders"><div id="rem"></div></section></div></main>
<div class="selbar" id="selbar" hidden><div class="top"><b id="selN"></b><button type="button" class="btn amber" id="runStart">Start delivery run</button><button type="button" class="btn line" id="selClear" style="color:#fff">Clear</button></div>
<div id="runForm" hidden><div class="row"><input id="rVan" placeholder="Van (e.g. Van 1, DL 1L AB 1234)" aria-label="Van" value="Van 1"><input id="rDrv" placeholder="Driver name" aria-label="Driver name"><input id="rPh" inputmode="tel" placeholder="Driver mobile (for WhatsApp)" aria-label="Driver mobile"></div>
<button type="button" class="btn amber" id="rGo" style="margin-top:8px;width:100%">Send out and make the driver link</button></div></div>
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

# Operations upgrade: founder-only discounts, rent payments, complaints, order locations, delivery runs and live
# van tracking. Every statement is safe to run again.
OPS_SQL = r"""
-- ============ Operations upgrade: founder discounts, rent payments, complaints, live delivery tracking ============

-- Only this login can sign off discounts and change prices on an order
create or replace function public.is_founder() returns boolean language sql stable security definer set search_path = public as $$
  select lower(coalesce(auth.jwt() ->> 'email', '')) = 'founder@rentilla.in' and public.is_admin();
$$;
create or replace function public.ist_today() returns date language sql stable as $$
  select (now() at time zone 'Asia/Kolkata')::date;
$$;

-- ---------- New order details: exact location, tracking link, rent dates, delivery run ----------
alter table public.orders add column if not exists lat double precision;
alter table public.orders add column if not exists lng double precision;
alter table public.orders add column if not exists loc_source text;      -- 'customer' (pinned on the order page) or 'team'
alter table public.orders add column if not exists track_id uuid;        -- secret in the customer's tracking link
alter table public.orders add column if not exists rent_start date;      -- installation day: rent counts from here
alter table public.orders add column if not exists paid_until date;      -- rent is paid up to this day
alter table public.orders add column if not exists run_id uuid;          -- delivery run (van) carrying this order
create unique index if not exists orders_track_idx on public.orders (track_id);
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'orders_location_check') then
    alter table public.orders add constraint orders_location_check
      check ((lat is null and lng is null) or (lat between 6 and 38 and lng between 68 and 98));
  end if;
  if not exists (select 1 from pg_constraint where conname = 'orders_loc_source_check') then
    alter table public.orders add constraint orders_loc_source_check check (loc_source is null or loc_source in ('customer', 'team'));
  end if;
end $$;

-- customers may pin their location and carry a tracking id, but cannot set rent dates or a van
drop policy if exists "anyone can place an order" on public.orders;
create policy "anyone can place an order" on public.orders for insert to anon, authenticated
  with check (status = 'New' and admin_note is null and consent = true and rent_start is null and paid_until is null
              and run_id is null and (loc_source is null or loc_source = 'customer'));

-- prices on an order can only be changed by the founder (the team can still change status, notes, dates, location)
create or replace function public.orders_price_guard() returns trigger language plpgsql set search_path = public as $$
begin
  -- website and dashboard logins only (the Supabase SQL editor is not limited)
  if current_user in ('anon', 'authenticated') and not public.is_founder()
     and (new.monthly_rent, new.deposit, new.due_on_delivery, new.items) is distinct from (old.monthly_rent, old.deposit, old.due_on_delivery, old.items) then
    raise exception 'Only the founder can change the items or prices on an order';
  end if;
  return new;
end $$;
drop trigger if exists orders_price_guard on public.orders;
create trigger orders_price_guard before update on public.orders for each row execute function public.orders_price_guard();

-- ---------- Founder discounts: a signed-off final rent per order ----------
create table if not exists public.order_discounts (
  order_id uuid primary key references public.orders(id) on delete cascade,
  original_rent integer not null,
  final_rent integer not null check (final_rent > 0),
  final_deposit integer not null check (final_deposit >= 0),
  note text check (note is null or char_length(note) <= 300),
  approved_by text not null,
  approved_at timestamptz not null default now(),
  check (final_rent <= original_rent)
);
alter table public.order_discounts enable row level security;
drop policy if exists "team sees discounts" on public.order_discounts;
create policy "team sees discounts" on public.order_discounts for select to authenticated using (public.is_admin());
drop policy if exists "founder adds discounts" on public.order_discounts;
create policy "founder adds discounts" on public.order_discounts for insert to authenticated with check (public.is_founder());
drop policy if exists "founder changes discounts" on public.order_discounts;
create policy "founder changes discounts" on public.order_discounts for update to authenticated using (public.is_founder()) with check (public.is_founder());
drop policy if exists "founder removes discounts" on public.order_discounts;
create policy "founder removes discounts" on public.order_discounts for delete to authenticated using (public.is_founder());
-- the original rent, who signed off and when are always filled in by the database, never by the browser
create or replace function public.discount_stamp() returns trigger language plpgsql security definer set search_path = public as $$
begin
  select monthly_rent into new.original_rent from public.orders where id = new.order_id;
  if new.original_rent is null then raise exception 'Order not found'; end if;
  if new.final_rent > new.original_rent then raise exception 'A discount cannot raise the rent'; end if;
  new.approved_by := lower(coalesce(auth.jwt() ->> 'email', 'unknown'));
  new.approved_at := now();
  return new;
end $$;
drop trigger if exists discount_stamp on public.order_discounts;
create trigger discount_stamp before insert or update on public.order_discounts for each row execute function public.discount_stamp();

-- ---------- Rent payments ----------
create table if not exists public.order_payments (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.orders(id) on delete cascade,
  created_at timestamptz not null default now(),
  paid_on date not null,
  amount integer not null check (amount > 0 and amount <= 1000000),
  months integer not null default 1 check (months between 0 and 24),
  kind text not null default 'rent' check (kind in ('rent', 'deposit', 'rent+deposit', 'other')),
  method text not null default 'UPI' check (method in ('UPI', 'Cash', 'Bank transfer', 'Card', 'Cheque', 'Other')),
  note text check (note is null or char_length(note) <= 300),
  recorded_by text
);
create index if not exists order_payments_order_idx on public.order_payments (order_id, paid_on desc);
alter table public.order_payments enable row level security;
drop policy if exists "team sees payments" on public.order_payments;
create policy "team sees payments" on public.order_payments for select to authenticated using (public.is_admin());
-- payments are added through record_payment() only; only the founder can delete one (delete_payment)

create or replace function public.record_payment(p_code text, p_amount integer, p_months integer default 1, p_kind text default 'rent',
  p_method text default 'UPI', p_note text default null, p_paid_on date default null)
returns json language plpgsql security definer set search_path = public as $$
declare o public.orders; d date := coalesce(p_paid_on, public.ist_today()); pu date;
begin
  if not public.is_admin() then raise exception 'Only the Rentilla team can record payments'; end if;
  select * into o from public.orders where code = p_code for update;
  if not found then raise exception 'Order not found'; end if;
  insert into public.order_payments (order_id, paid_on, amount, months, kind, method, note, recorded_by)
  values (o.id, d, p_amount, coalesce(p_months, 0), coalesce(p_kind, 'rent'), coalesce(p_method, 'UPI'),
          nullif(trim(p_note), ''), lower(auth.jwt() ->> 'email'));
  pu := o.paid_until;
  if coalesce(p_months, 0) > 0 then
    pu := (coalesce(o.paid_until, o.rent_start, d) + make_interval(months => p_months))::date;
    update public.orders set paid_until = pu, rent_start = coalesce(rent_start, d), updated_at = now() where id = o.id;
  end if;
  return json_build_object('ok', true, 'paid_until', pu);
end $$;
grant execute on function public.record_payment(text, integer, integer, text, text, text, date) to authenticated;

create or replace function public.delete_payment(p_id uuid) returns json language plpgsql security definer set search_path = public as $$
declare p public.order_payments;
begin
  if not public.is_founder() then raise exception 'Only the founder can delete a payment'; end if;
  delete from public.order_payments where id = p_id returning * into p;
  if not found then raise exception 'Payment not found'; end if;
  if p.months > 0 then
    update public.orders set paid_until = (paid_until - make_interval(months => p.months))::date, updated_at = now()
     where id = p.order_id and paid_until is not null;
  end if;
  return json_build_object('ok', true);
end $$;
grant execute on function public.delete_payment(uuid) to authenticated;

-- ---------- Complaints (with a 48-hour clock in the dashboard) ----------
create table if not exists public.order_complaints (
  id uuid primary key default gen_random_uuid(),
  order_id uuid not null references public.orders(id) on delete cascade,
  opened_at timestamptz not null default now(),
  opened_by text,
  note text not null check (char_length(note) between 2 and 500),
  resolved_at timestamptz, resolved_by text,
  resolution text check (resolution is null or char_length(resolution) <= 500)
);
create index if not exists order_complaints_open_idx on public.order_complaints (order_id) where resolved_at is null;
alter table public.order_complaints enable row level security;
drop policy if exists "team manages complaints" on public.order_complaints;
create policy "team manages complaints" on public.order_complaints for all to authenticated using (public.is_admin()) with check (public.is_admin());
create or replace function public.complaint_stamp() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if tg_op = 'INSERT' then
    new.opened_by := lower(auth.jwt() ->> 'email'); new.opened_at := now(); new.resolved_at := null; new.resolved_by := null;
  elsif new.resolved_at is not null and old.resolved_at is null then
    new.resolved_by := lower(auth.jwt() ->> 'email'); new.resolved_at := now();
  end if;
  return new;
end $$;
drop trigger if exists complaint_stamp on public.order_complaints;
create trigger complaint_stamp before insert or update on public.order_complaints for each row execute function public.complaint_stamp();

-- ---------- Delivery runs: one van trip, its secret driver link and the van's last location ----------
create table if not exists public.delivery_runs (
  id uuid primary key default gen_random_uuid(),
  token uuid not null unique default gen_random_uuid(),  -- secret in the driver's link
  created_at timestamptz not null default now(),
  created_by text,
  van text not null check (char_length(van) between 1 and 60),
  driver text check (driver is null or char_length(driver) <= 60),
  driver_phone text check (driver_phone is null or driver_phone ~ '^[6-9][0-9]{9}$'),
  started_at timestamptz, ended_at timestamptz,
  lat double precision, lng double precision, accuracy real, heading real, speed real, seen_at timestamptz,
  trail jsonb not null default '[]'::jsonb
);
alter table public.delivery_runs enable row level security;
drop policy if exists "team manages runs" on public.delivery_runs;
create policy "team manages runs" on public.delivery_runs for all to authenticated using (public.is_admin()) with check (public.is_admin());
create or replace function public.run_stamp() returns trigger language plpgsql security definer set search_path = public as $$
begin new.created_by := lower(auth.jwt() ->> 'email'); return new; end $$;
drop trigger if exists run_stamp on public.delivery_runs;
create trigger run_stamp before insert on public.delivery_runs for each row execute function public.run_stamp();
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'orders_run_id_fkey') then
    alter table public.orders add constraint orders_run_id_fkey foreign key (run_id) references public.delivery_runs(id) on delete set null;
  end if;
end $$;

-- the driver's phone sends its location here every few seconds (the link's secret token is the only key)
create or replace function public.van_ping(p_token uuid, p_lat double precision, p_lng double precision,
  p_acc real default null, p_heading real default null, p_speed real default null)
returns json language plpgsql security definer set search_path = public as $$
declare r public.delivery_runs;
begin
  if p_lat is null or p_lng is null or p_lat not between 6 and 38 or p_lng not between 68 and 98 then
    return json_build_object('ok', false, 'error', 'Location is outside India');
  end if;
  select * into r from public.delivery_runs where token = p_token and ended_at is null for update;
  if not found then return json_build_object('ok', false, 'error', 'This delivery run has ended or the link is wrong'); end if;
  if r.seen_at is not null and r.seen_at > now() - interval '4 seconds' then return json_build_object('ok', true, 'skipped', true); end if;
  update public.delivery_runs set lat = p_lat, lng = p_lng, accuracy = p_acc, heading = p_heading, speed = p_speed, seen_at = now(),
    started_at = coalesce(started_at, now()),
    trail = (case when jsonb_array_length(trail) >= 60 then trail - 0 else trail end)
            || jsonb_build_array(jsonb_build_array(round(p_lat::numeric, 5), round(p_lng::numeric, 5)))
  where id = r.id;
  return json_build_object('ok', true);
end $$;
grant execute on function public.van_ping(uuid, double precision, double precision, real, real, real) to anon, authenticated;

-- the driver's page: the van's stops (only while the run is open)
create or replace function public.van_run(p_token uuid) returns json language plpgsql stable security definer set search_path = public as $$
declare r public.delivery_runs;
begin
  select * into r from public.delivery_runs where token = p_token;
  if not found then return null; end if;
  return json_build_object('van', r.van, 'driver', r.driver, 'ended', r.ended_at is not null, 'started', r.started_at, 'seen', r.seen_at,
    'stops', case when r.ended_at is not null then '[]'::json else coalesce((
      select json_agg(json_build_object('code', o.code, 'name', o.name, 'phone', o.phone, 'address', o.address, 'pincode', o.pincode,
        'city', o.city, 'lat', o.lat, 'lng', o.lng, 'status', o.status,
        'items', (select string_agg((i ->> 'qty') || ' × ' || (i ->> 'name'), ', ') from jsonb_array_elements(o.items) i),
        'due', coalesce((select d.final_rent * 3 from public.order_discounts d where d.order_id = o.id), o.due_on_delivery))
        order by o.status = 'Delivered', o.pincode, o.code)
      from public.orders o where o.run_id = r.id), '[]'::json) end);
end $$;
grant execute on function public.van_run(uuid) to anon, authenticated;

create or replace function public.van_delivered(p_token uuid, p_code text) returns json language plpgsql security definer set search_path = public as $$
declare r public.delivery_runs; n integer;
begin
  select * into r from public.delivery_runs where token = p_token and ended_at is null;
  if not found then return json_build_object('ok', false, 'error', 'This delivery run has ended'); end if;
  update public.orders set status = 'Delivered', rent_start = coalesce(rent_start, public.ist_today()), updated_at = now()
   where code = p_code and run_id = r.id and status = 'Out for delivery';
  get diagnostics n = row_count;
  return json_build_object('ok', n = 1);
end $$;
grant execute on function public.van_delivered(uuid, text) to anon, authenticated;

create or replace function public.van_end(p_token uuid) returns json language plpgsql security definer set search_path = public as $$
begin
  update public.delivery_runs set ended_at = now() where token = p_token and ended_at is null;
  return json_build_object('ok', found);
end $$;
grant execute on function public.van_end(uuid) to anon, authenticated;

-- the customer's tracking page: their own order only, and the van only while it is bringing their order
create or replace function public.track_order(p_track uuid) returns json language plpgsql stable security definer set search_path = public as $$
declare o public.orders; r public.delivery_runs; van json; rent integer; dep integer; paying boolean; ap json;
begin
  select * into o from public.orders where track_id = p_track;
  if not found then return null; end if;
  -- rent autopay (src/autopay.sql): what the customer approved, and the approval link while it's waiting
  if to_regclass('public.autopay') is not null then
    select json_build_object('status', a.status, 'amount', a.amount, 'method', a.method, 'first', a.first_debit, 'last', a.last_debit,
             'next', (a.next_debit_at at time zone 'Asia/Kolkata')::date,
             'link', case when a.status = 'created' and a.link_expires_at > now() then a.link end,
             'link_until', case when a.status = 'created' then a.link_expires_at end)
      into ap from public.autopay a
     where a.order_id = o.id and a.status in ('created', 'authenticated', 'active', 'pending', 'halted', 'paused')
     order by a.created_at desc limit 1;
  end if;
  if o.run_id is not null and o.status = 'Out for delivery' then
    select * into r from public.delivery_runs where id = o.run_id and ended_at is null;
    if found and r.seen_at > now() - interval '20 minutes' then
      van := json_build_object('lat', r.lat, 'lng', r.lng, 'at', r.seen_at, 'speed', r.speed, 'heading', r.heading, 'van', r.van);
    end if;
  end if;
  select coalesce(d.final_rent, o.monthly_rent), coalesce(d.final_deposit, o.deposit) into rent, dep from (select 1) x left join public.order_discounts d on d.order_id = o.id;
  paying := o.status = 'Delivered';
  return json_build_object('code', o.code, 'status', o.status, 'placed', o.created_at, 'first_name', split_part(o.name, ' ', 1),
    'due_amount', case when paying then case when o.paid_until is null then rent + dep else rent end end,
    'upi', case when paying then (select value from public.site_settings where key = 'upi_id') end,
    'payee', case when paying then (select value from public.site_settings where key = 'upi_name') end,
    'pincode', o.pincode, 'city', o.city, 'delivery_date', o.delivery_date, 'rent', rent, 'rent_start', o.rent_start, 'paid_until', o.paid_until,
    'dest', case when o.lat is not null then json_build_array(o.lat, o.lng) end, 'van', van, 'van_assigned', o.run_id is not null, 'autopay', ap,
    'items', (select json_agg(json_build_object('n', i ->> 'name', 'q', (i ->> 'qty')::int)) from jsonb_array_elements(o.items) i));
end $$;
grant execute on function public.track_order(uuid) to anon, authenticated;

-- lost the link? order number + the mobile number used on the order gives it back
create or replace function public.find_track(p_code text, p_phone text) returns uuid language plpgsql security definer set search_path = public as $$
declare o public.orders; t uuid;
begin
  select * into o from public.orders where code = upper(trim(p_code)) and phone = right(regexp_replace(coalesce(p_phone, ''), '\D', '', 'g'), 10);
  if not found then return null; end if;
  t := o.track_id;
  if t is null then update public.orders set track_id = gen_random_uuid() where id = o.id returning track_id into t; end if;
  return t;
end $$;
grant execute on function public.find_track(text, text) to anon, authenticated;
"""

def _src(name):
    return open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", name), encoding="utf-8").read()

TRACK_CSS = """
.oh.sm{padding-bottom:22px}.oh.sm h1{font-size:clamp(28px,6vw,40px);margin:18px 0 6px}
.done2 .code,.trc .code{font:700 30px "Playfair Display",serif;color:var(--green);letter-spacing:.04em}
.steps3{list-style:none;margin:16px 0 4px;padding:0;display:grid;grid-template-columns:repeat(4,1fr);gap:6px;font-size:12.5px;font-weight:600;color:var(--mut);text-align:center}
.steps3 li span{display:block;height:6px;border-radius:3px;background:var(--line);margin-bottom:6px}.steps3 li.pass span{background:var(--green)}.steps3 li.cur span{background:#e9a324}
.steps3 li.pass,.steps3 li.cur{color:var(--ink)}#msg{font-size:16px;margin:12px 0 0}
.tmap{height:min(58vh,420px);border-radius:14px;overflow:hidden;background:#e8ece8;margin-top:10px}.tmap .leaflet-tile-pane{filter:saturate(.6)}
.mhead{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:baseline}.mhead b{font-size:17px}
.kv{display:flex;justify-content:space-between;gap:14px;padding:8px 0;border-bottom:1px dashed var(--line);font-size:15px}.kv span{color:var(--mut)}.kv b{text-align:right}
.help{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.help b{margin-right:auto}
.share{text-align:center}.shst{display:flex;gap:10px;align-items:center;justify-content:center;font-size:18px}.dot2{width:14px;height:14px;border-radius:50%;background:#9aa39c}
.dot2.on{background:#1e8e3e;box-shadow:0 0 0 0 #1e8e3e88;animation:pulse2 2s infinite}@keyframes pulse2{70%{box-shadow:0 0 0 12px #1e8e3e00}100%{box-shadow:0 0 0 0 #1e8e3e00}}
@media(prefers-reduced-motion:reduce){.dot2.on{animation:none}}.btn.big{min-height:58px;font-size:18px;width:100%;margin:10px 0}
.stop{background:#fff;border:1px solid var(--line);border-left:5px solid #1a73e8;border-radius:14px;padding:12px 14px;margin-bottom:10px}.stop.done{border-left-color:var(--green);opacity:.8}
.stop h3{margin:0;font:700 18px Inter}.stop h3 small{font:500 12px Inter;color:var(--mut)}.stop p{margin:4px 0;font-size:14.5px}.stop .due{font-weight:700;color:#5c4100}.stop .ok{color:var(--green);font-weight:700}
.stop .acts{display:flex;gap:8px;flex-wrap:wrap;margin-top:8px}.stop .btn{min-height:44px;font-size:15px}
.bad{background:#fff4d6;border:1px solid #e9a32466;border-radius:14px;padding:16px;font-size:16px;margin:16px 0}
.pay .qr{width:210px;max-width:70%;margin:14px auto 4px;background:#fff;border:1px solid var(--line);border-radius:12px;padding:6px}.pay .qr svg{display:block;width:100%;height:auto}
.pay .hint{text-align:center}.pay #paidWa{display:flex;width:100%;white-space:normal;text-align:center;justify-content:center;height:auto;min-height:48px;padding:10px 14px;line-height:1.3}.pay .upiid{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font-size:15px}.pay .upiid .btn{min-height:36px;font-size:13px;padding:0 12px}
.locbox{display:grid;gap:8px}.locbox .btn{justify-self:start;min-height:44px}.pinmap{height:300px;border-radius:14px;overflow:hidden;position:relative;background:#e8ece8}
.pinmap .leaflet-tile-pane{filter:saturate(.6)}.cross{position:absolute;left:50%;top:50%;z-index:500;pointer-events:none;transform:translate(-50%,-100%)}
.tvan svg,.thome svg,.cross svg{filter:drop-shadow(0 2px 2px #0006)}
.apb{border-left:5px solid var(--green)}.apb h2{margin-top:0}.apb p{font-size:16px}.apb .lnk{display:inline-block;margin-top:4px;color:var(--green);font-weight:600}.apb .hint{color:var(--mut);font-size:14px;margin:6px 0}
"""

def _logo(pre):
    return f'<a class="logo" href="{pre}"><img src="{pre}img/logo-96.webp" alt="" width="46" height="46"><span><b>RENTILLA</b><small>RENT FURNITURE &amp; APPLIANCES</small></span></a>'

def track_page(CONFIG, css):
    C = CONFIG; pre = "../"; ph1 = C["phones"][0]
    cfg = {"url": C.get("supabase_url", ""), "key": C.get("supabase_anon_key", ""), "wa": C["whatsapp"]}
    js = _src("track.js").replace("__CFG__", json.dumps(cfg))
    wa = f"https://wa.me/{C['whatsapp']}?text=" + "Hi%20Rentilla%2C%20I%27d%20like%20an%20update%20on%20my%20order."
    return head("Track your order | Rentilla", "See where your Rentilla order is, and the delivery van live on a map.", pre, css, ORDER_CSS + TRACK_CSS, noindex=True) + f"""
<header class="oh sm">{_logo(pre)}<h1>Track your <em>order</em></h1><p>Order status, and the van live on a map while it’s on the way.</p></header>
<main class="box"><section id="find" class="card2" hidden><h2>Find your order</h2>
<form id="ff" class="fm" novalidate><label>Order number<input id="fc" placeholder="RNT-AB12CD" autocapitalize="characters" autocomplete="off" required></label>
<label>Mobile number used for the order<input id="fp" type="tel" inputmode="tel" autocomplete="tel" placeholder="10-digit mobile" required></label>
<div class="err" id="ferr" role="alert"></div><button class="btn amber" type="submit">Show my order</button></form></section>
<section id="tr" hidden><div class="card2 trc"><p class="mut" id="hi" style="margin:0"></p><div class="code" id="tc"></div><ol class="steps3" id="steps" aria-label="Order progress"></ol><p id="msg" role="status"></p></div>
<div class="card2" id="mapc" hidden><div class="mhead"><b id="vanTxt"></b><span class="mut" id="seenTxt"></span></div><div id="tmap" class="tmap" role="region" aria-label="Map of the delivery van and your address"></div></div>
<div class="card2 apb" id="apbox" hidden aria-live="polite"></div>
<div class="card2 pay" id="pay" hidden><h2>Pay your <em style="color:var(--green)">rent</em></h2><p id="payTxt" style="font-size:17px;font-weight:600;margin:6px 0 12px"></p><div id="payUpi"></div>
<a class="btn line" id="paidWa" href="#" target="_blank" rel="noopener">Paid? Send us the screenshot on WhatsApp</a></div>
<div class="card2" id="info"></div></section>
<div class="card2 help"><b>Your details, documents and autopay</b><a class="btn line" href="{pre}profile/">Open my profile</a></div>
<div class="card2 help"><b>Questions about your order?</b><a class="btn" href="{wa}">WhatsApp us</a><a class="btn line" href="tel:+91{ph1}">Call {ph1}</a></div></main>
<script src="{pre}config.js"></script><script>{js}</script><script>{TRACK_JS}</script></body></html>"""

def driver_page(CONFIG, css):
    C = CONFIG; pre = "../"
    cfg = {"url": C.get("supabase_url", ""), "key": C.get("supabase_anon_key", "")}
    js = _src("driver.js").replace("__CFG__", json.dumps(cfg))
    return head("Delivery run | Rentilla", "Rentilla delivery driver page", pre, css, ORDER_CSS + TRACK_CSS, noindex=True) + f"""
<header class="oh sm">{_logo(pre)}<h1>Delivery <em>run</em></h1><p id="vanName"></p></header>
<main class="box"><div class="bad" id="bad" role="alert" hidden></div>
<section id="dv" hidden><div class="card2 share"><div class="shst"><span class="dot2" id="sdot" aria-hidden="true"></span><b id="sTxt">Location sharing is off</b></div>
<p class="hint" id="sSub" role="status">Customers on this run see the van on a map while sharing is on.</p>
<button class="btn amber big" id="sBtn" type="button">Start sharing location</button>
<p class="hint" style="margin:0">Keep this page open while you drive: the screen stays on by itself. Put the phone on charge. If you switch to another app, sharing pauses until you come back.</p></div>
<h2 style="font-size:24px">Stops</h2><div id="stops"></div><button class="btn line" id="endBtn" type="button" style="width:100%;min-height:52px;margin:10px 0 40px">End delivery run</button></section></main>
<script src="{pre}config.js"></script><script>{js}</script></body></html>"""


# Payment reminder emails (src/reminders.sql): sent by the database itself (pg_cron + pg_net) through Resend,
# from sales@rentilla.in, 3 days before and on the due date. Off until the founder switches them on.
def reminders_sql(CONFIG):
    return _src("reminders.sql").replace("__PHONE__", CONFIG["phones"][0])

# Rent autopay through Razorpay (src/autopay.sql + supabase/functions/razorpay-*): mandates, debits, receipts and notices.
def autopay_sql(CONFIG):
    return _src("autopay.sql").replace("__PHONE__", CONFIG["phones"][0])

# Customer profile page (src/account.sql + account.py): mobile + WhatsApp-code login, details, documents, deposit/discount requests.
def account_sql(CONFIG):
    return _src("account.sql").replace("__PHONE__", CONFIG["phones"][0])
