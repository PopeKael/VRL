const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../irl/web/app_v4.js'), 'utf8');
const helper = source.slice(source.indexOf('async function prepareBatch('), source.indexOf('async function loadBatch('));

test('preview polls without holding an HTTP request open', async () => {
  const calls = [], status = {};
  const context = {batchGeneration:1, $:()=>status, setTimeout:fn=>fn(), request:async route=>{
    calls.push(route);
    if(route.endsWith('/prepare-start')) return {id:'run'};
    if(calls.length===2) return {state:'running',phase:'destinations',done:2,total:3};
    return {state:'completed',data:{items:[]},prepared:{plans:{}}};
  }};
  vm.createContext(context);
  vm.runInContext(helper, context);
  const result = await context.prepareBatch('batch',1);
  assert.deepEqual(calls,['batches/batch/prepare-start','batches/batch/preparations/run','batches/batch/preparations/run']);
  assert.match(status.textContent,/2 \/ 3/);
  assert.ok(result.prepared);
});

test('failed previews surface an error and superseded previews stop polling', async () => {
  const context = {batchGeneration:1, $:()=>({}), request:async route=>
    route.endsWith('/prepare-start') ? {id:'run'} : {state:'failed',error:'Archive unavailable'}};
  vm.createContext(context);
  vm.runInContext(helper,context);
  await assert.rejects(context.prepareBatch('batch',1),/Archive unavailable/);
  context.batchGeneration=2;
  assert.equal(await context.prepareBatch('batch',1),null);
});
