// Exercise the browser's real request and draft handlers without a production catalogue.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('vrl/web/app.js', 'utf8');
const elements = new Map();
const storage = new Map();
const element = id => {
  if (!elements.has(id)) elements.set(id, {value: '', checked: false, disabled: false, addEventListener() {}});
  return elements.get(id);
};
const context = vm.createContext({
  document: {getElementById: element},
  sessionStorage: {getItem: k => storage.get(k), setItem: (k, v) => storage.set(k, v), removeItem: k => storage.delete(k)},
  crypto: {randomUUID: () => '01234567-89ab-cdef-0123-456789abcdef'},
  console: {error() {}}, confirm: () => true,
});
const run = code => vm.runInContext(code, context);
run(source.slice(0, source.indexOf('async function gallery('))
  .replace(/\$\("discard-draft"\)\.onclick = \(\) => \{[\s\S]*$/, ''));
const submit = source.slice(source.indexOf('$("detail-form").onsubmit ='), source.indexOf('$("existing").onchange ='));
run(submit);

function response(status, type, data) {
  return {status, ok: status >= 200 && status < 300, headers: {get: () => type},
    json: async () => { if (data instanceof Error) throw data; return data; }};
}
(async () => {
  context.fetch = async () => response(501, 'text/html; charset=utf-8', new Error('HTML must not be parsed'));
  await assert.rejects(run('api("assets/test", "PATCH", {title:"test"})'), /HTTP 501, text\/html.*Reference/);
  context.fetch = async () => response(409, 'application/json', {error: 'Master must remain approved'});
  await assert.rejects(run('api("assets/test", "PATCH", {})'), /Master must remain approved.*HTTP 409/);
  context.fetch = async () => response(200, 'application/json', new Error('Malformed'));
  await assert.rejects(run('api("assets/test")'), /unexpected response.*HTTP 200/);
  context.fetch = async () => { throw new Error('offline'); };
  run('current = {id:"test", title:"Original", description:"", tags:[], origin:"other", purpose:"production", approved:false}');
  element('edit-title').value = 'Unsaved title';
  element('edit-tags').value = 'one, two';
  await element('detail-form').onsubmit({preventDefault() {}});
  assert.equal(element('edit-title').value, 'Unsaved title');
  assert.match(element('detail-status').textContent, /edits remain/);
  assert.equal(JSON.parse(storage.get('vrl-image-draft:test')).values['edit-title'], 'Unsaved title');
  element('edit-title').value = '';
  run('applyEdits(readDraft("test").values)');
  assert.equal(element('edit-title').value, 'Unsaved title');
  run('clearDraft("test")');
  assert.equal(storage.has('vrl-image-draft:test'), false);
  process.stdout.write('VRL HTTP error and draft tests passed\n');
})().catch(error => { console.error(error); process.exitCode = 1; });
