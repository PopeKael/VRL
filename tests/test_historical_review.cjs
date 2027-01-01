const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '../irl/web/app_v4.js'), 'utf8');
const start = source.indexOf("$('historical-review-recover').onclick=");
const end = source.indexOf('function renderEnrichment(', start);
assert.ok(start >= 0 && end > start);

function setup(confirmed, request) {
  const elements = {'historical-review-recover':{disabled:false}, 'historical-review-status':{}};
  let reloaded = false;
  const context = {current:'asset', historicalReviewRecovery:{available:true}, historicalReviewSubmitting:false,
    $: id => elements[id], confirm:() => confirmed, request,
    loadReview:async () => { reloaded = true; }, setTimeout};
  vm.createContext(context);
  vm.runInContext(source.slice(start,end), context);
  return {elements, click:() => elements['historical-review-recover'].onclick(), reloaded:() => reloaded};
}

test('recovery requires confirmation and follows the individual job', async () => {
  const calls = [];
  const request = async (route, body) => {
    calls.push([route, body?.confirmed]);
    return route.startsWith('assets/') ? {job:'job'} : {job:{state:'completed'}};
  };
  await setup(false, request).click();
  assert.equal(calls.length, 0);
  const ui = setup(true, request);
  await ui.click();
  assert.deepEqual(calls, [['assets/asset/historical-recover',true], ['jobs/job',undefined]]);
  assert.equal(ui.reloaded(), true);
});

test('an uncertain submission stays disabled and directs the operator to jobs', async () => {
  const ui = setup(true, async () => { throw Error('Connection lost'); });
  await ui.click();
  assert.equal(ui.elements['historical-review-recover'].disabled, true);
  assert.match(ui.elements['historical-review-status'].textContent, /Check Bulk jobs/);
});

test('selection control uses the inclusive label', () => {
  const html = fs.readFileSync(path.join(__dirname, '../irl/web/index_v4.html'), 'utf8');
  assert.match(html, /id="historical-recover" disabled>Recover selected images</);
});
