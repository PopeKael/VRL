const test = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const path = require("node:path");

function element(tag) {
  return {tag, attrs:{}, children:[], style:{setProperty(k,v){this[k]=v;}},
    setAttribute(k,v){this.attrs[k]=v;}, append(n){this.children.push(n);}};
}
const context = vm.createContext({
  URLSearchParams, location:{search:""},
  document:{createElement:element, createElementNS:(_,tag)=>element(tag), createTextNode:text=>({text})}
});
vm.runInContext(fs.readFileSync(path.join(__dirname,"../vrl/web/characters.js"),"utf8"),context);
const guides = vm.runInContext("CharacterGuides",context);

test("direction and slot proportions are explicit", () => {
  assert.match(guides.direction("face-left45"), /screen left/);
  assert.match(guides.direction("face-right45"), /screen right/);
  assert.match(guides.direction("full-rear"), /Back to camera/);
  const frame = guides.frame({key:"full-side",width:864,height:1536});
  assert.equal(frame.style["--slot-ratio"], 864/1536);
  assert.equal(frame.children[0].children[0].attrs.href,"#cg-full-side");
});
test("assigned image replaces the guide even when dimensions differ", () => {
  const frame = guides.frame({key:"face-front",width:1024,height:1280},{id:"asset",title:"Portrait"});
  assert.equal(frame.children[0].tag,"img");
  assert.equal(frame.children[0].src,"api/v1/assets/asset/thumbnail");
});
