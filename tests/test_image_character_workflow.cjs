const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');

test('image review opens the saved character identity without changing approval', async () => {
  const source = fs.readFileSync('vrl/web/app.js', 'utf8');
  const handler = source.slice(source.indexOf('$("link-ref").onclick ='), source.indexOf('$("history").onclick ='));
  const elements = Object.fromEntries(['link-ref','master','existing','ref-name','ref-category','new-ref',
    'open-character','detail-status'].map(id => [id, {value:'', checked:false}]));
  elements['ref-name'].value = 'Chanya'; elements['ref-category'].value = 'characters';
  const calls = [];
  const context = vm.createContext({$:id => elements[id], current:{id:'asset', approved:false}, refs:[],
    window:{vrlNavigation:{href:query=>'?' + new URLSearchParams(query).toString()}}, URLSearchParams,
    api:async (path, method, body) => {
      calls.push({path, method, body});
      return path === 'references' && !method ? [{id:'ref', category:'characters'}] : {id:'ref', category:'characters'};
    }, Option:class {}, human:value => value, showIdentity() {}, gallery:async () => {}, confirm:() => true});
  elements.existing.add = () => {};
  elements.existing.options = [];
  vm.runInContext(handler, context);
  await elements['link-ref'].onclick();
  assert.equal(calls[0].method, 'POST');
  assert.equal(calls[0].body.category, 'characters');
  assert.equal(calls[0].body.master_id, undefined);
  assert.equal(elements['open-character'].hidden, false);
  assert.equal(elements['open-character'].href, '?character=ref');
});
