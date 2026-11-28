"""Products admin (/admin/products/) for Rentilla, plus the Supabase SQL for the products catalogue.

Works with Supabase when config.js has supabaseUrl + supabaseAnonKey; otherwise runs in demo mode
(changes kept in this browser only, seeded from the built-in catalogue).
"""
import json, html
E = html.escape
SB_JS = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.45.4/dist/umd/supabase.js"

CSS = """
body{background:#eef2ee}[hidden]{display:none!important}
.ah{background:var(--forest);color:#fff;padding:10px max(4vw,14px);display:flex;align-items:center;gap:10px 16px;flex-wrap:wrap;position:sticky;top:0;z-index:20}
.ah .logo{color:#fff}.ah .logo img{width:40px;height:40px}.ah .logo small{color:#7fd6a0}
.tabs{display:flex;gap:6px;margin-left:auto;flex-wrap:wrap}.tabs a{color:#cfe0d4;text-decoration:none;font-weight:600;padding:9px 14px;border-radius:999px;min-height:40px;display:inline-flex;align-items:center}
.tabs a.on{background:#ffffff1f;color:#fff}.tabs a:hover{color:#fff}
.lo{background:none;border:1px solid #ffffff55;color:#fff;border-radius:999px;padding:0 14px;min-height:40px;font:600 14px Inter;cursor:pointer}
.demo{background:#fff4d6;color:#5c4100;font-size:14px;padding:10px 14px;text-align:center}.demo button{background:none;border:0;color:#5c4100;text-decoration:underline;font:600 14px Inter;cursor:pointer;padding:4px}
.aw{max-width:1000px;margin:auto;padding:18px max(4vw,12px) 120px}
.hd{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}.hd h1{font-size:clamp(28px,5vw,38px);margin:0}
.hd .btn{min-height:50px;font-size:17px;padding:0 22px}
.meta{color:var(--mut);font-size:14px;margin:6px 0 0}
.tool{margin:16px 0 10px}.tool input{width:100%;font:17px Inter;padding:12px 16px;border:1px solid #cdd6cf;border-radius:14px;min-height:52px;background:#fff}
.chips2{display:flex;gap:6px;overflow-x:auto;padding:2px 0 10px;scrollbar-width:none}.chips2 button{flex:none;min-height:40px;border-radius:999px;border:1px solid var(--line);background:#fff;padding:0 14px;font:500 14px Inter;cursor:pointer;color:var(--ink)}
.chips2 button[aria-pressed=true]{background:var(--forest);color:#fff;border-color:var(--forest)}
.pr{background:#fff;border:1px solid var(--line);border-radius:16px;padding:10px;display:flex;align-items:center;gap:10px 14px;flex-wrap:wrap;margin-bottom:10px}
.pr.off{opacity:.62;background:#f7f7f5}
.pr-main{flex:1 1 260px;display:flex;align-items:center;gap:12px;background:none;border:0;padding:0;text-align:left;cursor:pointer;color:inherit;min-height:64px}
.pr-main img,.noimg{width:64px;height:64px;border-radius:12px;object-fit:cover;flex:none;background:#f4f3ef}.noimg{display:grid;place-items:center;font-size:11px;color:var(--mut);text-align:center}
.pr-t b{display:block;font:600 16px/1.3 Inter}.pr-t small{display:block;color:var(--mut);font-size:13px;margin-top:2px}
.pr-s{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-left:auto}
@media(max-width:600px){.pr-s{flex:1 1 100%;justify-content:space-between;gap:8px;flex-wrap:nowrap}.pp input{width:64px}.pp{padding:0 8px}.ed{padding:0 14px}.tg span{font-size:13px}}
.pp{display:flex;align-items:center;gap:4px;border:1.5px solid #cdd6cf;border-radius:12px;padding:0 10px;background:#fff;min-height:48px}
.pp:focus-within{border-color:var(--green)}.pp span{font-weight:700;color:var(--green)}
.pp input{width:84px;border:0;font:700 18px Inter;color:var(--ink);background:transparent;padding:8px 0;outline:none}.pp small{color:var(--mut)}
.tg{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:600;cursor:pointer;min-height:48px;padding:0 4px}.tg input{width:22px;height:22px;accent-color:var(--green)}
.ed{min-height:48px;padding:0 18px}
.empty{background:#fff;border-radius:16px;padding:30px;text-align:center;color:var(--mut)}
.linkbtn{background:none;border:0;color:var(--green);font:600 15px Inter;text-decoration:underline;cursor:pointer}
.sheet{position:fixed;inset:0;z-index:50;background:#07140d99;display:flex;justify-content:center}
.sh{background:#fff;width:100%;max-width:680px;height:100%;overflow-y:auto;display:flex;flex-direction:column}
.sh-h{position:sticky;top:0;background:#fff;z-index:2;display:flex;align-items:center;gap:8px;padding:10px 14px;border-bottom:1px solid var(--line)}
.sh-h h2{font-size:22px;margin:0;flex:1}.x{width:44px;height:44px;border-radius:50%;border:0;background:#eef2ee;font-size:22px;cursor:pointer;color:var(--ink)}
.fm2{padding:16px;display:grid;gap:18px}.fm2 label{display:grid;gap:6px;font-weight:600;font-size:15px}
.fm2 input,.fm2 select,.fm2 textarea{font:17px Inter,sans-serif;padding:12px 14px;border:1.5px solid #cdd6cf;border-radius:12px;background:#fff;color:var(--ink);min-height:52px;width:100%}
.fm2 input:focus,.fm2 select:focus,.fm2 textarea:focus{border-color:var(--green);outline:none}
.fm2 textarea{min-height:120px;resize:vertical}.hint{font-weight:400;color:var(--mut);font-size:13.5px}
.price-in{position:relative}.price-in span{position:absolute;left:14px;top:50%;transform:translateY(-50%);font-weight:700;color:var(--green);font-size:18px}.price-in input{padding-left:34px;font-weight:700;font-size:20px}
.box{border:1.5px dashed #cdd6cf;border-radius:16px;padding:14px;display:grid;gap:12px}.box h3{font:700 16px Inter;margin:0}
.phs{display:grid;grid-template-columns:repeat(auto-fill,minmax(130px,1fr));gap:10px}
.phs figure{margin:0;position:relative;border-radius:12px;overflow:hidden;background:#f4f3ef;aspect-ratio:1;border:2px solid transparent}
.phs figure.main{border-color:var(--green)}.phs img{width:100%;height:100%;object-fit:cover;display:block}
.phs .mainb{position:absolute;left:6px;top:6px;background:var(--green);color:#fff;font:700 11.5px Inter;border-radius:999px;padding:3px 9px}
.phs .acts{position:absolute;left:0;right:0;bottom:0;display:flex;gap:4px;padding:6px;background:linear-gradient(transparent,#000a)}
.phs .acts button{flex:1;min-height:36px;border:0;border-radius:8px;font:600 12.5px Inter;cursor:pointer;background:#fffffff0;color:var(--ink)}.phs .acts .rm{color:#b3261e}
.upl{position:relative;overflow:hidden;min-height:52px;font-size:16px;justify-self:start}.upl input{position:absolute;inset:0;opacity:0;cursor:pointer;font-size:0}
.up{font-size:14px;color:var(--green);font-weight:600;min-height:1.2em}
.sw{display:flex!important;align-items:center;gap:12px;background:#f4f7f4;border-radius:14px;padding:12px 14px;cursor:pointer}.sw input{width:26px!important;height:26px;min-height:0!important;accent-color:var(--green);flex:none}
.sw b{display:block}.sw .hint{display:block}
.err{color:#b3261e;font-weight:600;font-size:15px;min-height:1.2em}
.sh-f{position:sticky;bottom:0;background:#fff;border-top:1px solid var(--line);padding:12px 16px calc(12px + env(safe-area-inset-bottom));display:flex;gap:10px;margin-top:auto}
.sh-f .btn{flex:1;min-height:54px;font-size:17px}
.del{background:none;border:0;color:#b3261e;font:600 15px Inter;text-decoration:underline;cursor:pointer;justify-self:start;padding:8px 0;min-height:44px}
.cf{position:fixed;inset:0;z-index:70;background:#07140db3;display:grid;place-items:center;padding:16px}
.cf-b{background:#fff;border-radius:20px;padding:22px;max-width:420px;width:100%;display:grid;gap:12px}.cf-b h3{font-size:22px;margin:0}.cf-b p{margin:0;color:var(--mut)}
.cf-b div{display:flex;gap:10px;flex-wrap:wrap;margin-top:6px}.cf-b .btn{flex:1;min-height:50px}.btn.danger{background:#b3261e;color:#fff}
.toast{position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:90;background:var(--forest);color:#fff;padding:13px 18px;border-radius:14px;box-shadow:0 10px 30px #0005;font-weight:600;max-width:min(92vw,520px);text-align:center}
.toast.bad{background:#b3261e}
.login{max-width:420px;margin:40px auto;background:#fff;border:1px solid var(--line);border-radius:20px;padding:24px;display:grid;gap:12px}
.login input{font:17px Inter;padding:12px 14px;border:1.5px solid #cdd6cf;border-radius:12px;min-height:52px}.login .btn{min-height:52px;font-size:17px}
.help{background:#fff;border:1px solid var(--line);border-radius:16px;padding:14px 16px;margin:14px 0;font-size:14.5px;color:var(--mut)}.help b{color:var(--ink)}
@media(min-width:760px){.sheet{padding:24px}.sh{height:auto;max-height:100%;border-radius:20px}}
"""

JS = r"""
{
const RC=window.RENTILLA_CONFIG||{};
const CFG={url:RC.supabaseUrl||__URL__,key:RC.supabaseAnonKey||__KEY__};
const ROOT="../../",SEED=__SEED__,KNOWN=__CATS__;
const $=id=>document.getElementById(id),fmt=n=>"₹"+Math.round(n||0).toLocaleString("en-IN");
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>"&#"+c.charCodeAt(0)+";");
const okUrl=u=>typeof u==="string"&&(/^https:\/\/[^\s"'<>]+$/.test(u)||/^img\/[\w\/.-]+$/.test(u)||/^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+\/=]+$/.test(u));
const src=u=>/^(https:|data:)/.test(u)?u:ROOT+u;
const thumb=u=>/^img\/real\/(?!t\/)/.test(u)?u.replace("img/real/","img/real/t/"):(/\/storage\/v1\/object\/public\/products\/.+\.jpg$/.test(u)&&!/-t\.jpg$/.test(u)?u.replace(/\.jpg$/,"-t.jpg"):u);
const live=!!(CFG.url&&CFG.key&&window.supabase);
const sb=live?window.supabase.createClient(CFG.url,CFG.key):null;
let items=[],cat="all",cur=null,draft=null,dirty=false,pending=[],removed=[];
const catTitle=k=>(KNOWN.find(c=>c[0]===k)||[k,k])[1];
const catIdx=k=>{const i=KNOWN.findIndex(c=>c[0]===k);return i<0?999:i};
const makeKey=()=>"p"+Date.now().toString(36).slice(-5)+Math.random().toString(36).slice(2,5);
function msg(e){const m=(e&&(e.message||e.error_description||e.error))||String(e||"Something went wrong");
 if(/row-level security|permission denied|not allowed|Unauthorized|JWT/i.test(m))return "your account isn't allowed to edit products. Ask the owner to add your email to the admins list.";
 if(/Failed to fetch|NetworkError|network/i.test(m))return "no internet connection. Please try again.";
 if(/duplicate key/i.test(m))return "a product with this code already exists. Please try again.";
 return m}
let tt=null;function toast(t,bad){const d=$("toast");d.textContent=t;d.className="toast"+(bad?" bad":"");d.hidden=false;clearTimeout(tt);tt=setTimeout(()=>d.hidden=true,bad?6000:3200)}
function ask(title,text,yes,no,danger){return new Promise(res=>{$("cfT").textContent=title;$("cfP").textContent=text;$("cfY").textContent=yes;$("cfN").textContent=no;
 $("cfY").className="btn"+(danger?" danger":"");$("cf").hidden=false;$("cfN").focus();
 const done=v=>{$("cf").hidden=true;$("cfY").onclick=$("cfN").onclick=null;res(v)};$("cfY").onclick=()=>done(true);$("cfN").onclick=()=>done(false)})}

/* ---------- storage: Supabase or this browser (demo) ---------- */
const DKEY="rentilla-demo-products";
const demo={load(){try{const s=JSON.parse(localStorage.getItem(DKEY)||"null");if(Array.isArray(s))return s}catch(e){}return SEED.map((x,i)=>Object.assign({},x,{id:"d"+i,active:true}))},
 save(l){try{localStorage.setItem(DKEY,JSON.stringify(l));return true}catch(e){return false}}};
function storagePath(u){const m=/\/storage\/v1\/object\/public\/products\/(.+)$/.exec(u||"");return m?decodeURIComponent(m[1]):null}
const api={
 async list(){if(!live)return demo.load();const {data,error}=await sb.from("products").select("*").order("sort",{ascending:true});if(error)throw error;return data},
 async upsert(p){const row={key:p.key,name:p.name,category:p.category,tag:p.tag||null,price:p.price,features:p.features||[],images:p.images||[],active:p.active!==false,sort:p.sort||0,updated_at:new Date().toISOString()};
  if(!live){const l=demo.load(),i=l.findIndex(x=>x.id===p.id),s=Object.assign({},row,{id:p.id||("d"+Date.now())});if(i>=0)l[i]=s;else l.push(s);
   if(!demo.save(l))throw new Error("demo storage in this browser is full. Use smaller or fewer photos, or connect Supabase.");return s}
  const {data,error}=p.id?await sb.from("products").update(row).eq("id",p.id).select().single():await sb.from("products").insert(row).select().single();if(error)throw error;return data},
 async remove(p){if(!live){demo.save(demo.load().filter(x=>x.id!==p.id));return}
  const {error}=await sb.from("products").delete().eq("id",p.id);if(error)throw error;await api.removeFiles(p.images||[])},
 async upload(file,key){if(!live)return await toDataURL(await resize(file,1000,.78));
  const full=await resize(file,1600,.86),small=await resize(file,640,.8),base=key+"/"+Date.now()+"-"+Math.random().toString(36).slice(2,7);
  let r=await sb.storage.from("products").upload(base+".jpg",full,{contentType:"image/jpeg",cacheControl:"31536000",upsert:false});if(r.error)throw r.error;
  r=await sb.storage.from("products").upload(base+"-t.jpg",small,{contentType:"image/jpeg",cacheControl:"31536000",upsert:false});if(r.error)throw r.error;
  return sb.storage.from("products").getPublicUrl(base+".jpg").data.publicUrl},
 async removeFiles(urls){if(!live)return;const ps=urls.map(storagePath).filter(Boolean);if(ps.length)await sb.storage.from("products").remove(ps.flatMap(x=>[x,x.replace(/\.jpg$/,"-t.jpg")]))}
};
async function resize(file,max,q){let img;
 try{img=await createImageBitmap(file,{imageOrientation:"from-image"})}catch(e){
  img=await new Promise((res,rej)=>{const im=new Image();im.onload=()=>res(im);im.onerror=()=>rej(new Error("couldn't read this photo. Please choose a JPG or PNG photo."));im.src=URL.createObjectURL(file)})}
 const w=img.width||img.naturalWidth,h=img.height||img.naturalHeight;if(!w||!h)throw new Error("couldn't read this photo.");
 const s=Math.min(1,max/Math.max(w,h)),c=document.createElement("canvas");c.width=Math.round(w*s);c.height=Math.round(h*s);
 const x=c.getContext("2d");x.fillStyle="#fff";x.fillRect(0,0,c.width,c.height);x.drawImage(img,0,0,c.width,c.height);
 return await new Promise((res,rej)=>c.toBlob(b=>b?res(b):rej(new Error("couldn't process this photo.")),"image/jpeg",q))}
const toDataURL=b=>new Promise(r=>{const f=new FileReader();f.onload=()=>r(f.result);f.readAsDataURL(b)});

/* ---------- list ---------- */
function renderList(){const qv=$("q").value.trim().toLowerCase();
 const cats=[...new Set(items.map(x=>x.category))].sort((a,b)=>catIdx(a)-catIdx(b)||String(a).localeCompare(b));
 if(cat!=="all"&&!cats.includes(cat))cat="all";
 $("cats").innerHTML=[["all","All ("+items.length+")"]].concat(cats.map(c=>[c,catTitle(c)+" ("+items.filter(x=>x.category===c).length+")"]))
  .map(([k,t])=>'<button type="button" data-cat="'+esc(k)+'" aria-pressed="'+(k===cat)+'">'+esc(t)+'</button>').join("");
 const list=items.filter(x=>(cat==="all"||x.category===cat)&&(!qv||(x.name+" "+catTitle(x.category)+" "+(x.tag||"")).toLowerCase().includes(qv)))
  .sort((a,b)=>catIdx(a.category)-catIdx(b.category)||(a.sort||0)-(b.sort||0));
 $("count").textContent=items.length+" products · "+items.filter(x=>x.active!==false).length+" shown on website";
 $("list").innerHTML=list.map(x=>{const ims=(x.images||[]).filter(okUrl),img=ims[0],n=ims.length,on=x.active!==false;
  return '<article class="pr'+(on?'':' off')+'"><button type="button" class="pr-main" data-edit="'+esc(x.id)+'">'+(img?'<img src="'+esc(src(thumb(img)))+'" alt="" loading="lazy">':'<span class="noimg">No photo</span>')+
  '<span class="pr-t"><b>'+esc(x.name)+'</b><small>'+esc(catTitle(x.category))+' · '+n+' photo'+(n===1?'':'s')+'</small></span></button>'+
  '<div class="pr-s"><label class="pp"><span>₹</span><input type="number" min="0" step="1" inputmode="numeric" value="'+esc(x.price)+'" data-price="'+esc(x.id)+'" aria-label="Monthly rent for '+esc(x.name)+'"><small>/month</small></label>'+
  '<label class="tg"><input type="checkbox" data-active="'+esc(x.id)+'"'+(on?' checked':'')+'><span>'+(on?'Shown':'Hidden')+'</span></label>'+
  '<button type="button" class="btn line ed" data-edit="'+esc(x.id)+'">Edit</button></div></article>'}).join("")||
  '<p class="empty">No products match. <button type="button" class="linkbtn" data-clear>Show all products</button></p>'}
const byId=id=>items.find(x=>String(x.id)===String(id));
document.addEventListener("change",async e=>{
 const pi=e.target.closest("[data-price]");if(pi){const x=byId(pi.dataset.price);if(!x)return;const raw=pi.value.trim(),v=Math.round(Number(raw));
  if(raw===""||!(v>=0)){pi.value=x.price;toast("Please type the monthly rent in rupees, like 600",true);return}
  if(v===x.price)return;const old=x.price;x.price=v;
  try{Object.assign(x,await api.upsert(x));toast("Saved: "+x.name+" is now "+fmt(v)+"/month")}catch(err){x.price=old;pi.value=old;toast("Couldn't save: "+msg(err),true)}return}
 const ac=e.target.closest("[data-active]");if(ac){const x=byId(ac.dataset.active);if(!x)return;const old=x.active!==false;x.active=ac.checked;
  try{Object.assign(x,await api.upsert(x));renderList();toast(x.active?"Now shown on the website":"Hidden from the website")}catch(err){x.active=old;renderList();toast("Couldn't save: "+msg(err),true)}}});
document.addEventListener("keydown",e=>{if(e.key==="Enter"&&e.target.matches("[data-price]"))e.target.blur();
 if(e.key==="Escape"){if(!$("cf").hidden)$("cfN").click();else if(!$("ed").hidden)closeEditor()}});
document.addEventListener("click",e=>{const c=e.target.closest("[data-cat]");if(c){cat=c.dataset.cat;renderList();return}
 if(e.target.closest("[data-clear]")){$("q").value="";cat="all";renderList();return}
 const ed=e.target.closest("[data-edit]");if(ed){openEditor(byId(ed.dataset.edit));return}
 const mk=e.target.closest("[data-main]");if(mk){const i=+mk.dataset.main,u=draft.images.splice(i,1)[0];draft.images.unshift(u);dirty=true;renderPhotos();return}
 const rm=e.target.closest("[data-rm]");if(rm){const i=+rm.dataset.rm,u=draft.images.splice(i,1)[0];
  if(pending.includes(u)){pending=pending.filter(p=>p!==u);api.removeFiles([u]).catch(()=>{})}else removed.push(u);dirty=true;renderPhotos()}});
$("q").addEventListener("input",renderList);

/* ---------- editor ---------- */
function fillCats(sel){const extra=[...new Set(items.map(x=>x.category))].filter(k=>catIdx(k)===999);if(sel&&catIdx(sel)===999&&!extra.includes(sel))extra.push(sel);
 $("fCat").innerHTML=KNOWN.map(c=>'<option value="'+esc(c[0])+'">'+esc(c[1])+'</option>').join("")+extra.map(k=>'<option value="'+esc(k)+'">'+esc(k)+'</option>').join("")+'<option value="__new">+ New category…</option>';
 $("fCat").value=sel;$("nc").hidden=true}
function renderPhotos(){const im=draft.images||[];
 $("phs").innerHTML=im.map((u,i)=>'<figure class="'+(i===0?'main':'')+'"><img src="'+esc(src(thumb(u)))+'" alt="Photo '+(i+1)+'">'+(i===0?'<span class="mainb">Main photo</span>':'')+
  '<div class="acts">'+(i===0?'':'<button type="button" data-main="'+i+'">Make main</button>')+'<button type="button" class="rm" data-rm="'+i+'" aria-label="Remove photo '+(i+1)+'">Remove</button></div></figure>').join("");
 $("phHint").textContent=im.length?"The main photo is shown on the website card. Customers can tap to see the rest.":"No photos yet. Add at least one so customers can see the product."}
function openEditor(x){cur=x||null;draft=x?JSON.parse(JSON.stringify(x)):{id:null,key:null,name:"",category:cat!=="all"?cat:KNOWN[0][0],tag:"",price:"",features:[],images:[],active:true,sort:null};
 draft.images=(draft.images||[]).filter(okUrl);pending=[];removed=[];dirty=false;$("eErr").textContent="";$("up").textContent="";
 $("edT").textContent=x?"Edit product":"Add a new product";$("delP").hidden=!x;
 $("fName").value=draft.name;$("fPrice").value=draft.price;fillCats(draft.category);$("fNew").value="";$("fTag").value=draft.tag||"";
 $("fFeat").value=(draft.features||[]).join("\n");$("fActive").checked=draft.active!==false;renderPhotos();
 $("ed").hidden=false;document.documentElement.style.overflow="hidden";$("ed").querySelector(".sh").scrollTop=0;setTimeout(()=>$(x?"fPrice":"fName").focus(),60)}
async function closeEditor(force){if(dirty&&!force){if(!await ask("Discard your changes?","Your changes to this product are not saved yet.","Discard","Keep editing",true))return}
 if(pending.length)api.removeFiles(pending).catch(()=>{});pending=[];removed=[];
 $("ed").hidden=true;document.documentElement.style.overflow="";cur=null;draft=null;dirty=false}
$("ef").addEventListener("input",()=>{dirty=true});
$("fCat").addEventListener("change",()=>{const n=$("fCat").value==="__new";$("nc").hidden=!n;if(n)$("fNew").focus()});
$("edX").addEventListener("click",()=>closeEditor());$("cancel").addEventListener("click",()=>closeEditor());
$("file").addEventListener("change",async e=>{const files=[...e.target.files];e.target.value="";if(!files.length)return;
 if(!draft.key)draft.key=makeKey();let ok=0;
 for(let i=0;i<files.length;i++){$("up").textContent="Uploading photo "+(i+1)+" of "+files.length+"…";
  try{const u=await api.upload(files[i],draft.key);draft.images.push(u);if(live)pending.push(u);ok++;dirty=true;renderPhotos()}catch(err){toast("Photo "+(i+1)+": "+msg(err),true)}}
 $("up").textContent=ok?(ok+" photo"+(ok>1?"s":"")+" added. Press “Save changes” to keep them."):""});
$("ef").addEventListener("submit",async e=>{e.preventDefault();const err=$("eErr");err.textContent="";
 const name=$("fName").value.trim(),raw=$("fPrice").value.trim(),price=Math.round(Number(raw));let category=$("fCat").value;
 if(name.length<2){err.textContent="Please type the product name.";$("fName").focus();return}
 if(raw===""||!(price>=0)){err.textContent="Please type the monthly rent in rupees, like 600.";$("fPrice").focus();return}
 if(category==="__new"){category=$("fNew").value.trim();if(category.length<2){err.textContent="Please type a name for the new category.";$("fNew").focus();return}}
 Object.assign(draft,{name:name.slice(0,120),price,category:category.slice(0,60),tag:$("fTag").value.trim().slice(0,40),
  features:$("fFeat").value.split("\n").map(s=>s.trim()).filter(Boolean).slice(0,8).map(s=>s.slice(0,90)),active:$("fActive").checked});
 if(!draft.key)draft.key=makeKey();if(draft.sort==null)draft.sort=Math.max(0,...items.map(x=>x.sort||0))+10;
 const b=$("save");b.disabled=true;b.textContent="Saving…";
 try{const s=await api.upsert(draft),i=items.findIndex(x=>String(x.id)===String(s.id));if(i>=0)items[i]=s;else items.push(s);
  const rem=removed;removed=[];pending=[];api.removeFiles(rem).catch(()=>{});dirty=false;const isNew=!cur;closeEditor(true);renderList();
  toast((isNew?"Product added. ":"Saved. ")+(live?"It's live on the website now.":"(Demo mode: saved in this browser.)"))}
 catch(x){err.textContent="Couldn't save: "+msg(x)}finally{b.disabled=false;b.textContent="Save changes"}});
$("delP").addEventListener("click",async()=>{if(!cur)return;
 if(!await ask("Delete “"+cur.name+"”?","It will be removed from the website. This can't be undone. To hide it for a while instead, switch off “Show on website”.","Delete","Cancel",true))return;
 try{await api.remove(cur);items=items.filter(x=>x.id!==cur.id);if(pending.length)api.removeFiles(pending).catch(()=>{});pending=[];removed=[];dirty=false;closeEditor(true);renderList();toast("Product deleted")}
 catch(x){toast("Couldn't delete: "+msg(x),true)}});
$("add").addEventListener("click",()=>openEditor(null));

/* ---------- start ---------- */
async function start(){$("lf").hidden=true;$("app").hidden=false;
 try{items=await api.list()}catch(e){toast("Couldn't load products: "+msg(e),true);items=[]}renderList()}
if(!live){$("demo").hidden=false;$("lo").hidden=true;start();
 $("reset").addEventListener("click",async()=>{if(await ask("Reset the demo?","This clears the changes you made in demo mode and brings back the original products.","Reset","Cancel")){try{localStorage.removeItem(DKEY)}catch(e){}start();toast("Demo reset")}})}
else{sb.auth.getSession().then(({data})=>{if(data.session)check();else $("lf").hidden=false});
 async function check(){const {data,error}=await sb.rpc("is_admin");if(error||data!==true){$("lf").hidden=false;$("app").hidden=true;$("lerr").textContent="This account isn't on the admins list. Ask the owner to add your email.";await sb.auth.signOut();return}start()}
 $("lf").addEventListener("submit",async e=>{e.preventDefault();$("lerr").textContent="";const b=$("lb");b.disabled=true;b.textContent="Logging in…";
  const {error}=await sb.auth.signInWithPassword({email:$("le").value.trim(),password:$("lp").value});b.disabled=false;b.textContent="Log in";
  if(error)$("lerr").textContent=/Invalid login/i.test(error.message)?"Wrong email or password.":msg(error);else check()});
 $("lo").addEventListener("click",async()=>{await sb.auth.signOut();location.reload()})}
}
"""


def page(CONFIG, ITEMS, CATS, base_css):
    C = CONFIG
    pre = "../../"
    seed = [{"key": i["key"], "name": i["name"], "category": i["cat"], "tag": i["tag"], "price": i["price"],
             "features": i["bullets"], "images": i["images"], "sort": (n + 1) * 10} for n, i in enumerate(ITEMS)]
    cats = [[c[0], (c[1].rstrip(" &") + " & " + c[2]) if "&" in c[1] else c[1] + " " + c[2]] for c in CATS]
    js = (JS.replace("__URL__", json.dumps(C.get("supabase_url", ""))).replace("__KEY__", json.dumps(C.get("supabase_anon_key", "")))
            .replace("__SEED__", json.dumps(seed, ensure_ascii=False)).replace("__CATS__", json.dumps(cats, ensure_ascii=False)))
    return f"""<!DOCTYPE html>
<html lang="en-IN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Products | Rentilla admin</title><meta name="robots" content="noindex,nofollow"><meta name="theme-color" content="#0d2518">
<link rel="icon" type="image/png" href="{pre}img/favicon.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Krona+One&family=Playfair+Display:ital,wght@0,600;0,700;1,700&display=swap" rel="stylesheet">
<script src="{pre}config.js"></script><script src="{pre}js/supabase.js"></script>
<style>{base_css}{CSS}</style></head><body>
<header class="ah"><a class="logo" href="{pre}index.html"><img src="{pre}img/logo.png" alt="Rentilla" width="40" height="40"><span><b>RENTILLA</b><small>ADMIN</small></span></a>
<nav class="tabs" aria-label="Admin sections"><a href="../">Orders</a><a class="on" href="./" aria-current="page">Products</a><a href="{pre}index.html" target="_blank" rel="noopener">View website</a></nav>
<button class="lo" id="lo" type="button">Log out</button></header>
<div class="demo" id="demo" hidden>Demo mode: changes are saved in this browser only. Connect Supabase to update the live website. <button type="button" id="reset">Reset demo</button></div>
<form class="login" id="lf" hidden><h2>Team <em style="color:var(--green)">login</em></h2>
<input id="le" type="email" placeholder="Email" autocomplete="username" required><input id="lp" type="password" placeholder="Password" autocomplete="current-password" required>
<button class="btn" id="lb" type="submit">Log in</button><div class="err" id="lerr" role="alert"></div></form>
<main class="aw" id="app" hidden>
<div class="hd"><div><h1>Products</h1><p class="meta" id="count"></p></div><button class="btn amber" id="add" type="button">+ Add product</button></div>
<div class="help"><b>Change a price:</b> type the new amount and tap outside the box. It saves by itself.
<b>Change name or photos:</b> tap <b>Edit</b>. <b>Hide a product:</b> untick it.</div>
<div class="tool"><input id="q" type="search" placeholder="Search products, e.g. fridge" aria-label="Search products"></div>
<div class="chips2" id="cats" role="group" aria-label="Filter by category"></div>
<div id="list"></div></main>

<div class="sheet" id="ed" hidden role="dialog" aria-modal="true" aria-labelledby="edT"><div class="sh">
<div class="sh-h"><button class="x" id="edX" type="button" aria-label="Close">←</button><h2 id="edT">Edit product</h2></div>
<form class="fm2" id="ef" novalidate>
<div class="box"><h3>Photos</h3><p class="hint" id="phHint"></p><div class="phs" id="phs"></div>
<label class="btn line upl">+ Add photos<input id="file" type="file" accept="image/*" multiple aria-label="Add photos"></label>
<div class="up" id="up" role="status"></div></div>
<label>Product name<input id="fName" maxlength="120" autocomplete="off" placeholder="e.g. 3 Seater Sofa"></label>
<label>Monthly rent<span class="price-in"><span>₹</span><input id="fPrice" type="number" min="0" step="1" inputmode="numeric" placeholder="600"></span>
<span class="hint">Deposit is worked out automatically (2 months’ rent).</span></label>
<label>Category<select id="fCat"></select></label>
<label id="nc" hidden>New category name<input id="fNew" maxlength="60" placeholder="e.g. Kids Furniture"></label>
<label>Small label on the photo <span class="hint">(optional, e.g. “Double bed”)</span><input id="fTag" maxlength="40"></label>
<label>Features <span class="hint">(one per line, up to 8)</span><textarea id="fFeat" placeholder="Premium seasoned solid wood&#10;Mattress size: 6×3 ft"></textarea></label>
<label class="sw"><input id="fActive" type="checkbox"><span><b>Show on website</b><span class="hint">Untick to hide it without deleting.</span></span></label>
<div class="err" id="eErr" role="alert"></div>
<button class="del" id="delP" type="button">Delete this product</button>
<div class="sh-f"><button class="btn" id="save" type="submit">Save changes</button><button class="btn line" id="cancel" type="button">Cancel</button></div>
</form></div></div>
<div class="cf" id="cf" hidden role="alertdialog" aria-modal="true" aria-labelledby="cfT"><div class="cf-b"><h3 id="cfT"></h3><p id="cfP"></p><div><button type="button" id="cfY" class="btn"></button><button type="button" id="cfN" class="btn line"></button></div></div></div>
<div class="toast" id="toast" hidden role="status" aria-live="polite"></div>
<script>{js}</script></body></html>"""


def sql(ITEMS):
    def q(s): return "'" + str(s).replace("'", "''") + "'"
    def arr(xs): return "array[" + ",".join(q(x) for x in xs) + "]::text[]" if xs else "'{}'::text[]"
    rows = ",\n".join(
        f"  ({q(i['key'])}, {q(i['name'])}, {q(i['cat'])}, {q(i['tag'])}, {int(i['price'])}, {arr(i['bullets'])}, {arr(i['images'])}, {(n + 1) * 10})"
        for n, i in enumerate(ITEMS))
    return f"""
-- ============ Products catalogue (edited from /admin/products/) ============
create table if not exists public.products (
  id uuid primary key default gen_random_uuid(),
  key text unique not null check (key ~ '^[a-z0-9_-]{{1,40}}$'),
  name text not null check (char_length(name) between 2 and 120),
  category text not null check (char_length(category) between 1 and 60),
  tag text check (tag is null or char_length(tag) <= 40),
  price integer not null check (price between 0 and 1000000),
  features text[] not null default '{{}}',
  images text[] not null default '{{}}',
  active boolean not null default true,
  sort integer not null default 0,
  updated_at timestamptz not null default now()
);
create index if not exists products_sort_idx on public.products (sort);
alter table public.products enable row level security;
drop policy if exists "anyone can see shown products" on public.products;
create policy "anyone can see shown products" on public.products for select to anon, authenticated using (active or public.is_admin());
drop policy if exists "admins add products" on public.products;
create policy "admins add products" on public.products for insert to authenticated with check (public.is_admin());
drop policy if exists "admins edit products" on public.products;
create policy "admins edit products" on public.products for update to authenticated using (public.is_admin()) with check (public.is_admin());
drop policy if exists "admins delete products" on public.products;
create policy "admins delete products" on public.products for delete to authenticated using (public.is_admin());

-- Public bucket for product photos (anyone can view, only admins can change)
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('products', 'products', true, 5242880, array['image/jpeg','image/png','image/webp']) on conflict (id) do nothing;
drop policy if exists "admins see product photos" on storage.objects;
create policy "admins see product photos" on storage.objects for select to authenticated using (bucket_id = 'products' and public.is_admin());
drop policy if exists "admins upload product photos" on storage.objects;
create policy "admins upload product photos" on storage.objects for insert to authenticated with check (bucket_id = 'products' and public.is_admin());
drop policy if exists "admins change product photos" on storage.objects;
create policy "admins change product photos" on storage.objects for update to authenticated using (bucket_id = 'products' and public.is_admin());
drop policy if exists "admins delete product photos" on storage.objects;
create policy "admins delete product photos" on storage.objects for delete to authenticated using (bucket_id = 'products' and public.is_admin());

-- Starting catalogue (only added if missing, so your later edits are never overwritten)
insert into public.products (key, name, category, tag, price, features, images, sort) values
{rows}
on conflict (key) do nothing;
"""
