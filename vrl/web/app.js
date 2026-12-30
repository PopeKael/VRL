"use strict";
const $ = id => document.getElementById(id);
const human = value => String(value || 'Unknown').replace(/[_-]/g,' ').replace(/^./, c=>c.toUpperCase());
function showProvenance(value){
  const target=$("detail-provenance");target.replaceChildren();
  for(const [key,entry] of Object.entries(value || {})){
    const term=document.createElement('dt'), description=document.createElement('dd');
    term.textContent=human(key);
    description.textContent=typeof entry==='object' ? displayMetadata(entry) : String(entry);
    target.append(term,description);
  }
}
function showIdentity(){
  const ref=refs.find(r=>r.id===$("existing").value);
  $("reference-identity").textContent=ref ? ref.name+' · '+human(ref.category)+(ref.master_id===current.id?' · This image is the master':'') :
    'Create a reference identity or attach this image to an existing one.';
  $("master").checked=Boolean(ref&&ref.master_id===current.id);
  const character = ref?.category === "characters" || (!ref && $("ref-category").value === "characters");
  $("master").disabled = !current.approved || (character && current.root !== null);
}
  const displayMetadata = value => JSON.stringify(value, (_, v) =>
    typeof v === "string" ? v.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]/g, "") : v, 2);
// Never interpret an upstream HTML error page as a successful API response.
const api = async (path, method = "GET", body) => {
  const requestId = method === "GET" ? "" : (globalThis.crypto?.randomUUID?.().replace(/-/g,"") ||
    Date.now().toString(16).padStart(16,"0") + Math.random().toString(16).slice(2).padEnd(16,"0").slice(0,16));
  const headers = body ? {"Content-Type":"application/json"} : {};
  if (requestId) headers["X-VRL-Request-ID"] = requestId;
  let r;
  try {
    r = await fetch("api/v1/" + path, {method, headers, body:body ? JSON.stringify(body) : undefined});
  } catch (_) {
    console.error("VRL request failed", {method, route:path.split("/")[0], requestId, status:"network"});
    throw new Error("VRL could not be reached. Your edits remain here. Retry when the connection returns." +
      (requestId ? " Reference " + requestId : ""));
  }
  const contentType = (r.headers.get("Content-Type") || "").split(";")[0].trim().toLowerCase();
  const diagnostic = {method, route:path.split("/")[0], status:r.status, contentType, requestId};
  let data;
  if (contentType === "application/json" || contentType.endsWith("+json")) {
    try { data = await r.json(); } catch (_) { /* Report malformed responses below. */ }
  }
  if (!r.ok || data === undefined) {
    console.error("VRL request failed", diagnostic);
    const reason = data?.error || data?.message || "The service returned an unexpected response";
    throw new Error(reason + " (HTTP " + r.status + ", " + (contentType || "unknown content type") + ")." +
      (requestId ? " Reference " + requestId : ""));
  }
  return data;
};
const tags = s => s.split(",").map(t => t.trim()).filter(Boolean);
const options = (el, values) => values.forEach(v => el.add(new Option(human(v), v)));
let current = null, refs = [], offset = 0, generation = 0, legacyService = false, detailViewer = null;
const editIds = ["edit-title","edit-description","edit-tags","edit-origin","edit-purpose","edit-approved"];
const draftKey = id => "vrl-image-draft:" + id;
const draftBase = a => JSON.stringify([a.title,a.description,a.tags,a.origin,a.purpose,a.approved]);
const editValues = () => Object.fromEntries(editIds.map(id => [id, id === "edit-approved" ? $(id).checked : $(id).value]));
function applyEdits(values) {
  for (const id of editIds) if (Object.hasOwn(values, id)) {
    if (id === "edit-approved") { if (!$(id).disabled) $(id).checked = !!values[id]; }
    else $(id).value = values[id];
  }
}
// Drafts stay in this browser tab and are never submitted automatically.
function readDraft(id) {
  try { return JSON.parse(sessionStorage.getItem(draftKey(id)) || "null"); } catch (_) { return null; }
}
function saveDraft() {
  if (!current) return;
  try {
    sessionStorage.setItem(draftKey(current.id), JSON.stringify({values:editValues(), base:draftBase(current)}));
    $("discard-draft").hidden = false;
  } catch (_) { /* The open form still retains edits if storage is unavailable. */ }
}
function clearDraft(id) {
  try { sessionStorage.removeItem(draftKey(id)); } catch (_) {}
  $("discard-draft").hidden = true;
}
for (const id of editIds) $(id).addEventListener("input", saveDraft);
$("discard-draft").onclick = () => {
  clearDraft(current.id);
  applyEdits({"edit-title":current.title,"edit-description":current.description,"edit-tags":current.tags.join(", "),
    "edit-origin":current.origin || "other","edit-purpose":current.purpose || "unspecified","edit-approved":current.approved});
  $("detail-status").textContent = "Local draft discarded.";
};
async function gallery(reset = true) {
  const request = ++generation;
  if (reset) { offset = 0; $("gallery").replaceChildren(); }
  const params = new URLSearchParams({q:$("search").value, [legacyService ? "kind" : "origin"]:$("kind").value, purpose:$("purpose").value,
    category:$("category").value, approved:$("approval").value, offset, limit:60});
  try {
    const data = await api("assets?" + params);
    if (request !== generation) return;
    data.items.forEach(item => {
      const tile = document.createElement("article");
      tile.className = "tile";
      const thumb = document.createElement("button"); thumb.type = "button"; thumb.className = "rv-thumb";
      thumb.setAttribute("aria-label", "View original: " + item.title);
      thumb.onclick = () => ReferenceViewer.open({source:"api/v1/assets/" + item.id + "/content", metadata:{title:item.title}});
      const image = document.createElement("img");
      image.src = "api/v1/assets/" + item.id + "/thumbnail";
      image.alt = ""; image.loading = "lazy";
      const body = document.createElement("div");
      const title = document.createElement("strong"); title.textContent = item.title;
      const info = document.createElement("span");
      info.textContent = (item.origin || item.kind) + " · " + (item.purpose || "unspecified") + " · " + (item.approved ? "Approved" : "Pending");
      const group = document.createElement("span");
      group.textContent = item.references.map(r => r.name + " · " + r.category).join(", ") || "No reference identity";
      thumb.append(image);
      const review = document.createElement("button"); review.type = "button"; review.textContent = "Review";
      review.onclick = () => detail(item.id);
      body.append(title, info, group, review); tile.append(thumb, body);
      $("gallery").append(tile);
    });
    offset += data.items.length;
    $("status").textContent = offset + " of " + data.total + " assets";
    $("more").hidden = offset >= data.total;
  } catch (e) { $("status").textContent = e.message; }
}
async function detail(id, {character = false} = {}) {
  try {
    current = await api("assets/" + id);
    refs = await api("references");
    if (detailViewer) detailViewer.destroy();
    $("asset-info").textContent = human(current.origin || current.kind) + ' · ' + current.width + ' × ' + current.height
      + ' · ' + (current.approved ? 'Approved for reuse' : 'Pending approval');
    $("edit-title").value = current.title; $("edit-description").value = current.description;
    $("edit-tags").value = current.tags.join(", "); $("edit-approved").checked = current.approved;
    $("edit-origin").value = current.origin || "other"; $("edit-purpose").value = current.purpose || "unspecified";
    showProvenance(current.provenance);
      $("detail-metadata").textContent = displayMetadata(current.source_metadata || {});
    $("existing").replaceChildren(new Option("Create a new reference", ""));
    refs.forEach(r => $("existing").add(new Option(r.name + " · " + human(r.category), r.id)));
    const linked=refs.find(r=>r.versions.some(v=>v.asset_id===current.id));
    if(linked)$("existing").value=linked.id;
    $("ref-name").value = current.title; showIdentity();
    $("detail-identity").hidden = character;
    $("open-character").hidden = true;
    const master = refs.some(r => r.master_id === current.id);
    $("edit-approved").disabled = master;
    $("edit-approval-hint").textContent = master ? "This image is a master. Change or clear its master selection before revoking approval." :
      character && current.root !== null ? "Make an independent VRL copy before approving this source." :
      "Approval makes this image available for reuse. Saving a change requires confirmation.";
    if (character && current.root !== null) $("edit-approved").disabled = true;
    $("detail-status").textContent = legacyService ? "Restart VRL to edit with the updated schema." : "";
    $("save-asset").disabled = legacyService; $("link-ref").disabled = legacyService;
    $("history-output").hidden = true;
    const draft = readDraft(id);
    $("discard-draft").hidden = !draft;
    if (draft?.values) {
      applyEdits(draft.values);
      $("detail-status").textContent = draft.base !== draftBase(current) ?
        "Local draft restored, but the catalogue changed since it was started. Review before saving." :
        "Local draft restored. Review the fields before saving.";
    }
    $("new-ref").hidden = Boolean($("existing").value);
    if (!$("detail").open) $("detail").showModal();
    detailViewer = ReferenceViewer.mount($("preview-viewer"), {source:"api/v1/assets/" + id + "/content", metadata:{title:current.title}});
  } catch (e) { $("status").textContent = e.message; }
}
$("detail").addEventListener("close", () => { if (detailViewer) detailViewer.destroy(); detailViewer = null; });
$("detail-form").onsubmit = async e => {
  e.preventDefault();
  try {
    if ($("edit-approved").checked !== current.approved &&
        !confirm(($("edit-approved").checked ? "Approve “" : "Revoke reuse approval for “") + current.title + "” ?")) return;
    current = await api("assets/" + current.id, "PATCH", {title:$("edit-title").value,
      description:$("edit-description").value, tags:tags($("edit-tags").value), approved:$("edit-approved").checked,
      origin:$("edit-origin").value, purpose:$("edit-purpose").value});
    clearDraft(current.id);
    $("detail-status").textContent = "Asset saved.";
    showIdentity();
    await gallery();
  } catch (err) {
    saveDraft();
    $("detail-status").textContent = err.message + " Your edits remain in the form; retry the save.";
  }
};
$("existing").onchange = () => { $("new-ref").hidden = Boolean($("existing").value); showIdentity(); };
$("ref-category").onchange = showIdentity;
$("link-ref").onclick = async () => {
  try {
    if ($("master").checked && !current.approved) throw new Error("Save asset approval first.");
    const rid = $("existing").value;
    const previous = refs.find(r => r.id === rid)?.master_id;
    const next = $("master").checked ? current.id : previous === current.id ? null : previous;
    if (next !== previous && !confirm(next ? "Set “" + current.title + "” as the master for this reference?" :
      "Clear this image as the reference master?")) return;
    const body = rid ? {asset_ids:[current.id]} : {name:$("ref-name").value, category:$("ref-category").value, asset_ids:[current.id]};
    if ($("master").checked) body.master_id = current.id;
    else if(refs.find(r=>r.id===rid)?.master_id===current.id)body.master_id=null;
    const saved=await api("references" + (rid ? "/" + rid : ""), rid ? "PATCH" : "POST", body);
    refs=await api("references");
    // A new name may resolve to an existing character identity.
    if(!rid && !Array.from($("existing").options).some(option => option.value === saved.id))
      $("existing").add(new Option(saved.name+" · "+human(saved.category),saved.id));
    $("existing").value=saved.id;$("new-ref").hidden=true;showIdentity();
    // The reference ID is also the persistent character profile ID.
    $("open-character").hidden = saved.category !== "characters";
    if (saved.category === "characters") $("open-character").href = window.vrlNavigation.href({character:saved.id});
    $("detail-status").textContent = "Reference saved.";
    await gallery();
  } catch (e) { $("detail-status").textContent = e.message; }
};
$("history").onclick = async () => {
  try {
    $("history-output").textContent = JSON.stringify(await api("assets/" + current.id + "/history"), null, 2);
    $("history-output").hidden = false;
  } catch (e) { $("detail-status").textContent = e.message; }
};
function sourceMode() {
  const link = $("source-mode").value === "link";
  $("link-fields").hidden = !link; $("upload-field").hidden = link;
  $("sidecar-field").hidden = link;
  $("file").required = !link; $("path").required = link;
}
let inspected = null, duplicate = null;
function resetInspection() {
  inspected = null; duplicate = null;
  $("review").hidden = true; $("inspection-visual").hidden = true;
  $("register-submit").hidden = true; $("open-duplicate").hidden = true;
  $("register-error").textContent = "";
}
$("source-mode").onchange = () => { sourceMode(); resetInspection(); };
["file","sidecars","root","path"].forEach(id => $(id).addEventListener("change", resetInspection));
$("path").addEventListener("input", resetInspection);
$("add").onclick = () => { $("register-form").reset(); sourceMode(); resetInspection(); $("register").showModal(); };
const fileData = file => new Promise((resolve, reject) => {
  const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(",")[1]);
  reader.onerror = reject; reader.readAsDataURL(file);
});
async function selectedSource() {
  if ($("source-mode").value === "link") {
    if (!$("root").value || !$("path").value.trim()) throw new Error("Choose a root and relative path.");
    return {root:$("root").value, path:$("path").value};
  }
  const file = $("file").files[0], sides = [...$("sidecars").files];
  if (!file || file.size > 24*1024*1024) throw new Error("Select an image under 24 MiB.");
  if (sides.length > 4 || sides.some(f => f.size > 256*1024)) throw new Error("Use up to four sidecars under 256 KiB each.");
  return {filename:file.name, data:await fileData(file),
    sidecars:await Promise.all(sides.map(async f => ({name:f.name, data:await fileData(f)})))};
}
$("inspect").onclick = async () => {
  resetInspection(); $("inspect").disabled = true;
  try {
    const source = await selectedSource();
    const result = await api("inspect", "POST", source);
    inspected = {...source, expected_sha256:result.facts.sha256}; duplicate = result.duplicate_id;
    $("inspect-preview").src = "data:image/jpeg;base64," + result.thumbnail;
    document.querySelector(".inspection-preview").dataset.orientation =
      (result.facts.display_height || result.facts.height) > (result.facts.display_width || result.facts.width) ? "portrait" : "landscape";
    $("inspect-info").textContent = result.facts.filename + " · " + result.facts.width + " × " +
      result.facts.height + " · " + result.facts.format + (duplicate ? " · Already registered" : "");
    $("title").value = result.suggestions.title.slice(0,200);
    $("reg-description").value = result.suggestions.description;
    $("reg-tags").value = result.suggestions.tags.join(", ");
    $("reg-origin").value = result.suggestions.origin; $("reg-purpose").value = result.suggestions.purpose;
    $("provenance").value = JSON.stringify(result.suggestions.provenance, null, 2);
    ["title","description","tags","origin","provenance"].forEach(k => $(k + "-source").textContent = result.sources[k]);
      $("inspect-metadata").textContent = displayMetadata(result.facts);
    $("review").hidden = false; $("inspection-visual").hidden = false; $("register-submit").hidden = Boolean(duplicate);
    $("open-duplicate").hidden = !duplicate;
    if (duplicate) $("register-error").textContent = "Identical image already registered.";
  } catch (err) { $("register-error").textContent = err.message; }
  finally { $("inspect").disabled = false; }
};
const onCharacterPage = () => new URLSearchParams(location.search).has("character");
$("open-duplicate").onclick = async () => {
  const id = duplicate; $("register").close(); if (id) await detail(id, {character:onCharacterPage()});
};
$("register-form").onsubmit = async e => {
  e.preventDefault();
  try {
    if (!inspected || duplicate) throw new Error("Inspect the source first.");
    const body = {...inspected, title:$("title").value, description:$("reg-description").value,
      origin:$("reg-origin").value, purpose:$("reg-purpose").value, tags:tags($("reg-tags").value),
      approved:$("reg-approved").checked, provenance:JSON.parse($("provenance").value || "{}")};
    if (body.approved && !confirm("Register “" + body.title + "” as approved for reuse?")) return;
    $("register-submit").disabled = true;
    const item = await api("assets", "POST", body);
    window.dispatchEvent(new CustomEvent("vrl-registered", {detail:item}));
    $("register").close(); await gallery(); await detail(item.id, {character:onCharacterPage()});
  } catch (err) { $("register-error").textContent = err.message; }
  finally { $("register-submit").disabled = false; }
};
document.querySelectorAll("[data-close]").forEach(b => b.onclick = () => $(b.dataset.close).close());
let debounce;
$("search").oninput = () => { clearTimeout(debounce); debounce = setTimeout(() => gallery(), 180); };
["kind","purpose","category","approval"].forEach(id => $(id).onchange = () => gallery());
$("more").onclick = () => gallery(false);
(async () => {
  try {
    const info = await api("info");
    legacyService = !Array.isArray(info.origins);
    if (legacyService) {
      $("service-notice").textContent = "The running VRL service needs a restart to enable inspection and the updated metadata fields. Existing assets remain available.";
      $("service-notice").hidden = false; $("add").disabled = true;
      options($("kind"), info.kinds || []); await gallery(); return;
    }
    options($("kind"), info.origins); options($("purpose"), info.purposes);
    ["reg-origin","edit-origin"].forEach(id => options($(id), info.origins));
    ["reg-purpose","edit-purpose"].forEach(id => options($(id), info.purposes));
    options($("category"), info.categories); options($("ref-category"), info.categories);
    options($("root"), info.roots);
    if (!info.roots.length) $("source-mode").options[1].disabled = true;
    sourceMode(); await gallery();
    const asset=new URLSearchParams(location.search).get("asset");
    if(asset&&/^[a-f0-9-]{36}$/i.test(asset))await detail(asset);
  } catch (e) { $("status").textContent = e.message; }
})();

async function pollLibraryActivity(){
  try {
    const response=await fetch('api/v1/operations');
    if(!response.ok) return;
    const rows=await response.json(), now=Date.now()/1000;
    document.getElementById('operation-status').textContent=rows
      .filter(r=>['working','waiting','queued','warning','error'].includes(r.state)||now-(r.finished||0)<10)
      .map(r=>r.title+' — '+r.stage+' · '+r.state+
        (r.done==null?'':' · '+r.done+(r.total==null?'':' / '+r.total))+
        ' · '+Math.max(0,Math.floor((r.finished||now)-r.started))+'s'+(r.message?' · '+r.message:'')).join(' | ');
  } catch (_) { /* Standalone library remains usable if status is unavailable. */ }
}
pollLibraryActivity();setInterval(pollLibraryActivity,1500);
