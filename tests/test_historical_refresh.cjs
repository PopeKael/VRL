const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('irl/web/app_v4.js', 'utf8');
const start = source.indexOf('async function initHistorical()');
const end = source.indexOf('\nsafe(async()=>{', start);
assert.ok(start >= 0 && end > start);

function setup(request, initial = null) {
  const elements = {}, storage = new Map(initial ? [['irl-historical-job', JSON.stringify(initial)]] : []);
  const $ = id => elements[id] ||= {textContent:'', replaceChildren(){}};
  const context = {$, request, info:{historical:true}, selected:new Set(), selectionInfo:new Map(),
    sessionStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)},
    document:{hidden:false,addEventListener(){}}, setInterval:()=>1, safe:fn=>fn, confirm:()=>true,
    pageReady:false, window:{addEventListener(){}}, notice(){}, browse:async()=>{}, el:()=>({append(){}}), link:()=>({}), base:''};
  vm.createContext(context);
  vm.runInContext(source.slice(start,end), context);
  context.initHistorical();
  return {$, context, storage};
}
const tick = () => new Promise(resolve=>setImmediate(resolve));

test('refresh restores Stop while archive discovery is still pending', async()=>{
  const calls=[];
  const ui=setup(async(path,body)=>{
    calls.push([path,body]);
    if(path==='historical/status')return {job:{id:'job',state:calls.some(([p])=>p.endsWith('/stop'))?'stopping':'running',counts:{done:2},total:5}};
    if(path.startsWith('historical?'))return new Promise(()=>{});
    if(path==='historical/job/stop')return {state:'stopping'};
  });
  await tick();
  assert.equal(ui.$('historical-stop').disabled,false);
  await ui.$('historical-stop').onclick();
  assert.equal(ui.$('historical-stop').disabled,true);
  assert.ok(calls.some(([p,b])=>p==='historical/job/stop'&&b.confirmed));
});

test('last known Stop remains available during a status failure', async()=>{
  const ui=setup(async path=>{
    if(path.startsWith('historical?'))return new Promise(()=>{});
    throw Error('Connection lost');
  },{id:'job',state:'running'});
  await tick();
  assert.equal(ui.$('historical-stop').disabled,false);
  assert.match(ui.$('historical-progress').textContent,/Stop remains available/);
});

test('older host reconnects from activity without waiting for inventory', async()=>{
  const ui=setup(async path=>{
    if(path==='historical/status')throw Error('Route not found.');
    if(path==='operations')return {items:[{id:'irl:job',title:'Historical archive processing',state:'working',started:Date.now()/1000}]};
    if(path==='jobs/job')return {job:{id:'job',state:'running',done:2,failed:0,total:5}};
    if(path.startsWith('historical?'))return new Promise(()=>{});
  });
  await tick();
  assert.equal(ui.$('historical-stop').disabled,false);
  assert.match(ui.$('historical-progress').textContent,/running.*2 \/ 5/);
});

test('a slow checkpoint endpoint still exposes Stop from activity', async()=>{
  const ui=setup(async path=>{
    if(path==='historical/status')throw Error('Request timed out');
    if(path==='operations')return {items:[{id:'irl:job',title:'Historical archive processing',state:'working',done:2,total:5}]};
    if(path==='jobs/job'||path.startsWith('historical?'))return new Promise(()=>{});
  });
  await tick();
  assert.equal(ui.$('historical-stop').disabled,false);
});
