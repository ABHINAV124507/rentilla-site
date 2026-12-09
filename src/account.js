{
/* Customer profile page (/profile/): log in with a mobile number and a 6-digit code on WhatsApp, then everything
   for one order: deposit & discount request, details, documents, address + location + landlord, rent autopay.
   Database: src/account.sql (my_* functions). ?o=RNT-XXXXXX opens that order, ?demo shows sample data. */
const RC=window.RENTILLA_CONFIG||{};
const CFG=Object.assign(__CFG__, RC.supabaseUrl&&RC.supabaseAnonKey?{url:RC.supabaseUrl,key:RC.supabaseAnonKey}:{}), P=__ITEMS__, CATS=__CATS__;
const MIN=__MIN__,NEAR=__NEAR__,OK=__OK__,RZP=__RZP__;
const zone=p=>!/^[1-9][0-9]{5}$/.test(p)?"":NEAR.test(p)?"near":OK.test(p)?"far":"out";
const $=id=>document.getElementById(id), fmt=n=>"₹"+Math.round(n).toLocaleString("en-IN");
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";");
const qs=new URLSearchParams(location.search), DEMO=qs.has("demo"), live=!!(CFG.url&&CFG.key)&&!DEMO;
const WA="https://wa.me/"+CFG.wa, ten=v=>{const d=String(v||"").replace(/\D/g,"").replace(/^(?:91|0)(?=\d{10}$)/,"");return /^[6-9]\d{9}$/.test(d)?d:""};
const dstr=d=>d?new Date(String(d).slice(0,10)+"T00:00:00").toLocaleDateString("en-IN",{day:"numeric",month:"short",year:"numeric"}):"";
const spaced=p=>String(p).replace(/^(\d{5})(\d{5})$/,"$1 $2");
let sb=null,A=null,cur=null,openK=null,phone="",tmr=null,pmap=null,PINC=null,pmapP=null;
function toast(t){const d=document.createElement("div");d.className="toast";d.setAttribute("role","status");d.textContent=t;document.body.append(d);setTimeout(()=>d.remove(),3800)}
function says(x){const m=String(x&&x.message||x||"");
 if(/Failed to fetch|NetworkError|Load failed/i.test(m))return"No connection. Please check your internet and try again.";
 if(/Signups? not allowed|signups are disabled|phone provider|Phone logins? (are|is) disabled|sms_send_failed|Error sending/i.test(m))return"Logging in with a mobile number isn’t open yet. Please WhatsApp us.";
 if(/JWT|not authenticated|log in/i.test(m))return"Please log in again.";
 return m.replace(/^(Error|Hook):\s*/,"")||"Something went wrong. Please try again."}
async function rpc(fn,args){const {data,error}=await sb.rpc(fn,args||{});if(error)throw new Error(error.message);return data}

/* ---------------- login: mobile number, then the code from WhatsApp ---------------- */
function waitResend(s){const b=$("resend");let n=s;clearInterval(tmr);const t=()=>{b.disabled=n>0;b.textContent=n>0?"Send again in "+n+" s":"Send the code again";if(n<=0)clearInterval(tmr);n--};t();tmr=setInterval(t,1000)}
async function sendCode(again){const e=again?$("e2"):$("e1");e.textContent="";if(!again)phone=ten($("ph").value);
 if(!phone){e.textContent="Please enter your 10-digit mobile number.";return}
 const b=again?$("resend"):$("b1");b.disabled=true;const was=b.textContent;b.textContent="Sending…";
 try{if(live){const {error}=await sb.auth.signInWithOtp({phone:"+91"+phone});if(error)throw error}
  $("f1").hidden=true;$("f2").hidden=false;$("sentTo").innerHTML="We’ve sent a 6-digit code on WhatsApp to <b>+91 "+esc(spaced(phone))+"</b>. Open the message from Rentilla and copy the code.";
  if(!again){$("otp").value="";$("otp").focus()}else toast("New code sent");waitResend(60)}
 catch(x){e.textContent=says(x);b.disabled=false;b.textContent=was}
 finally{if(!again){b.disabled=false;b.textContent=was}}}
async function verify(){if(verify.busy)return;const e=$("e2");e.textContent="";const t=$("otp").value.replace(/\D/g,"");
 if(t.length!==6){e.textContent="Enter the 6-digit code from WhatsApp.";return}
 const b=$("b2");b.disabled=true;b.textContent="Checking…";verify.busy=true;
 try{if(live){const {error}=await sb.auth.verifyOtp({phone:"+91"+phone,token:t,type:"sms"});if(error)throw error}await enter()}
 catch(x){e.textContent=/expired|invalid|token/i.test(x&&x.message||"")?"That code didn’t work. Check it, or send a new one.":says(x)}
 finally{verify.busy=false;b.disabled=false;b.textContent="Log in"}}
async function enter(){$("login").hidden=true;$("acct").hidden=false;$("hsub").textContent="Everything for your rental in one place.";await loadAcct()}
function showLogin(){$("acct").hidden=true;$("shop").hidden=true;$("login").hidden=false;$("f1").hidden=false;$("f2").hidden=true;$("hsub").textContent="Log in with your mobile number to see your order, add your details and set up rent autopay."}

/* ---------------- the account ---------------- */
async function loadAcct(sel){
 if(live){try{A=await rpc("my_account")}catch(x){if(/log in/i.test(x.message)){await sb.auth.signOut();showLogin();return}toast(says(x));return}}
 else A=A||demoAcct();
 if(sel)cur=sel;
 const want=(qs.get("o")||"").toUpperCase();
 if(!A.orders.some(o=>o.code===cur))cur=((want&&A.orders.find(o=>o.code===want))||A.orders[0]||{}).code||null;
 if(want&&!A.orders.some(o=>o.code===want)&&!loadAcct.warned){loadAcct.warned=1;toast("Order "+want+" isn’t on this mobile number. Log in with the number used for that order.")}
 render()}
const ON=["created","authenticated","active","pending","halted","paused"],EDIT=["New","KYC pending","KYC verified","Order in process"];
const DOCS=[["aadhaar_front","Aadhaar card, front"],["aadhaar_back","Aadhaar card, back"],["pan","PAN card"],["selfie","A selfie","A clear photo of your face"],
 ["address_proof","Rent agreement or electricity bill","Proof of the delivery address"],["office_id","Office ID, college ID or business proof","For a business: visiting card, GST or shop registration"]];
const rentOf=o=>o.final?o.final.rent:o.monthly_rent, depOf=o=>o.final?o.final.deposit:o.deposit;
function cards(o,pr){const R=o.request,AP=o.autopay,lock=AP&&ON.includes(AP.status),docs=A.docs||[],dk=k=>docs.find(d=>d.kind===k);
 const out=[],pill=(t,c)=>[t,c];
 /* 1. the order */
 const items=(o.items||[]).map(i=>'<div><span>'+esc(i.qty)+' × '+esc(i.name)+'</span><span>'+fmt(i.price*i.qty)+'</span></div>').join("");
 out.push({k:"order",t:"Your order",done:true,p:pill(o.status==="New"?"Placed":o.status,"ok"),b:
  '<div class="lines">'+items+'</div><dl class="tot"><dt>Monthly rent <span class="mut">(6-month lock-in)</span></dt><dd class="big">'+fmt(rentOf(o))+(rentOf(o)<o.monthly_rent?' <s class="mut">'+fmt(o.monthly_rent)+'</s>':'')+'</dd>'+
  '<dt>Refundable deposit</dt><dd>'+fmt(depOf(o))+'</dd><dt>Pay after installation</dt><dd>'+fmt(rentOf(o)+depOf(o))+'</dd></dl>'+
  '<p class="hint">Order '+esc(o.code)+' · placed '+esc(dstr(o.created_at))+(o.delivery_date?' · delivery '+esc(dstr(o.delivery_date)):'')+(o.paid_until?' · rent paid until '+esc(dstr(o.paid_until)):'')+'</p>'+
  '<div class="acts2">'+(o.track_id?'<a class="btn line" href="../track/?t='+encodeURIComponent(o.track_id)+'">Track your order</a>':'')+
  '<a class="btn line" href="'+WA+'?text='+encodeURIComponent("Hi Rentilla, about my order "+o.code+": ")+'">WhatsApp us to change items</a></div>'});
 /* 2. deposit and discount */
 const m=R?R.deposit_months:2,pct=R?+R.discount_pct:0,st=!R||R.status==="none"?pill("Standard","ok"):R.status==="pending"?pill("Waiting for approval","wait"):
  R.status==="approved"?pill("Approved","ok"):R.status==="changed"?pill("Approved with changes","ok"):pill("Not approved","bad");
 const dec=R&&R.status!=="none"&&R.status!=="pending"?'<p class="note '+(R.status==="refused"?"bad":"")+'">'+(R.status==="refused"?"Our team couldn’t approve this request.":"Our team approved: rent <b>"+fmt(rentOf(o))+"</b> a month and a deposit of <b>"+fmt(depOf(o))+"</b>.")+(R.note?" "+esc(R.note):"")+'</p>':
  R&&R.status==="pending"?'<p class="note wait">Sent to our team on '+esc(dstr(R.asked_at))+'. You’ll see the answer here, usually the same day.</p>':'';
 out.push({k:"money",t:"Deposit &amp; discount",done:!R||R.status!=="pending",p:st,b:dec+(lock?'<p class="note">Autopay is set up for this order, so the rent and deposit are fixed. WhatsApp us to change them.</p>':
  '<fieldset class="opts"><legend>Refundable security deposit</legend>'+[2,1,0].map(n=>'<label class="opt"><input type="radio" name="dep" value="'+n+'"'+(n===m?" checked":"")+'><span><b>'+(n===2?"2 months’ rent":n===1?"1 month’s rent":"No deposit")+' <i data-depamt="'+n+'"></i></b><small>'+(n===2?"Standard: accepted straight away":"Needs approval from our team")+'</small></span></label>').join("")+'</fieldset>'+
  '<label class="lbl"><span>Discount you’d like <span class="hint">(optional)</span></span><span class="pct"><input id="dPct" type="number" inputmode="decimal" min="0" max="50" step="0.5" value="'+(pct||"")+'" placeholder="0"><span>%</span></span></label>'+
  '<label class="lbl"><span>Why are you asking? <span class="hint">(needed for a discount: e.g. staying 12 months, referred by a friend, student)</span></span><textarea id="dWhy" maxlength="300">'+esc(R&&R.reason||"")+'</textarea></label>'+
  '<p class="calc" id="dCalc" aria-live="polite"></p><p class="err" id="eM" role="alert"></p><button type="button" class="btn" data-save="money">Save</button>')});
 /* 3. details */
 const w=pr.work||"",dDone=!!(pr.name&&w&&(w==="Other"||pr.org_name)&&pr.home_address&&pr.emergency_name&&pr.emergency_phone);
 const f=(id,label,val,x)=>'<label class="lbl"'+(x&&x.w?' data-w="'+x.w+'"':'')+'><span>'+label+(x&&x.opt?' <span class="hint">(optional)</span>':'')+'</span>'+
  (x&&x.area?'<textarea id="'+id+'" maxlength="'+(x.max||400)+'">'+esc(val||"")+'</textarea>':'<input id="'+id+'" value="'+esc(val||"")+'"'+(x&&x.tel?' type="tel" inputmode="tel" maxlength="14" placeholder="10-digit mobile"':' maxlength="'+(x&&x.max||100)+'"')+(x&&x.ac?' autocomplete="'+x.ac+'"':'')+(x&&x.email?' type="email" inputmode="email"':'')+'>')+'</label>';
 out.push({k:"details",t:"Your details",done:dDone,p:dDone?pill("Done","ok"):pill("To do","todo"),b:'<div class="fm">'+
  '<div class="two">'+f("pName","Full name (as on your ID)",pr.name,{ac:"name"})+f("pEmail","Email",pr.email,{opt:1,email:1,ac:"email",max:200})+'</div>'+
  f("pAlt","Another mobile number",pr.alt_phone,{opt:1,tel:1})+
  '<label class="lbl"><span>What do you do?</span><select id="pWork"><option value="">Choose…</option>'+["Salaried","Business","Student","Other"].map(x=>'<option'+(x===w?" selected":"")+'>'+x+'</option>').join("")+'</select></label>'+
  '<div class="two">'+f("pOrg",'<span data-l="org">Company name</span>',pr.org_name,{w:"SBT",max:150})+f("pDes","Designation",pr.designation,{w:"S",opt:1})+'</div>'+
  f("pOff",'<span data-l="off">Office address</span>',pr.office_address,{w:"SBT",area:1,opt:1})+
  f("pBiz","About your business <span class=\"hint\">(what it does, GSTIN if you have one)</span>",pr.business_details,{w:"B",area:1,max:500,opt:1})+
  f("pHome","Permanent home address",pr.home_address,{area:1})+
  '<p class="sub">Emergency contact <span class="hint">(a family member or friend we can call if we can’t reach you)</span></p>'+
  '<div class="two">'+f("pEmN","Name",pr.emergency_name)+f("pEmR","Relation",pr.emergency_relation,{opt:1,max:50})+'</div>'+f("pEmP","Their mobile number",pr.emergency_phone,{tel:1})+
  '<p class="err" id="eD" role="alert"></p><button type="button" class="btn" data-save="details">Save details</button></div>'});
 /* 4. documents */
 const need=DOCS.filter(([k])=>k!=="office_id"||w!=="Other"),have=need.filter(([k])=>dk(k)&&dk(k).checked!=="redo").length,redo=docs.some(d=>d.checked==="redo");
 out.push({k:"docs",t:"Documents",done:have===need.length,p:redo?pill("Upload again","bad"):have===need.length?pill("Done","ok"):pill(have+" of "+need.length,"todo"),b:
  '<p class="hint">Photos or PDFs, up to 8 MB each. They’re stored privately and seen only by the Rentilla team.</p>'+DOCS.map(([k,n,h])=>{const d=dk(k);
   const s=!d?'<small>'+esc(h||"Not uploaded yet")+'</small>':d.checked==="redo"?'<small class="red">Please upload again'+(d.note?": "+esc(d.note):"")+'</small>':
    '<small class="okc">'+(d.checked==="ok"?"Checked ✓":"Uploaded "+esc(dstr(d.at)))+'</small>';
   return '<div class="doc'+(d&&d.checked!=="redo"?" has":"")+'"><span class="di" aria-hidden="true">'+(d&&d.checked!=="redo"?"✓":"")+'</span><div class="dt"><b>'+esc(n)+(k==="office_id"&&w==="Other"?' <span class="hint">(optional)</span>':'')+'</b>'+s+'</div>'+
    (d?'<button type="button" class="lnk" data-view="'+esc(d.path)+'">View</button>':'')+
    '<label class="btn line up"><span>'+(d?"Replace":"Upload")+'</span><input type="file" data-doc="'+k+'" accept="'+(k==="selfie"?'image/*" capture="user':'image/*,application/pdf')+'"></label></div>'}).join("")});
 /* 5. address, location and landlord */
 const ed=EDIT.includes(o.status),hDone=o.lat!=null&&(pr.owns_home||!!(pr.landlord_name&&pr.landlord_phone));
 out.push({k:"home",t:"Address, location &amp; landlord",done:hDone,p:hDone?pill("Done","ok"):pill("To do","todo"),b:'<div class="fm">'+
  (ed?'<label class="lbl"><span>Delivery address</span><textarea id="hAddr" maxlength="500">'+esc(o.address)+'</textarea></label><div class="two"><label class="lbl"><span>Pincode</span><input id="hPin" inputmode="numeric" maxlength="6" value="'+esc(o.pincode)+'"></label><label class="lbl"><span>City</span><input id="hCity" maxlength="80" value="'+esc(o.city||"")+'"></label></div>'
   :'<p><b>Delivery address</b><br>'+esc(o.address)+', '+esc(o.city||"")+' '+esc(o.pincode)+'</p>')+
  '<div class="locbox"><span class="sub">Exact location of your home</span><p class="hint" id="locTxt" style="margin:0">'+(o.lat!=null?"📍 Pinned"+(o.loc_source==="customer"?" by you":" by our team")+": "+(+o.lat).toFixed(5)+", "+(+o.lng).toFixed(5):"Not pinned yet. If you’re at home now, use your phone’s location.")+'</p>'+
  '<div class="acts2"><button type="button" class="btn line" id="gps">📍 Use my current location</button><button type="button" class="btn line" id="mapBtn">Pick on the map</button></div>'+
  '<div id="pinWrap" hidden><p class="hint" style="margin:0 0 6px">Drag the map until the pin is on your building, then tap “Use this spot”.</p><div class="pinmap" id="pinMap"></div><div class="acts2"><button type="button" class="btn" id="pinUse">Use this spot</button></div></div></div>'+
  '<p class="sub">Landlord</p><label class="chk"><input type="checkbox" id="hOwn"'+(pr.owns_home?" checked":"")+'><span>I own this home (no landlord)</span></label>'+
  '<div class="two" id="llBox"'+(pr.owns_home?" hidden":"")+'>'+f("hLN","Landlord’s name",pr.landlord_name)+f("hLP","Landlord’s mobile number",pr.landlord_phone,{tel:1})+'</div>'+
  '<p class="err" id="eH" role="alert"></p><button type="button" class="btn" data-save="home">Save</button></div>'});
 /* 6. rent autopay */
 const a=AP&&!["cancelled","completed","expired"].includes(AP.status)?AP:null,how={upi:"UPI AutoPay",card:"card",emandate:"bank mandate",nach:"bank mandate"}[a&&a.method]||"";
 let ap,ab;
 if(a&&["authenticated","active"].includes(a.status)){ap=pill("On","ok");ab='<p class="note">Autopay is on'+(how?" ("+how+")":"")+': <b>'+fmt(a.amount)+'</b> is debited on your due date every month'+(a.next_debit_at?", next on "+esc(dstr(a.next_debit_at)):(a.first_debit?", first on "+esc(dstr(a.first_debit)):""))+'. Your bank or UPI app tells you a day before each debit.</p>'}
 else if(a&&a.status==="created"){ap=pill("Approve it","wait");ab=a.link?'<p>Your autopay link is ready: approve <b>'+fmt(a.amount)+'</b> a month with your UPI app, a debit or credit card, or net banking.</p><a class="btn amber" href="'+esc(a.link)+'">Approve autopay on Razorpay</a>':'<p class="note wait">Your autopay link has expired. Please WhatsApp us for a new one.</p>'}
 else if(a){ap=pill("Needs attention","bad");ab='<p class="note bad">A rent debit didn’t go through. Please keep enough money in your account, or WhatsApp us.</p>'}
 else if(R&&R.status==="pending"){ap=pill("Waiting","wait");ab='<p>Once our team decides on your deposit and discount request, you can start autopay here.</p>'}
 else if(o.status!=="Delivered"){ap=pill("At delivery","todo");ab='<p>On delivery day, after installation, our team records your first payment (first month’s rent + deposit). Then tap <b>Set up autopay</b> here: it takes a minute.</p>'}
 else if(!o.paid_until){ap=pill("After first payment","todo");ab='<p>Our team is recording your first payment. When it’s done, the button appears here.</p><button type="button" class="btn line" data-reload>Check again</button>'}
 else{ap=pill("Set it up","todo");ab='<p>Approve <b>'+fmt(rentOf(o))+'</b> a month once, with your UPI app, a debit or credit card, or net banking. It’s debited on your due date, starting '+esc(dstr(o.paid_until))+'.</p><p class="err" id="eA" role="alert"></p><button type="button" class="btn amber" data-autopay>Set up autopay</button>'}
 out.push({k:"autopay",t:"Rent autopay",done:!!(a&&["authenticated","active"].includes(a.status)),p:ap,b:ab+'<p class="hint">You can pause or cancel autopay any time from your UPI app or bank. <a href="../autopay/">How autopay works</a></p>'+RZP});
 return out}
function render(){const pr=A.profile||{},os=A.orders;
 $("hi").textContent="Hi "+(pr.name?pr.name.trim().split(/\s+/)[0]:"there");$("myPh").textContent="+91 "+spaced(A.phone);
 $("pick").innerHTML=os.length>1?'<span class="hint">Your orders</span>'+os.map(o=>'<button type="button" data-o="'+esc(o.code)+'" aria-pressed="'+(o.code===cur)+'">'+esc(o.code)+'<small>'+esc(o.status)+'</small></button>').join(""):"";
 if(!os.length){$("prog").innerHTML="";$("cards").innerHTML='<p class="note">You don’t have an order with us yet. Choose what you’d like to rent below.</p>';$("newBtn").hidden=true;showShop();return}
 $("newBtn").hidden=false;const o=os.find(x=>x.code===cur),C=cards(o,pr),n=C.filter(c=>c.done).length;
 $("prog").innerHTML='<b>'+(n===C.length?"All done. Thank you!":n+" of "+C.length+" done")+'</b><span class="hint">'+(n===C.length?"":"Please finish the steps below before delivery.")+'</span><div class="pbar"><i style="width:'+Math.round(n/C.length*100)+'%"></i></div>';
 if(!openK||!C.some(c=>c.k===openK))openK=(C.find(c=>!c.done)||{}).k||null;
 pmap=null;$("cards").innerHTML=C.map((c,i)=>'<article class="pc'+(c.done?" fin":"")+(c.k===openK?" open":"")+'" id="c-'+c.k+'"><button type="button" class="ph2" data-card="'+c.k+'" aria-expanded="'+(c.k===openK)+'"><span class="n">'+(c.done?"✓":i+1)+'</span><span class="tt">'+c.t+'</span><span class="tag2 '+c.p[1]+'">'+esc(c.p[0])+'</span></button><div class="pb">'+c.b+'</div></article>').join("");
 workUI();depUI()}
function workUI(){const s=$("pWork");if(!s)return;const w=s.value,k={Salaried:"S",Business:"B",Student:"T"}[w]||"";
 document.querySelectorAll("[data-w]").forEach(e=>e.hidden=!k||!e.dataset.w.includes(k));
 const L={S:["Company name","Office address"],B:["Business name","Business address"],T:["College or school","College address"]}[k]||["",""];
 document.querySelectorAll('[data-l="org"]').forEach(e=>e.textContent=L[0]);document.querySelectorAll('[data-l="off"]').forEach(e=>e.textContent=L[1])}
function depUI(){if(!$("dCalc"))return;const o=cur&&A.orders.find(x=>x.code===cur);const pct=Math.min(50,Math.max(0,Math.round((+$("dPct").value||0)*2)/2)),r=Math.max(1,Math.round(o.monthly_rent*(1-pct/100)));
 const m=+((document.querySelector('input[name="dep"]:checked')||{}).value??2);
 document.querySelectorAll("[data-depamt]").forEach(e=>e.textContent="· "+fmt(r*+e.dataset.depamt));
 $("dCalc").textContent=pct||m<2?"You’re asking for "+(pct?fmt(r)+" a month ("+pct+"% off "+fmt(o.monthly_rent)+")":"the full rent of "+fmt(r)+" a month")+" and a deposit of "+fmt(r*m)+". Our team will confirm.":"Standard plan: "+fmt(o.monthly_rent)+" a month and a deposit of "+fmt(o.monthly_rent*2)+"."}

/* ---------------- saving ---------------- */
async function save(k,btn){const o=A.orders.find(x=>x.code===cur),v=id=>($(id)?$(id).value.trim():"");
 const err={money:"eM",details:"eD",home:"eH"}[k];$(err).textContent="";btn.disabled=true;const was=btn.textContent;btn.textContent="Saving…";
 try{
  if(k==="money"){const m=+document.querySelector('input[name="dep"]:checked').value,pct=+$("dPct").value||0,why=v("dWhy");
   if(pct<0||pct>50)throw new Error("Ask for a discount between 0 and 50%");if(pct>0&&why.length<3)throw new Error("Please tell us why you’re asking for a discount");
   const r=live?await rpc("my_request",{p_code:cur,p_months:m,p_pct:pct,p_reason:why||null}):demoReq(o,m,pct,why);
   toast(r.status==="pending"?"Sent to our team for approval":r.status==="none"?"Saved: standard deposit":"Saved")}
  if(k==="details"){const p={name:v("pName"),email:v("pEmail"),alt_phone:v("pAlt"),work:v("pWork"),org_name:v("pOrg"),designation:v("pDes"),office_address:v("pOff"),
    business_details:v("pBiz"),home_address:v("pHome"),emergency_name:v("pEmN"),emergency_relation:v("pEmR"),emergency_phone:v("pEmP")};
   if(p.name.length<2)throw new Error("Please enter your full name");if(!p.work)throw new Error("Please choose what you do");
   if(p.work!=="Other"&&!p.org_name)throw new Error("Please add the "+(p.work==="Student"?"college":p.work==="Business"?"business":"company")+" name");
   if(p.home_address.length<8)throw new Error("Please add your permanent home address");if(!p.emergency_name||!ten(p.emergency_phone))throw new Error("Please add an emergency contact with a 10-digit mobile number");
   if(live)await rpc("my_profile_save",{p});else Object.assign(A.profile=A.profile||{},p,{emergency_phone:ten(p.emergency_phone),alt_phone:ten(p.alt_phone)||null});toast("Details saved")}
  if(k==="home"){const own=$("hOwn").checked,lp=v("hLP");
   if(!own&&(!v("hLN")||!ten(lp)))throw new Error("Please add your landlord’s name and 10-digit mobile number, or tick “I own this home”");
   if($("hAddr")){const a={address:v("hAddr"),pincode:v("hPin"),city:v("hCity")};if(a.address.length<8)throw new Error("Please enter your full delivery address");if(!/^[1-9]\d{5}$/.test(a.pincode))throw new Error("Please enter a valid 6-digit pincode");
    if(live)await rpc("my_location",{p_code:cur,p:a});else Object.assign(o,a)}
   const p={owns_home:own,landlord_name:own?null:v("hLN"),landlord_phone:own?null:lp};
   if(live)await rpc("my_profile_save",{p});else Object.assign(A.profile=A.profile||{},p,{landlord_phone:own?null:ten(lp)});toast(o.lat==null?"Saved. Please pin your location too.":"Saved")}
  openK=null;await loadAcct()}
 catch(x){$(err).textContent=says(x)}finally{btn.disabled=false;btn.textContent=was}}
async function savePin(lat,lng,how){try{if(live)await rpc("my_location",{p_code:cur,p:{lat:+lat.toFixed(6),lng:+lng.toFixed(6)}});else{const o=A.orders.find(x=>x.code===cur);o.lat=lat;o.lng=lng;o.loc_source="customer"}
  toast("Location saved ("+how+")");openK="home";await loadAcct()}catch(x){toast(says(x))}}
const loadMap=()=>pmapP||(pmapP=new Promise((ok,no)=>{const l=document.createElement("link");l.rel="stylesheet";l.href="../vendor/leaflet/leaflet.css";document.head.append(l);
 const s=document.createElement("script");s.src="../vendor/leaflet/leaflet.js";s.onload=()=>fetch("../js/pincodes.json").then(r=>r.json()).then(p=>{PINC=p;ok()}).catch(()=>ok());
 s.onerror=()=>{s.remove();pmapP=null;no(new Error("map"))};document.head.append(s)}));
async function openMap(){const o=A.orders.find(x=>x.code===cur),b=$("mapBtn");b.disabled=true;
 try{await loadMap()}catch(e){toast("The map couldn’t load. Use your current location instead.");b.disabled=false;return}
 $("pinWrap").hidden=false;b.hidden=true;const pc=PINC&&PINC[o.pincode],c=o.lat!=null?[+o.lat,+o.lng]:pc?[pc[0],pc[1]]:[28.6139,77.209];
 pmap=L.map("pinMap",{scrollWheelZoom:false}).setView(c,o.lat!=null?17:pc?15:11);
 L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png",{maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'}).addTo(pmap);
 const x=document.createElement("div");x.className="cross";x.innerHTML='<svg width="34" height="46" viewBox="0 0 30 40" aria-hidden="true"><path d="M15 38.5S27.5 24.6 27.5 14.2A12.5 12.5 0 0 0 2.5 14.2C2.5 24.6 15 38.5 15 38.5Z" fill="#e9a324" stroke="#fff" stroke-width="2"/><circle cx="15" cy="14" r="4.5" fill="#fff"/></svg>';$("pinMap").append(x)}
function gps(){if(!navigator.geolocation){toast("Your browser can’t share location: pick it on the map instead.");return}
 $("locTxt").textContent="Finding you… (allow location if your phone asks)";
 navigator.geolocation.getCurrentPosition(p=>savePin(p.coords.latitude,p.coords.longitude,"from your phone"),
  ()=>{$("locTxt").textContent="Couldn’t get your location. Allow location for this site, or pick it on the map."},{enableHighAccuracy:true,timeout:20000,maximumAge:0})}
/* documents: big photos are shrunk on the phone first, so they upload quickly on mobile data */
async function shrink(f){if(!/^image\/(jpeg|png|webp)$/i.test(f.type)||!window.createImageBitmap)return f;
 try{const b=await createImageBitmap(f),s=Math.min(1,1800/Math.max(b.width,b.height));if(s===1&&f.size<1.5e6)return f;
  const c=document.createElement("canvas");c.width=Math.round(b.width*s);c.height=Math.round(b.height*s);c.getContext("2d").drawImage(b,0,0,c.width,c.height);
  const out=await new Promise(r=>c.toBlob(r,"image/jpeg",.85));return out&&out.size<f.size?new File([out],"photo.jpg",{type:"image/jpeg"}):f}catch(e){return f}}
async function upload(kind,input){let f=input.files&&input.files[0];if(!f)return;const lab=input.closest("label"),sp=lab.querySelector("span"),was=sp.textContent;
 lab.classList.add("busy");sp.textContent="Uploading…";
 try{f=await shrink(f);if(f.size>8*1024*1024)throw new Error("This file is over 8 MB. Please take a smaller photo.");
  const ext={"image/jpeg":"jpg","image/png":"png","image/webp":"webp","image/heic":"heic","image/heif":"heif","application/pdf":"pdf"}[f.type]||(f.name.split(".").pop()||"jpg").toLowerCase().replace(/[^a-z0-9]/g,"").slice(0,5);
  const path="p/"+A.phone+"/"+kind+"-"+Date.now()+"."+ext;
  if(live){const {error}=await sb.storage.from("kyc").upload(path,f,{upsert:false,contentType:f.type||undefined});if(error)throw error;
   const r=await rpc("my_doc_saved",{p_kind:kind,p_path:path});if(r&&r.old)sb.storage.from("kyc").remove([r.old]).catch(()=>{})}
  else{A.docs=(A.docs||[]).filter(d=>d.kind!==kind).concat([{kind,path,at:new Date().toISOString(),checked:null}])}
  toast("Uploaded");openK="docs";await loadAcct()}
 catch(x){toast(/mime|type/i.test(x.message||"")?"Please upload a photo or a PDF.":says(x));sp.textContent=was;lab.classList.remove("busy");input.value=""}}
async function view(path){if(!live){toast("Demo: documents open once you’re logged in");return}
 const w=window.open("","_blank");const {data,error}=await sb.storage.from("kyc").createSignedUrl(path,120);
 if(error||!data){if(w)w.close();toast("Couldn’t open the document");return}if(w)w.location=data.signedUrl;else location.href=data.signedUrl}
async function autopay(btn){btn.disabled=true;const was=btn.textContent;btn.textContent="Opening Razorpay…";$("eA").textContent="";
 if(!live){setTimeout(()=>{btn.disabled=false;btn.textContent=was;toast("Demo: this opens Razorpay’s secure page")},700);return}
 try{const {data,error}=await sb.functions.invoke("razorpay-autopay",{body:{action:"create",code:cur}});
  if(error){let m=error.message;try{const j=await error.context.json();if(j&&j.error)m=j.error}catch(e){}throw new Error(m)}
  const link=data&&data.autopay&&data.autopay.link;if(!link)throw new Error("Razorpay didn’t send a link. Please try again.");location.href=link}
 catch(x){$("eA").textContent=says(x);btn.disabled=false;btn.textContent=was}}

/* ---------------- a new order from the catalogue ---------------- */
const q={};let cat="all";
function showShop(){$("shop").hidden=false;$("s2").hidden=true;$("s1").hidden=false;renderList();const pr=A&&A.profile||{};
 if(!$("oName").value)$("oName").value=pr.name||"";if(!$("oEmail").value)$("oEmail").value=pr.email||"";$("shop").scrollIntoView({behavior:"smooth"})}
function totals(){let mo=0,n=0;for(const k in q){mo+=P[k].p*q[k];n+=q[k]}return{mo,n}}
function stepper(k){return '<div class="step"><button type="button" data-k="'+k+'" data-d="-1" aria-label="Remove one">−</button><output>'+q[k]+'</output><button type="button" data-k="'+k+'" data-d="1" aria-label="Add one">+</button></div>'}
function renderList(){$("cats").innerHTML=[["all","All"],...CATS].map(([k,n])=>'<button type="button" data-c="'+k+'" aria-pressed="'+(k===cat)+'">'+esc(n)+'</button>').join("");
 $("list").innerHTML=Object.entries(P).filter(([k,it])=>cat==="all"||it.c===cat).map(([k,it])=>'<div class="it"><img src="'+esc(it.i)+'" alt="" loading="lazy"><div class="t"><b>'+esc(it.n)+'</b><span class="pr">'+fmt(it.p)+' <small>/month</small></span></div>'+
  (q[k]?stepper(k):'<button class="btn add" type="button" data-k="'+k+'" data-d="1">Add</button>')+'</div>').join("");
 const t=totals();$("sbar").hidden=!t.n;$("sMo").textContent=fmt(t.mo)+"/mo";$("sN").textContent=t.n+" item"+(t.n>1?"s":"")+" · deposit "+fmt(t.mo*2)}
function special(){const z=zone($("oPin").value.trim()),t=totals();return z==="out"||(z==="far"&&t.mo<MIN)}
function pinNote(){const z=zone($("oPin").value.trim()),t=totals();
 $("oPinNote").textContent=z==="near"?"✓ Delhi NCR: no minimum order":z==="far"?(t.mo<MIN?"Orders outside Delhi NCR start at "+fmt(MIN)+" a month: this one goes as a special request and our team will call you.":"✓ We deliver here."):z==="out"?"Outside our usual area: this goes as a special request and we’ll confirm.":"";
 $("oGo").textContent=special()?"Request special order":"Place order"}
async function placeOrder(){const e=$("oErr");e.textContent="";const v=id=>$(id).value.trim(),t=totals();
 if(!t.n){e.textContent="Please add at least one item.";return}if(v("oName").length<2){e.textContent="Please enter your full name.";return}
 if(v("oEmail")&&!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v("oEmail"))){e.textContent="Please check your email address.";return}
 if(v("oAddr").length<8){e.textContent="Please enter your full delivery address.";return}if(!/^[1-9]\d{5}$/.test(v("oPin"))){e.textContent="Please enter a valid 6-digit pincode.";return}
 if(!$("oOk").checked){e.textContent="Please accept the rental terms to continue.";return}
 const sp=special(),z=zone(v("oPin")),note=v("oNotes");
 const notes=sp?("SPECIAL REQUEST: "+(z==="out"?"pincode outside the usual delivery area":"below the "+fmt(MIN)+"/month minimum outside Delhi NCR")+"."+(note?" Customer note: "+note:"")).slice(0,1000):note||null;
 const p={items:Object.keys(q).map(k=>({key:k,qty:q[k]})),name:v("oName"),email:v("oEmail")||null,address:v("oAddr"),pincode:v("oPin"),city:v("oCity")||null,date:v("oDate")||null,notes};
 for(const k of ["utm_source","utm_medium","utm_campaign","utm_content"])if(qs.get(k))p[k]=qs.get(k).slice(0,200);
 const b=$("oGo");b.disabled=true;b.textContent="Placing order…";
 try{let c;if(live)c=(await rpc("my_place_order",{p})).code;else{c="RNT-DEMO"+String(A.orders.length+1).padStart(2,"0");
   A.orders.unshift({code:c,created_at:new Date().toISOString(),status:"New",items:p.items.map(i=>({name:P[i.key].n,price:P[i.key].p,qty:i.qty})),monthly_rent:t.mo,deposit:t.mo*2,due_on_delivery:t.mo*3,address:p.address,pincode:p.pincode,city:p.city,lat:null,lng:null})}
  for(const k in q)delete q[k];$("shop").hidden=true;openK="money";toast("Order "+c+" placed. Our team will call you to confirm.");await loadAcct(c);scrollTo({top:0,behavior:"smooth"})}
 catch(x){e.textContent=says(x)}finally{b.disabled=false;pinNote()}}

/* ---------------- events ---------------- */
document.addEventListener("click",e=>{const t=e.target;
 const c=t.closest("[data-card]");if(c){const k=c.dataset.card;openK=openK===k?null:k;document.querySelectorAll(".pc").forEach(x=>{const on=x.id==="c-"+openK;x.classList.toggle("open",on);x.querySelector("[data-card]").setAttribute("aria-expanded",on)});
  if(openK)$("c-"+openK).scrollIntoView({behavior:"smooth",block:"nearest"});return}
 const s=t.closest("[data-save]");if(s){save(s.dataset.save,s);return}
 const o=t.closest("[data-o]");if(o){cur=o.dataset.o;openK=null;render();return}
 const vw=t.closest("[data-view]");if(vw){view(vw.dataset.view);return}
 if(t.closest("[data-autopay]")){autopay(t.closest("[data-autopay]"));return}
 if(t.closest("[data-reload]")){loadAcct();return}
 if(t.closest("#gps")){gps();return}if(t.closest("#mapBtn")){openMap();return}
 if(t.closest("#pinUse")&&pmap){const m=pmap.getCenter();savePin(m.lat,m.lng,"on the map");return}
 const d=t.closest("button[data-d]");if(d){const k=d.dataset.k;q[k]=Math.max(0,(q[k]||0)+ +d.dataset.d);if(!q[k])delete q[k];renderList();return}
 const ct=t.closest("button[data-c]");if(ct){cat=ct.dataset.c;renderList()}});
document.addEventListener("change",e=>{const t=e.target;if(t.matches("input[data-doc]"))upload(t.dataset.doc,t);if(t.id==="pWork")workUI();if(t.name==="dep")depUI();
 if(t.id==="hOwn")$("llBox").hidden=t.checked});
document.addEventListener("input",e=>{if(e.target.id==="dPct")depUI();if(e.target.id==="oPin")pinNote();
 if(e.target.id==="otp"&&e.target.value.replace(/\D/g,"").length===6)verify()});
$("f1").addEventListener("submit",e=>{e.preventDefault();sendCode(false)});$("f2").addEventListener("submit",e=>{e.preventDefault();verify()});
$("resend").addEventListener("click",()=>sendCode(true));$("chg").addEventListener("click",()=>{$("f2").hidden=true;$("f1").hidden=false;$("ph").focus()});
$("out").addEventListener("click",async()=>{if(live)await sb.auth.signOut();A=null;cur=null;openK=null;if(live)showLogin();else toast("Demo: logged out")});
$("newBtn").addEventListener("click",showShop);$("next").addEventListener("click",()=>{$("s1").hidden=true;$("s2").hidden=false;pinNote();$("shop").scrollIntoView({behavior:"smooth"})});
$("back2").addEventListener("click",()=>{$("s2").hidden=true;$("s1").hidden=false});$("oGo").addEventListener("click",placeOrder);
const dmin=new Date();dmin.setDate(dmin.getDate()+1);$("oDate").min=dmin.toISOString().slice(0,10);

/* live products and prices, as on the order page */
(async()=>{if(!(CFG.url&&CFG.key))return;
 const okUrl=u=>typeof u==="string"&&(/^https:\/\/[^\s"'<>]+$/.test(u)||/^img\/[\w\/.-]+$/.test(u));
 const thumb=u=>/^img\/real\/(?!t\/)/.test(u)?u.replace("img/real/","img/real/t/"):(/\/storage\/v1\/object\/public\/products\/.+\.jpg$/.test(u)&&!/-t\.jpg$/.test(u)?u.replace(/\.jpg$/,"-t.jpg"):u);
 const src=u=>/^https:/.test(u)?u:"../"+u.replace(/\.(?:jpe?g|png)$/i,".webp");
 try{const r=await fetch(CFG.url.replace(/\/$/,"")+"/rest/v1/products?select=key,name,category,price,images,sort&active=eq.true&order=sort.asc",{headers:{apikey:CFG.key}});
  if(!r.ok)return;const rows=(await r.json()).filter(x=>x&&x.key&&x.name&&Number.isFinite(+x.price));if(!rows.length)return;
  for(const k in P)delete P[k];rows.forEach(x=>{const im=(x.images||[]).filter(okUrl);P[x.key]={n:x.name,p:+x.price,c:x.category,i:im[0]?src(thumb(im[0])):"../img/logo.png"}});
  const used=[...new Set(rows.map(x=>x.category))],known=CATS.filter(c=>used.includes(c[0])),extra=used.filter(k=>!CATS.some(c=>c[0]===k)).map(k=>[k,k]);
  CATS.splice(0,CATS.length,...known,...extra);if(cat!=="all"&&!used.includes(cat))cat="all";for(const k in q)if(!P[k])delete q[k];if(!$("shop").hidden)renderList()}catch(e){}})();

/* sample data for ?demo (nothing is saved) */
function demoAcct(){const t=new Date(),d=n=>{const x=new Date(t);x.setDate(x.getDate()+n);return x.toISOString().slice(0,10)};
 return{phone:"9876543210",profile:{name:"Asha Verma",email:"asha@example.com",work:"Salaried",org_name:"Infosys",designation:"Engineer",home_address:"12 Civil Lines, Kanpur 208001",emergency_name:"Ravi Verma",emergency_relation:"Father",emergency_phone:"9811111111",owns_home:false},
  docs:[{kind:"aadhaar_front",path:"p/9876543210/aadhaar_front-1.jpg",at:d(-1),checked:"ok"},{kind:"aadhaar_back",path:"p/9876543210/aadhaar_back-1.jpg",at:d(-1),checked:"ok"},{kind:"pan",path:"p/9876543210/pan-1.jpg",at:d(-1),checked:"redo",note:"the photo is blurred"}],
  orders:[{code:"RNT-DEMO42",created_at:d(-3),status:"Delivered",items:[{name:"Double bed with storage",price:550,qty:1},{name:"3-seater sofa",price:450,qty:1},{name:"Study table",price:200,qty:1}],
   monthly_rent:1200,deposit:2400,due_on_delivery:3600,address:"Flat 12, Tower B, Sector 62",pincode:"201301",city:"Noida",delivery_date:d(0),lat:null,lng:null,track_id:"demo",paid_until:d(30),
   request:{deposit_months:1,discount_pct:5,reason:"Staying for 12 months",status:"pending",asked_at:d(0)},final:null,autopay:null}]}}
function demoReq(o,m,pct,why){const st=m===2&&!pct?"none":"pending";o.request={deposit_months:m,discount_pct:pct,reason:why,status:st,asked_at:new Date().toISOString()};return{status:st}}

/* ---------------- start ---------------- */
if(DEMO){const b=$("demoBar");b.hidden=false;enter()}
else if(!live){$("e1").textContent="Not connected to the database yet."}
else{sb=window.supabase.createClient(CFG.url,CFG.key,{auth:{storageKey:"rentilla-customer",persistSession:true,autoRefreshToken:true,detectSessionInUrl:false}});
 sb.auth.getSession().then(({data})=>{const u=data.session&&data.session.user;if(u&&u.phone)enter();else{showLogin();if(u)sb.auth.signOut()}})}
}
