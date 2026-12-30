const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

// Small DOM fixture for exercising the actual control handlers without a catalogue.
class Node {
  constructor(tag, text = "") {
    this.tag = tag; this.textContent = text; this.children = []; this.value = "";
    this.dataset = {}; this.classList = {add() {}}; this.style = {setProperty() {}};
    this.events = {}; this.attributes = {}; this.scrollLeft = 0; this.scrollWidth = 0; this.clientWidth = 0;
  }
  append(...nodes) { nodes.forEach(n => { n.parentElement = this; this.children.push(n); }); }
  add(n) { this.append(n); }
  replaceChildren(...nodes) { this.children = []; this.append(...nodes); }
  setAttribute(key, value) { this.attributes[key] = value; }
  addEventListener(key, fn) { this.events[key] = fn; }
  scrollBy({left}) {
    this.scrollLeft = Math.max(0, Math.min(this.scrollWidth - this.clientWidth, this.scrollLeft + left));
    this.events.scroll?.();
  }
  focus() {}
  remove() {
    if (this.parentElement) this.parentElement.children = this.parentElement.children.filter(n => n !== this);
  }
  get options() { return this.children.filter(n => n.tag === "option"); }
  findAll(predicate) {
    return [...(predicate(this) ? [this] : []), ...this.children.flatMap(n => n.findAll(predicate))];
  }
}
class Option extends Node {
  constructor(text, value) { super("option", text); this.value = value; }
}
const tick = () => new Promise(resolve => setImmediate(resolve));
const vrlNavigation = {href: query => '?' + new URLSearchParams(query).toString()};

test("character gallery uses approved masters, scrolls and refreshes on return", async () => {
  const root = new Node("section"), elements = {"character-workspace":root}, events = {};
  const profiles = [
    {id:"one", name:"First", master_id:"approved", complete:2, approved_count:1, total:15,
      sources:[{id:"approved", approved:true, managed:true}]},
    {id:"two", name:"Second", master_id:"pending", complete:0, approved_count:0, total:15,
      sources:[{id:"pending", approved:false, managed:true}]}
  ];
  const document = {getElementById:id => elements[id] ||= new Node("section"),
    createElement:tag => new Node(tag), createElementNS:(_,tag) => new Node(tag)};
  const window = {vrlNavigation, addEventListener:(name, fn) => { events[name] = fn; }};
  const api = async route => route === "characters" ? structuredClone(profiles) :
    route === "character-templates" ? [{id:"default", name:"Default", slots:[]}] : [];
  const context = vm.createContext({document, window, Option, URLSearchParams,
    location:{search:"?view=characters", pathname:"/vrl/"}, $:document.getElementById, api});
  vm.runInContext(fs.readFileSync(path.join(__dirname,"../vrl/web/characters.js"),"utf8"), context);
  await tick();
  const byClass = cls => root.findAll(n => n.className === cls);
  const track = byClass("character-gallery-track")[0], controls = byClass("character-gallery-controls")[0];
  let cards = byClass("character-gallery-card");
  assert.equal(cards[0].href, "?character=one");
  assert.equal(cards[0].findAll(n => n.tag === "img")[0].src, "api/v1/assets/approved/thumbnail");
  assert.equal(cards[0].findAll(n => n.textContent === "2 / 15 complete").length, 1);
  assert.equal(cards[1].findAll(n => n.tag === "svg").length, 1);
  track.scrollWidth = 400; track.clientWidth = 180; events.resize();
  const [previous, next] = controls.children;
  assert.equal(controls.hidden, false); assert.equal(previous.disabled, true);
  next.onclick(); assert.equal(track.scrollLeft, 124); assert.equal(previous.disabled, false);
  next.onclick(); assert.equal(next.disabled, true);
  previous.onclick(); assert.equal(next.disabled, false);
  profiles[1].sources[0].approved = true;
  await events.focus();
  cards = byClass("character-gallery-card");
  assert.equal(cards[1].findAll(n => n.tag === "img")[0].src, "api/v1/assets/pending/thumbnail");
  assert.equal(track.scrollLeft, 96);
  track.scrollWidth = 180; events.resize(); assert.equal(controls.hidden, true);
});

async function fixture() {
  const root = new Node("section"), elements = {"character-workspace":root};
  const template = {id:"default", name:"Default", slots:[
    {key:"face-front", group:"Face", label:"Front", width:1024, height:1280},
    {key:"face-left", group:"Face", label:"Left", width:1024, height:1280}]};
  const source = {id:"asset", title:"Portrait", width:1024, height:1280, origin:"photograph",
    approved:false, managed:true, sha256:"hash", irl_asset_id:"irl"};
  const other = {...source, id:"other", title:"Second portrait"};
  const profile = {id:"character", name:"Test", character_type:"real", template_id:"default",
    master_id:null, sources:[source], slots:template.slots.map(s => ({...s, asset_id:null})), complete:0, approved_count:0, total:2};
  const calls = [];
  const api = async (route, method = "GET", body) => {
    calls.push({route, method, body:body && structuredClone(body)});
    if (route === "character-templates") return [structuredClone(template)];
    if (route.startsWith("character-templates/")) return structuredClone(body);
    if (route.startsWith("assets?")) return {items:[source,other], total:2};
    if (route === "characters/character/sources" && method === "POST") {
      profile.sources.push(other); return structuredClone(profile);
    }
    if (route === "assets/asset" && method === "PATCH") { source.approved = body.approved; return source; }
    if (route === "characters/character") {
      if (method === "PATCH") Object.assign(profile, body);
      return structuredClone(profile);
    }
    throw Error("Unexpected route " + route);
  };
  const document = {
    getElementById:id => elements[id] ||= new Node("section"),
    createElement:tag => new Node(tag), createElementNS:(_,tag) => new Node(tag),
    createTextNode:text => new Node("text",text), querySelectorAll:() => []
  };
  const context = vm.createContext({document, Option, URLSearchParams, location:{search:"?character=character", pathname:"/vrl/"},
    window:{vrlNavigation, addEventListener() {}}, $:document.getElementById, api, human:s => s, confirm:() => true});
  vm.runInContext(fs.readFileSync(path.join(__dirname,"../vrl/web/characters.js"),"utf8"), context);
  await tick();
  const find = (tag, text) => root.findAll(n => n.tag === tag && n.textContent === text);
  return {root, calls, find, source};
}

test("approval and master changes require separate confirmation", async () => {
  const {root,calls,find} = await fixture();
  const master = root.findAll(n => n.tag === "select" && n.parentElement?.textContent === "Approved master image")[0];
  assert.equal(master.disabled, true);
  const initial = calls.length;
  find("button","Approve for reuse")[0].onclick();
  assert.equal(calls.length, initial);
  await find("button","Confirm approval")[0].onclick();
  assert.equal(calls.filter(c => c.method === "PATCH" && c.route === "assets/asset").length, 1);
  const next = root.findAll(n => n.tag === "select" && n.parentElement?.textContent === "Approved master image")[0];
  assert.equal(next.disabled, false);
  next.value = "asset"; next.onchange();
  find("button","Save master selection")[0].onclick();
  assert.equal(calls.filter(c => c.method === "PATCH" && c.route === "characters/character").length, 0);
  await find("button","Set master")[0].onclick();
  assert.equal(calls.find(c => c.method === "PATCH" && c.route === "characters/character").body.master_id, "asset");
  assert.equal(find("button","Revoke approval")[0].disabled, true);
});

test("existing image attachment is distinct from direct import and requires a selection", async () => {
  const {root,calls,find} = await fixture();
  const select = root.findAll(n => n.tag === "select" && n.parentElement?.textContent === "Existing VRL image")[0];
  const attach = find("button","Attach selected VRL image")[0];
  assert.equal(attach.disabled, true);
  assert.equal(find("a","Open IRL to transfer")[0].href, "/image-reference-library");
  assert.equal(find("button","Import a new image directly").length, 1);
  select.value = "other"; select.onchange();
  assert.equal(attach.disabled, false);
  await attach.onclick(); await tick();
  assert.equal(calls.find(c => c.route === "characters/character/sources").body.asset_id, "other");
});

test("visual template editing retains slot identities and order", async () => {
  const {root,calls,find} = await fixture();
  const choice = root.findAll(n => n.tag === "select" && n.parentElement?.textContent === "Template")[0];
  choice.value = "default"; choice.onchange();
  const label = root.findAll(n => n.tag === "label" && n.textContent === "Slot name")[0];
  const input = label.children[0]; input.value = "Straight on"; input.oninput();
  find("button","Move down")[0].onclick();
  const form = find("button","Save template")[0].parentElement;
  await form.onsubmit({preventDefault() {}});
  const saved = calls.find(c => c.route === "character-templates/default");
  assert.deepEqual(saved.body.slots.map(s => s.key), ["face-left","face-front"]);
  assert.equal(saved.body.slots[1].label, "Straight on");
});
