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
  function confirmAction(parent, title, explanation, confirmLabel, action) {
    const panel = el("div", null, "character-confirm"); panel.hidden = true;
    const message = el("p"); message.setAttribute("role", "status");
    const accept = button(confirmLabel, async () => {
      accept.disabled = true;
      try { await action(); panel.hidden = true; }
      catch (e) { message.textContent = e.message; }
      finally { accept.disabled = false; }
    });
    const open = () => {
      message.textContent = ""; panel.hidden = false; accept.focus();
    };
    const trigger = button(title, open);
    panel.append(el("p", explanation), accept, button("Cancel", () => { panel.hidden = true; trigger.focus(); }), message);
    parent.append(trigger, panel);
    return {button:trigger, panel, open};
  }
  const link = (text, href) => { const a = el("a", text, "button"); a.href = href; return a; };
  const field = (parent, title, value = "", kind = "input", placeholder = "") => {
    const label = el("label", title), input = el(kind);
    input.value = value ?? ""; input.placeholder = placeholder;
    label.append(input); parent.append(label); return input;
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
  // Empty examples are placeholders only. The returned values contain operator input.
  function listField(parent, title, values, placeholder) {
    const section = el("fieldset"); section.append(el("legend", title));
    const rows = [], list = el("div"); section.append(list);
    function add(value = "") {
      const row = el("div", null, "character-edit-row"), input = el("input");
      input.value = value; input.placeholder = placeholder; input.setAttribute("aria-label", title);
      const entry = {row, input}; rows.push(entry);
      row.append(input, button("Remove", () => { rows.splice(rows.indexOf(entry), 1); row.remove(); }));
      list.append(row);
    }
    (values.length ? values : [""]).forEach(add);
    section.append(button("Add " + title.toLowerCase(), () => add())); parent.append(section);
    return () => rows.map(r => r.input.value.trim()).filter(Boolean);
  }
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
    const gallery = el("section", null, "character-gallery");
    gallery.setAttribute("aria-label", "Character profiles");
    const track = el("div", null, "character-gallery-track");
    const controls = el("div", null, "character-gallery-controls");
    const updateControls = () => {
      const end = track.scrollWidth - track.clientWidth;
      controls.hidden = end <= 1;
      previous.disabled = track.scrollLeft <= 1;
      next.disabled = track.scrollLeft >= end - 1;
    };
    const scroll = direction => {
      const reduced = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches;
      track.scrollBy({left:direction * Math.max(124, track.clientWidth - 124), behavior:reduced ? "auto" : "smooth"});
    };
    const previous = button("Previous", () => scroll(-1)), next = button("Next", () => scroll(1));
    previous.setAttribute("aria-label", "Previous characters"); next.setAttribute("aria-label", "Next characters");
    controls.hidden = true; controls.append(previous, next); gallery.append(track, controls); root.append(gallery);
    function drawGallery(profiles) {
      const position = track.scrollLeft;
      track.replaceChildren();
      for (const p of profiles) {
        const card = el("a", null, "character-gallery-card"); card.href = window.vrlNavigation.href({character:p.id});
        const portrait = el("span", null, "character-gallery-portrait");
        // Only an approved master is displayed. Never substitute an unapproved source.
        const master = p.sources?.find(s => s.id === p.master_id && s.approved && s.managed);
        if (master) {
          const image = el("img"); image.src = "api/v1/assets/" + encodeURIComponent(master.id) + "/thumbnail";
          image.alt = ""; image.loading = "lazy"; portrait.append(image);
        } else {
          const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
          svg.setAttribute("viewBox", "0 0 160 200"); svg.setAttribute("aria-hidden", "true");
          const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
          use.setAttribute("href", "#cg-front-structure"); use.setAttribute("width", "160"); use.setAttribute("height", "200");
          svg.append(use); portrait.append(svg);
        }
        card.append(portrait, el("strong", p.name), el("span", p.complete + " / " + p.total + " complete"),
          el("span", p.approved_count + " approved"));
        track.append(card);
      }
      track.scrollLeft = position;
      updateControls();
    }
    drawGallery(rows);
    track.addEventListener("scroll", updateControls, {passive:true});
    window.addEventListener("resize", updateControls);
    if (typeof ResizeObserver !== "undefined") new ResizeObserver(updateControls).observe(track);
    // Refresh on return from a profile or another tab so a changed master is visible.
    let refreshSequence = 0;
    const refreshGallery = async () => {
      const sequence = ++refreshSequence;
      try { const profiles = await api("characters"); if (sequence === refreshSequence) drawGallery(profiles); }
      catch (e) { if (sequence === refreshSequence) notice.textContent = e.message; }
    };
    window.addEventListener("pageshow", refreshGallery);
    window.addEventListener("focus", refreshGallery);
    window.requestAnimationFrame?.(updateControls);
    const form = el("form", null, "character-panel");
    form.append(el("h3", "Create character"));
    const name = field(form, "Character name"); name.required = true;
    const type = select(form, "Character type", [["real","Real"],["fictional","Fictional"],["stylised","Stylised"]], "fictional");
    const template = select(form, "Reference template", templates.map(t => [t.id,t.name]), templates[0].id);
    template.dataset.profileTemplate = "";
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
        location.href = window.vrlNavigation.href({character:p.id});
      } finally { submit.disabled = false; }
    }); };
    root.append(form); templateEditor();
  }
  function templateEditor() {
    const box = el("details", null, "character-panel");
    box.append(el("summary", "Configure reference templates"));
    const choice = select(box, "Template", [["","New template"], ...templates.map(t => [t.id,t.name])], "");
    const form = el("form"), name = field(form, "Template name", "", "input", "Template name");
    name.required = true;
    const rows = el("div"), message = el("p"); message.setAttribute("role", "status");
    let slots = [], selected = "", dirty = false, sequence = 0;
    // Slot keys are internal identities. Keep them when labels or ordering change.
    const newSlot = () => ({key:"slot-" + Date.now().toString(36) + "-" + (++sequence),
      label:"", group:"", width:"", height:""});
    function draw() {
      rows.replaceChildren();
      slots.forEach((s, index) => {
        const row = el("fieldset"); row.append(el("legend", "Slot " + (index + 1)));
        const bind = (title, key, kind, placeholder) => {
          const input = field(row, title, s[key], "input", placeholder);
          input.required = true; input.type = kind;
          if (kind === "number") { input.min = "1"; input.max = "16000"; input.step = "1"; }
          input.oninput = () => { s[key] = input.value; dirty = true; };
        };
        bind("Slot name", "label", "text", "Front portrait");
        bind("Group", "group", "text", "Facial portraits");
        const dims = el("div", null, "review-grid"); row.append(dims);
        for (const [title, key] of [["Width (px)","width"],["Height (px)","height"]]) {
          const input = field(dims, title, s[key], "input", "Pixels");
          input.type = "number"; input.min = "1"; input.max = "16000"; input.step = "1"; input.required = true;
          input.oninput = () => { s[key] = input.value; dirty = true; };
        }
        const actions = el("div", null, "actions");
        const move = delta => { [slots[index], slots[index + delta]] = [slots[index + delta], slots[index]]; dirty = true; draw(); };
        const up = button("Move up", () => move(-1)), down = button("Move down", () => move(1));
        const remove = button("Remove slot", () => { slots.splice(index, 1); dirty = true; draw(); });
        up.disabled = index === 0; down.disabled = index === slots.length - 1; remove.disabled = slots.length === 1;
        actions.append(up, down, remove); row.append(actions); rows.append(row);
      });
    }
    function load(id) {
      selected = id; choice.value = id;
      const t = templates.find(x => x.id === id);
      name.value = t?.name || ""; slots = t ? t.slots.map(s => ({...s})) : [newSlot()];
      dirty = false; message.textContent = ""; draw();
    }
    name.oninput = () => { dirty = true; };
    choice.onchange = () => {
      if (dirty && !confirm("Discard unsaved template edits?")) { choice.value = selected; return; }
      load(choice.value);
    };
    const add = button("Add slot", () => { slots.push(newSlot()); dirty = true; draw(); });
    const save = el("button", "Save template");
    form.append(el("p", "Changes to an existing template apply to every character using it. Assigned slots cannot be removed."),
      rows, add, save, message);
    form.onsubmit = async e => {
      e.preventDefault(); message.textContent = "";
      if (selected && !confirm("Save changes to this shared template? Existing characters will use the updated slot names, dimensions and order.")) return;
      const id = selected || "template-" + Date.now().toString(36);
      const body = {id, name:name.value.trim(), slots:slots.map(s => ({...s, label:s.label.trim(),
        group:s.group.trim(), width:Number(s.width), height:Number(s.height)}))};
      if (!body.name || body.slots.some(s => !s.label || !s.group)) {
        message.textContent = "Enter a template name, slot names and groups."; return;
      }
      save.disabled = true;
      try {
        const saved = await api("character-templates" + (selected ? "/" + selected : ""), selected ? "PATCH" : "POST", body);
        templates = [...templates.filter(t => t.id !== saved.id), saved];
        choice.replaceChildren(new Option("New template", ""), ...templates.map(t => new Option(t.name,t.id)));
        load(saved.id); message.textContent = "Template saved.";
        document.querySelectorAll("[data-profile-template]").forEach(input => {
          const value = input.value;
          input.replaceChildren(...templates.map(t => new Option(t.name,t.id))); input.value = value;
        });
        if (profile && profile.template_id === saved.id) { await refresh(); renderReferences(); }
      } catch (err) { message.textContent = err.message; }
      finally { save.disabled = false; }
    };
    load(""); box.append(form);
    root.append(box);
  }
  function profileForm() {
    const form = el("form", null, "character-panel");
    form.append(el("h3", "Character details"));
    const name = field(form, "Name", profile.name, "input", "Character name"); name.required = true;
    const aliases = listField(form, "Alias", profile.aliases || [], "Another name");
    const types = [["real","Real"],["fictional","Fictional"],["stylised","Stylised"]];
    if (!types.some(([id]) => id === profile.character_type)) types.push([profile.character_type, human(profile.character_type)]);
    const type = select(form, "Character type", types, profile.character_type);
    const height = field(form, "Height (cm)", profile.height_cm, "input", "Height in centimetres");
    height.type = "number"; height.min = "0.01"; height.step = "any";
    const proportions = field(form, "Body proportions", profile.body_proportions, "textarea", "Describe proportions");
    const features = field(form, "Distinguishing features", profile.distinguishing_features, "textarea", "Describe identifying features");
    const continuity = field(form, "Continuity instructions", profile.continuity, "textarea", "Details to keep consistent");
    const template = select(form, "Reference template", templates.map(t => [t.id,t.name]), profile.template_id);
    template.dataset.profileTemplate = "";
    const templateHint = el("p", "To switch templates, clear any assignments that the new template does not contain.", "hint");
    form.append(templateHint);
    function templateAvailability() {
      const assigned = profile.slots.filter(s => s.asset_id).map(s => s.key);
      for (const option of template.options) {
        const keys = new Set(templates.find(t => t.id === option.value)?.slots.map(s => s.key));
        option.disabled = assigned.some(key => !keys.has(key));
      }
    }
    template.onfocus = templateAvailability; templateAvailability();
    const variantBox = el("section"), variants = [];
    variantBox.append(el("h4", "Appearance variants")); form.append(variantBox);
    function variant(v = {}) {
      const box = el("fieldset"); box.append(el("legend", "Appearance variant")); variantBox.append(box);
      const n = field(box, "Name", v.name, "input", "Variant name"), h = field(box, "Hairstyle", v.hairstyle, "input", "Hair description"),
        c = field(box, "Costume", v.costume, "input", "Costume description"),
        a = listField(box, "Accessory", v.accessories || [], "Accessory name"),
        notes = field(box, "Notes", v.notes, "textarea", "Optional notes");
      const entry = () => ({name:n.value, hairstyle:h.value, costume:c.value, accessories:a(), notes:notes.value});
      variants.push(entry);
      box.append(button("Remove variant", () => { variants.splice(variants.indexOf(entry), 1); box.remove(); }));
    }
    (profile.variants || []).forEach(variant);
    variantBox.append(button("Add appearance variant", () => variant()));
    const measureBox = el("fieldset"), measureRows = el("div"), measurements = [];
    measureBox.append(el("legend", "Additional measurements"), measureRows);
    function measurement(key = "", value = "") {
      const row = el("div", null, "character-measurement"), label = key ? human(key) : "";
      const n = field(row, "Measurement name", label, "input", "Measurement name");
      const v = field(row, "Centimetres", value, "input", "cm");
      v.type = "number"; v.min = "0.01"; v.step = "any";
      const entry = {key, label, n, v}; measurements.push(entry);
      row.append(button("Remove", () => { measurements.splice(measurements.indexOf(entry), 1); row.remove(); }));
      measureRows.append(row);
    }
    Object.entries(profile.measurements || {}).forEach(([key,value]) => measurement(key,value));
    measureBox.append(button("Add measurement", () => measurement())); form.append(measureBox);
    function measurementValues() {
      const result = {};
      for (const m of measurements) {
        if (!m.n.value.trim() && !m.v.value) continue;
        const key = m.n.value.trim() === m.label ? m.key :
          m.n.value.trim().toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
        if (!/^[a-z][a-z0-9_-]{0,63}$/.test(key) || !Number(m.v.value) || key in result)
          throw new Error("Use unique measurement names starting with a letter and a positive centimetre value.");
        result[key] = Number(m.v.value);
      }
      return result;
    }
    const overlay = profile.scale_overlay || {};
    const enabled = field(form, "Enable optional scale overlay settings"); enabled.type = "checkbox"; enabled.checked = !!overlay.enabled;
    enabled.parentElement.classList.add("check");
    const label = field(form, "Scale label", overlay.label, "input", "Optional label"),
      pixels = field(form, "Pixels per cm", overlay.pixels_per_cm, "input", "Pixels per centimetre");
    pixels.type = "number"; pixels.min = "0.01"; pixels.step = "any";
    const scaleState = () => { label.disabled = pixels.disabled = !enabled.checked; };
    enabled.onchange = scaleState; scaleState();
    form.append(el("p", "Scale settings are stored as metadata. Original images remain unchanged."));
    const save = el("button", "Save character details"); form.append(save);
    form.onsubmit = e => { e.preventDefault(); run(async () => {
      await patch({name:name.value, aliases:aliases(), character_type:type.value,
        height_cm:height.value ? Number(height.value) : null, body_proportions:proportions.value,
        distinguishing_features:features.value, continuity:continuity.value, template_id:template.value,
        variants:variants.map(f => f()), measurements:measurementValues(),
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
      el("p", "Review each image and approve it for reuse before selecting a master. Only independent VRL copies can be selected."));
    const master = select(box, "Approved master image", [["","No master selected"],
      ...p.sources.filter(s => s.approved && s.managed).map(s => [s.id,s.title])], p.master_id);
    const masterHelp = el("p", "", "hint"); box.append(masterHelp);
    const masterActions = el("div"); box.append(masterActions);
    // The confirmation names the selected image and the identity it will affect.
    let masterConfirmation;
    const clearMasterConfirmation = () => {
      masterConfirmation?.button.remove(); masterConfirmation?.panel.remove(); masterConfirmation = null;
    };
    const saveMaster = button("Save master selection", () => {
      clearMasterConfirmation();
      const selected = master.value;
      const name = p.sources.find(s => s.id === master.value)?.title;
      masterConfirmation = confirmAction(masterActions, "Confirm master change",
        name ? "Use “" + name + "” as the master for " + p.name + "?" : "Clear the master for " + p.name + "?",
        name ? "Set master" : "Clear master", async () => {
          await patch({master_id:selected || null}); renderReferences(); notice.textContent = "Master selection saved.";
        });
      masterConfirmation.button.hidden = true; masterConfirmation.open();
    });
    masterActions.append(saveMaster);
    function masterState() {
      const eligible = p.sources.some(s => s.approved && s.managed);
      master.disabled = !eligible && !p.master_id;
      saveMaster.disabled = master.value === (p.master_id || "");
      masterHelp.textContent = !eligible && !p.master_id ? "Approve an independent source first to enable master selection." :
        "Choose a different approved image or clear the current master, then save.";
      clearMasterConfirmation();
    }
    master.onchange = masterState; masterState();
    const cards = el("div", null, "character-sources");
    for (const s of p.sources) {
      const card = el("article", null, "character-source");
      const thumb = button("", () => ReferenceViewer.open({source:"api/v1/assets/" + s.id + "/content", metadata:{title:s.title}}));
      thumb.setAttribute("aria-label", "View original " + s.title);
      const img = el("img"); img.src = "api/v1/assets/" + s.id + "/thumbnail"; img.alt = ""; thumb.append(img);
      card.append(thumb, el("strong", s.title), el("p", s.width + " × " + s.height + " · " + origin(s.origin)),
        el("p", (s.approved ? "Approved for reuse" : "Awaiting approval") + (p.master_id === s.id ? " · Master" : "")),
        el("p", s.managed ? "Independent VRL copy" : "Linked original"),
        button("Review image", () => detail(s.id, {character:true})));
      if (!s.managed) card.append(button("Make independent copy", () => run(async () => {
        profile = await api("characters/" + ident + "/sources", "POST", {asset_id:s.id});
        renderReferences(); notice.textContent = "Independent copy verified.";
      })));
      const action = el("div", null, "character-source-actions"); card.append(action);
      const revoke = s.approved;
      const approval = confirmAction(action, revoke ? "Revoke approval" : "Approve for reuse",
        revoke ? "Remove reuse approval from “" + s.title + "”?" :
          "Confirm that you have reviewed “" + s.title + "” and approve it for reuse in VRL.",
        revoke ? "Confirm revocation" : "Confirm approval", async () => {
          await api("assets/" + s.id, "PATCH", {approved:!revoke});
          await refresh(); renderReferences(); notice.textContent = revoke ? "Approval revoked." : "Image approved for reuse.";
        });
      if (!s.managed || (revoke && p.master_id === s.id)) {
        approval.button.disabled = true;
        action.append(el("p", !s.managed ? "Make an independent copy before approval." :
          "Clear or change the master before revoking approval.", "hint"));
      }
      const technical = el("details"); technical.append(el("summary", "Technical details"));
      technical.append(el("p", "VRL image ID: " + s.id), el("p", "SHA-256: " + s.sha256));
      if (s.irl_asset_id) technical.append(el("p", "IRL source ID: " + s.irl_asset_id));
      card.append(technical);
      cards.append(card);
    }
    box.append(cards);
    const available = allAssets.filter(a => !p.sources.some(s => s.id === a.id));
    const addPanel = el("section", null, "character-add-source");
    addPanel.append(el("h4", "Add source"), el("p", "Prefer transferring images from the Image Reference Library to preserve IRL provenance."));
    if (location.pathname.startsWith("/vrl/")) {
      addPanel.append(link("Open IRL to transfer", "/image-reference-library"),
        el("p", "Transfer the image in IRL, then return here and refresh the VRL image list.", "hint"));
    } else {
      addPanel.append(el("p", "Transfer from IRL in Ariadne, then return here to select the image.", "hint"));
    }
    const existing = select(addPanel, "Existing VRL image", [["","Choose an image"], ...available.map(a => [a.id,a.title])], "");
    existing.disabled = !available.length;
    const actions = el("div", null, "actions");
    const addExisting = button("Attach selected VRL image", () => run(async () => {
      profile = await api("characters/" + ident + "/sources", "POST", {asset_id:existing.value});
      renderReferences(); notice.textContent = "Source added.";
    }));
    addExisting.disabled = true; existing.onchange = () => { addExisting.disabled = !existing.value; };
    actions.append(addExisting, button("Refresh VRL images", () => run(async () => {
      await loadAssets(); await refresh(); renderReferences(); notice.textContent = "VRL image list refreshed.";
    })), button("Import a new image directly", () => { pendingImport = true; $("add").click(); }));
    addPanel.append(el("p", available.length ? "Choose an existing image to enable attachment." :
      "No other VRL images are available to attach yet.", "hint"));
    addPanel.append(actions, el("p", "Direct import creates a VRL copy without an IRL transfer record.", "hint"));
    box.append(addPanel);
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
    root.replaceChildren(link("All characters", window.vrlNavigation.href({view:'characters'})), el("h2", profile.name), notice);
    referenceArea = el("div"); root.append(referenceArea); renderReferences(); profileForm(); templateEditor();
  });
})();
