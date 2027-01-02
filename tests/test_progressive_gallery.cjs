const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('irl/web/app_v4.js','utf8');
const section=source.slice(source.indexOf('function galleryPlaceholder()'),source.indexOf('\nfunction filters()'));
const tick=()=>new Promise(resolve=>setImmediate(resolve));
class Element {
 constructor(tag='div'){this.tag=tag;this.children=[];this.dataset={};this.classList={add(){}};this.textContent='';}
 setAttribute(){}
 append(...nodes){for(const n of nodes){if(typeof n==='object')n.parent=this;this.children.push(n);}}
 replaceChildren(...nodes){this.children=[];this.append(...nodes);}
 replaceWith(n){const p=this.parent;const i=p.children.indexOf(this);p.children[i]=n;n.parent=p;}
 remove(){if(this.parent)this.parent.children=this.parent.children.filter(n=>n!==this);}
 querySelector(){return this.children.find(n=>n.className==='card')||null;}
 querySelectorAll(){return this.children.filter(n=>n.className?.includes('gallery-placeholder'));}
}
function setup(){
 const nodes={},calls=[],pending=[],timers=[];
 const $=id=>nodes[id]||=(new Element());
 $('sort').value='oldest';
 const fetch=async url=>{
  const q=new URLSearchParams(url.split('?')[1]);calls.push(q);
  return new Promise((resolve,reject)=>pending.push({resolve,reject,offset:Number(q.get('offset'))}));
 };
 const response=(offset,n=42,more=true)=>({ok:true,headers:{get:()=> 'application/json'},
  json:async()=>({items:Array.from({length:n},(_,i)=>({id:String(offset+i),title:'Image '+(offset+i),historical_state:'pending'})),total:null,has_more:more})});
 const context={$ ,fetch,URLSearchParams,AbortController,AbortSignal,Set,Map,Promise,Error,TypeError,
  performance:{mark(){},measure(){}},requestAnimationFrame:f=>f(),window:{scrollY:0,irlMark(){},dispatchEvent(){}},
  document:{hidden:false},api:'/irl/api/v1/',pageSize:42,batchSize:6,view:'historical',offset:0,browseRequest:0,
  pageKey:'',pageReady:false,controller:null,restoredSelection:true,selected:new Set(),
  selectionInfo:new Map(),gallerySignature:'',restoreScroll:null,total:0,
  filters:()=>new URLSearchParams('root=archive&historical=1&quick=1'),
  el:(tag,text,cls)=>{const n=new Element(tag);n.textContent=text;n.className=cls;return n;},
  galleryPager(){},updateBatchActions(){},saveSelection(){},markGalleryReady(){},reportTiming(){},
  imagePresentation:()=>({physical:'Archive',semantic:'Indexed'}),safe:f=>f,link:()=>new Element(),
  sessionStorage:{},request:async()=>[],Event:class{},setTimeout:(f,ms)=>{if(!ms)return setImmediate(f);const t={f,ms};timers.push(t);return t;},
  clearTimeout(){},notice(){}};
 vm.createContext(context);vm.runInContext(section,context);
 return {context,$,calls,pending,response,timers};
}
test('placeholders appear immediately and one read fills ordered rows',async()=>{
 const ui=setup(),done=ui.context.browse();await tick();
 assert.equal(ui.$('gallery').children.length,42);
 assert.equal(ui.calls.length,1);assert.equal(ui.calls[0].get('limit'),'42');
 ui.pending[0].resolve(ui.response(0));await done;
 assert.equal(ui.$('gallery').children.filter(n=>n.className==='card').length,42);
 assert.equal(ui.context.pageReady,true);
});
test('rapid navigation coalesces to the latest intent without overlapping reads',async()=>{
 const ui=setup(),first=ui.context.browse();await tick();
 ui.context.offset=42;const second=ui.context.browse();
 ui.context.offset=84;const third=ui.context.browse();
 assert.equal(ui.calls.length,1);
 ui.pending[0].resolve(ui.response(0));await tick();
 assert.equal(ui.calls.length,2);assert.equal(ui.pending[1].offset,84);
 ui.pending[1].resolve(ui.response(84));await Promise.all([first,second,third]);
 assert.equal(ui.$('gallery').children[0].dataset.assetId,'84');
});
test('failed refresh keeps the previous gallery and schedules a delayed retry',async()=>{
 const ui=setup(),first=ui.context.browse();ui.pending[0].resolve(ui.response(0));await first;
 const card=ui.$('gallery').children[0],refresh=ui.context.browse(true);
 assert.equal(ui.$('gallery').children[0],card);
 ui.pending[1].reject(Error('Connection lost'));await refresh;
 assert.equal(ui.$('gallery').children[0],card);
 assert.match(ui.$('browse-state').textContent,/Showing the previous page/);
 assert.equal(ui.timers.at(-1).ms,5000);
 ui.timers.at(-1).f();await tick();
 ui.pending[2].resolve(ui.response(0));
 for(let i=0;i<12;i++)await tick();
 assert.equal(ui.context.pageReady,true);
});
