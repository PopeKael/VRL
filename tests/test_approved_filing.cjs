const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname, '../irl/web/app_v4.js'), 'utf8');
const start = source.indexOf('let approvedPlanSerial=');
const end = source.indexOf("$('edit-reviewed').onclick", start);
assert.ok(start >= 0 && end > start);

function setup(request, filing = true) {
  const elements = {};
  const context = {current:'portrait', info:{filing}, request,
    $: id => elements[id] ||= {disabled:false, hidden:false, textContent:''}};
  vm.createContext(context);
  vm.runInContext(source.slice(start, end), context);
  return {context, elements};
}

test('approved destination is checked automatically without submitting a filing job', async () => {
  const calls = [];
  const {context, elements} = setup(async route => {
    calls.push(route);
    if (route === 'batches') return {id:'group'};
    return {authorization:'token', plans:{portrait:{
      relative:'People/Holidays/Christmas.png', filename:'Christmas.png', token:'metadata'
    }}};
  });
  await context.prepareApprovedDestination('portrait');
  assert.deepEqual(calls, ['batches', 'batches/group/prepare']);
  assert.equal(elements['file-image'].disabled, false);
  assert.match(elements['file-preview'].textContent, /People\/Holidays.*Christmas.png/);
});

test('blocked destinations and disabled writes never enable filing', async () => {
  const failed = setup(async () => { throw Error('Archive offline'); });
  await failed.context.prepareApprovedDestination('portrait');
  assert.equal(failed.elements['file-image'].disabled, true);
  assert.equal(failed.elements['preview-file'].hidden, false);
  assert.match(failed.elements['file-preview'].textContent, /Archive offline.*Check/);
  const disabled = setup(async route => route === 'batches' ? {id:'group'} :
    {authorization:'token',plans:{portrait:{relative:'a.png',filename:'a.png',token:'metadata'}}}, false);
  await disabled.context.prepareApprovedDestination('portrait');
  assert.equal(disabled.elements['file-image'].disabled, true);
  assert.match(disabled.elements['file-preview'].textContent, /writes are disabled/);
});

test('a late response cannot enable filing for another image', async () => {
  let finish, started;
  const preparing = new Promise(resolve => { started = resolve; });
  const {context, elements} = setup(async route => {
    if (route === 'batches') return {id:'group'};
    return new Promise(resolve => { finish = resolve; started(); });
  });
  const pending = context.prepareApprovedDestination('portrait');
  await preparing;
  context.current = 'other';
  finish({authorization:'token',plans:{portrait:{relative:'a.png',filename:'a.png',token:'metadata'}}});
  await pending;
  assert.equal(elements['file-image'].disabled, true);
});
