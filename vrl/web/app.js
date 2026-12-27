"use strict";
const $ = id => document.getElementById(id);
const api = async (path, method = "GET", body) => {
  const r = await fetch("api/v1/" + path, {
    method, headers: body ? {"Content-Type": "application/json"} : {},
    body: body ? JSON.stringify(body) : undefined
  });
  const data = await r.json();
  if (!r.ok) throw new Error(data.error + (data.asset_id ? " · " + data.asset_id : ""));
  return data;
};
const tags = s => s.split(",").map(t => t.trim()).filter(Boolean);
const options = (el, values) => values.forEach(v => el.add(new Option(v, v)));
let current = null, refs = [], offset = 0, generation = 0;
async function gallery(reset = true) {
  const request = ++generation;
  if (reset) { offset = 0; $("gallery").replaceChildren(); }
  const params = new URLSearchParams({q:$("search").value, kind:$("kind").value,
    category:$("category").value, approved:$("approval").value, offset, limit:60});
  try {
    const data = await api("assets?" + params);
    if (request !== generation) return;
    data.items.forEach(item => {
      const tile = document.createElement("button");
      tile.className = "tile";
      const image = document.createElement("img");
      image.src = "api/v1/assets/" + item.id + "/thumbnail";
      image.alt = ""; image.loading = "lazy";
      const body = document.createElement("div");
      const title = document.createElement("strong"); title.textContent = item.title;
      const info = document.createElement("span");
      info.textContent = item.kind + " · " + (item.approved ? "Approved" : "Pending");
      const group = document.createElement("span");
      group.textContent = item.references.map(r => r.name + " · " + r.category).join(", ") || "No reference identity";
      body.append(title, info, group); tile.append(image, body);
      tile.onclick = () => detail(item.id);
      $("gallery").append(tile);
    });
    offset += data.items.length;
    $("status").textContent = offset + " of " + data.total + " assets";
    $("more").hidden = offset >= data.total;
  } catch (e) { $("status").textContent = e.message; }
}
async function detail(id) {
  try {
    current = await api("assets/" + id);
    refs = await api("references");
    $("preview").src = "api/v1/assets/" + id + "/content";
    $("asset-info").textContent = current.kind + " · " + current.width + " × " + current.height +
      " · " + current.id + " · " + JSON.stringify(current.provenance);
    $("edit-title").value = current.title; $("edit-description").value = current.description;
    $("edit-tags").value = current.tags.join(", "); $("edit-approved").checked = current.approved;
    $("existing").replaceChildren(new Option("Create a new reference", ""));
    refs.forEach(r => $("existing").add(new Option(r.name + " · " + r.category, r.id)));
    $("ref-name").value = current.title; $("master").checked = false;
    $("detail-status").textContent = ""; $("history-output").hidden = true;
    $("new-ref").hidden = false;
    $("detail").showModal();
  } catch (e) { $("status").textContent = e.message; }
}
$("detail-form").onsubmit = async e => {
  e.preventDefault();
  try {
    current = await api("assets/" + current.id, "PATCH", {title:$("edit-title").value,
      description:$("edit-description").value, tags:tags($("edit-tags").value), approved:$("edit-approved").checked});
    $("detail-status").textContent = "Asset saved.";
    await gallery();
  } catch (err) { $("detail-status").textContent = err.message; }
};
$("existing").onchange = () => { $("new-ref").hidden = Boolean($("existing").value); };
$("link-ref").onclick = async () => {
  try {
    if ($("master").checked && !current.approved) throw new Error("Save asset approval first.");
    const rid = $("existing").value;
    const body = rid ? {asset_ids:[current.id]} : {name:$("ref-name").value, category:$("ref-category").value, asset_ids:[current.id]};
    if ($("master").checked) body.master_id = current.id;
    await api("references" + (rid ? "/" + rid : ""), rid ? "PATCH" : "POST", body);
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
  $("file").required = !link; $("path").required = link;
}
$("source-mode").onchange = sourceMode;
$("file").onchange = () => { if (!$("title").value && $("file").files[0]) $("title").value = $("file").files[0].name.replace(/\.[^.]+$/, ""); };
$("add").onclick = () => { $("register-form").reset(); sourceMode(); $("register-error").textContent = ""; $("register").showModal(); };
$("register-form").onsubmit = async e => {
  e.preventDefault();
  try {
    const body = {title:$("title").value, kind:$("reg-kind").value, tags:tags($("reg-tags").value),
      provenance:{notes:$("provenance").value}};
    if ($("source-mode").value === "link") { body.root = $("root").value; body.path = $("path").value; }
    else {
      const file = $("file").files[0];
      if (!file || file.size > 24*1024*1024) throw new Error("Select an image under 24 MiB.");
      body.data = await new Promise((resolve, reject) => {
        const reader = new FileReader(); reader.onload = () => resolve(reader.result.split(",")[1]);
        reader.onerror = reject; reader.readAsDataURL(file);
      });
      body.provenance.filename = file.name;
    }
    const item = await api("assets", "POST", body);
    $("register").close(); await gallery(); await detail(item.id);
  } catch (err) { $("register-error").textContent = err.message; }
};
document.querySelectorAll("[data-close]").forEach(b => b.onclick = () => $(b.dataset.close).close());
let debounce;
$("search").oninput = () => { clearTimeout(debounce); debounce = setTimeout(() => gallery(), 180); };
["kind","category","approval"].forEach(id => $(id).onchange = () => gallery());
$("more").onclick = () => gallery(false);
(async () => {
  try {
    const info = await api("info");
    options($("kind"), info.kinds); options($("reg-kind"), info.kinds);
    options($("category"), info.categories); options($("ref-category"), info.categories);
    options($("root"), info.roots);
    if (!info.roots.length) $("source-mode").options[1].disabled = true;
    sourceMode(); await gallery();
  } catch (e) { $("status").textContent = e.message; }
})();
