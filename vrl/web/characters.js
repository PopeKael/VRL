/* Reusable SVG components live in the character-guide-sprite in index.html.
   Direction names describe the screen, never the subject's anatomical left. */
const CharacterGuides = (() => {
  const ns = "http://www.w3.org/2000/svg";
  const components = {
    "face-front": [160, "Faces camera"],
    "face-left45": [160, "← Faces screen left"],
    "face-right45": [160, "Faces screen right →"],
    "face-left": [160, "← Faces screen left"],
    "face-right": [160, "Faces screen right →"],
    "half-front": [150, "Faces camera"],
    "half-left45": [150, "← Faces screen left"],
    "half-right45": [150, "Faces screen right →"],
    "full-front": [112.5, "Faces camera"],
    "full-side": [112.5, "← Faces screen left"],
    "full-rear": [112.5, "Back to camera"],
    "expression-smile": [160, "Faces camera"],
    "expression-serious": [160, "Faces camera"],
    "expression-surprised": [160, "Faces camera"],
    "expression-singing": [160, "Faces camera"]
  };
  function frame(slot, image) {
    const box = document.createElement("div");
    box.className = "character-frame";
    box.style.setProperty("--slot-ratio", slot.width / slot.height);
    if (image) {
      const img = document.createElement("img");
      img.src = "api/v1/assets/" + image.id + "/thumbnail";
      img.alt = image.title;
      box.append(img);
    } else if (components[slot.key]) {
      const svg = document.createElementNS(ns, "svg");
      svg.setAttribute("viewBox", "0 0 " + components[slot.key][0] + " 200");
      svg.setAttribute("aria-hidden", "true");
      const use = document.createElementNS(ns, "use");
      use.setAttribute("href", "#cg-" + slot.key);
      use.setAttribute("width", components[slot.key][0]);
      use.setAttribute("height", "200");
      svg.append(use); box.append(svg);
    } else {
      // Custom templates may define slots without matching artwork.
      box.append(document.createTextNode("Empty slot"));
    }
    return box;
  }
  return {frame, direction: key => components[key]?.[1] || ""};
})();

/* Character identities share VRL assets, approvals and the original image viewer. */
(() => {
  const params = new URLSearchParams(location.search);
  const ident = params.get("character");
  if (params.get("view") !== "characters" && !ident) return;
  const root = $("character-workspace");
  $("asset-browser").hidden = true; root.hidden = false;
  let profile, templates, allAssets = [], pendingImport = false;
  const el = (tag, text, cls) => {
    const n = document.createElement(tag);
    if (text != null) n.textContent = text;
    if (cls) n.className = cls;
    return n;
  };
  const button = (text, fn) => {
    const b = el("button", text); b.type = "button"; b.onclick = fn; return b;
  };
  const link = (text, href) => { const a = el("a", text, "button"); a.href = href; return a; };
  const field = (parent, title, value = "", kind = "input") => {
    const label = el("label", title), input = el(kind);
    input.value = value ?? ""; label.append(input); parent.append(label); return input;
  };
  const select = (parent, title, values, value) => {
    const label = el("label", title), input = el("select");
    values.forEach(([id, name]) => input.add(new Option(name, id)));
    input.value = value ?? ""; label.append(input); parent.append(label); return input;
  };
  const notice = el("p", "", "character-notice"); notice.setAttribute("role", "status");
  const run = async fn => {
    try { notice.textContent = ""; await fn(); }
    catch (e) { notice.textContent = e.message; }
  };
  const refresh = async () => { profile = await api("characters/" + ident); };
  const patch = async body => { profile = await api("characters/" + ident, "PATCH", body); };
  async function loadAssets() {
    allAssets = [];
    let offset = 0, total = 1;
    while (offset < total) {
      const page = await api("assets?limit=100&offset=" + offset);
      allAssets.push(...page.items); total = page.total;
      if (!page.items.length) break;
      offset += page.items.length;
    }
  }
  async function listing() {
    const rows = await api("characters");
    root.replaceChildren(el("h2", "Character profiles"), notice);
    for (const p of rows) {
      const row = el("article", null, "character-row");
      row.append(link(p.name, "?character=" + p.id),
        el("span", p.complete + " / " + p.total + " complete · " + p.approved_count + " approved"));
      root.append(row);
    }
    const form = el("form", null, "character-panel");
    form.append(el("h3", "Create character"));
    const name = field(form, "Character name"); name.required = true;
    const type = select(form, "Character type", [["real","Real"],["fictional","Fictional"],["stylised","Stylised"]], "fictional");
    const template = select(form, "Reference template", templates.map(t => [t.id,t.name]), templates[0].id);
    const refs = await api("references");
    const adopt = select(form, "Existing character identity (optional)",
      [["","Create a new identity"], ...refs.filter(r => r.category === "characters" && !rows.some(p => p.id === r.id))
        .map(r => [r.id,r.name])], "");
    const submit = el("button", "Create profile"); form.append(submit);
    form.onsubmit = e => { e.preventDefault(); run(async () => {
      submit.disabled = true;
      try {
        const p = await api("characters", "POST", {name:name.value, character_type:type.value,
          template_id:template.value, reference_id:adopt.value || null});
        location.href = "?character=" + p.id;
      } finally { submit.disabled = false; }
    }); };
    root.append(form); templateEditor();
  }
  function templateEditor() {
    const box = el("details", null, "character-panel");
    box.append(el("summary", "Configure reference templates"));
    const choice = select(box, "Template", [["","New template"], ...templates.map(t => [t.id,t.name])], "");
    const key = field(box, "Template key (lowercase letters, numbers, hyphens)"),
      name = field(box, "Template name"), slots = field(box, "Slots (JSON: key, group, label, width, height)", "", "textarea");
    slots.rows = 12;
    choice.onchange = () => {
      const t = templates.find(x => x.id === choice.value);
      key.value = t?.id || ""; key.disabled = !!t; name.value = t?.name || "";
      slots.value = JSON.stringify(t?.slots || [], null, 2);
    };
    choice.onchange();
    box.append(button("Save template", () => run(async () => {
      const body = {id:key.value, name:name.value, slots:JSON.parse(slots.value)};
      await api("character-templates" + (choice.value ? "/" + choice.value : ""), choice.value ? "PATCH" : "POST", body);
      location.reload();
    })));
    root.append(box);
  }
  function profileForm() {
    const form = el("form", null, "character-panel");
    form.append(el("h3", "Character details"));
    const name = field(form, "Name", profile.name); name.required = true;
    const aliases = field(form, "Aliases (comma separated)", (profile.aliases || []).join(", "));
    const type = field(form, "Character type", profile.character_type);
    const height = field(form, "Height (cm)", profile.height_cm);
    height.type = "number"; height.min = "0.01"; height.step = "any";
    const proportions = field(form, "Body proportions", profile.body_proportions, "textarea");
    const features = field(form, "Distinguishing features", profile.distinguishing_features, "textarea");
    const continuity = field(form, "Continuity instructions", profile.continuity, "textarea");
    const template = select(form, "Reference template", templates.map(t => [t.id,t.name]), profile.template_id);
    const variantBox = el("section"), variants = [];
    variantBox.append(el("h4", "Appearance variants")); form.append(variantBox);
    function variant(v = {}) {
      const box = el("fieldset"); box.append(el("legend", "Appearance variant")); variantBox.append(box);
      const n = field(box, "Name", v.name), h = field(box, "Hairstyle", v.hairstyle),
        c = field(box, "Costume", v.costume), a = field(box, "Accessories (comma separated)", (v.accessories || []).join(", ")),
        notes = field(box, "Notes", v.notes);
      const entry = () => ({name:n.value, hairstyle:h.value, costume:c.value, accessories:tags(a.value), notes:notes.value});
      variants.push(entry);
      box.append(button("Remove variant", () => { variants.splice(variants.indexOf(entry), 1); box.remove(); }));
    }
    (profile.variants || []).forEach(variant);
    variantBox.append(button("Add appearance variant", () => variant()));
    const measurements = field(form, "Additional measurements in cm (JSON key and value)", JSON.stringify(profile.measurements || {}, null, 2), "textarea");
    const overlay = profile.scale_overlay || {};
    const enabled = field(form, "Enable optional scale overlay settings"); enabled.type = "checkbox"; enabled.checked = !!overlay.enabled;
    const label = field(form, "Scale label", overlay.label), pixels = field(form, "Pixels per cm", overlay.pixels_per_cm);
    pixels.type = "number"; pixels.min = "0.01"; pixels.step = "any";
    form.append(el("p", "Scale settings are stored as metadata. Original images remain unchanged."));
    const save = el("button", "Save character details"); form.append(save);
    form.onsubmit = e => { e.preventDefault(); run(async () => {
      await patch({name:name.value, aliases:tags(aliases.value), character_type:type.value,
        height_cm:height.value ? Number(height.value) : null, body_proportions:proportions.value,
        distinguishing_features:features.value, continuity:continuity.value, template_id:template.value,
        variants:variants.map(f => f()), measurements:JSON.parse(measurements.value || "{}"),
        scale_overlay:{enabled:enabled.checked, label:label.value, pixels_per_cm:pixels.value ? Number(pixels.value) : null}});
      notice.textContent = "Character details saved."; renderReferences();
    }); };
    const panel = el("details", null, "character-panel");
    panel.append(el("summary", "Edit character details"), form); root.append(panel);
  }
  let referenceArea;
  const origin = v => ({photograph:"Photographed", generated:"Generated", other:"Unknown origin"}[v] || v);
  function renderReferences() {
    referenceArea.replaceChildren();
    const p = profile;
    const box = el("section", null, "character-panel");
    box.append(el("h3", "Source references and master"),
      el("p", "Sources retain their original bytes and IRL provenance. Approval is managed in image review."));
    const master = select(box, "Approved master image", [["","No master selected"],
      ...p.sources.filter(s => s.approved && s.managed).map(s => [s.id,s.title])], p.master_id);
    box.append(button("Save master selection", () => run(async () => {
      await patch({master_id:master.value || null}); renderReferences(); notice.textContent = "Master selection saved.";
    })));
    const cards = el("div", null, "character-sources");
    for (const s of p.sources) {
      const card = el("article", null, "character-source");
      const thumb = button("", () => ReferenceViewer.open({source:"api/v1/assets/" + s.id + "/content", metadata:{title:s.title}}));
      thumb.setAttribute("aria-label", "View original " + s.title);
      const img = el("img"); img.src = "api/v1/assets/" + s.id + "/thumbnail"; img.alt = ""; thumb.append(img);
      card.append(thumb, el("strong", s.title), el("p", s.width + " × " + s.height + " · " + origin(s.origin)),
        el("p", (s.approved ? "Approved for reuse" : "Awaiting approval") + (p.master_id === s.id ? " · Master" : "")),
        el("p", s.managed ? "Independent VRL copy" : "Linked original"),
        button("Review image", () => detail(s.id)));
      if (!s.managed) card.append(button("Make independent copy", () => run(async () => {
        profile = await api("characters/" + ident + "/sources", "POST", {asset_id:s.id});
        renderReferences(); notice.textContent = "Independent copy verified.";
      })));
      if (s.irl_asset_id) card.append(el("p", "IRL source: " + s.irl_asset_id));
      cards.append(card);
    }
    box.append(cards);
    const available = allAssets.filter(a => !p.sources.some(s => s.id === a.id));
    const existing = select(box, "Add an existing VRL image", [["","Choose an image"], ...available.map(a => [a.id,a.title])], "");
    const actions = el("div", null, "actions");
    actions.append(button("Add source", () => run(async () => {
      if (!existing.value) throw new Error("Choose an image first.");
      profile = await api("characters/" + ident + "/sources", "POST", {asset_id:existing.value});
      renderReferences(); notice.textContent = "Source added.";
    })), button("Import new source", () => { pendingImport = true; $("add").click(); }));
    box.append(actions);
    const slots = el("section", null, "character-panel");
    slots.append(el("h3", "Reference template"),
      el("p", p.complete + " / " + p.total + " dimension-complete · " + p.approved_count + " / " + p.total + " approved"));
    const groups = new Map();
    for (const s of p.slots) {
      if (!groups.has(s.group)) {
        const group = el("section"); group.append(el("h4", s.group));
        const grid = el("div", null, "character-slots"); group.append(grid); slots.append(group); groups.set(s.group, grid);
      }
      const card = el("article", null, "character-slot");
      const source = p.sources.find(a => a.id === s.asset_id);
      card.append(CharacterGuides.frame(s, source));
      card.append(el("strong", s.label));
      const direction = CharacterGuides.direction(s.key);
      if (direction) card.append(el("p", direction, "character-direction"));
      card.append(el("p", "Required " + s.width + " × " + s.height));
      card.append(el("p", !source ? "Unassigned" : !s.dimensions_match ? "Dimension mismatch · " + source.width + " × " + source.height :
        s.approved ? "Approved for reuse" : "Awaiting approval"));
      const choice = select(card, "Source image", [["","Unassigned"], ...p.sources.filter(a => a.managed).map(a => [a.id,a.title])], s.asset_id);
      choice.onchange = () => run(async () => {
        try { await patch({slots:{[s.key]:choice.value || null}}); }
        finally { renderReferences(); }
        notice.textContent = "Slot assignment saved.";
      });
      groups.get(s.group).append(card);
    }
    referenceArea.append(slots, box);
  }
  $("detail").addEventListener("close", () => {
    if (profile) run(async () => { await refresh(); renderReferences(); });
  });
  $("register").addEventListener("close", () => { if (!$("register-submit").disabled) pendingImport = false; });
  window.addEventListener("vrl-registered", e => {
    if (!pendingImport) return;
    pendingImport = false;
    run(async () => {
      profile = await api("characters/" + ident + "/sources", "POST", {asset_id:e.detail.id});
      await loadAssets(); renderReferences(); notice.textContent = "Imported source added.";
    });
  });
  run(async () => {
    templates = await api("character-templates");
    if (!ident) { await listing(); return; }
    await refresh(); await loadAssets();
    root.replaceChildren(link("All characters", "?view=characters"), el("h2", profile.name), notice);
    referenceArea = el("div"); root.append(referenceArea); renderReferences(); profileForm(); templateEditor();
  });
})();
