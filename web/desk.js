"use strict";
const $ = selector => document.querySelector(selector);
const esc = value => String(value ?? "").replace(/[&<>"']/g, c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const percent = x => (100*x).toFixed(1)+"%";
const stamp = x => new Date(x).toLocaleString("en-IN",{day:"2-digit",month:"short",year:"numeric",hour:"2-digit",minute:"2-digit",timeZone:"Asia/Kolkata"});
const badge = t=>`<span class="pill ${esc(t)}">${esc(t)}</span>`;
const options = (names, selected)=> names.map(n=>`<option ${n===selected?"selected":""}>${esc(n)}</option>`).join("");
const pictures = {
  intake:"M5 3h10l4 4v14H5z M8 13h8 M12 9v8",
  queue:"M4 5h16v14H4z M4 13h5l1 2h4l1-2h5",
  register:"M5 3h14v18H5z M9 8h6 M9 12h6 M9 16h4",
  overview:"M4 19V9 M11 19V4 M18 19v-7",
  accuracy:"M4 19h16 M4 16l5-6 4 3 7-9",
  track:"M3 6h18v13H3z M3 7l9 6 9-6",
  mic:"M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0z M5 10v1a7 7 0 0 0 14 0v-1 M12 18v4"
};
const icon = name => `<svg viewBox="0 0 24 24" fill="none" aria-hidden="true" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${pictures[name]}"/></svg>`;
const logo = `<div class="logo"><svg viewBox="0 0 36 36" aria-hidden="true"><path fill="#80ddc3" d="M2 10 18 1l16 9-16 9z"/><path d="m2 17 16 9 16-9M2 24l16 9 16-9" stroke="#daf9eb" stroke-width="3" fill="none"/></svg>Civirevia</div>`;
const skyline = `<svg class="city" viewBox="0 0 480 230" aria-hidden="true">
<circle cx="332" cy="135" r="111" fill="#e9d497"/><circle cx="332" cy="135" r="128" fill="none" stroke="#335459"/>
<path fill="#42787c" d="M0 124h38V91h36v28h30V76h18V49h30v50h29V60h37v59h31V94h35v100H0z"/>
<path fill="#23555f" d="M0 141h42v-30h18V70h33v89h67v-40h26v-17h34v42h40v-32h13a54 54 0 0 1 108 0h11v43h20V84h34v58h34v88H0z"/>
<path d="M327 38v26M247 132h161M265 178h129M276 138v32m18-32v32m18-32v32m18-32v32m18-32v32m18-32v32m18-32v32M336 80q23 8 24 31" fill="none" stroke="#83b6af" stroke-width="4"/>
<path d="M0 176q75-71 161 0t170 12q50-24 149-14v56H0" fill="#148071"/><path d="M0 195q74-65 175-5t185 8q57-30 120-5v37H0" fill="#0d424a"/><path d="M0 219q79-54 168-16t175 10q80-34 137-14" fill="none" stroke="#85dbc0" stroke-width="2"/></svg>`;

let followReceipt, user, rows=[], audit, current, epoch=0, toastId, speech;
const sections = {intake:"New petition",queue:"Review queue",register:"Case register",overview:"Ward overview",accuracy:"Model results",track:"Track a receipt"};
function say(text, bad=false) {
  clearTimeout(toastId);
  $("#toast").hidden=false;
  $("#toast").textContent=text;
  $("#toast").className=bad?"error":"";
  toastId=setTimeout(()=>$("#toast").hidden=true,6500);
}
async function api(path, data={}) {
  const response=await fetch("/api/"+path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
  const result=await response.json();
  if(response.status===401){user=null;rows=[];gate(false);}
  if(!response.ok) throw new Error(result.error);
  return result;
}
function listen(el, event, fn) {
  if(!el)return;
  el.addEventListener(event, async e=>{
    if(event==="submit")e.preventDefault();
    const btn=event==="submit"?e.submitter:el.tagName==="BUTTON"?el:null;
    if(btn)btn.disabled=true;
    try{await fn(e);}catch(err){say(err.message,true);}
    finally{if(btn)btn.disabled=false;}
  });
}
function go(name) {
  if(location.hash==="#"+name)return render();
  location.hash=name;
}
function gate(track) {
  $("#app").innerHTML=`<div class="access"><div class="gate">
    <section class="welcome"><div>${logo}<h1>Municipal service desk</h1><p>Find an earlier complaint, check the repair history and keep residents informed.</p></div>${skyline}</section>
    <section class="auth"><div class="upper">Galaxy Warriors · DSCET</div>
    ${track?tracking()+`<a href="#login">Staff sign in</a>`:`<h2>Staff sign in</h2>
    <p class="muted">Enter the officer or supervisor code printed in the terminal when you started the app.</p>
    <form id="login"><label for="code">Local access code</label><input type="password" id="code" required maxlength="80" autocomplete="off" placeholder="Enter your code">
    <button class="primary full">Sign in</button></form>
    <a href="#track">Track a petition with a receipt →</a>
    <footer>Local prototype · Use fictional details only</footer>`}</section></div></div>`;
  if(track)return bindTracking();
  listen($("#login"),"submit",async()=>{
    const {role}=await api("login",{code:$("#code").value.trim()});
    await go(role==="Officer"?"intake":"queue");
  });
}
function tracking(){
 return `<h2>Track a petition</h2><p class="muted">Use the complete receipt from the service desk. Only public updates are shown.</p>
 <form id="trackForm"><label for="receipt">Receipt code</label><input id="receipt" required autocomplete="off" maxlength="80" placeholder="CV-…">
 <button class="primary full">Check status</button></form><div id="updates" aria-live="polite"></div>`;
}
function timeline(list) {
 return `<div class="timeline">${list.map(e=>`<div class="event"><b>${esc(e.status)}</b> ${e.role?esc(e.role):""}<br>
   <small>${stamp(e.at)} IST</small><p>${esc(e.message||e.public)}</p>${e.note?`<small>Internal note · ${esc(e.note)}</small>`:""}</div>`).join("")}</div>`;
}
function bindTracking(){
 listen($("#trackForm"),"submit",async()=>{
   $("#updates").innerHTML="";
   const r=await api("track",{receipt:$("#receipt").value.trim()});
   $("#updates").innerHTML=`<div class="block"><div class="between"><b>${esc(r.id)} · ${esc(r.department)}</b>${badge(r.status)}</div>${timeline(r.updates)}</div>`;
 });
}
async function render(){
  const run=++epoch;
  if(speech)speech.abort();
  user=await api("session");
  if(run!==epoch)return;
  const [page,id]=location.hash.slice(1).split("/");
  if(!user.role)return gate(page==="track");
  const res=await api("register");
  if(run!==epoch)return;
  rows=res.rows;audit=res.audit;
  current=Object.hasOwn(sections,page)?page:user.role==="Officer"?"intake":"queue";
  if(current==="intake" && user.role!=="Officer")current="queue";
  const pending=rows.filter(r=>r.status==="Pending").length;
  $("#app").innerHTML=`<aside>${logo}<div class="upper">Workspace</div><nav>${Object.entries(sections)
    .filter(([k])=>k!=="intake"||user.role==="Officer")
    .map(([key,label])=>`<a href="#${key}" class="${key===current?"on":""}">${icon(key)}${label}${key==="queue"&&pending?`<b>${pending}</b>`:""}</a>`).join("")}</nav>
    <div class="tail"><strong>${user.role}</strong><small>Local session</small><button class="link" id="logout">Sign out</button></div></aside>
    <main><div class="wrapper"><div class="header between"><div><div class="upper">Service desk &nbsp; / &nbsp; Galaxy Warriors</div>
    <h1>${id?"Petition "+esc(id):sections[current]}</h1></div><div class="row"><span class="pill green">● Local demo</span>
    <button class="mini" id="reload">Refresh</button></div></div><section id="content"></section>
    <footer>PS 1.3 &nbsp;·&nbsp; Fictional records only &nbsp;·&nbsp; Times in IST &nbsp;·&nbsp; No emergency dispatch</footer></div></main>`;
  document.querySelectorAll("nav a").forEach(a=>listen(a,"click",async e=>{
    if(a.hash===location.hash){e.preventDefault();await render();}
  }));
  listen($("#logout"),"click",async()=>{await api("logout");rows=[];user=null;await go("login");});
  listen($("#reload"),"click",render);
  window.scrollTo(0,0);
  if(id && ["register","queue"].includes(current))return detail(id,run);
  if(current==="intake")return intake();
  if(current==="track"){
    $("#content").innerHTML=`<div class="panel auth">${tracking()}</div>`;
    bindTracking();
    if(followReceipt){$("#receipt").value=followReceipt;followReceipt=null;$("#trackForm").requestSubmit();}
    return;
  }
  if(current==="overview")return overview();
  if(current==="accuracy")return results(run);
  register();
}

const examples=[
 ["School gate leak · Tanglish","School gate pakkathula pipe leak aagudhu.","W07","Lotus School Gate A","PIPE-W07-014"],
 ["Only the school name","School gate pakkathula pipe leak aagudhu.","","Lotus School Gate A",""],
 ["New live wire hazard","The pipe is leaking again. A live wire is exposed.","W07","Lotus School Gate A","PIPE-W07-014"],
 ["Road damage after repair","The road has a crack at the gate.","W07","Lotus School Gate A",""],
 ["Garbage · Tamil","குப்பை தொட்டி நிரம்பியுள்ளது. குப்பை அகற்றப்படவில்லை.","W03","Jade Park","BIN-W03-006"],
 ["Leak · Hindi","पाइप से पानी टपक रहा है।","W07","Lotus School Gate A","PIPE-W07-014"],
 ["Power outage · Telugu","మా వీధిలో కరెంట్ పోయింది.","W02","Stone Bridge",""],
 ["Asset ID only","Water is leaking from the valve.","","","PIPE-W07-014"]
];
const linkId = id=>`<a href="#register/${esc(id)}">${esc(id)}</a>`;
function shortList(items){
  return items.map(r=>`<div class="list"><div class="between">${linkId(r.id)}${badge(r.status)}</div><p>${esc(r.text.slice(0,100))}</p>
   <small>${esc(r.department)} · ${esc(r.ward||"Ward unknown")} · ${stamp(r.reported_at)}</small></div>`).join("")||`<p class="muted">No reports here yet.</p>`;
}
function intake(){
 $("#content").innerHTML=`<div class="grid intake"><form class="panel" id="intake">
   <div class="between"><h2>Petition details</h2><button type="reset" class="link">Clear</button></div>
   <label for="example">Example</label><select id="example"><option value="">Enter a complaint</option>
   ${examples.map((x,i)=>`<option value="${i}">${x[0]}</option>`).join("")}</select>
   <label for="text">Complaint</label><textarea id="text" name="text" required maxlength="2000" rows="4" placeholder="Describe the incident in your own words"></textarea>
   <div class="actions"><button type="button" class="iconbtn mini" id="voice">${icon("mic")}Dictate</button>
   <select class="mini" id="locale" aria-label="Dictation language"><option value="en-IN">English (India)</option><option value="en-US">English (US)</option><option value="ta-IN">தமிழ்</option><option value="hi-IN">हिन्दी</option><option value="te-IN">తెలుగు</option></select></div>
   <div class="hint" id="speechInfo" aria-live="polite">On-device dictation needs a supported browser and language pack.</div>
   <div class="pair"><div><label for="ward">Ward</label><input name="ward" id="ward" placeholder="W07" maxlength="8"></div>
   <div><label for="asset_id">Asset ID</label><input name="asset_id" id="asset_id" maxlength="32" placeholder="PIPE-W07-014"></div></div>
   <label for="landmark">Landmark</label><input name="landmark" id="landmark" maxlength="80" placeholder="Lotus School Gate A">
   <p class="hint">Omit personal details. Keep the location fields as precise as possible.</p>
   <button class="primary full">Analyse petition</button></form><div id="evidence" aria-live="polite"></div></div>`;
 let version=0;
 function reset(){
   version++;
   $("#evidence").innerHTML=`<div class="panel hero"><div class="upper">Case W-041</div><h2>Did the leak ever stop?</h2>
    <p>Two wards have a Lotus School. Find the correct repair and see how the resident’s answer changes the recommendation.</p>
    <button class="primary" id="sample">Try the school gate case</button></div>
    <div class="panel"><div class="between"><h2>Latest reports</h2><a href="#register">View all</a></div>${shortList(rows.slice(0,3))}</div>`;
   listen($("#sample"),"click",()=>{load("0");$("#intake").requestSubmit();});
 }
 function load(i){
   const record=examples[i]||[];
   $("#example").value=i;
   ["text","ward","landmark","asset_id"].forEach((k,n)=>$("#"+k).value=record[n+1]||"");
   reset();
 }
 reset();
 const form=$("#intake");
 listen(form,"input",reset);
 listen(form,"reset",reset);
 listen($("#example"),"change",e=>load(e.target.value));
 listen($("#voice"),"click",dictate);
 listen(form,"submit",async()=>{
   const report=Object.fromEntries(new FormData(form));
   const seq=++version;
   await inspect({report},null,()=>seq===version&&form.isConnected);
 });
}

async function dictate(){
 if(speech){speech.stop();return;}
 const Recognition=window.SpeechRecognition||window.webkitSpeechRecognition;
 const box=$("#speechInfo"), text=$("#text"), code=$("#locale").value;
 const unavailable="Local speech recognition is unavailable for this language. Type a report or use your device’s offline keyboard dictation.";
 if(!Recognition || !("processLocally" in Recognition.prototype)){box.textContent=unavailable;return;}
 try{
   if(Recognition.available && await Recognition.available({langs:[code],processLocally:true})!=="available"){
      box.textContent=unavailable;return;
   }
   if(!text.isConnected)return;
   const recognizer=new Recognition();
   recognizer.lang=code;recognizer.processLocally=true;
   recognizer.onresult=e=>{
     text.value=(text.value+" "+e.results[0][0].transcript).trim().slice(0,2000);
     text.dispatchEvent(new Event("input",{bubbles:true}));
     box.textContent="Check the transcript before analysing.";
   };
   recognizer.onerror=()=>box.textContent=unavailable;
   const btn=$("#voice");
   recognizer.onend=()=>{speech=null;btn.innerHTML=icon("mic")+"Dictate";if(box.textContent==="Listening…")box.textContent="Dictation ended.";};
   recognizer.start();speech=recognizer;btn.textContent="Stop";box.textContent="Listening…";
 }catch{speech=null;box.textContent=unavailable;}
}
const answers = {NEVER_STOPPED:"Never stopped",STOPPED_THEN_RETURNED:"Stopped, then returned",UNSURE:"Unsure"};
const guidance = {
 NEEDS_LOCATION_CHECK:"Confirm the site before linking. If several places remain plausible, keep the report separate.",
 NEW_OR_UNCERTAIN:"No earlier case has sufficient evidence for a link.",
 NEEDS_RESTORATION_CHECK:"Ask the reporter whether the repair worked.",
 OPEN_CASE_REPEAT:"Review this report alongside the existing open case.",
 SUSPECTED_UNRESOLVED:"Check the earlier closure. A failed repair is possible.",
 POSSIBLE_RECURRENCE:"Link this report as a new occurrence after service returned.",
 UNCERTAIN_RELATION:"The resident is unsure. Confirm the repair history or save separately.",
 POSSIBLE_CROSS_DEPARTMENT_LINK:"Review the shared site with the other department. A common cause is unconfirmed."
};
const meter=(label,value,total=1,text=percent(value))=>`<div class="meter"><span>${esc(label)}</span><progress max="${total}" value="${value}"></progress><b>${esc(text)}</b></div>`;
function match(m){
 return `<div class="match"><div class="between">${linkId(m.case_id)} · ${m.state==="CLOSED"?"Closed":"Open"}<b class="score">${percent(m.score)} match</b></div>
 <p>${esc(m.text)}</p><small>${esc(m.department)} · ${esc(m.place_reason)} · ${m.days.toFixed(1)} days earlier</small>
 <details><summary>Scoring and timeline</summary>
 ${meter("TF-IDF",m.lexical)}${meter("Pair projection",m.paired)}${meter("Location",m.location)}${meter("Recency",m.recency)}
 <small>55% combined text, 35% location and 10% recency. The score describes similarity.</small>
 ${m.events.map(e=>`<p class="compact">${stamp(e.event_at)} · ${e.event_type}</p>`).join("")}</details></div>`;
}
function assessment(a,interactive=false){
 const rest=[...a.candidates,...a.related].filter(r=>r.case_id!==a.best?.case_id);
 const n=a.stress.filter(s=>s.supported).length;
 return `<div class="between"><h2>${esc(a.routes[0].name)}</h2>${badge(a.urgency)}</div>
 <p class="muted">Model score ${percent(a.routes[0].score)} · Next ${a.routes[1].name} ${percent(a.routes[1].score)}</p>
 ${a.uncertain?'<div class="warn">Check the department. The wording is unfamiliar or the score is low.</div>':""}
 <p><b>Summary</b> · ${esc(a.summary)}</p>
 <p class="compact"><b>Priority</b> · ${esc(a.reason)} ${a.urgency!=="NORMAL"||a.reason.startsWith("Possible")?"“"+esc(a.evidence)+"”":""}</p>
 ${a.best?match(a.best):""}
 ${rest.length?`<details><summary>Other candidates (${rest.length})</summary>${rest.map(match).join("")}</details>`:""}
 ${a.stress.length?`<details ${a.fragile?"open":""}><summary>Location checks · ${n}/${a.stress.length} stable</summary>
 <p class="muted">What if a location detail was missing?</p>${a.stress.map(s=>`<div class="between compact"><span>Without ${esc(s.field)}</span>${s.supported?badge("Same case"):badge("Check site")}</div>`).join("")}
 ${a.fragile?'<div class="warn">The match depends on a single clue. Verify it and leave a note before linking.</div>':""}</details>`:""}
 ${a.clarify?`<div class="warn"><strong>Ask for the ${a.clarify.label.toLowerCase()}</strong>
 <p>${a.clarify.cases} earlier reports could fit. Confirm the value with the reporter.</p>
 <small>Possible values · ${esc(a.clarify.choices.join(", "))}</small></div>`:""}
 ${a.question&&interactive?`<div class="block"><h3>${esc(a.question)}</h3>
 <div class="actions">${Object.entries(answers).map(([id,v])=>`<button type="button" data-answer="${id}" class="mini ${id===a.answer?"selected":""}">${v}</button>`).join("")}</div></div>`:""}
 <div class="tip"><h3>${esc(a.title)}</h3><p>${guidance[a.relation]}</p></div>`;
}
async function inspect(body,row,live){
 let generation=0;
 const target=$("#evidence"),req=crypto.randomUUID();
 async function choose(answer){
   const here=++generation;
   const a=await api("inspect",{...body,answer});
   if(!live()||!target.isConnected||generation!==here)return;
   const existing=target.querySelector("#note")?.value||"";
   const dept=target.querySelector("#department")?.value||a.routes[0].name;
   target.innerHTML=`<div class="panel">${assessment(a,true)}
    <form id="decision">
    ${row?`<label for="department">Route to</label><select id="department">${options(user.departments,dept)}</select>`:""}
    <label for="note">Internal note</label><textarea id="note" maxlength="400" rows="2" placeholder="What should the next reviewer know?">${esc(existing)}</textarea>
    <div class="actions">${row?`${a.can_approve?'<button class="primary" value="Link">Approve link</button>':""}
    <button value="Separate">Save separately</button>${a.best?'<button value="Reject">Reject link</button>':""}`:
    '<button class="primary" value="submit">Send to review</button>'}</div></form>
    <p class="hint">${row?"Explain a rejection, route change, critical decision or uncertain case.":"The supervisor confirms the route and any proposed link."}</p></div>`;
   target.querySelectorAll("[data-answer]").forEach(btn=>listen(btn,"click",()=>choose(btn.dataset.answer)));
   if(innerWidth<756&&!answer)target.scrollIntoView({block:"start"});
   listen($("#decision"),"submit",async e=>{
     if(!live()||here!==generation)return;
     const payload={...body,request:req,answer:a.answer,note:$("#note").value};
     if(row)Object.assign(payload,{choice:e.submitter.value,department:$("#department").value,rev:row.rev,fingerprint:a.fingerprint});
     const saved=await api(row?"decide":"submit",payload);
     if(row){await go("register/"+saved.id);say("Decision recorded.");return;}
     $("#content").innerHTML=`<div class="panel"><div class="between"><h2>Petition received</h2>${badge("Pending")}</div>
      <p>Give the reporter this private tracking code. This is the only time the desk shows it.</p>
      <code class="receipt" id="newReceipt">${esc(saved.receipt)}</code>
      <div class="actions"><button class="primary" id="copy">Copy receipt</button>
      <button id="follow">Track status</button>${linkId(saved.id)}<button id="again">New petition</button></div></div>`;
     listen($("#copy"),"click",async()=>{await navigator.clipboard.writeText(saved.receipt);say("Receipt copied.");});
     listen($("#again"),"click",render);
     listen($("#follow"),"click",()=>{followReceipt=saved.receipt;go("track");});
     window.scrollTo(0,0);
   });
 }
 await choose(row?.answer||"");
}

function register(){
 const pending=current==="queue";
 const list=rows.filter(r=>!pending||r.status==="Pending");
 list.sort((a,b)=>["CRITICAL","HIGH","NORMAL"].indexOf(a.priority)-["CRITICAL","HIGH","NORMAL"].indexOf(b.priority));
 $("#content").innerHTML=`<div class="panel"><div class="filters"><input type="search" id="search" aria-label="Search reports" placeholder="Search by ID, text or ward">
  <select id="service" aria-label="Department">${options(["All departments",...user.departments])}</select>
  <select id="state" aria-label="Status">${options(pending?["Pending"]:["All statuses","Pending","Assigned","In progress","Resolved","Reopened"])}</select>
  <select id="priority" aria-label="Priority">${options(["All priorities","CRITICAL","HIGH","NORMAL"])}</select></div>
  <div id="found"></div></div>`;
 function filter(){
   const term=$("#search").value.trim().toLowerCase();
   const data=list.filter(r=>[r.text,r.ward,r.landmark,r.id,r.link].join(" ").toLowerCase().includes(term)&&
    [[$("#service"),r.department],[$("#state"),r.status],[$("#priority"),r.priority]].every(([el,v])=>el.value.startsWith("All ")||el.value===v));
   $("#found").innerHTML=data.length?`<div class="scroller"><table><thead><tr><th>Petition</th><th>Description</th><th>Department</th><th>Priority</th><th>Status</th></tr></thead>
    <tbody>${data.map(r=>`<tr><td>${linkId(r.id)}<small>${stamp(r.reported_at)}</small></td>
    <td class="subject">${esc(r.text.slice(0,92))}${r.text.length>92?"…":""}<small>${esc(r.ward)} · ${esc(r.landmark)}</small></td>
    <td>${r.department}</td><td>${badge(r.priority)}</td><td>${badge(r.status)}<small>${esc(r.relation)}</small></td></tr>`).join("")}
    </tbody></table></div><p class="muted">${data.length} reports · Critical first</p>`:
    `<h3>${pending?"No matching petitions await review.":"No matching petitions."}</h3><p class="muted">Check the filters or refresh the register.</p>`;
 }
 filter();document.querySelectorAll(".filters>*").forEach(el=>listen(el,"input",filter));
}

async function detail(id,run){
 const {row:r,transitions}=await api("detail",{id});
 if(epoch!==run)return;
 const supervisor=user.role==="Supervisor",review=supervisor&&r.status==="Pending";
 const others=rows.filter(x=>x.link===r.id||r.link===x.id||(r.link&&x.link===r.link&&x.id!==r.id));
 $("#content").innerHTML=`<p><a href="#${current}">← Back to ${sections[current].toLowerCase()}</a></p>
 <div class="grid"><div><div class="panel">
 <div class="between"><h2>${r.department}</h2>${badge(r.status)} ${badge(r.priority)}</div>
 <p>${esc(r.text)}</p><small>${esc([r.ward,r.landmark,r.asset_id].filter(Boolean).join(" · ")||"No location supplied")}</small>
 <p><b>${r.status==="Pending"?"Suggested":"Decision"}</b> · ${esc(r.relation)} ${r.link?linkId(r.link):""}</p>
 ${r.answer?`<small>Repair response · ${answers[r.answer]}</small>`:""}
 <div class="block"><h3>History</h3>${timeline(r.timeline)}</div></div>
 ${others.length?`<div class="panel"><h2>Related reports</h2>${shortList(others)}</div>`:""}</div>
 <div><div id="evidence">${supervisor&&transitions.length?`<form class="panel" id="advance"><h2>Update work status</h2>
 <label for="status">Next status</label><select id="status">${options(transitions)}</select>
 <label for="message">Public update</label><textarea id="message" rows="2" maxlength="200" required placeholder="Visible with the receipt"></textarea>
 <label for="private">Internal note</label><input id="private" maxlength="400">
 <button class="primary full" id="postUpdate">Post update</button></form>`:""}
 ${!review&&r.analysis?`<div class="panel"><div class="upper">At time of review</div>${assessment(r.analysis)}<p class="hint">${r.analysis.version} · Evidence ${r.analysis.fingerprint.slice(0,16)}</p></div>`:""}
 ${!r.analysis&&!supervisor?'<div class="panel"><h2>Fictional history</h2><p class="muted">This case predates the live register. A supervisor can update its status.</p></div>':""}
 </div></div></div>`;
 if(review) await inspect({id},r,()=>run===epoch);
 const key=crypto.randomUUID();
 listen($("#advance"),"submit",async()=>{
   await api("progress",{id,rev:r.rev,request:key,status:$("#status").value,note:$("#private").value,message:$("#message").value});
   await render();say("Status available on the tracking receipt.");
 });
}
function stats(list){
 return `<div class="stats">${list.map(([k,v])=>`<div class="stat"><span>${esc(k)}</span><strong>${esc(v)}</strong></div>`).join("")}</div>`;
}
function overview(){
 const active=rows.filter(r=>r.status!=="Resolved");
 const open=rows.filter(r=>r.status==="Pending");
 $("#content").innerHTML=stats([["All petitions",rows.length],["Awaiting review",open.length],["Active critical",active.filter(r=>r.priority==="CRITICAL").length],["Approved links",rows.filter(r=>r.link).length]])+
 `<div class="grid"><div><section class="panel"><div class="between"><h2>Complaint hotspots</h2>
 <button class="mini" id="allWards">All wards</button></div>
 <p class="muted">Fictional ward grid · Select a ward to inspect active reports. Cells show counts, independent of real geography.</p>
 <div class="map" id="map"></div><p class="hint">Darker cells have more active reports. ${active.filter(r=>!r.ward).length} reports have no ward.</p></section>
 <section class="panel"><h2>Journal integrity</h2><p>${badge("Verified")} ${audit.count} events checked on refresh</p>
 <p class="muted">HMAC-SHA256 chain head</p><code class="receipt">${esc(audit.head)}</code>
 ${user.role==="Supervisor"?'<button id="export">Export register summary</button>':""}</section></div>
 <div><div class="panel"><h2>Active by department</h2>${user.departments.map(d=>{
  let n=active.filter(r=>r.department===d).length;
  return meter(d,n,active.length||1,n);
 }).join("")}</div><section class="panel" id="wardList"></section></div></div>`;
 const wards=[...new Set([...Array.from({length:12},(_,i)=>"W"+String(i+1).padStart(2,"0")),...active.map(r=>r.ward).filter(Boolean)])].sort();
 $("#map").innerHTML=wards.map(w=>{
  const n=active.filter(r=>r.ward===w).length;
  return `<button data-ward="${w}" class="${n>2?"high":n===2?"mid":n?"low":""}">${w}<b>${n}</b></button>`;
 }).join("");
 function show(w){
   $("#wardList").innerHTML=`<h2>${w||"All wards"} · Active reports</h2>`+shortList(active.filter(r=>!w||r.ward===w));
   document.querySelectorAll("[data-ward]").forEach(x=>x.classList.toggle("active",x.dataset.ward===w));
 }
 document.querySelectorAll("[data-ward]").forEach(x=>listen(x,"click",()=>show(x.dataset.ward)));
 listen($("#allWards"),"click",()=>show(""));
 listen($("#export"),"click",()=>{
   const summary=rows.map(({id,priority,department,status,ward,link,reported_at})=>({id,priority,department,status,ward,link,reported_at}));
   const url=URL.createObjectURL(new Blob([JSON.stringify({audit,summary},null,2)],{type:"application/json"}));
   const a=document.createElement("a");a.href=url;a.download="register.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 });
 show("");
}

async function results(run){
 const m=await api("metrics");if(run!==epoch)return;
 const f=m.fresh,r=m.matching;
 $("#content").innerHTML=stats([["Fresh wording",f.routing+"/"+f.total],["Macro-F1",f.macro_f1],["Priority",f.priority+"/"+f.total],["First match",r.ranked+"/"+r.pairs]])+
 `<div class="grid"><div class="panel"><h2>Routing by language</h2>
 <p class="muted">Separate synthetic wording test. These examples were excluded from training.</p>
 ${Object.entries(f.languages).map(([k,[n,d]])=>meter(k,n,d,n+" / "+d)).join("")}
 <p class="hint">Critical phrases detected in ${f.critical_found} of ${f.critical} critical reports. The sample is small.</p></div>
 <div class="panel"><h2>Finding the earlier report</h2><p class="muted">The same ${r.pairs} follow-ups and historical cases for each comparison.</p>
 ${[["TF-IDF",r.lexical],["With projection",r.projection],["Full checks",r.ranked]].map(([k,v])=>meter(k,v,r.pairs,v+"/"+r.pairs)).join("")}
 <p class="hint">The right case and relationship matched ${r.before} times before scripted repair answers and ${r.after} afterwards.</p>
 </div></div><div class="panel"><h2>Routing errors</h2>
 <p class="muted">Implicit descriptions and unfamiliar local terms can confuse the model. A supervisor can correct each route.</p>
 <div class="scroller"><table><thead><tr><th>Set</th><th>Complaint</th><th>Expected</th><th>Suggested</th><th>Review flag</th></tr></thead>
 <tbody>${[...f.errors,...m.template.errors].map(e=>`<tr><td>${f.errors.includes(e)?"Fresh":"Template"}</td><td class="subject">${esc(e.text)}</td>
 <td>${esc(e.expected)}</td><td>${esc(e.predicted)}</td><td>${e.check?"Yes":"No"}</td></tr>`).join("")}</tbody></table></div>
 <details><summary>Data split and missed follow-ups</summary>
 <p>${m.split.train} training reports · ${m.split.validation} validation · ${m.split.test} test. Incident pairs stay together. Template routing ${m.template.routing}/${m.template.total}.</p>
 <p>${m.development.total} separate development examples informed the glossary. Results above are for the fresh set. All data is fictional.</p>
 ${r.errors.map(([id,want,got])=>`<p>${id} · ${esc(want)} → ${esc(got)}</p>`).join("")}</details></div>`;
}
listen(window,"hashchange",render);
render().catch(e=>say(e.message,true));

