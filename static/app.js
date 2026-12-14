const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const esc = (s="") => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const api = async (url, options={}) => {
  const res = await fetch(url, {credentials:"same-origin", ...options});
  const data = await res.json().catch(()=>({error:"Unexpected server response"}));
  if(!res.ok) throw new Error(data.error || "Request failed");
  return data;
};
function showView(view){
  $$(".view").forEach(el=>el.classList.toggle("hidden",el.id!==view));
  $$(".tab").forEach(el=>el.classList.toggle("active",el.dataset.view===view));
}
$$(".tab").forEach(b=>b.addEventListener("click",()=>showView(b.dataset.view)));

$("#complaintForm").addEventListener("submit", async e=>{
  e.preventDefault(); $("#formError").textContent="";
  const form = e.currentTarget;
  try{
    const data = await api("/api/complaints",{method:"POST",body:new FormData(form)});
    const c=data.complaint;
    $("#submitted").classList.remove("hidden");
    $("#submitted").innerHTML=`<h3>✓ Complaint registered successfully</h3><p>Your tracking ID is:</p><div class="tracking-code">${esc(c.tracking_id)}</div><p>Keep this number to check progress. An acknowledgement has been created in the portal.</p><button class="btn btn-primary" id="goTrack">Track this complaint →</button>`;
    $("#goTrack").addEventListener("click",()=>{showView("track");$("#trackingInput").value=c.tracking_id;loadTracking(c.tracking_id)});
    form.reset(); $("#submitted").scrollIntoView({behavior:"smooth",block:"center"});
  }catch(err){$("#formError").textContent=err.message}
});
async function loadTracking(id){
  const slot=$("#trackingResult");slot.innerHTML="<p class='muted'>Looking up complaint…</p>";
  try{
    const {complaint:c}=await api(`/api/complaints/${encodeURIComponent(id.trim())}`);
    slot.innerHTML=`<div class="detail-card"><div class="section-head"><h3>${esc(c.tracking_id)}</h3><span class="status">${esc(c.status)}</span></div>
      <div class="detail-grid"><div><span>Category</span><strong>${esc(c.category)}</strong></div><div><span>Village / Ward</span><strong>${esc(c.village)} / ${esc(c.ward)}</strong></div><div><span>Assigned to</span><strong>${esc(c.assigned_to||"Not yet assigned")}</strong></div><div><span>Last updated</span><strong>${esc(new Date(c.updated_at).toLocaleString())}</strong></div></div>
      <p>${esc(c.description)}</p>${c.photo_url?`<img src="${c.photo_url}" alt="Complaint evidence">`:""}
      <h3>Activity timeline</h3><ol class="timeline">${c.timeline.map(t=>`<li><strong>${esc(t.status)}</strong><small>${esc(new Date(t.created_at).toLocaleString())} · ${esc(t.actor)}</small><p>${esc(t.remark)}</p></li>`).join("")}</ol></div>`;
  }catch(err){slot.innerHTML=`<p class="error">${esc(err.message)}</p>`}
}
$("#trackForm").addEventListener("submit",e=>{e.preventDefault();loadTracking($("#trackingInput").value)});
$("#voiceBtn").addEventListener("click",()=>{
  const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!SpeechRecognition){$("#formError").textContent="Voice typing is not supported in this browser. You can use your phone keyboard's microphone instead.";return}
  const rec=new SpeechRecognition();const lang=$("#language").value;
  rec.lang=lang.includes("Kannada")?"kn-IN":lang.includes("हिंदी")?"hi-IN":lang.includes("తెలుగు")?"te-IN":lang.includes("தமிழ்")?"ta-IN":lang.includes("मराठी")?"mr-IN":"en-IN";
  rec.interimResults=false;rec.onresult=e=>{const area=$('[name="description"]');area.value+=(area.value?" ":"")+e.results[0][0].transcript};
  rec.onerror=()=>{$("#formError").textContent="Could not capture voice. Please try again or type your complaint."};
  rec.start();
});
async function checkAdmin(){
  try{const me=await api("/api/admin/me");if(me.logged_in)openDashboard(me.username)}catch{}
}
function openDashboard(username){$("#loginPanel").classList.add("hidden");$("#dashboard").classList.remove("hidden");$("#adminName").textContent=username;loadAdmin()}
$("#loginForm").addEventListener("submit",async e=>{
  e.preventDefault();$("#loginError").textContent="";
  const f=new FormData(e.currentTarget);
  try{const r=await api("/api/admin/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({username:f.get("username"),password:f.get("password")})});openDashboard(r.username)}
  catch(err){$("#loginError").textContent=err.message}
});
$("#logoutBtn").addEventListener("click",async()=>{await api("/api/admin/logout",{method:"POST"});$("#dashboard").classList.add("hidden");$("#loginPanel").classList.remove("hidden")});
$("#refreshBtn").addEventListener("click",loadAdmin);$("#statusFilter").addEventListener("change",loadAdmin);
async function loadAdmin(){
  try{
    const status=$("#statusFilter").value;
    const {complaints}=await api(`/api/admin/complaints?status=${encodeURIComponent(status)}`);
    const all=await api("/api/admin/complaints");
    const list=all.complaints;
    $("#stats").innerHTML=[["Total",list.length],["Active",list.filter(c=>!["Resolved","Rejected"].includes(c.status)).length],["Resolved",list.filter(c=>c.status==="Resolved").length],["Escalated",list.filter(c=>c.status==="Escalated").length]].map(([a,b])=>`<div class="stat"><span>${a}</span><strong>${b}</strong></div>`).join("");
    $("#complaintList").innerHTML=complaints.length?complaints.map(c=>`
      <article class="complaint-card" data-id="${esc(c.tracking_id)}"><div class="section-head"><h3>${esc(c.tracking_id)} · ${esc(c.category)}</h3><span class="status">${esc(c.status)}</span></div>
      <p>${esc(c.village)}, Ward ${esc(c.ward)} · ${esc(c.citizen_name)} · ${esc(c.phone)}<br>${esc(c.description)}</p>
      ${c.photo_url?`<a href="${c.photo_url}" target="_blank" rel="noopener">View attached photo</a>`:""}
      <div class="admin-fields"><label>Assign to<input class="assign" value="${esc(c.assigned_to)}" placeholder="Officer / department"></label>
      <label>Status<select class="newstatus">${["Submitted","Under Review","Assigned","In Progress","Resolved","Rejected","Escalated"].map(s=>`<option ${c.status===s?"selected":""}>${s}</option>`).join("")}</select></label>
      <label class="wide">Official remarks (required)<textarea class="remark" rows="2" placeholder="Record action taken or reason for change"></textarea></label>
      <button class="btn btn-primary wide save-update">Save update & timeline</button><p class="error update-error wide"></p></div></article>`).join(""):"<p class='muted'>No complaints match this filter.</p>";
    $$(".save-update").forEach(btn=>btn.addEventListener("click",async()=>{
      const card=btn.closest(".complaint-card"),id=card.dataset.id;
      const payload={assigned_to:card.querySelector(".assign").value,status:card.querySelector(".newstatus").value,remark:card.querySelector(".remark").value};
      const err=card.querySelector(".update-error");err.textContent="";
      try{await api(`/api/admin/complaints/${encodeURIComponent(id)}`,{method:"PATCH",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});await loadAdmin()}
      catch(e){err.textContent=e.message}
    }));
  }catch(err){$("#complaintList").innerHTML=`<p class="error">${esc(err.message)}</p>`}
}
checkAdmin();
