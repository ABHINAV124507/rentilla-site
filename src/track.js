{
/* Customer tracking page: /track/?t=<tracking id>. Shows the order status and, while the order is on the van,
   the van live on a map (location from the driver's phone, refreshed every 15 seconds). */
const RC=window.RENTILLA_CONFIG||{};
const CFG=Object.assign(__CFG__, RC.supabaseUrl&&RC.supabaseAnonKey?{url:RC.supabaseUrl,key:RC.supabaseAnonKey}:{});
const $=id=>document.getElementById(id),fmt=n=>"₹"+Math.round(n||0).toLocaleString("en-IN");
const live=!!(CFG.url&&CFG.key),qs=new URLSearchParams(location.search);let T=(qs.get("t")||"").trim();
const dstr=s=>s?new Date(String(s).slice(0,10)+"T00:00:00+05:30").toLocaleDateString("en-IN",{day:"numeric",month:"long",timeZone:"Asia/Kolkata"}):"";
const rpc=(fn,body)=>fetch(CFG.url.replace(/\/$/,"")+"/rest/v1/rpc/"+fn,{method:"POST",headers:{apikey:CFG.key,"Content-Type":"application/json"},body:JSON.stringify(body)})
 .then(async r=>{const j=await r.json().catch(()=>null);if(!r.ok)throw new Error((j&&j.message)||"Error "+r.status);return j});
const STEPS=["Order placed","Confirmed","Out for delivery","Delivered"];
const stepOf=s=>s==="New"?0:["KYC pending","KYC verified","Order in process"].includes(s)?1:s==="Out for delivery"?2:s==="Delivered"||s==="Returned"?3:-1;
let data=null,timer=null,tick=null,map=null,vanM=null,homeM=null,mapP=null,fitted=false;
function demo(){if(T==="demo-autopay")return{code:"RNT-DEMO2",status:"Delivered",first_name:"Priya",pincode:"110017",city:"New Delhi",rent:2300,due_amount:2300,
  paid_until:new Date(Date.now()+198e5+12*864e5).toISOString().slice(0,10),rent_start:"2026-10-12",upi:"rentilla@okicici",payee:"Rentilla",items:[{n:"Double Bed",q:1},{n:"Washing Machine",q:1}],
  autopay:{status:"active",amount:2300,method:"upi",first:"2026-11-12",last:"2028-10-12",next:new Date(Date.now()+198e5+12*864e5).toISOString().slice(0,10)}};
 if(T==="demo-pay")return{code:"RNT-DEMO2",status:"Delivered",first_name:"Priya",pincode:"110017",city:"New Delhi",rent:2300,due_amount:2300,
  paid_until:new Date(Date.now()+198e5+3*864e5).toISOString().slice(0,10),rent_start:"2026-10-12",upi:"rentilla@okicici",payee:"Rentilla",items:[{n:"Double Bed",q:1},{n:"Washing Machine",q:1}]};
 const n=Date.now()/1e3,k=(Math.sin(n/40)+1)/2;
 return{code:"RNT-DEMO6",status:"Out for delivery",first_name:"Meera",pincode:"122002",city:"Gurugram",rent:1500,placed:new Date(Date.now()-864e5).toISOString(),
  dest:[28.4876,77.0933],van:{lat:28.4592+k*.022,lng:77.0266+k*.055,at:new Date(Date.now()-8e3).toISOString(),van:"Van 1"},van_assigned:true,
  items:[{n:"Queen Bed",q:1},{n:"Dining Set",q:1}]}}
function showFind(msg){$("find").hidden=false;$("tr").hidden=true;$("ferr").textContent=msg||""}
async function get(){if(document.visibilityState==="hidden")return;
 if(live&&!/^demo/.test(T)&&!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(T)){showFind("That tracking link looks incomplete. Enter your order number and mobile number instead.");return}
 try{const d=!live||/^demo/.test(T)?demo():await rpc("track_order",{p_track:T});
  if(!d){showFind("We couldn’t find that tracking link. Enter your order number and mobile number instead.");stop();return}
  data=d;draw()}
 catch(e){$("msg").textContent=/track_order|schema cache|function/i.test(e.message)?"Live tracking isn’t switched on yet. Please WhatsApp us for an update.":"Couldn’t refresh just now. We’ll keep trying.";$("tr").hidden=false}}
function stop(){clearInterval(timer);timer=null}
function draw(){const d=data,s=stepOf(d.status);$("find").hidden=true;$("tr").hidden=false;
 $("hi").textContent=d.first_name?"Hi "+d.first_name+", your order":"Your order";$("tc").textContent=d.code;
 $("steps").innerHTML=STEPS.map((t,i)=>'<li class="'+(s<0?"":i<s?"pass":i===s?"cur":"")+'"'+(i===s?' aria-current="step"':'')+'><span></span>'+t+'</li>').join("");
 const v=d.van,out=d.status==="Out for delivery";
 $("msg").textContent=d.status==="Cancelled"?"This order was cancelled. If that’s unexpected, please WhatsApp us.":
  d.status==="New"?"We’ve got your order. Our team will call you shortly to confirm delivery and KYC.":
  d.status==="KYC pending"?"We’re waiting for your ID and address proof. You can send them to us on WhatsApp.":
  s===1?"Your order is confirmed and being prepared for delivery.":
  out?(v?"Your van is on its way. The map updates every few seconds.":"Your order is on the van. You’ll see it on the map as soon as the driver starts sharing the location."):
  d.status==="Returned"?"Your rental has ended. Thank you for renting with Rentilla!":"Delivered and installed. Enjoy your new things!";
 const its=(d.items||[]).map(i=>i.q+" × "+i.n).join(", ");
 $("info").innerHTML="";const add=(k,val)=>{if(!val)return;const r=document.createElement("div");r.className="kv";const a=document.createElement("span");a.textContent=k;const b=document.createElement("b");b.textContent=val;r.append(a,b);$("info").append(r)};
 add("Items",its);add("Monthly rent",d.rent?fmt(d.rent)+" a month":"");add("Delivery area",[d.city,d.pincode].filter(Boolean).join(" "));
 if(d.status==="Delivered"){add("Rent started",dstr(d.rent_start));add("Rent paid until",d.paid_until?dstr(d.paid_until):"Pay after installation, as agreed")}
 $("mapc").hidden=!(out&&(v||d.dest));if(!$("mapc").hidden)drawMap();payBox(d,apBox(d));
 clearInterval(timer);if(!["Delivered","Cancelled","Returned"].includes(d.status))timer=setInterval(get,out?15000:60000)}
/* pay rent: UPI app button, QR code for paying from another phone, UPI ID, and a WhatsApp for the screenshot */
let qrP=null,jumped=false;
const loadQr=()=>qrP||(qrP=new Promise((ok,no)=>{const s=document.createElement("script");s.src="../vendor/qrcode.js";s.onload=ok;s.onerror=()=>{qrP=null;no()};document.head.append(s)}));
/* rent autopay (Razorpay): the approval link while it waits, "autopay is on" once approved, or why it stopped.
   Returns true when the pay-by-UPI box should stay hidden (autopay will collect, or Razorpay is retrying). */
const APV={upi:"UPI AutoPay",card:"your card",emandate:"your bank account",nach:"your bank account"};
function apBox(d){const box=$("apbox"),A=d.autopay;box.hidden=true;box.textContent="";if(!A||d.status!=="Delivered")return false;
 const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
 const dl=d.paid_until?Math.round((new Date(d.paid_until+"T00:00:00+05:30")-new Date(new Date(Date.now()+198e5).toISOString().slice(0,10)+"T00:00:00+05:30"))/864e5):null;
 const via=APV[A.method]||"autopay",next=A.next||d.paid_until;let hide=false,h,p,go=null;
 if(A.status==="created"&&/^https:\/\//.test(A.link||"")){h="Set up autopay";go=A.link;
  p="Approve "+fmt(A.amount)+" a month once, and your rent is paid automatically from "+dstr(A.first)+". Your bank or UPI app tells you at least 24 hours before every debit, and you can cancel any time."}
 else if(A.status==="authenticated"||A.status==="active"){if(dl!==null&&dl<-4)return false;hide=true;h="Autopay is on";
  p=fmt(A.amount)+" will be debited automatically"+(next?" on "+dstr(next):"")+" through "+via+". No need to pay by hand: your bank or UPI app will notify you at least 24 hours before."}
 else if(A.status==="pending"){hide=true;h="Your last auto-debit didn’t go through";
  p="We’ll try again automatically over the next 3 days. Please keep "+fmt(A.amount)+" in your account. To avoid paying twice, please don’t pay separately while we retry."}
 else if(A.status==="halted"){h="Autopay has stopped";p="We couldn’t collect your rent automatically after several tries. Please pay below, then WhatsApp us to restart autopay."}
 else if(A.status==="paused"){h="Autopay is paused";p="Autopay is paused in your UPI app. Please pay below, or resume it in your UPI app."}
 else return false;
 box.append(el("h2","",h),el("p","",p));
 if(go){const a=el("a","btn amber big","Set up autopay");a.href=go;a.rel="noopener";box.append(a);
  if(A.link_until)box.append(el("p","hint","This link works until "+new Date(A.link_until).toLocaleString("en-IN",{day:"numeric",month:"long",hour:"numeric",minute:"2-digit",timeZone:"Asia/Kolkata"})+"."))}
 if(hide&&A.status!=="pending")box.append(el("p","hint","To skip a month or stop autopay, use the Autopay or Mandates section of your UPI app or your bank, or WhatsApp us."));
 const rz=el("div","rzpl"),ri=new Image(113,45);ri.className="rzp";ri.src="../img/razorpay/badge-light.png";ri.alt="Payments powered by Razorpay";ri.decoding="async";
 rz.append(ri,el("p","rzpt",go?"The link opens Razorpay’s secure page. Rentilla never sees your UPI PIN, card or bank details.":"Autopay runs through Razorpay, an RBI-authorised payment aggregator."));box.append(rz);
 const l=el("a","lnk","How autopay works");l.href="../autopay/";box.append(l);box.hidden=false;return hide}
function payBox(d,auto){const box=$("pay");if(d.status!=="Delivered"||!d.due_amount||auto){box.hidden=true;return}box.hidden=false;
 const amt=+d.due_amount,first=!d.paid_until,dl=d.paid_until?Math.round((new Date(d.paid_until+"T00:00:00+05:30")-new Date(new Date(Date.now()+198e5).toISOString().slice(0,10)+"T00:00:00+05:30"))/864e5):null;
 $("payTxt").textContent=first?"First payment (first month’s rent + deposit): "+fmt(amt):
  fmt(amt)+(dl<0?" was due on "+dstr(d.paid_until):dl===0?" is due today":" is due on "+dstr(d.paid_until))+".";
 const u=$("payUpi");u.innerHTML="";
 if(d.upi&&/^[a-z0-9._-]+@[a-z0-9.-]+$/i.test(d.upi)){const link="upi://pay?pa="+d.upi+"&pn="+encodeURIComponent(d.payee||"Rentilla")+"&am="+amt.toFixed(2)+"&cu=INR&tn="+encodeURIComponent("Rent "+d.code);
  const a=document.createElement("a");a.className="btn amber big";a.href=link;a.textContent="Pay "+fmt(amt)+" with a UPI app";
  const q=document.createElement("div");q.className="qr";q.setAttribute("role","img");q.setAttribute("aria-label","QR code to pay "+fmt(amt)+" by UPI");
  const h=document.createElement("p");h.className="hint";h.textContent="On a computer? Scan this with your phone’s UPI app.";
  const id=document.createElement("p");id.className="upiid";id.append("UPI ID: ");const b=document.createElement("b");b.textContent=d.upi;id.append(b);
  const c=document.createElement("button");c.type="button";c.className="btn line";c.textContent="Copy";c.addEventListener("click",()=>{navigator.clipboard&&navigator.clipboard.writeText(d.upi).then(()=>{c.textContent="Copied"})});id.append(" ",c);
  u.append(a,q,h,id);loadQr().then(()=>{const r=qrcode(0,"M");r.addData(link);r.make();q.innerHTML=r.createSvgTag({cellSize:5,margin:2,scalable:true})}).catch(()=>{q.remove();h.remove()})}
 else{const p=document.createElement("p");p.textContent="WhatsApp us for the payment details.";u.append(p)}
 $("paidWa").href="https://wa.me/"+CFG.wa+"?text="+encodeURIComponent("Hi Rentilla, I’ve paid "+fmt(amt)+" rent for order "+d.code+". Here is the screenshot:");
 if(location.hash==="#pay"&&!jumped){jumped=true;setTimeout(()=>box.scrollIntoView({behavior:"smooth",block:"start"}),150)}}
function loadMap(){return mapP||(mapP=new Promise((ok,no)=>{const l=document.createElement("link");l.rel="stylesheet";l.href="../vendor/leaflet/leaflet.css";document.head.append(l);
 const s=document.createElement("script");s.src="../vendor/leaflet/leaflet.js";s.onload=ok;s.onerror=()=>{mapP=null;no()};document.head.append(s)}))}
const vanIcon=()=>L.divIcon({className:"tvan",iconSize:[42,42],iconAnchor:[21,21],html:'<svg width="42" height="42" viewBox="0 0 36 36" aria-hidden="true"><circle cx="18" cy="18" r="16" fill="#0d2518" stroke="#fff" stroke-width="2.5"/><path d="M8.5 12.5h11.5v9.5H8.5zM20 15.5h4.3l3.2 3.4v3.1H20z" fill="#fff"/><circle cx="12.5" cy="23.2" r="2.1" fill="#7fd6a0"/><circle cx="23.6" cy="23.2" r="2.1" fill="#7fd6a0"/></svg>'});
const homeIcon=()=>L.divIcon({className:"thome",iconSize:[30,40],iconAnchor:[15,39],html:'<svg width="30" height="40" viewBox="0 0 30 40" aria-hidden="true"><path d="M15 38.5S27.5 24.6 27.5 14.2A12.5 12.5 0 0 0 2.5 14.2C2.5 24.6 15 38.5 15 38.5Z" fill="#e9a324" stroke="#fff" stroke-width="2"/><path d="M9.5 15.5 15 10.5l5.5 5V21h-11z" fill="#fff"/></svg>'});
async function drawMap(){try{await loadMap()}catch(e){$("seenTxt").textContent="The map couldn’t load.";return}const d=data;
 if(!map){map=L.map("tmap",{scrollWheelZoom:false}).setView([28.61,77.21],11);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'}).addTo(map)}
 if(d.dest){if(!homeM)homeM=L.marker(d.dest,{icon:homeIcon(),keyboard:false}).addTo(map).bindTooltip("Your delivery address")}
 if(d.van){const p=[d.van.lat,d.van.lng];if(!vanM)vanM=L.marker(p,{icon:vanIcon(),keyboard:false,zIndexOffset:1000}).addTo(map).bindTooltip(d.van.van||"Rentilla van");else vanM.setLatLng(p)}
 else if(vanM){vanM.remove();vanM=null}
 $("vanTxt").textContent=d.van?(d.van.van||"Your van")+" is on the way":"Waiting for the van’s location";
 const pts=[d.van&&[d.van.lat,d.van.lng],d.dest].filter(Boolean);
 if(!fitted&&pts.length){if(pts.length>1)map.fitBounds(pts,{padding:[40,40],maxZoom:15});else map.setView(pts[0],14);fitted=true}
 setTimeout(()=>map.invalidateSize(),50);seen()}
function seen(){clearInterval(tick);const f=()=>{if(!data||!data.van){$("seenTxt").textContent="";return}const s=Math.round((Date.now()-new Date(data.van.at))/1e3);
 $("seenTxt").textContent="updated "+(s<60?s+" s":Math.round(s/60)+" min")+" ago"};f();tick=setInterval(f,1000)}
$("ff").addEventListener("submit",async e=>{e.preventDefault();const c=$("fc").value.trim().toUpperCase(),p=$("fp").value.replace(/\D/g,"").slice(-10);
 if(!/^RNT-[A-Z0-9]{6}$/.test(c)){$("ferr").textContent="Your order number looks like RNT-AB12CD.";return}
 if(!/^[6-9]\d{9}$/.test(p)){$("ferr").textContent="Enter the 10-digit mobile number you used for the order.";return}
 if(!live){T="demo";history.replaceState(null,"","?t=demo");get();return}
 try{const t=await rpc("find_track",{p_code:c,p_phone:p});if(!t){$("ferr").textContent="No order matches that number and mobile. Please check them, or WhatsApp us.";return}
  T=t;history.replaceState(null,"","?t="+encodeURIComponent(t));try{localStorage.setItem("rentilla-track",t)}catch(x){}get()}
 catch(x){$("ferr").textContent="Tracking isn’t available right now. Please WhatsApp us."}});
document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="visible"&&T)get()});
if(!T){try{T=localStorage.getItem("rentilla-track")||""}catch(e){}if(T)history.replaceState(null,"","?t="+encodeURIComponent(T))}
if(T)get();else showFind("");
}
