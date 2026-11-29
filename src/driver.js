{
/* Driver page: /driver/?run=<secret>. The phone's GPS is sent every ~10 seconds while sharing is on, so the team's map
   and the customers on this run can see the van. The screen is kept awake; sharing pauses if the page is closed. */
const RC=window.RENTILLA_CONFIG||{};
const CFG=Object.assign(__CFG__, RC.supabaseUrl&&RC.supabaseAnonKey?{url:RC.supabaseUrl,key:RC.supabaseAnonKey}:{});
const $=id=>document.getElementById(id),fmt=n=>"₹"+Math.round(n||0).toLocaleString("en-IN");
const live=!!(CFG.url&&CFG.key),T=(new URLSearchParams(location.search).get("run")||"").trim();
const rpc=(fn,body)=>fetch(CFG.url.replace(/\/$/,"")+"/rest/v1/rpc/"+fn,{method:"POST",headers:{apikey:CFG.key,"Content-Type":"application/json"},body:JSON.stringify(body)})
 .then(async r=>{const j=await r.json().catch(()=>null);if(!r.ok)throw new Error((j&&j.message)||"Error "+r.status);return j});
let run=null,watch=null,last=0,lastPos=null,lastSent=null,wl=null,beat=null,armed="";
const DEMO={van:"Van 1",driver:"Ramesh",ended:false,stops:[{code:"RNT-DEMO6",name:"Meera Joshi",phone:"9876543206",address:"Tower 3, DLF Phase 2",pincode:"122002",city:"Gurugram",lat:28.4876,lng:77.0933,status:"Out for delivery",items:"1 × Queen Bed, 1 × Dining Set",due:4500}]};
function fail(t){$("bad").hidden=false;$("bad").textContent=t;$("dv").hidden=true}
async function load(){if(!T&&live){fail("This link is incomplete. Ask the Rentilla team to send the driver link again.");return}
 try{run=!live?DEMO:await rpc("van_run",{p_token:T})}catch(e){fail(/van_run|schema cache|function/i.test(e.message)?"Van tracking isn’t switched on yet. Ask the Rentilla team.":"No internet connection. Pull down to try again.");return}
 if(!run){fail("This link is not valid. Ask the Rentilla team to send the driver link again.");return}
 if(run.ended){stopShare();fail("This delivery run has ended. Thank you!");return}
 $("dv").hidden=false;$("bad").hidden=true;$("vanName").textContent=run.van+(run.driver?" · "+run.driver:"");draw()}
function draw(){const s=run.stops||[];
 $("stops").innerHTML=s.length?"":'<p class="hint">No stops on this run.</p>';
 s.forEach(o=>{const el=document.createElement("article");el.className="stop"+(o.status==="Delivered"?" done":"");
  const h=document.createElement("h3");h.textContent=o.name+" ";const c=document.createElement("small");c.textContent=o.code;h.append(c);
  const p=(t,cl)=>{const x=document.createElement("p");x.textContent=t;if(cl)x.className=cl;return x};
  el.append(h,p(o.items||""),p(o.address+", "+(o.city||"")+" "+o.pincode));
  if(o.status==="Delivered")el.append(p("✓ Delivered","ok"));else el.append(p("Collect "+fmt(o.due)+" after installation (first month’s rent + deposit)","due"));
  const a=document.createElement("div");a.className="acts";
  const link=(t,href,cl)=>{const x=document.createElement("a");x.className="btn "+(cl||"line");x.textContent=t;x.href=href;if(/^https/.test(href)){x.target="_blank";x.rel="noopener"}a.append(x)};
  link("Call","tel:+91"+o.phone);
  link("Navigate",o.lat!=null?"https://www.google.com/maps/dir/?api=1&destination="+o.lat+","+o.lng:"https://www.google.com/maps/dir/?api=1&destination="+encodeURIComponent(o.address+", "+(o.city||"")+" "+o.pincode));
  if(o.status!=="Delivered"){const b=document.createElement("button");b.type="button";b.className="btn";b.dataset.del=o.code;b.textContent=armed===o.code?"Tap again to confirm":"Mark delivered";a.append(b)}
  el.append(a);$("stops").append(el)})}
function ui(on,msg){$("sBtn").textContent=on?"Stop sharing":"Start sharing location";$("sBtn").classList.toggle("line",on);$("sBtn").classList.toggle("amber",!on);
 $("sdot").classList.toggle("on",on);$("sTxt").textContent=on?"Sharing the van’s location":"Location sharing is off";if(msg!==undefined)$("sSub").textContent=msg}
let pend=null;
async function send(force){if(!lastPos)return;const now=Date.now();if(!force&&now-last<9000){clearTimeout(pend);pend=setTimeout(()=>send(true),9000-(now-last));return}clearTimeout(pend);last=now;const c=lastPos;
 if(!live){lastSent=now;ui(true,"Demo: location sent "+new Date().toLocaleTimeString("en-IN")+" · accurate to "+Math.round(c.accuracy||0)+" m");return}
 try{const r=await rpc("van_ping",{p_token:T,p_lat:c.latitude,p_lng:c.longitude,p_acc:c.accuracy,p_heading:Number.isFinite(c.heading)?c.heading:null,p_speed:Number.isFinite(c.speed)?c.speed:null});
  if(r&&r.ok===false){if(/ended|link/i.test(r.error||"")){stopShare();fail("This delivery run has ended. Thank you!")}else ui(true,r.error);return}
  lastSent=now;ui(true,"Last sent "+new Date().toLocaleTimeString("en-IN",{hour:"numeric",minute:"2-digit",second:"2-digit"})+" · accurate to "+Math.round(c.accuracy||0)+" m")}
 catch(e){ui(true,"No internet right now: will keep trying.")}}
async function keepAwake(){try{if("wakeLock" in navigator&&document.visibilityState==="visible"){wl=await navigator.wakeLock.request("screen")}}catch(e){}}
function startShare(){if(!("geolocation" in navigator)){ui(false,"This phone’s browser can’t share location. Try Chrome.");return}
 ui(true,"Finding the van’s location…");
 watch=navigator.geolocation.watchPosition(p=>{lastPos=p.coords;send(false)},
  e=>{if(e.code===1){stopShare();ui(false,"Location permission is blocked. Allow location for this site in the browser settings, then tap Start again.")}else ui(true,"Waiting for GPS… go outside or near a window if it takes long.")},
  {enableHighAccuracy:true,maximumAge:5000,timeout:30000});
 clearInterval(beat);beat=setInterval(()=>send(true),25000);keepAwake();try{localStorage.setItem("rentilla-driver-"+T,"on")}catch(e){}}
function stopShare(){if(watch!==null)navigator.geolocation.clearWatch(watch);watch=null;clearInterval(beat);if(wl){wl.release().catch(()=>{});wl=null}
 try{localStorage.removeItem("rentilla-driver-"+T)}catch(e){}ui(false,"Customers on this run see the van on a map while sharing is on.")}
document.addEventListener("visibilitychange",()=>{if(document.visibilityState==="visible"&&watch!==null){keepAwake();send(true)}});
$("sBtn").addEventListener("click",()=>watch===null?startShare():stopShare());
document.addEventListener("click",async e=>{const b=e.target.closest("[data-del]");if(!b)return;const c=b.dataset.del;
 if(armed!==c){armed=c;draw();return}armed="";
 try{const r=live?await rpc("van_delivered",{p_token:T,p_code:c}):{ok:true};if(r&&r.ok){const o=run.stops.find(x=>x.code===c);if(o)o.status="Delivered";draw()}else alert("Couldn’t mark it delivered. Call the office.")}
 catch(x){alert("No internet right now. Try again in a moment.")}});
$("endBtn").addEventListener("click",async()=>{if(armed!=="END"){armed="END";$("endBtn").textContent="Tap again to end the run";return}armed="";
 try{if(live)await rpc("van_end",{p_token:T});stopShare();fail("Delivery run ended. Thank you!")}catch(x){alert("No internet right now. Try again in a moment.")}});
load().then(()=>{try{if(run&&!run.ended&&localStorage.getItem("rentilla-driver-"+T)==="on")startShare()}catch(e){}});
setInterval(()=>{if(document.visibilityState==="visible"&&run&&!run.ended&&live)rpc("van_run",{p_token:T}).then(r=>{if(r&&!r.ended){run=r;draw()}else if(r&&r.ended){stopShare();fail("This delivery run has ended. Thank you!")}}).catch(()=>{})},60000);
}
