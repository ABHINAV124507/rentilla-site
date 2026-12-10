{
const RC=window.RENTILLA_CONFIG||{};
const CFG=Object.assign(__CFG__, RC.supabaseUrl&&RC.supabaseAnonKey?{url:RC.supabaseUrl,key:RC.supabaseAnonKey}:{}), ST=__ST__;
const $=id=>document.getElementById(id),fmt=n=>"₹"+Math.round(n||0).toLocaleString("en-IN");
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";");
const live=!!(CFG.url&&CFG.key&&window.supabase);const sb=live?window.supabase.createClient(CFG.url,CFG.key):null;
let orders=[],filt="All",seen=new Set(),timer=null;
const NEAR=__NEAR__,OK=__OK__,ZL={near:"Delhi NCR",far:"Outstation",out:"Outside usual area"};
const zone=p=>!/^[1-9][0-9]{5}$/.test(p||"")?"":NEAR.test(p)?"near":OK.test(p)?"far":"out",isSp=o=>/^SPECIAL REQUEST/.test(o.notes||"");
/* ---------- operations: founder discounts, rent payments, complaints, delivery runs (needs supabase/upgrade.sql) ---------- */
const FOUNDER="founder@rentilla.in",DAY=864e5;
let me="",ops=null,disc={},comps={},pays={},runs=[],rlog=[],rset={},sel=new Set(),open1=null,view="list",PINS=null,armed="";
const isF=()=>!live||me===FOUNDER, on=()=>ops===true||!live;
const isoToday=()=>new Date(Date.now()+198e5).toISOString().slice(0,10), today0=()=>new Date(isoToday()+"T00:00:00+05:30");
const dd=s=>s?Math.round((new Date(String(s).slice(0,10)+"T00:00:00+05:30")-today0())/DAY):null;
const dstr=s=>s?new Date(String(s).slice(0,10)+"T00:00:00+05:30").toLocaleDateString("en-IN",{day:"numeric",month:"short",timeZone:"Asia/Kolkata"}):"";
const dt=t=>t?new Date(t).toLocaleString("en-IN",{day:"numeric",month:"short",hour:"numeric",minute:"2-digit",timeZone:"Asia/Kolkata"}):"";
const ago=t=>{const m=Math.round((Date.now()-new Date(t))/6e4);return m<1?"just now":m<60?m+" min ago":m<2880?Math.round(m/60)+" h ago":Math.round(m/1440)+" days ago"};
const hrs=t=>(Date.now()-new Date(t))/36e5;
const rentOf=o=>disc[o.id]?disc[o.id].final_rent:o.monthly_rent, depOf=o=>disc[o.id]?disc[o.id].final_deposit:o.deposit;
const openC=o=>(comps[o.id]||[]).filter(c=>!c.resolved_at), active=o=>o.status!=="Cancelled"&&o.status!=="Returned";
const runOf=o=>o.run_id&&runs.find(r=>r.id===o.run_id), canRun=o=>["New","KYC pending","KYC verified","Order in process"].includes(o.status);
/* ---------- rent autopay through Razorpay (supabase/upgrade.sql + the two Edge Functions in supabase/functions) ---------- */
let aps={},apEv=[],apReady=null,apConn=null;
const LIVE_AP=["created","authenticated","active","pending","halted","paused"];
const apOf=o=>(aps[o.id]||[]).find(a=>LIVE_AP.includes(a.status)),apOn=o=>{const a=apOf(o);return a&&["authenticated","active","pending"].includes(a.status)?a:null};
const APS={created:["Autopay link sent","#7b4bb7"],authenticated:["Autopay approved","#1e8e3e"],active:["Autopay on","#1e8e3e"],pending:["Autopay failed: retrying","#e8710a"],
 halted:["Autopay stopped","#d93025"],paused:["Autopay paused","#e8710a"],cancelled:["Cancelled","#6b7a70"],completed:["Finished","#6b7a70"],expired:["Link expired","#6b7a70"]};
const APM={upi:"UPI AutoPay",card:"Card",emandate:"Bank mandate",nach:"Bank mandate (NACH)"};
const EVN={"subscription.authenticated":"Approved by the customer","subscription.activated":"Started","subscription.charged":"Debited","subscription.pending":"Debit failed",
 "subscription.halted":"Stopped after retries","subscription.cancelled":"Cancelled","subscription.completed":"All debits done","subscription.paused":"Paused by the customer",
 "subscription.resumed":"Resumed by the customer","subscription.updated":"Updated"};
const addM=(s,n)=>{const d=new Date(String(s).slice(0,10)+"T00:00:00Z"),day=d.getUTCDate();d.setUTCDate(1);d.setUTCMonth(d.getUTCMonth()+n);
 d.setUTCDate(Math.min(day,new Date(Date.UTC(d.getUTCFullYear(),d.getUTCMonth()+1,0)).getUTCDate()));return d.toISOString().slice(0,10)};
const dy=s=>s?new Date(String(s).slice(0,10)+"T00:00:00+05:30").toLocaleDateString("en-IN",{day:"numeric",month:"short",year:"numeric",timeZone:"Asia/Kolkata"}):"";
const apNext=a=>a.next_debit_at?dstr(new Date(new Date(a.next_debit_at).getTime()+198e5).toISOString()):dstr(a.first_debit);
const SL={complaint:"Complaint open",late:"Late payment",due:"Payment due",out:"Out for delivery",await:"Awaiting delivery",ok:"Paid up"};
const SC={complaint:"#d93025",late:"#e8710a",due:"#f0b400",out:"#1a73e8",await:"#7b4bb7",ok:"#1e8e3e"},SO=Object.keys(SL);
function stateOf(o){if(openC(o).length)return"complaint";
 if(o.status==="Delivered"){const d=dd(o.paid_until),auto=!!apOn(o);return d===null?"due":d<0?(auto&&d>=-4?"due":"late"):d<=3?"due":"ok"}
 return o.status==="Out for delivery"?"out":"await"}
function payTxt(o){if(o.status!=="Delivered")return"";const d=dd(o.paid_until),A=apOn(o);
 if(d===null)return"No rent payment recorded yet";
 if(A&&d>=-4&&d<=3)return d<0?"Auto-debit in progress":"Auto-debit "+(d===0?"today":"in "+d+" day"+(d>1?"s":""));if(d<0)return"Rent late by "+(-d)+" day"+(d===-1?"":"s");
 if(d===0)return"Rent due today";if(d<=3)return"Rent due in "+d+" day"+(d>1?"s":"");return"Paid until "+dstr(o.paid_until)}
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
  "The visitor counter needs a one-time database update: run supabase/upgrade.sql in Supabase → SQL Editor.":"Couldn't load visitor numbers right now.";return}
 $("lvNote").hidden=true;lvShow(r.data||{})}
document.addEventListener("visibilitychange",liveVisitors);
/* demo mode: sample orders around Delhi NCR so the map, panels and vans can be tried without the database */
function sample(){const d=n=>new Date(Date.now()+198e5+n*DAY).toISOString().slice(0,10),t=h=>new Date(Date.now()-h*36e5).toISOString();
 const mk=(n,name,addr,pin,city,lat,lng,items,status,x)=>{const mo=items.reduce((a,i)=>a+i.price*i.qty,0);return Object.assign({id:"demo-"+n,code:"RNT-DEMO"+n,created_at:t(n*30),name,phone:"98765432"+String(n).padStart(2,"0"),email:null,
  address:addr,pincode:pin,city,delivery_date:null,items,monthly_rent:mo,deposit:mo*2,due_on_delivery:mo*3,status,utm_source:"instagram",utm_campaign:"sample-ad",notes:n===1?"Sample order for the demo":null,
  kyc_id_path:null,kyc_address_path:null,admin_note:"",lat,lng,loc_source:lat?"customer":null,track_id:null,rent_start:null,paid_until:null,run_id:null},x)};
 const I=(n,p,q)=>({name:n,price:p,qty:q||1});
 return [mk(1,"Sample customer","Flat 12, Sample Apartments, Sector 45","122003","Gurugram",null,null,[I("3 Seater Sofa",600),I("Refrigerator — Single Door",500)],"New"),
  mk(2,"Priya Nair","B-14, Saket","110017","New Delhi",28.5245,77.2066,[I("Double Bed",700),I("Washing Machine",640),I("Sofa Set",1000)],"Delivered",{rent_start:d(-48),paid_until:d(12)}),
  mk(3,"Rohit Mehra","C-201, Sector 18","201301","Noida",28.5706,77.3219,[I("Double Door Fridge",900),I("Study Table",250)],"Delivered",{rent_start:d(-95),paid_until:d(-5)}),
  mk(4,"Ananya Gupta","Plot 7, Sector 6, Dwarka","110075","New Delhi",28.5921,77.046,[I("Single Bed",350),I("Wardrobe",450)],"Delivered",{rent_start:d(-29),paid_until:d(1)}),
  mk(5,"Karan Singh","House 220, Sector 15","121002","Faridabad",28.3967,77.3266,[I("Split AC",1200)],"Delivered",{rent_start:d(-60),paid_until:d(20)}),
  mk(6,"Meera Joshi","Tower 3, DLF Phase 2","122002","Gurugram",28.4876,77.0933,[I("Queen Bed",800),I("Dining Set",700)],"Out for delivery",{run_id:"demo-run-1"}),
  mk(7,"Vikram Rao","Shipra Sun City, Indirapuram","201014","Ghaziabad",null,null,[I("Washing Machine",640)],"KYC verified")]}
function demoOps(){const now=Date.now();if(runs.length)return;
 disc={"demo-2":{order_id:"demo-2",original_rent:2340,final_rent:2300,final_deposit:4600,note:"Rounded off",approved_by:FOUNDER,approved_at:new Date(now-40*DAY).toISOString()}};
 comps={"demo-5":[{id:"c1",order_id:"demo-5",note:"AC not cooling",opened_at:new Date(now-30*36e5).toISOString(),opened_by:"sales@rentilla.in"}]};
 rset={key_saved:false,scheduled:true,upi_id:null,upi_name:null,on:false,last_run:null};
 rlog=[{id:"l1",order_id:"demo-2",kind:"before3",due_date:null,email:"priya@example.com",created_at:new Date(now-2*DAY).toISOString(),status:"sent"},
  {id:"l2",order_id:"demo-3",kind:"due",due_date:null,email:"rohit@example.com",created_at:new Date(now-5*DAY).toISOString(),status:"failed",error:"The rentilla.in domain is not verified"}];
 pays={"demo-2":[{id:"p2",order_id:"demo-2",paid_on:isoToday(),amount:2300,months:1,kind:"rent",method:"Autopay",note:"Razorpay pay_DemoA1b2C3 · upi",recorded_by:"razorpay"},
  {id:"p1",order_id:"demo-2",paid_on:new Date(now+198e5-48*DAY).toISOString().slice(0,10),amount:6900,months:1,kind:"rent+deposit",method:"UPI",recorded_by:"sales@rentilla.in"}]};
 const D=n=>new Date(now+198e5+n*DAY).toISOString().slice(0,10);apReady=true;
 aps={"demo-2":[{id:"ap1",order_id:"demo-2",mode:"live",status:"active",method:"upi",amount:2300,total_count:24,paid_count:1,first_debit:D(-18),last_debit:addM(D(-18),23),
   next_debit_at:D(12)+"T03:30:00Z",created_by:"sales@rentilla.in",created_at:new Date(now-25*DAY).toISOString()}],
  "demo-5":[{id:"ap2",order_id:"demo-5",mode:"live",status:"created",amount:1200,total_count:24,paid_count:0,first_debit:D(20),last_debit:addM(D(20),23),link:"https://rzp.io/rzp/DemoLink",
   link_expires_at:new Date(now+6*DAY).toISOString(),next_debit_at:D(20)+"T03:30:00Z",created_by:"founder@rentilla.in",created_at:new Date(now-36e5).toISOString()}]};
 apEv=[{event:"subscription.charged",received_at:new Date(now-18*DAY).toISOString(),order_id:"demo-2",amount:2300,outcome:"rent recorded · customer emailed"},
  {event:"subscription.authenticated",received_at:new Date(now-24*DAY).toISOString(),order_id:"demo-2",outcome:"customer emailed"}];
 runs=[{id:"demo-run-1",token:"00000000-0000-4000-8000-000000000000",van:"Van 1",driver:"Ramesh",driver_phone:"9811111111",created_at:new Date(now-36e5).toISOString(),
  started_at:new Date(now-33e5).toISOString(),seen_at:new Date(now-2e4).toISOString(),lat:28.4721,lng:77.0705,trail:[[28.4592,77.0266],[28.4634,77.0441],[28.4689,77.0597],[28.4721,77.0705]]}]}
function demoLoad(){let a=[];try{a=JSON.parse(localStorage.getItem("rentilla-demo-orders")||"[]")}catch(e){}return a.concat(sample())}
function demoSave(){try{localStorage.setItem("rentilla-demo-orders",JSON.stringify(orders.filter(o=>!/^RNT-DEMO/.test(o.code))))}catch(e){}}
async function loadOps(){if(!live){demoOps();ops=true;return}
 const q=await Promise.all([sb.from("order_discounts").select("*"),sb.from("order_complaints").select("*").order("opened_at",{ascending:false}).limit(3000),
  sb.from("order_payments").select("*").order("paid_on",{ascending:false}).limit(5000),sb.from("delivery_runs").select("*").order("created_at",{ascending:false}).limit(60),
  sb.from("reminder_log").select("*").order("created_at",{ascending:false}).limit(300),sb.rpc("reminder_setup")]);
 const bad=q.find(r=>r.error);
 if(bad){if(bad.status===404||/PGRST20|42P01/.test(bad.error.code||"")||/schema cache|does not exist|relation|Could not find/i.test(bad.error.message||"")){ops=false;$("upg").hidden=false}else if(ops===null)toast("Couldn't load payments and vans: "+bad.error.message);return}
 ops=true;$("upg").hidden=true;disc={};comps={};pays={};
 q[0].data.forEach(d=>disc[d.order_id]=d);q[1].data.forEach(c=>(comps[c.order_id]=comps[c.order_id]||[]).push(c));
 q[2].data.forEach(p=>(pays[p.order_id]=pays[p.order_id]||[]).push(p));runs=q[3].data;rlog=q[4].data||[];rset=q[5].data||{};await loadAp();await loadProf()}
async function load(force){if(!live){if(!orders.length)orders=demoLoad();await loadOps();refreshAll([],force);return}
 const {data,error}=await sb.from("orders").select("*").order("created_at",{ascending:false}).limit(1000);
 if(error){toast("Couldn't load orders: "+error.message);return}
 const fresh=data.filter(o=>seen.size&&!seen.has(o.code));orders=data;await loadOps();refreshAll(fresh.map(o=>o.code),force);
 if(fresh.length)toast(fresh.length+" new order"+(fresh.length>1?"s":"")+"!");data.forEach(o=>seen.add(o.code))}
function refreshAll(fresh=[],force){stats();if(force||!open1||view!=="list")render(fresh);if(view==="runs")renderRuns();if(view==="map")drawMap();if(view==="rem"&&(force||!document.activeElement||!document.activeElement.closest("#rem")))renderRem();
 const n=runs.filter(r=>!r.ended_at).length;$("runN").textContent=n?"("+n+")":""}
function toast(t){const d=document.createElement("div");d.className="toast";d.setAttribute("role","status");d.textContent=t;document.body.append(d);setTimeout(()=>d.remove(),3500)}
function stats(){const today=new Date().toDateString();const act=orders.filter(active);
 const s=[[orders.filter(o=>new Date(o.created_at).toDateString()===today).length,"Orders today"],[orders.filter(o=>o.status==="New").length,"New, to call"],
 [orders.filter(o=>o.status==="KYC pending").length,"KYC pending"],[orders.filter(o=>["Order in process","Out for delivery"].includes(o.status)).length,"In process"],
 [orders.filter(o=>o.status==="Delivered").length,"Delivered"],[orders.filter(o=>isSp(o)&&!["Cancelled","Delivered"].includes(o.status)).length,"Special requests open"],[fmt(orders.filter(o=>o.status==="Delivered").reduce((a,o)=>a+(rentOf(o)||0),0)),"Monthly rent, delivered"]];
 if(on())s.push([act.filter(o=>stateOf(o)==="late").length,"Late payments","late"],[act.filter(o=>stateOf(o)==="due").length,"Payment due (3 days)","due"],[act.filter(o=>openC(o).length).length,"Open complaints","complaint"]);
 $("stats").innerHTML=s.map(([b,t,k])=>"<div"+(k?' class="sk" style="--c:'+SC[k]+'"':"")+"><b>"+esc(b)+"</b><span>"+esc(t)+"</span></div>").join("")}
function badges0(o){const z=zone(o.pincode),st=on()&&active(o)?stateOf(o):"",oc=openC(o),run=runOf(o);
 const t=st==="complaint"?"Complaint open · "+ago(oc[0].opened_at):st==="late"||st==="due"||st==="ok"?payTxt(o):st==="out"?"Out for delivery"+(run?" · "+run.van:""):"";
 return (z?'<span class="bd z-'+z+'">'+ZL[z]+'</span>':"")+(isSp(o)?'<span class="bd sp">Special request</span>':"")+
  (t?'<span class="bd st" style="--c:'+SC[st]+'">'+esc(t)+'</span>':"")+(disc[o.id]?'<span class="bd disc">'+(disc[o.id].final_rent<o.monthly_rent?"Founder discount":"")+(disc[o.id].final_rent<o.monthly_rent&&disc[o.id].final_deposit!==disc[o.id].final_rent*2?" · ":"")+(disc[o.id].final_deposit!==disc[o.id].final_rent*2?"Deposit "+fmt(disc[o.id].final_deposit):"")+'</span>':"")+(on()&&apOf(o)?'<span class="bd st" style="--c:'+APS[apOf(o).status][1]+'">'+esc(APS[apOf(o).status][0])+'</span>':"")+
  (on()&&o.lat!=null?'<span class="bd loc">📍 '+(o.loc_source==="customer"?"Customer pinned":"Location set")+'</span>':"")}
function money(o){const D=disc[o.id];
 return D?'Rent '+(D.final_rent<o.monthly_rent?'<s>'+fmt(o.monthly_rent)+'</s> ':'')+'<b>'+fmt(D.final_rent)+'/mo</b> · deposit '+fmt(D.final_deposit)+(D.final_deposit!==D.final_rent*2?' <span class="meta">(not 2 months)</span>':'')+'<br>Due after installation: '+fmt(D.final_rent+D.final_deposit)+
  '<br><span class="meta">Set by the founder '+esc(dt(D.approved_at))+(D.note?' · '+esc(D.note):"")+'</span>'
  :'Rent <b>'+fmt(o.monthly_rent)+'/mo</b> · deposit '+fmt(o.deposit)+'<br>Due after installation: '+fmt(o.due_on_delivery)}
function opsRow(o){if(!on())return"";const c=esc(o.code),b=(op,t,x)=>'<button type="button" class="btn line'+(x||"")+'" data-op="'+op+'" data-code="'+c+'" aria-expanded="'+(open1&&open1.code===o.code&&open1.op===op)+'">'+t+'</button>';
 return '<div class="acts ops">'+b("prof","Customer profile")+b("pay","₹ Payments")+b("ap","Autopay")+b("comp","Complaint")+b("trk","Tracking link")+b("loc","Location")+(isF()?b("disc","Discount &amp; deposit"," fd"):"")+'</div>'+
  (canRun(o)?'<label class="pick"><input type="checkbox" data-sel="'+c+'"'+(sel.has(o.code)?" checked":"")+'> Add to a van</label>':"")}
function render(fresh=[]){const q=$("q").value.trim().toLowerCase();
 $("chips").innerHTML=["All",...ST,"Special requests"].map(s=>'<button type="button" data-f="'+esc(s)+'" aria-pressed="'+(s===filt)+'">'+esc(s)+" ("+(s==="All"?orders.length:s==="Special requests"?orders.filter(isSp).length:orders.filter(o=>o.status===s).length)+")</button>").join("");
 const list=orders.filter(o=>(filt==="All"||(filt==="Special requests"?isSp(o):o.status===filt))&&(!q||[o.code,o.name,o.phone,o.pincode,o.city,o.email].join(" ").toLowerCase().includes(q)));
 $("list").innerHTML=list.map(o=>{const its=(o.items||[]).map(i=>"<li>"+esc(i.qty)+" × "+esc(i.name)+" <span class='meta'>"+fmt(i.price*i.qty)+"</span></li>").join("");
  const wa="https://wa.me/91"+esc(o.phone)+"?text="+encodeURIComponent("Hi "+o.name+", this is Rentilla about your order "+o.code+".");
  const src=[o.utm_source,o.utm_campaign,o.utm_content].filter(Boolean).map(esc).join(" / ")||"direct";
  return '<article class="oc s-'+esc(o.status).replace(/ /g,"-")+(fresh.includes(o.code)?" new":"")+'" id="o-'+esc(o.code)+'"><div><h3>'+esc(o.name)+' <span class="meta">'+esc(o.code)+'</span></h3>'+
  '<div class="bds">'+badges(o)+'</div>'+
  '<div class="meta">'+new Date(o.created_at).toLocaleString("en-IN",{dateStyle:"medium",timeStyle:"short"})+' · source: '+src+'</div>'+
  '<p style="margin:8px 0 0;font-size:14px">'+esc(o.address)+', '+esc(o.city||"")+' <b>'+esc(o.pincode)+'</b></p>'+
  (o.delivery_date?'<div class="meta">Preferred delivery: '+esc(o.delivery_date)+'</div>':"")+(o.notes?'<div class="meta">Customer note: '+esc(o.notes)+'</div>':"")+
  '<div class="acts"><a class="btn" href="tel:+91'+esc(o.phone)+'">Call '+esc(o.phone)+'</a><a class="btn line" href="'+wa+'">WhatsApp</a>'+(o.email?'<a class="btn line" href="mailto:'+esc(o.email)+'">Email</a>':"")+'</div></div>'+
  '<div><ul>'+its+'</ul><div class="money" style="margin-top:8px">'+money(o)+'</div>'+
  '<div class="acts">'+(o.kyc_id_path?'<button class="btn line" data-kyc="'+esc(o.kyc_id_path)+'">ID proof</button>':'<span class="meta">No ID proof yet</span>')+(o.kyc_address_path?'<button class="btn line" data-kyc="'+esc(o.kyc_address_path)+'">Address proof</button>':"")+'</div></div>'+
  '<div><label class="meta">Status<select data-st="'+esc(o.code)+'">'+ST.map(s=>'<option'+(s===o.status?" selected":"")+'>'+esc(s)+'</option>').join("")+'</select></label>'+
  '<label class="meta">Team note<textarea data-note="'+esc(o.code)+'" placeholder="Visible only to the team">'+esc(o.admin_note||"")+'</textarea></label>'+opsRow(o)+'</div>'+
  (open1&&open1.code===o.code?panel(o,open1.op):"")+'</article>'}).join("")||'<p class="meta" style="padding:30px;text-align:center">No orders here yet.</p>';
 selBar()}
/* ---------- panels inside an order card ---------- */
function apPanel(o){const c=esc(o.code),close='<button type="button" class="btn line" data-close>Close</button>',A=apOf(o),r=rentOf(o);
 if(apReady===false)return '<div class="pan"><h4>Autopay</h4><p class="meta">Autopay switches on after the one-time database step: run <b>supabase/upgrade.sql</b> again in Supabase → SQL Editor.</p><div class="acts">'+close+'</div></div>';
 const H=(aps[o.id]||[]).filter(a=>a!==A),evs=apEv.filter(e=>e.order_id===o.id).slice(0,6);
 const hist=(H.length?'<p class="meta" style="margin:0">Earlier autopays</p><ul class="hist">'+H.slice(0,6).map(a=>'<li><span>'+fmt(a.amount)+'/month · '+esc((APS[a.status]||[a.status])[0])+' · '+esc(a.paid_count)+' debit'+(a.paid_count===1?"":"s")+
   (a.end_reason?' · '+esc(a.end_reason):'')+' <span class="meta">'+esc(dt(a.ended_at||a.created_at))+(a.mode==="test"?" · test mode":"")+'</span></span></li>').join("")+'</ul>':"")+
  (evs.length?'<p class="meta" style="margin:0">From Razorpay</p><ul class="hist">'+evs.map(e=>'<li><span>'+esc(dt(e.received_at))+' · '+esc(EVN[e.event]||e.event)+(e.amount?' · '+fmt(e.amount):'')+
   (e.outcome?' <span class="meta">'+esc(e.outcome)+'</span>':'')+'</span></li>').join("")+'</ul>':"");
 if(!A){const d=dd(o.paid_until),why=o.status!=="Delivered"?"Autopay is set up after delivery, once the first payment (first month’s rent + deposit) is recorded.":
   !o.paid_until?"Record the first payment (first month’s rent + deposit) in ₹ Payments first.":
   d<2?"The next rent is due on "+dstr(o.paid_until)+(d<0?" (late)":"")+": too soon for autopay. Collect it by UPI, record it, then set up autopay from the next month.":"";
  return '<div class="pan"><h4>Autopay <span class="meta">Razorpay · UPI AutoPay, card or bank mandate</span></h4>'+(why?'<p class="meta">'+esc(why)+'</p><div class="acts">'+close+'</div>':
   '<p class="calc">Debits <b>'+fmt(r)+' a month</b>, the first on <b>'+esc(dstr(o.paid_until))+'</b> (the next due date). '+esc(firstName(o.name))+' approves it once on Razorpay’s page; Razorpay may check the account with ₹5, refunded automatically.</p>'+
   '<div class="row"><label>Monthly debits to approve<select id="apCount">'+[6,12,24,36].map(n=>'<option value="'+n+'"'+(n===24?" selected":"")+'>'+n+' (last on '+esc(dy(addM(o.paid_until,n-1)))+')</option>').join("")+'</select></label></div>'+
   '<p class="meta">'+(o.email?'The link is emailed to '+esc(o.email)+'; you can also send it on WhatsApp.':'No email on this order: send the link on WhatsApp.')+
   (r>15000?' Above ₹15,000 a month, UPI and cards aren’t offered for autopay, so the customer will use a bank mandate (net banking or debit card).':'')+'</p>'+
   '<div class="acts"><button type="button" class="btn" data-apnew="'+c+'">Create autopay link</button>'+close+'</div>')+hist+'</div>'}
 const S=APS[A.status]||[A.status,"#6b7a70"],via=APM[A.method]||"",fn=firstName(o.name);
 const line=A.status==="created"?"Waiting for "+fn+" to approve. The link works until "+dt(A.link_expires_at)+".":
  A.status==="authenticated"?"Approved"+(via?" ("+via+")":"")+". First debit of "+fmt(A.amount)+" on "+apNext(A)+".":
  A.status==="active"?"On"+(via?" ("+via+")":"")+". Next debit "+fmt(A.amount)+" on "+apNext(A)+" · "+A.paid_count+" of "+A.total_count+" done.":
  A.status==="pending"?"The last debit failed. Razorpay tries again daily for 3 days and "+fn+" has been emailed. Don’t ask for a separate payment yet.":
  A.status==="halted"?"Stopped after 3 failed debits. Collect the rent by UPI and record it, then cancel this autopay and set up a new one.":
  "Paused by "+fn+" in their UPI app. Debits restart only when they resume it there; until then, collect the rent by UPI.";
 const msg=A.status==="created"&&A.link?"Hi "+fn+", here’s the secure link to set up autopay for your Rentilla rent of "+fmt(A.amount)+" a month (order "+o.code+"): "+A.link+
   "\nFirst debit: "+dstr(A.first_debit)+". Your bank or UPI app will notify you at least 24 hours before every debit, and you can cancel any time from your UPI app. Please approve it by "+dt(A.link_expires_at)+". – Team Rentilla":
  A.status==="pending"?"Hi "+fn+", your Rentilla rent auto-debit of "+fmt(A.amount)+" didn’t go through. It will be tried again automatically over the next 3 days, so please keep the amount in your account. – Team Rentilla":
  A.status==="halted"||A.status==="paused"?"Hi "+fn+", we couldn’t collect your Rentilla rent of "+fmt(r)+" by autopay. Please pay here: "+payLink(o)+" . Once it’s paid, we’ll help you restart autopay. – Team Rentilla":"";
 return '<div class="pan"><h4>Autopay <span class="bd st" style="--c:'+S[1]+'">'+esc(S[0])+'</span>'+(A.mode==="test"?' <span class="bd sp">Razorpay test mode</span>':'')+'</h4>'+
  '<p class="calc">'+esc(line)+'</p><p class="meta" style="margin:0">'+fmt(A.amount)+' a month · '+esc(A.total_count)+' debits, '+esc(dy(A.first_debit))+' to '+esc(dy(A.last_debit))+
  ' · set up by '+esc((A.created_by||"team").split("@")[0])+' '+esc(dt(A.created_at))+'</p>'+
  (A.amount!==r&&o.status==="Delivered"?'<p class="calc red">The rent is now '+fmt(r)+' but autopay debits '+fmt(A.amount)+'. Cancel it and set up a new one to change the amount.</p>':'')+
  (A.status==="created"&&A.link?'<input readonly class="lnkbox" aria-label="Autopay link" value="'+esc(A.link)+'">':'')+
  '<div class="acts">'+(A.status==="created"&&A.link?'<button type="button" class="btn" data-copy="'+esc(A.link)+'">Copy link</button>':'')+
  (msg?'<a class="btn line" target="_blank" rel="noopener" href="https://wa.me/91'+esc(o.phone)+'?text='+encodeURIComponent(msg)+'">'+(A.status==="created"?"Send link on WhatsApp":"WhatsApp "+esc(fn))+'</a>':'')+
  (A.status==="created"&&o.email?'<button type="button" class="btn line" data-apsend="'+esc(A.id)+'">Email the link again</button>':'')+
  (A.status!=="created"?'<button type="button" class="btn line" data-apref="'+c+'">Refresh from Razorpay</button>':'')+
  '<button type="button" class="btn line red" data-apcan="'+c+'">'+(armed==="ap"+o.code?"Tap again to confirm":A.status==="created"?"Cancel the link":"Cancel autopay")+'</button>'+close+'</div>'+hist+'</div>'}
async function apCall(action,args,okMsg,reload=true){if(!live){toast("Works once the database and Razorpay are connected (demo mode)");return null}
 let res;try{res=await sb.functions.invoke("razorpay-autopay",{body:{action,...args}})}catch(e){res={error:e}}
 if(res.error){let m=res.error.message||"Autopay didn’t work";try{const j=await res.error.context.json();if(j&&j.error)m=j.error}catch(e){}
  if(/Failed to send|Failed to fetch|not found|404/i.test(m))m="Autopay isn’t connected yet: deploy the razorpay-autopay function in Supabase (see the setup steps).";toast(m);return null}
 if(okMsg)toast(okMsg);if(reload)await load(true);return res.data}
async function loadAp(){if(!live)return;
 const [a,e]=await Promise.all([sb.from("autopay").select("*").order("created_at",{ascending:false}).limit(3000),
  sb.from("autopay_events").select("event,received_at,order_id,amount,outcome").order("received_at",{ascending:false}).limit(400)]);
 if(a.error){if(/PGRST20|42P01/.test(a.error.code||"")||/schema cache|does not exist|relation|Could not find/i.test(a.error.message||""))apReady=false;return}
 apReady=true;aps={};a.data.forEach(x=>(aps[x.order_id]=aps[x.order_id]||[]).push(x));apEv=e.error?[]:e.data||[]}
function roundOpts(r){const out=[];for(const s of [50,100,500,1000]){const v=Math.floor(r/s)*s;if(v<r&&v>=r*.7&&v>0&&!out.includes(v))out.push(v)}
 if(!out.length&&r>50)out.push(Math.floor((r-1)/50)*50);return out.filter(v=>v>0).sort((a,b)=>b-a).slice(0,4)}
const pct=(a,r)=>Math.round((r-a)/r*1000)/10;
function panel(o,op){const c=esc(o.code),close='<button type="button" class="btn line" data-close>Close</button>';
 if(op==="prof")return profPanel(o,close);
 if(op==="disc"){if(!isF())return"";const D=disc[o.id],r=o.monthly_rent,ro=roundOpts(r),v=D?D.final_rent:r,dp=D?D.final_deposit:v*2;
  return '<div class="pan"><h4>Rent &amp; deposit <span class="meta">only the founder login can change these · the customer’s profile page shows them within seconds</span></h4>'+
  '<p class="meta">List rent '+fmt(r)+'/month · standard deposit 2 months’ rent. Offer a discount by rounding the rent off:</p>'+
  '<div class="rch">'+ro.map(x=>'<button type="button" class="rnd" data-round="'+x+'" aria-pressed="'+(x===v)+'">'+fmt(x)+'<small>−'+fmt(r-x)+' · '+pct(x,r)+'%</small></button>').join("")+'</div>'+
  '<div class="row"><label>Final rent, ₹ a month<input id="dAmt" type="number" inputmode="numeric" min="1" max="'+r+'" value="'+v+'" data-of="'+c+'"></label>'+
  '<label><span>Deposit, ₹ <span class="meta">(refundable)</span></span><input id="dDep" type="number" inputmode="numeric" min="0" value="'+dp+'"'+(D&&dp!==v*2?' data-touched="1"':'')+'></label></div>'+
  '<div class="rch">'+[2,1,0].map(n=>'<button type="button" class="rnd" data-depm="'+n+'" aria-pressed="'+(dp===v*n)+'">'+(n?n+" month"+(n>1?"s’":"’s")+" rent":"No deposit")+'</button>').join("")+'</div><div class="row">'+
  '<label><span>Note <span class="meta">(optional)</span></span><input id="dNote" maxlength="300" value="'+esc(D&&D.note||"")+'" placeholder="e.g. repeat customer"></label></div>'+
  '<p class="calc" id="dCalc" aria-live="polite">'+discCalc(o,v,dp)+'</p><div class="acts"><button type="button" class="btn" id="dSave" data-dsave="'+c+'">Save '+fmt(v)+'/month, deposit '+fmt(dp)+'</button>'+
  (D?'<button type="button" class="btn line" data-ddel="'+c+'">Back to list rent and 2-month deposit</button>':"")+close+'</div></div>'}
 if(op==="ap")return apPanel(o);
 if(op==="pay"){const P=pays[o.id]||[],first=!P.length&&!o.paid_until,r=rentOf(o),A=apOn(o);
  return '<div class="pan"><h4>Rent payments <span class="meta">'+esc(payTxt(o)||"Rent starts on the installation day")+'</span></h4>'+
  (A?'<p class="calc">Autopay is on: Razorpay debits '+fmt(A.amount)+' on '+esc(apNext(A))+' by itself and it is recorded here automatically. Record only payments made outside autopay.</p>':'')+
  '<div class="row"><label>Amount, ₹<input id="pAmt" type="number" inputmode="numeric" min="1" value="'+(first?r+depOf(o):r)+'"></label>'+
  '<label>Covers<select id="pMon">'+[1,2,3,6,12,0].map(n=>'<option value="'+n+'">'+(n?n+" month"+(n>1?"s":"")+" of rent":"No rent (deposit or other)")+'</option>').join("")+'</select></label>'+
  '<label>For<select id="pKind">'+[["rent+deposit","First rent + deposit"],["rent","Rent"],["deposit","Deposit"],["other","Other"]].map(([k,n])=>'<option value="'+k+'"'+(k===(first?"rent+deposit":"rent")?" selected":"")+'>'+n+'</option>').join("")+'</select></label>'+
  '<label>Paid by<select id="pMeth">'+["UPI","Cash","Bank transfer","Card","Cheque","Other"].map(m=>'<option>'+m+'</option>').join("")+'</select></label>'+
  '<label>Paid on<input id="pDate" type="date" value="'+isoToday()+'" max="'+isoToday()+'"></label>'+
  '<label><span>Note <span class="meta">(UPI ref, receipt)</span></span><input id="pNote" maxlength="300"></label></div>'+
  '<div class="acts"><button type="button" class="btn" data-psave="'+c+'">Save payment</button>'+close+'</div>'+
  (P.length?'<ul class="hist">'+P.map(p=>'<li><span>'+esc(dstr(p.paid_on))+' · <b>'+fmt(p.amount)+'</b> · '+esc(p.method)+' · '+esc(p.kind)+(p.months?' · '+esc(p.months)+' mo':'')+(p.note?' · '+esc(p.note):'')+
   ' <span class="meta">by '+esc((p.recorded_by||"").split("@")[0])+'</span></span>'+(isF()?'<button type="button" class="lnk" data-pdel="'+esc(p.id)+'">'+(armed==="p"+p.id?"Tap again to delete":"Delete")+'</button>':'')+'</li>').join("")+'</ul>':'<p class="meta">No payments recorded yet. For customers who were already renting, record their last payment once so the paid-until date is right.</p>')+
  remHist(o)+
  '<details class="fix"><summary>Correct the dates</summary><div class="row"><label>Rent started (installation day)<input id="pStart" type="date" value="'+esc(o.rent_start||"")+'"></label>'+
  '<label>Paid until<input id="pUntil" type="date" value="'+esc(o.paid_until||"")+'"></label></div><div class="acts"><button type="button" class="btn line" data-pdates="'+c+'">Save dates</button></div></details></div>'}
 if(op==="comp"){const C=comps[o.id]||[];
  return '<div class="pan"><h4>Complaints</h4>'+(C.length?'<ul class="hist">'+C.map(x=>'<li><span>'+(x.resolved_at?'✓ ':'<b class="red">Open</b> ')+esc(x.note)+' <span class="meta">'+
   (x.resolved_at?'resolved '+esc(dt(x.resolved_at))+(x.resolution?': '+esc(x.resolution):''):'logged '+ago(x.opened_at)+' by '+esc((x.opened_by||"").split("@")[0])+(hrs(x.opened_at)>48?' · <b class="red">past the 48-hour promise</b>':''))+'</span></span>'+
   (x.resolved_at?'':'<span class="res"><input data-resn="'+esc(x.id)+'" placeholder="What was done?" maxlength="500" aria-label="What was done?"><button type="button" class="btn line" data-resolve="'+esc(x.id)+'">Resolve</button></span>')+'</li>').join("")+'</ul>':'<p class="meta">No complaints on this order.</p>')+
  '<div class="row"><label>New complaint<input id="cNote" maxlength="500" placeholder="What is the problem?"></label></div><div class="acts"><button type="button" class="btn" data-csave="'+c+'">Log complaint</button>'+close+'</div></div>'}
 if(op==="trk"){const u=o.track_id?location.origin+"/track/?t="+o.track_id:"";
  return '<div class="pan"><h4>Customer tracking link</h4>'+(u?'<p class="meta">The customer sees the order status, the van live on a map while it is on its way, and later their rent and paid-until date.</p><input readonly class="lnkbox" aria-label="Tracking link" value="'+esc(u)+'">'+
   '<div class="acts"><button type="button" class="btn" data-copy="'+esc(u)+'">Copy link</button><a class="btn line" target="_blank" rel="noopener" href="https://wa.me/91'+esc(o.phone)+'?text='+encodeURIComponent("Hi "+o.name+", you can track your Rentilla order "+o.code+" here: "+u)+'">Send on WhatsApp</a>'+close+'</div>'
   :'<p class="meta">This order was placed before tracking links existed.</p><div class="acts"><button type="button" class="btn" data-mktrk="'+c+'">Make a tracking link</button>'+close+'</div>')+'</div>'}
 if(op==="loc"){const P=PINS&&PINS[o.pincode];
  return '<div class="pan"><h4>Delivery location</h4><p class="meta">'+(o.lat!=null?(o.loc_source==="customer"?"Pinned by the customer":"Set by the team")+' · '+(+o.lat).toFixed(5)+', '+(+o.lng).toFixed(5)
   :'No exact location yet. The map shows this order at the centre of pincode '+esc(o.pincode)+(P?' ('+esc(P[2])+')':'')+'.')+'</p>'+
   '<div class="acts">'+(o.lat!=null?'<a class="btn line" target="_blank" rel="noopener" href="https://www.google.com/maps/dir/?api=1&destination='+(+o.lat)+','+(+o.lng)+'">Directions in Google Maps</a>':'<a class="btn line" target="_blank" rel="noopener" href="https://www.google.com/maps/search/?api=1&query='+encodeURIComponent(o.address+", "+(o.city||"")+" "+o.pincode)+'">Find the address in Google Maps</a>')+
   '<button type="button" class="btn" data-setloc="'+c+'">'+(o.lat!=null?"Move the pin on the map":"Place the pin on the map")+'</button></div>'+
   '<div class="row"><label><span>Or paste coordinates <span class="meta">(from a WhatsApp location or Google Maps, like 28.4595, 77.0266)</span></span><input id="lPaste" inputmode="decimal" placeholder="28.4595, 77.0266"></label></div>'+
   '<div class="acts"><button type="button" class="btn line" data-lsave="'+c+'">Save location</button>'+close+'</div></div>'}
 return""}
function discCalc(o,v,dp){const r=o.monthly_rent;if(!(v>0))return"Enter the final rent.";if(v>r)return"The final rent can’t be more than the list rent ("+fmt(r)+").";if(!(dp>=0))return"Enter the deposit (0 for none).";
 return (v===r?"No discount":"Discount "+fmt(r-v)+" a month ("+pct(v,r)+"%)")+" · deposit "+fmt(dp)+(dp===v*2?" (2 months)":dp===v?" (1 month)":dp===0?" (none)":"")+" · due after installation "+fmt(v+dp)+(pct(v,r)>20?" · ⚠ more than 20% off, please double-check":"")}
function selBar(){const n=sel.size;$("selbar").hidden=!n;if(!n)return;$("selN").textContent=n+" order"+(n>1?"s":"")+" for the van"}
/* ---------- saving ---------- */
const byCode=c=>orders.find(x=>x.code===c);
async function patch(code,ch){const o=byCode(code);Object.assign(o,ch);
 if(live){const {error}=await sb.from("orders").update({...ch,updated_at:new Date().toISOString()}).eq("code",code);if(error){toast("Save failed: "+error.message);return load()}}else demoSave();
 toast("Saved");stats();render();if(view==="map")drawMap();if(view==="runs")renderRuns()}
async function saveDisc(o){const v=Math.round(+$("dAmt").value),dp=Math.round(+$("dDep").value),r=o.monthly_rent;
 if(!(v>0&&v<=r)){toast("Enter a final rent between ₹1 and "+fmt(r));return}if(!(dp>=0)){toast("Enter the deposit (0 for none)");return}
 if(v===r&&dp===r*2){if(disc[o.id])delDisc(o);else toast("That’s the list rent and the standard deposit: nothing to change");return}
 const row={order_id:o.id,final_rent:v,final_deposit:dp,note:$("dNote").value.trim()||null};
 if(live){const {error}=await sb.from("order_discounts").upsert(row,{onConflict:"order_id"});if(error){toast("Not saved: "+error.message);return}}
 else disc[o.id]=Object.assign(row,{original_rent:r,approved_by:FOUNDER,approved_at:new Date().toISOString()});
 open1=null;toast("Saved: "+fmt(v)+" a month, deposit "+fmt(dp)+" for "+o.code+". The customer’s page updates by itself.");await load(true)}
async function delDisc(o){if(live){const {error}=await sb.from("order_discounts").delete().eq("order_id",o.id);if(error){toast("Not removed: "+error.message);return}}else delete disc[o.id];
 open1=null;toast("Back to the list rent and the 2-month deposit");await load(true)}
async function savePay(o){const amt=Math.round(+$("pAmt").value),mo=+$("pMon").value;
 if(!(amt>0)){toast("Enter the amount paid");return}
 const a={p_code:o.code,p_amount:amt,p_months:mo,p_kind:$("pKind").value,p_method:$("pMeth").value,p_note:$("pNote").value.trim()||null,p_paid_on:$("pDate").value||null};
 if(live){const {data,error}=await sb.rpc("record_payment",a);if(error){toast("Not saved: "+error.message);return}toast("Payment saved"+(data&&data.paid_until?": paid until "+dstr(data.paid_until):""))}
 else{(pays[o.id]=pays[o.id]||[]).unshift({id:"p"+Date.now(),order_id:o.id,paid_on:a.p_paid_on||isoToday(),amount:amt,months:mo,kind:a.p_kind,method:a.p_method,note:a.p_note,recorded_by:"demo"});
  if(mo){const b=new Date((o.paid_until||o.rent_start||a.p_paid_on||isoToday())+"T00:00:00Z");b.setUTCMonth(b.getUTCMonth()+mo);o.paid_until=b.toISOString().slice(0,10);o.rent_start=o.rent_start||a.p_paid_on||isoToday()}toast("Payment saved (demo)")}
 open1=null;await load(true)}
async function delPay(id){if(armed!=="p"+id){armed="p"+id;render();return}armed="";
 if(live){const {error}=await sb.rpc("delete_payment",{p_id:id});if(error){toast("Not deleted: "+error.message);return}}
 else for(const k in pays)pays[k]=pays[k].filter(p=>p.id!==id);toast("Payment deleted");await load(true)}
async function saveComp(o){const n=$("cNote").value.trim();if(n.length<2){toast("Describe the problem first");return}
 if(live){const {error}=await sb.from("order_complaints").insert({order_id:o.id,note:n});if(error){toast("Not saved: "+error.message);return}}
 else (comps[o.id]=comps[o.id]||[]).unshift({id:"c"+Date.now(),order_id:o.id,note:n,opened_at:new Date().toISOString(),opened_by:"demo"});
 toast("Complaint logged: 48-hour clock started");await load(true)}
async function resolveComp(id){const inp=document.querySelector('[data-resn="'+CSS.escape(id)+'"]'),res=inp?inp.value.trim():"";
 if(live){const {error}=await sb.from("order_complaints").update({resolved_at:new Date().toISOString(),resolution:res||null}).eq("id",id);if(error){toast("Not saved: "+error.message);return}}
 else for(const k in comps)comps[k].forEach(c=>{if(c.id===id){c.resolved_at=new Date().toISOString();c.resolution=res}});
 toast("Complaint resolved");await load(true)}
async function createRun(){const van=$("rVan").value.trim()||"Van 1",drv=$("rDrv").value.trim()||null,ph=$("rPh").value.replace(/\D/g,"").slice(-10)||null;
 if(ph&&!/^[6-9]\d{9}$/.test(ph)){toast("Driver’s mobile should be 10 digits");return}
 const codes=[...sel];if(!codes.length)return;let run;$("rGo").disabled=true;
 try{if(live){const r1=await sb.from("delivery_runs").insert({van,driver:drv,driver_phone:ph}).select().single();if(r1.error){toast("Couldn’t start the run: "+r1.error.message);return}run=r1.data;
   const r2=await sb.from("orders").update({run_id:run.id,status:"Out for delivery",updated_at:new Date().toISOString()}).in("code",codes);if(r2.error)toast("Run started, but the orders weren’t added: "+r2.error.message)}
  else{run={id:"demo-run-"+Date.now(),token:crypto.randomUUID(),van,driver:drv,driver_phone:ph,created_at:new Date().toISOString(),trail:[]};runs.unshift(run);
   orders.forEach(o=>{if(codes.includes(o.code)){o.run_id=run.id;o.status="Out for delivery"}});demoSave()}
  sel.clear();$("runForm").hidden=true;toast(van+" is out with "+codes.length+" order"+(codes.length>1?"s":"")+". Send the driver link.");await load(true);showView("runs")}
 finally{$("rGo").disabled=false}}
async function endRun(id){if(armed!=="r"+id){armed="r"+id;renderRuns();return}armed="";
 if(live){const {error}=await sb.from("delivery_runs").update({ended_at:new Date().toISOString()}).eq("id",id);if(error){toast(error.message);return}}
 else runs.forEach(r=>{if(r.id===id)r.ended_at=new Date().toISOString()});toast("Run ended");await load(true)}
async function copy(t){try{await navigator.clipboard.writeText(t);toast("Link copied")}catch(e){prompt("Copy this link:",t)}}
/* ---------- delivery runs (vans) ---------- */
function runCard(r){const st=orders.filter(o=>o.run_id===r.id),done=st.filter(o=>o.status==="Delivered").length,u=location.origin+"/driver/?run="+r.token,livev=r.seen_at&&Date.now()-new Date(r.seen_at)<12e4;
 const seenTxt=r.ended_at?"Ended "+dt(r.ended_at):r.seen_at?(livev?"● Live · ":"")+"location updated "+ago(r.seen_at):"The driver hasn’t started sharing location yet";
 return '<article class="rcard'+(livev&&!r.ended_at?" live2":"")+'"><h3>'+esc(r.van)+(r.driver?' <span class="meta">· '+esc(r.driver)+(r.driver_phone?' · '+esc(r.driver_phone):"")+'</span>':"")+'</h3>'+
 '<div class="meta">'+esc(seenTxt)+' · '+done+' of '+st.length+' delivered</div><ul>'+st.map(o=>'<li><b>'+esc(o.code)+'</b> · '+esc(o.name)+' · '+esc(o.pincode)+' — '+esc(o.status)+'</li>').join("")+'</ul>'+
 (r.ended_at?'':'<div class="acts"><button type="button" class="btn" data-copy="'+esc(u)+'">Copy driver link</button>'+
  (r.driver_phone?'<a class="btn line" target="_blank" rel="noopener" href="https://wa.me/91'+esc(r.driver_phone)+'?text='+encodeURIComponent("Rentilla delivery "+r.van+": open this link, tap Start sharing location, and keep the screen on while you drive. "+u)+'">WhatsApp the driver</a>':'')+
  '<button type="button" class="btn line" data-runmap="'+esc(r.id)+'">Show on map</button><button type="button" class="btn line" data-endrun="'+esc(r.id)+'">'+(armed==="r"+r.id?"Tap again to end":"End run")+'</button></div>')+'</article>'}
function renderRuns(){const act=runs.filter(r=>!r.ended_at),old=runs.filter(r=>r.ended_at).slice(0,15);
 $("runs").innerHTML=(on()?"":'<p class="meta">Delivery runs switch on after the one-time database step above.</p>')+(act.length?act.map(runCard).join(""):'<p class="meta empty">No van is out right now. In the Orders list, tick “Add to a van” on the orders going out, then press “Start delivery run”. You get a link for the driver’s phone: it shares the van’s location with you and with those customers until the run ends.</p>')+
  (old.length?'<details class="old"><summary>Earlier runs ('+old.length+')</summary>'+old.map(runCard).join("")+'</details>':"")}
/* ---------- payment reminder emails (sent by the database from sales@rentilla.in) ---------- */
const KL={before3:"3 days before",due:"On the due date",test:"Test",ap_predebit:"Autopay notice, 3 days before",ap_invite:"Autopay link",ap_nudge:"Autopay link reminder",
 ap_on:"Autopay confirmed",ap_receipt:"Autopay receipt",ap_failed:"Autopay debit failed",ap_halted:"Autopay stopped",ap_cancelled:"Autopay cancelled",ap_ended:"Autopay finished",ap_alert:"Alert to the founder"},RS={sent:["Sent","ok"],queued:["Handing over","wait"],retry:["Retrying","warn"],failed:["Failed","bad"]};
const firstName=n=>String(n||"").trim().split(/\s+/)[0]||"there";
const payLink=o=>o.track_id?location.origin+"/track/?t="+o.track_id+"#pay":"";
function waRem(o){const d=dd(o.paid_until),when=d<0?"was due on "+dstr(o.paid_until):d===0?"is due today":"is due on "+dstr(o.paid_until),l=payLink(o);
 return "https://wa.me/91"+o.phone+"?text="+encodeURIComponent("Hi "+firstName(o.name)+", a friendly reminder from Rentilla: your rent of "+fmt(rentOf(o))+" for order "+o.code+" "+when+"."+(l?" You can pay here: "+l:"")+" Thank you!")}
function remState(o,kind){const l=rlog.find(x=>x.order_id===o.id&&x.kind===kind&&String(x.due_date||"").slice(0,10)===String(o.paid_until||"").slice(0,10));return l?RS[l.status]||[l.status,""]:null}
function remHist(o){const L=rlog.filter(x=>x.order_id===o.id&&x.kind!=="test");if(!L.length)return o.email?"":'<p class="meta">No email address on this order, so no reminder emails: use WhatsApp.</p>';
 return '<p class="meta" style="margin:0">Reminder emails</p><ul class="hist">'+L.map(x=>'<li><span>'+esc(KL[x.kind])+' · '+esc(dt(x.created_at))+'</span><span class="rs '+(RS[x.status]||["",""])[1]+'">'+esc((RS[x.status]||[x.status])[0])+'</span></li>').join("")+'</ul>'}
function upcoming(){return orders.filter(o=>o.status==="Delivered"&&o.paid_until&&dd(o.paid_until)>=-7&&dd(o.paid_until)<=3).sort((a,b)=>dd(a.paid_until)-dd(b.paid_until))}
function renderRem(){const S=rset||{},F=isF();let lr=null;try{lr=JSON.parse(S.last_run||"null")}catch(e){}
 const it=(ok,t,h)=>'<li class="'+(ok?"y":"n")+'"><span aria-hidden="true">'+(ok?"✓":"!")+'</span><div><b>'+esc(t)+'</b>'+(h&&!ok?'<br><span class="meta">'+h+'</span>':'')+'</div></li>';
 const up=upcoming(),name=id=>{const o=orders.find(x=>x.id===id);return o?o.name+" · "+o.code:"Order"};
 $("rem").innerHTML=(on()?"":'<p class="meta">Reminder emails switch on after the one-time database step above.</p>')+
 '<article class="rcard"><h3>Payment reminder emails</h3><p class="meta">Sent from sales@rentilla.in to every customer with an email address: 3 days before the rent is due and on the due date, with their name, amount, items and a pay-by-UPI link. Customers without an email are listed below with a WhatsApp button.</p>'+
 '<ul class="chk">'+it(S.key_saved,"Email key from Resend saved","Create it in Resend (your guide shows how), then paste it below.")+it(!!S.upi_id,S.upi_id?"UPI ID: "+S.upi_id:"UPI ID not set yet","Add the UPI ID customers should pay to.")+
 it(S.scheduled,"Sent every morning, 8:30 to 10:30 am","Turn on Cron in Supabase (Integrations → Cron), then run supabase/upgrade.sql again.")+it(S.on,S.on?"Switched on":"Switched off","Tick “Send reminders automatically” and save.")+'</ul>'+
 (lr?'<p class="meta">Last run '+esc(dt(lr.at))+': '+esc(lr.queued)+' email'+(lr.queued===1?"":"s")+' sent to Resend</p>':'')+
 (F?'<h4>Settings <span class="meta">only the founder login can change these</span></h4><div class="row"><label>UPI ID customers pay to<input id="sUpi" value="'+esc(S.upi_id||"")+'" placeholder="rentilla@okicici" autocapitalize="off" spellcheck="false"></label>'+
  '<label>Name shown in UPI apps<input id="sPayee" value="'+esc(S.upi_name||"")+'" placeholder="Rentilla"></label></div>'+
  '<label class="pick"><input type="checkbox" id="sOn"'+(S.on?" checked":"")+'> Send reminders automatically</label><div class="acts"><button type="button" class="btn" data-ssave>Save settings</button></div>'+
  '<details class="fix"'+(S.key_saved?'':' open')+'><summary>'+(S.key_saved?"Replace the email key":"Add the email key from Resend")+'</summary><div class="row"><label>Resend API key<input id="sKey" type="password" autocomplete="off" placeholder="re_…" spellcheck="false"></label></div>'+
  '<div class="acts"><button type="button" class="btn line" data-skey>Save key</button></div><p class="meta">Stored encrypted in Supabase Vault. Nobody can read it back from the website, including the team.</p></details>'
  :'<p class="meta">Only the founder login can change the UPI ID and these settings.</p>')+
 '<h4>Check it works</h4><div class="row"><label>Send a sample reminder to<input id="tTo" type="email" value="'+esc(me||"")+'" placeholder="you@gmail.com"></label></div>'+
 '<div class="acts"><button type="button" class="btn line" data-stest>Send test email</button><button type="button" class="btn line" data-scheck>Check delivery</button></div></article>'+
 apCard(it)+waCard(it)+'<article class="rcard"><h3>Rent due soon</h3>'+(up.length?'<ul class="hist">'+up.map(o=>{const d=dd(o.paid_until),b=remState(o,"before3"),w=remState(o,"due");
  const A=apOn(o),ab=A&&remState(o,"ap_predebit");
  const em=A?'<span class="meta">Autopay: '+fmt(A.amount)+' on '+esc(apNext(A))+(o.email?' · 3-day notice: '+(ab?ab[0].toLowerCase():"will send"):'')+'</span>':!o.email?'<span class="meta">No email</span>':d<0?'<span class="meta">Due-date email '+(w?w[0].toLowerCase():"not sent")+'</span>':'<span class="meta">3-day email: '+(b?b[0].toLowerCase():"will send")+' · due-date email: '+(w?w[0].toLowerCase():"will send")+'</span>';
  return '<li><span><b>'+esc(o.name)+'</b> · '+esc(o.code)+' · '+fmt(rentOf(o))+' · <span class="'+(d<0?"red":"")+'">'+esc(payTxt(o))+'</span><br>'+em+'</span>'+
   (!A&&(!o.email||d<0)?'<a class="btn line" target="_blank" rel="noopener" href="'+esc(waRem(o))+'">WhatsApp reminder</a>':'')+'</li>'}).join("")+'</ul>':'<p class="meta">No rent is due in the next 3 days, and nobody is more than a week late.</p>')+'</article>'+
 '<article class="rcard"><h3>Emails sent</h3>'+(rlog.length?'<ul class="hist">'+rlog.slice(0,40).map(x=>'<li><span>'+esc(dt(x.created_at))+' · '+esc(x.kind==="test"?"Test to "+x.email:name(x.order_id))+' · '+esc(KL[x.kind]||x.kind)+
  (x.status==="failed"&&x.error?'<br><span class="meta red">'+esc(String(x.error).slice(0,160))+'</span>':'')+'</span><span class="rs '+(RS[x.status]||["",""])[1]+'">'+esc((RS[x.status]||[x.status])[0])+'</span></li>').join("")+'</ul>':'<p class="meta">Nothing sent yet.</p>')+'</article>'}
function apCard(it){const L=Object.values(aps).flat(),n=s=>L.filter(a=>a.status===s).length,last=apEv[0],C=apConn;
 const chk=!C?'':C.checking?'<p class="meta">Checking…</p>':C.failed?'<p class="meta red">Couldn’t reach the razorpay-autopay function: deploy it in Supabase → Edge Functions first.</p>':
  '<ul class="chk">'+it(C.keys,C.keys?"Razorpay keys saved ("+(C.mode==="live"?"live":"test")+" mode)":"Razorpay keys not saved","Add RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET in Supabase → Edge Functions → Secrets.")+
  it(C.keys_work,C.keys_work?"Razorpay accepts the keys":"Razorpay didn’t accept the keys",esc(C.problem||"Check the key id and secret."))+
  it(C.webhook_secret,"Webhook secret saved","Add RAZORPAY_WEBHOOK_SECRET in Supabase → Edge Functions → Secrets: the same text you type in Razorpay → Webhooks.")+
  it(!!last,last?"Last message from Razorpay "+dt(last.received_at):"No message from Razorpay yet","Add the webhook in Razorpay → Accounts & Settings → Webhooks.")+'</ul>';
 return '<article class="rcard"><h3>Rent autopay (Razorpay)</h3><p class="meta">The customer approves a monthly UPI AutoPay, card or bank mandate once. Razorpay then debits the rent on the due date and it is recorded here by itself, with a receipt email. Set it up from an order: Autopay.</p>'+
  (apReady===false?'<p class="meta">Switches on after you run <b>supabase/upgrade.sql</b> again in Supabase → SQL Editor.</p>':
   '<p class="meta">'+n("active")+' on · '+n("authenticated")+' approved, first debit coming · '+n("created")+' waiting for the customer · '+(n("pending")+n("halted")+n("paused"))+' need attention</p>')+
  chk+'<div class="acts"><button type="button" class="btn line" data-apstat>Check Razorpay connection</button></div></article>'}
async function remCall(fn,args,okMsg){if(!live){toast("Works once the database is connected (demo mode)");return false}
 const {error}=await sb.rpc(fn,args);if(error){toast(error.message);return false}if(okMsg)toast(okMsg);await load(true);return true}
/* ---------- the map: every active order as a pin coloured by what needs doing ---------- */
let mapP=null,mapApi=null,hidden=new Set(),pickFor="";
const jit=c=>{let h=0;for(const ch of c)h=(h*31+ch.charCodeAt(0))>>>0;return[((h%1000)/1000-.5)*.012,(((h/1000|0)%1000)/1000-.5)*.012]};
const area=o=>PINS&&PINS[o.pincode]?PINS[o.pincode][2]:(o.city||"Pincode "+o.pincode);
function tipLines(o,approx){const st=stateOf(o),D=disc[o.id],oc=openC(o),run=runOf(o),n=(o.items||[]).reduce((a,i)=>a+(+i.qty||0),0);
 return [[o.code+" · "+SL[st],"h"],[o.name+" · "+area(o)+" "+o.pincode],[n+" item"+(n===1?"":"s")+" · "+fmt(rentOf(o))+" a month"+(D?" (founder discount)":"")],
  [o.status==="Delivered"?payTxt(o):"Status: "+o.status],oc.length?["Complaint: "+oc[0].note+" · "+ago(oc[0].opened_at),"w"]:null,
  run?["On "+run.van+(run.driver?" with "+run.driver:"")]:null,approx?["Approximate: centre of the pincode","m"]:null].filter(Boolean)}
function mapData(){const items=[];let missing=0;
 orders.filter(active).forEach(o=>{let la=o.lat,ln=o.lng,approx=false;
  if(la==null){const P=PINS&&PINS[o.pincode];if(!P){missing++;return}const j=jit(o.code);la=P[0]+j[0];ln=P[1]+j[1];approx=true}
  items.push({code:o.code,lat:+la,lng:+ln,approx,state:stateOf(o),area:area(o),tip:tipLines(o,approx),dir:o.lat!=null?[+o.lat,+o.lng]:null})});
 const vans=runs.filter(r=>!r.ended_at&&r.lat!=null).map(r=>({id:r.id,lat:+r.lat,lng:+r.lng,trail:r.trail||[],
  tip:[[r.van+(r.driver?" · "+r.driver:""),"h"],["Location "+(r.seen_at?ago(r.seen_at):"not shared yet")],[orders.filter(o=>o.run_id===r.id&&o.status!=="Delivered").length+" stops left"]]}));
 return{items,vans,missing}}
function legend(d){const k={};d.items.forEach(i=>k[i.state]=(k[i.state]||0)+1);
 $("legend").innerHTML=SO.map(s=>'<button type="button" data-hide="'+s+'" aria-pressed="'+!hidden.has(s)+'"><i style="--c:'+SC[s]+'"></i>'+SL[s]+' <b>'+(k[s]||0)+'</b></button>').join("");
 const A={};d.items.forEach(i=>{const a=A[i.area]=A[i.area]||{n:0,k:{},codes:[]};a.n++;a.k[i.state]=(a.k[i.state]||0)+1;a.codes.push(i.code)});
 const rows=Object.entries(A).sort((x,y)=>y[1].n-x[1].n).slice(0,14),max=rows.length?rows[0][1].n:1;
 $("areas").innerHTML=rows.map(([name,a])=>'<button type="button" class="arow" data-area="'+esc(name)+'"><span class="an">'+esc(name)+'</span><span class="abar" style="width:'+Math.max(8,a.n/max*100)+'%">'+
  SO.filter(s=>a.k[s]).map(s=>'<i style="flex:'+a.k[s]+';background:'+SC[s]+'" title="'+esc(SL[s]+": "+a.k[s])+'"></i>').join("")+'</span><b>'+a.n+'</b></button>').join("")||'<p class="meta">No active orders yet.</p>';
 $("mapNote").textContent=(d.items.filter(i=>i.approx).length?d.items.filter(i=>i.approx).length+" pin"+(d.items.filter(i=>i.approx).length>1?"s are":" is")+" approximate (pincode centre, dashed outline). ":"")+(d.missing?d.missing+" order"+(d.missing>1?"s":"")+" with an unknown pincode not shown.":"")}
function loadMap(){return mapP||(mapP=new Promise((ok,no)=>{for(const h of ["../vendor/leaflet/leaflet.css","../vendor/leaflet/markercluster.css"]){const l=document.createElement("link");l.rel="stylesheet";l.href=h;document.head.append(l)}
 const js=s=>new Promise((a,b)=>{const e=document.createElement("script");e.src=s;e.onload=a;e.onerror=()=>b(new Error("The map files didn’t load"));document.head.append(e)});
 js("../vendor/leaflet/leaflet.js").then(()=>js("../vendor/leaflet/markercluster.js")).then(()=>js("map.js")).then(()=>pinsP)
  .then(()=>{mapApi=window.RMap.mount($("map"),{onOpen:c=>{showView("list");openCard(c)},onPick:(c,la,ln)=>pickDone(c,la,ln),onHidePick:()=>{pickFor="";$("pickbar").hidden=true},onPickStart:c=>{pickFor=c;$("pickbar").hidden=false;$("pickTxt").textContent="Tap the exact delivery spot for "+c+" on the map."}});ok(mapApi)})
  .catch(e=>{mapP=null;no(e)})}))}
async function drawMap(){try{await loadMap()}catch(e){$("mapNote").textContent=e.message;return}const d=mapData();legend(d);mapApi.update(d,{hidden,grouped:$("grp").checked})}
function pickDone(code,la,ln){pickFor="";$("pickbar").hidden=true;if(!code)return;patch(code,{lat:+la.toFixed(6),lng:+ln.toFixed(6),loc_source:"team"})}
function openCard(code){filt="All";$("q").value="";open1=null;render();const el=$("o-"+code);if(el){el.scrollIntoView({behavior:"smooth",block:"center"});el.classList.add("new");setTimeout(()=>el.classList.remove("new"),2100)}}
function pollVans(){if(!live||!ops)return;sb.from("delivery_runs").select("*").is("ended_at",null).then(({data})=>{if(data){runs=runs.filter(r=>r.ended_at).concat(data);if(view==="map")drawMap()}})}
function showView(v){view=v;["list","map","runs","rem"].forEach(x=>{$("v-"+x).hidden=x!==v;document.querySelector('[data-view="'+x+'"]').setAttribute("aria-selected",x===v)});
 try{localStorage.setItem("rentilla-admin-view",v)}catch(e){}
 if(v==="map"){drawMap();pollVans()}if(v==="runs")renderRuns();if(v==="rem"){renderRem();loadCodes()}if(v==="list")render()}
/* ---------- customer profile (rentilla.in/profile/): details, documents, deposit/discount requests, login codes ---------- */
let profs={},docsBy={},profReady=null,waSet=null,codes={},codesAt=0;
const DOCN={aadhaar_front:"Aadhaar, front",aadhaar_back:"Aadhaar, back",pan:"PAN card",selfie:"Selfie",address_proof:"Address proof",office_id:"Office / college / business ID"};
async function loadProf(){if(!live)return;
 const r=await Promise.all([sb.from("customer_profiles").select("*"),sb.from("customer_docs").select("*"),sb.rpc("wa_setup")]);
 if(r.slice(0,2).some(x=>x.error)){profReady=false;return}profReady=true;profs={};docsBy={};
 r[0].data.forEach(p=>profs[p.phone]=p);r[1].data.forEach(d=>(docsBy[d.phone]=docsBy[d.phone]||[]).push(d));waSet=r[2].error?null:r[2].data}
function profScore(o){const P=profs[o.phone],D=docsBy[o.phone]||[];if(!P&&!D.length)return null;const Q=P||{};
 const det=!!(Q.name&&Q.work&&(Q.work==="Other"||Q.org_name)&&Q.home_address&&Q.emergency_name&&Q.emergency_phone),docs=D.filter(d=>d.checked!=="redo").length;
 const home=o.lat!=null&&(Q.owns_home||!!(Q.landlord_name&&Q.landlord_phone));return {det,docs,home}}
function badges(o){const S=profReady?profScore(o):null;
 return badges0(o)+
  (S?'<span class="bd prof">Profile: '+(S.det?"details ✓":"no details")+' · '+S.docs+'/6 documents'+(S.home?" · landlord ✓":"")+'</span>':"")}
function profPanel(o,close){const P=profs[o.phone]||{},D=docsBy[o.phone]||[],u=location.origin+"/profile/?o="+o.code,c=esc(o.code);
 const wa="https://wa.me/91"+o.phone+"?text="+encodeURIComponent("Hi "+firstName(o.name)+", please open your Rentilla profile to add your details and documents and set up rent autopay for order "+o.code+": "+u+(waSet&&waSet.on?" (log in with this mobile number, the code comes on WhatsApp).":" (log in with this mobile number, I’ll tell you the code)."));
 const row=(k,v)=>v?'<div><dt>'+k+'</dt><dd>'+esc(v)+'</dd></div>':"";
 return '<div class="pan"><h4>Customer profile <span class="meta">what the customer filled in on rentilla.in/profile/</span></h4>'+
  '<p class="meta">At delivery, send this link. The customer logs in with '+esc(o.phone)+' and a 6-digit code ('+(waSet&&waSet.on?'on WhatsApp':'you read it out')+'), then adds details, documents and location, and starts autopay.</p>'+
  '<input readonly class="lnkbox" aria-label="Profile link" value="'+esc(u)+'"><div class="acts"><button type="button" class="btn" data-copy="'+esc(u)+'">Copy link</button><a class="btn line" target="_blank" rel="noopener" href="'+esc(wa)+'">Send on WhatsApp</a></div>'+
  (isF()?'<h5>Login code <span class="meta">only your login sees it</span></h5><div data-lc="'+esc(o.phone)+'">'+codeHtml(o.phone)+'</div>':'')+
  '<h5>Rent &amp; deposit <span class="meta">the customer sees these on their page</span></h5><p class="money" style="margin:4px 0">'+money(o)+'</p>'+
  (isF()?'<div class="acts"><button type="button" class="btn line" data-op="disc" data-code="'+c+'">Change discount or deposit</button></div>':'<p class="meta">Only the founder login can change the rent or deposit.</p>')+
  '<h5>Details</h5>'+(profs[o.phone]?'<dl class="kv">'+row("Name",P.name)+row("Email",P.email)+row("Other mobile",P.alt_phone)+row("Work",[P.work,P.org_name,P.designation].filter(Boolean).join(" · "))+
   row(P.work==="Business"?"Business address":P.work==="Student"?"College address":"Office address",P.office_address)+row("About the business",P.business_details)+row("Permanent address",P.home_address)+
   row("Emergency contact",[P.emergency_name,P.emergency_relation,P.emergency_phone].filter(Boolean).join(" · "))+row("Landlord",P.owns_home?"Owns the home":[P.landlord_name,P.landlord_phone].filter(Boolean).join(" · "))+'</dl>'
   :'<p class="meta">Not filled in yet.</p>')+
  '<h5>Documents</h5><ul class="hist">'+Object.keys(DOCN).map(k=>{const d=D.find(x=>x.kind===k),key=esc(o.phone+"|"+k);
   return '<li><span><b>'+DOCN[k]+'</b> <span class="meta">'+(d?esc(dt(d.uploaded_at))+(d.checked==="ok"?" · ✓ checked by "+esc((d.checked_by||"").split("@")[0]):d.checked==="redo"?" · asked again"+(d.note?": "+esc(d.note):""):""):"not uploaded")+'</span></span>'+
    (d?'<span class="res"><button type="button" class="btn line" data-kyc="'+esc(d.path)+'">View</button>'+(d.checked!=="ok"?'<button type="button" class="lnk" style="color:var(--green)" data-dok="'+key+'">Looks right</button>':'')+'<button type="button" class="lnk" data-dredo="'+key+'">Ask again</button></span>':'')+'</li>'}).join("")+'</ul>'+
  (D.length?'<div class="row"><label><span>Note for “Ask again” <span class="meta">(the customer sees it)</span></span><input id="docNote" maxlength="300" placeholder="e.g. the PAN photo is blurred"></label></div>':'')+
  '<div class="acts">'+close+'</div></div>'}
/* login codes the customer asked for in the last 5 minutes (founder only): read out at delivery, or send only to the same number */
async function loadCodes(){if(!live||!isF())return;const {data,error}=await sb.rpc("login_codes_now",{p_phone:null});if(error)return;
 codes={};(data||[]).forEach(c=>codes[c.phone]=c);codesAt=Date.now();paintCodes()}
const codeLeft=c=>Math.max(0,c.left_s-Math.round((Date.now()-codesAt)/1000)),code6=c=>esc(String(c.code).replace(/^(\d{3})(\d{3})$/,"$1 $2")),
 mins=s=>(s>=60?Math.floor(s/60)+" min ":"")+(s%60)+" s left";
function codeHtml(ph){const c=codes[ph];
 if(!live)return '<p class="lcode"><b>482 913</b> <span class="meta">4 min 12 s left (sample)</span></p>';
 if(!c||!codeLeft(c))return '<p class="meta">No code asked for in the last 5 minutes. When the customer taps <b>'+(waSet&&waSet.on?'Send code on WhatsApp':'Get my login code')+'</b>, it shows here within a few seconds.</p>';
 return '<p class="lcode"><b>'+code6(c)+'</b> <span class="meta">'+mins(codeLeft(c))+'</span></p><p class="meta">Tell it to the customer in person, or send it only to '+esc(ph)+' on WhatsApp.</p>'}
function codeList(){const L=Object.values(codes).filter(codeLeft);if(!L.length)return '<p class="meta">No login codes asked for in the last 5 minutes.</p>';
 return '<ul class="hist">'+L.map(c=>'<li><span><b class="lcode">'+code6(c)+'</b> · '+esc(c.phone)+(c.name?' · '+esc(c.name):'')+'</span><span class="meta">'+mins(codeLeft(c))+'</span></li>').join("")+'</ul>'}
function paintCodes(){document.querySelectorAll("[data-lc]").forEach(e=>e.innerHTML=codeHtml(e.dataset.lc));document.querySelectorAll("[data-lcall]").forEach(e=>e.innerHTML=codeList())}
async function checkDoc(key,ok){if(!live){toast("Works once the database is connected (demo mode)");return}const [ph,kind]=key.split("|"),note=ok?null:(($("docNote")||{}).value||"").trim()||null;
 if(!ok&&!note){toast("Write what’s wrong in the note box first, so the customer knows");return}
 const {error}=await sb.rpc("check_doc",{p_phone:ph,p_kind:kind,p_ok:ok,p_note:note});if(error){toast(error.message);return}toast(ok?"Marked as checked":"The customer will be asked to upload it again");await load(true)}
function waCard(it){const W=waSet;
 if(!W)return '<article class="rcard"><h3>Login codes</h3><p class="meta">For the customer profile page. Switches on after you run <b>supabase/upgrade.sql</b> again in Supabase → SQL Editor.</p></article>';
 const F=isF(),P=W.token_saved||W.phone_id||W.number?W.provider:"msg91",M=P==="msg91",tokOk=!!W.token_saved&&W.token_provider===P,
  last=(W.recent||[]).find(x=>x.status!=="blocked"&&x.status!=="team"),hid=k=>k===P?'':' hidden',num=String(W.number||"918510006470").replace(/^91/,"");
 return '<article class="rcard"><h3>Login codes</h3><p class="meta">Customers log in to rentilla.in/profile/ with their mobile number and a 6-digit code. '+
  (W.on?'The code goes to them on WhatsApp'+(W.provider==="msg91"?' through MSG91':'')+', and also shows in their order’s Customer profile for you.':'WhatsApp codes are off, so each code shows here and in the order’s Customer profile for you to read out.')+'</p>'+
  (F?'<h4>Codes right now <span class="meta">last 5 minutes, only your login sees them</span></h4><div data-lcall>'+codeList()+'</div>':'')+
  '<ul class="chk">'+it(!!W.ready,W.ready?(W.provider==="msg91"?"MSG91 connected: "+W.number:"Meta connected: phone number ID "+W.phone_id):(M?"MSG91 not connected yet":"Meta not connected yet"),
   M?"In MSG91 → WhatsApp, connect your number with “WhatsApp Business App” (coexistence), then save the number and the MSG91 authkey below.":"Meta → WhatsApp Manager: save the phone number ID and a permanent access token below.")+
  it(!!(last&&last.status==="sent"),last?(last.status==="sent"?"Last code reached "+(W.provider==="msg91"?"MSG91":"WhatsApp")+" "+dt(last.at):last.status==="queued"?"Last code is on its way: press Check delivery":"Last code failed: "+(last.error||"")):"No WhatsApp code sent yet","Send a test code below and check it arrives on WhatsApp.")+
  it(!!W.on,W.on?"Customers get their code on WhatsApp":"WhatsApp codes are off for customers","Tick “Send login codes to customers on WhatsApp” once a test code arrives.")+'</ul>'+
  '<p class="meta">Last 24 hours: '+esc(W.sent_24h)+' on WhatsApp, '+esc(W.team_24h||0)+' shown to you · template “'+esc(W.template)+'” ('+esc(W.lang)+')</p>'+
  (F?'<h4>Settings <span class="meta">only the founder login can change these</span></h4>'+
   '<div class="row"><label>Send codes through<select id="waProv"><option value="msg91"'+(M?" selected":"")+'>MSG91: your WhatsApp Business number (coexistence)</option><option value="meta"'+(M?"":" selected")+'>Meta Cloud API: a number used only for the API</option></select></label></div>'+
   '<div class="row" data-wp="msg91"'+hid("msg91")+'><label>WhatsApp number connected in MSG91<input id="waNum" inputmode="tel" value="'+esc(num)+'"></label><label>Template namespace <span class="meta">(if MSG91 asks for it)</span><input id="waNs" value="'+esc(W.namespace||"")+'" autocapitalize="off" spellcheck="false"></label></div>'+
   '<div class="row" data-wp="meta"'+hid("meta")+'><label>Phone number ID<input id="waPid" inputmode="numeric" value="'+esc(W.phone_id||"")+'" placeholder="e.g. 123456789012345"></label></div>'+
   '<div class="row"><label>Template name<input id="waTpl" value="'+esc(W.template||"rentilla_login")+'" autocapitalize="off" spellcheck="false"></label><label>Language code<input id="waLang" value="'+esc(W.lang||"en")+'" autocapitalize="off" spellcheck="false"></label></div>'+
   '<details class="fix"'+(tokOk?'':' open')+'><summary>'+(tokOk?"Replace the key":"Add the key")+'</summary><div class="row"><label><span data-wp="msg91"'+hid("msg91")+'>MSG91 authkey</span><span data-wp="meta"'+hid("meta")+'>WhatsApp access token</span><input id="waTok" type="password" autocomplete="off" spellcheck="false"></label></div>'+
   '<p class="meta">Stored encrypted in Supabase Vault. Nobody can read it back from the website, including the team.</p></details>'+
   '<label class="pick"><input type="checkbox" id="waOn"'+(W.on?" checked":"")+'> Send login codes to customers on WhatsApp</label><div class="acts"><button type="button" class="btn" data-wasave>Save</button></div>'+
   '<h4>Check it works</h4><div class="row"><label>Send a test code to<input id="waTo" inputmode="tel" placeholder="10-digit mobile"></label></div><div class="acts"><button type="button" class="btn line" data-watest>Send test code</button><button type="button" class="btn line" data-wacheck>Check delivery</button></div>'
  :'<p class="meta">Only the founder login can change these settings.</p>')+
 ((W.recent||[]).length?'<ul class="hist">'+W.recent.slice(0,8).map(x=>'<li><span>'+esc(dt(x.at))+' · '+esc(x.phone)+(x.kind==="test"?" · test":"")+(x.error?'<br><span class="meta'+(x.status==="failed"?" red":"")+'">'+esc(String(x.error).slice(0,160))+'</span>':'')+'</span>'+
  '<span class="rs '+({sent:"ok",queued:"wait",failed:"bad",blocked:"warn"}[x.status]||"")+'">'+esc({sent:"Sent",queued:"Sending",failed:"Failed",blocked:"Blocked",team:"Shown to you"}[x.status]||x.status)+'</span></li>').join("")+'</ul>':'')+'</article>'}
/* ---------- events ---------- */
document.addEventListener("change",e=>{const s=e.target.closest("[data-st]");if(s){const o=byCode(s.dataset.st),ch={status:s.value};if(on()&&s.value==="Delivered"&&o&&!o.rent_start)ch.rent_start=isoToday();patch(s.dataset.st,ch);
  if(o&&["Returned","Cancelled"].includes(s.value)&&apOf(o))apCall("cancel",{code:o.code,reason:"Rental ended ("+s.value+")"},"Autopay cancelled too, so "+firstName(o.name)+" isn’t debited again");return}
 const k=e.target.closest("[data-sel]");if(k){k.checked?sel.add(k.dataset.sel):sel.delete(k.dataset.sel);selBar();return}
 if(e.target.id==="waProv"){document.querySelectorAll("[data-wp]").forEach(x=>x.hidden=x.dataset.wp!==e.target.value);return}
 if(e.target.id==="grp")drawMap()});
document.addEventListener("input",e=>{const id=e.target.id;if(id==="dAmt"||id==="dDep"){const o=byCode($("dAmt").dataset.of),v=Math.round(+$("dAmt").value);
 if(id==="dDep")$("dDep").dataset.touched="1";else if(!$("dDep").dataset.touched)$("dDep").value=v*2;const dp=Math.round(+$("dDep").value);
 $("dCalc").textContent=discCalc(o,v,dp);$("dSave").textContent="Save "+fmt(v)+"/month, deposit "+fmt(dp);
 document.querySelectorAll("[data-round]").forEach(b=>b.setAttribute("aria-pressed",+b.dataset.round===v));document.querySelectorAll("[data-depm]").forEach(b=>b.setAttribute("aria-pressed",dp===v*+b.dataset.depm))}});
document.addEventListener("focusout",e=>{const n=e.target.closest("[data-note]");if(n){const o=byCode(n.dataset.note);if(o&&(o.admin_note||"")!==n.value)patch(n.dataset.note,{admin_note:n.value})}});
document.addEventListener("click",async e=>{const t=e.target.closest("button,a");if(!t)return;const d=t.dataset,o=d.code?byCode(d.code):null;
 if(d.f){filt=d.f;render();return}
 if(d.view){showView(d.view);return}
 if(d.op){open1=open1&&open1.code===d.code&&open1.op===d.op?null:{code:d.code,op:d.op};armed="";render();const p=document.querySelector(".pan input,.pan select");if(p&&open1)p.focus({preventScroll:true});if(open1&&open1.op==="prof")loadCodes();return}
 if("close" in d){open1=null;render();return}
 if(d.round){$("dAmt").value=d.round;$("dAmt").dispatchEvent(new Event("input",{bubbles:true}));return}
 if("depm" in d){$("dDep").value=Math.round(+$("dAmt").value)*+d.depm;$("dDep").dispatchEvent(new Event("input",{bubbles:true}));return}
 if(d.dsave){saveDisc(byCode(d.dsave));return}if(d.ddel){delDisc(byCode(d.ddel));return}
 if(d.psave){savePay(byCode(d.psave));return}if(d.pdel){delPay(d.pdel);return}
 if(d.pdates){const s=$("pStart").value||null,u=$("pUntil").value||null;open1=null;patch(d.pdates,{rent_start:s,paid_until:u});return}
 if(d.apnew){t.disabled=true;const r=await apCall("create",{code:d.apnew,count:+(($("apCount")||{}).value)||24});t.disabled=false;
  if(r&&r.ok)toast(r.email==="queued"?"Autopay link made and emailed. You can also send it on WhatsApp.":"Autopay link made. Send it on WhatsApp.");return}
 if(d.apcan){if(armed!=="ap"+d.apcan){armed="ap"+d.apcan;render();return}armed="";const r=await apCall("cancel",{code:d.apcan,reason:"Cancelled by "+((me||"").split("@")[0]||"the team")});
  if(r&&r.ok)toast("Autopay cancelled: no more debits");return}
 if(d.apref){const r=await apCall("refresh",{code:d.apref});if(r&&r.ok)toast("Up to date with Razorpay"+(r.recorded?": "+r.recorded+" missed debit"+(r.recorded>1?"s":"")+" recorded":""));return}
 if(d.apsend){remCall("autopay_resend_invite",{p_id:d.apsend},"Link emailed again");return}
 if("apstat" in d){apConn={checking:true};renderRem();const r=await apCall("status",{},"",false);apConn=r||{failed:true};renderRem();return}
 if(d.dok){checkDoc(d.dok,true);return}if(d.dredo){checkDoc(d.dredo,false);return}
 if("wasave" in d){if(!live){toast("Works once the database is connected (demo mode)");return}const pv=$("waProv").value,
  a={provider:pv,number:$("waNum").value,namespace:$("waNs").value.trim(),phone_id:$("waPid").value.trim(),template:$("waTpl").value.trim(),lang:$("waLang").value.trim(),token:$("waTok").value.trim()||null,on:$("waOn").checked};
  t.disabled=true;const {data,error}=await sb.rpc("save_whatsapp",{p:a});t.disabled=false;if(error){toast(error.message);return}
  toast("Saved"+(a.token?", key stored in Vault":"")+(data&&data.on?". Customers now get their code on WhatsApp":a.on?". WhatsApp codes stay off until the "+(pv==="msg91"?"MSG91 authkey":"access token")+" is saved":". Codes show here for you to read out"));await load(true);return}
 if("watest" in d){remCall("wa_test",{p_to:$("waTo").value},"Test code sent. Check the phone, and press Check delivery in a few seconds.");return}
 if("wacheck" in d){await loadProf();renderRem();toast("Updated");return}
 if(d.csave){saveComp(byCode(d.csave));return}if(d.resolve){resolveComp(d.resolve);return}
 if(d.copy){copy(d.copy);return}
 if(d.mktrk){patch(d.mktrk,{track_id:crypto.randomUUID()});return}
 if(d.lsave){const m=($("lPaste").value||"").match(/(-?\d{1,2}\.\d+)\s*[, ]\s*(-?\d{2,3}\.\d+)/);if(!m||+m[1]<6||+m[1]>38||+m[2]<68||+m[2]>98){toast("Paste coordinates like 28.4595, 77.0266");return}
  open1=null;patch(d.lsave,{lat:+(+m[1]).toFixed(6),lng:+(+m[2]).toFixed(6),loc_source:"team"});return}
 if(d.setloc){const c=d.setloc;open1=null;showView("map");await loadMap().catch(()=>{});pickFor=c;$("pickbar").hidden=false;$("pickTxt").textContent="Tap the exact delivery spot for "+c+" on the map.";
  if(mapApi)mapApi.pick(c);return}
 if(d.pickx!==undefined){pickFor="";$("pickbar").hidden=true;if(mapApi)mapApi.pick("");return}
 if(d.hide){hidden.has(d.hide)?hidden.delete(d.hide):hidden.add(d.hide);drawMap();return}
 if(d.area){const codes=mapData().items.filter(i=>i.area===d.area).map(i=>i.code);if(mapApi)mapApi.fit(codes);return}
 if(d.runmap){showView("map");await loadMap().catch(()=>{});if(mapApi)mapApi.fitRun(d.runmap,orders.filter(x=>x.run_id===d.runmap).map(x=>x.code));return}
 if(d.endrun){endRun(d.endrun);return}
 if("ssave" in d){const on_=$("sOn").checked;if(on_&&!(rset||{}).key_saved)toast("Saved. Reminders start once the Resend key is saved too.");
  remCall("save_settings",{p_upi:$("sUpi").value,p_payee:$("sPayee").value,p_on:on_},on_?"Saved: reminders are on":"Saved: reminders are off");return}
 if("skey" in d){const k=$("sKey").value.trim();if(!k){toast("Paste the key from Resend first");return}remCall("save_resend_key",{p_key:k},"Email key saved");return}
 if("stest" in d){remCall("send_test_reminder",{p_to:$("tTo").value},"Test email handed to Resend. Check that inbox in a minute, then press Check delivery.");return}
 if("scheck" in d){remCall("check_reminders",{},"Delivery status updated");return}
 if(t.id==="runStart"){$("runForm").hidden=false;$("rVan").focus();return}
 if(t.id==="selClear"){sel.clear();$("runForm").hidden=true;render();return}
 if(t.id==="rGo"){createRun();return}
 const k=t.closest("[data-kyc]");if(k){if(!live){toast("Documents open once the database is connected");return}
  const {data,error}=await sb.storage.from("kyc").createSignedUrl(k.dataset.kyc,300);if(error){toast(error.message);return}
  const a=document.createElement("a");a.href=data.signedUrl;a.target="_blank";a.rel="noopener";a.click()}});
$("q").addEventListener("input",()=>render());$("refresh").addEventListener("click",()=>load(true));
$("csv").addEventListener("click",()=>{const cols=["code","created_at","status","name","phone","email","address","city","pincode","monthly_rent","deposit","due_on_delivery","utm_source","utm_campaign"];
 const rows=[cols.concat(["final_rent","rent_start","paid_until","payment_state","autopay","items"]).join(",")].concat(orders.map(o=>cols.map(c=>o[c]).concat([rentOf(o),o.rent_start,o.paid_until,on()&&active(o)?SL[stateOf(o)]:"",apOf(o)?APS[apOf(o).status][0]:"",(o.items||[]).map(i=>i.qty+"x "+i.name).join("; ")])
  .map(v=>'"'+String(v??"").replace(/"/g,'""')+'"').join(",")));
 const b=new Blob([rows.join("\n")],{type:"text/csv"});const a=document.createElement("a");a.href=URL.createObjectURL(b);a.download="rentilla-orders.csv";a.click()});
let pinsP=null;
function start(){$("lf").hidden=true;$("app").hidden=false;$("sp").hidden=false;
 pinsP=pinsP||fetch("../js/pincodes.json").then(r=>r.json()).then(p=>{PINS=p}).catch(()=>{});
 let v="list";try{v=localStorage.getItem("rentilla-admin-view")||"list"}catch(e){}if(!["list","map","runs","rem"].includes(v))v="list";
 load().then(()=>showView(v));clearInterval(timer);timer=setInterval(()=>{if(document.visibilityState!=="hidden")load()},30000);
 setInterval(()=>{if(view==="map"&&document.visibilityState!=="hidden")pollVans()},10000);
 liveVisitors();clearInterval(lvT);lvT=setInterval(liveVisitors,15000);
 setInterval(()=>{if(!document.querySelector("[data-lc],[data-lcall]"))return;if(live&&isF()&&document.visibilityState!=="hidden")loadCodes();else paintCodes()},4000);
 if(live)sb.channel("orders").on("postgres_changes",{event:"INSERT",schema:"public",table:"orders"},()=>load())
  .on("postgres_changes",{event:"*",schema:"public",table:"customer_docs"},()=>load())
  .on("postgres_changes",{event:"*",schema:"public",table:"customer_profiles"},()=>load()).subscribe()}
if(!live){$("demo").hidden=false;$("logout").hidden=true;start()}
else{sb.auth.getSession().then(({data})=>{if(data.session){me=(data.session.user.email||"").toLowerCase();start()}else $("lf").hidden=false});
 $("lf").addEventListener("submit",async e=>{e.preventDefault();$("lerr").textContent="";
  const {data,error}=await sb.auth.signInWithPassword({email:$("le").value.trim(),password:$("lp").value});if(error)$("lerr").textContent=error.message;else{me=(data.user&&data.user.email||$("le").value).trim().toLowerCase();start()}});
 $("logout").addEventListener("click",async()=>{await sb.auth.signOut();location.reload()})}
}
