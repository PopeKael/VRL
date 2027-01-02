const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync('irl/web/app_v4.js','utf8');
const start=source.indexOf('function renderEnrichment(');
const end=source.indexOf("$('generate-enrichment').onclick=",start);
test('review navigation opens recommendations without saving',()=>{
 const nodes={},calls=[];
 class Element {
  constructor(){this.children=[];this.hidden=false;}
  replaceChildren(){this.children=[];}
  append(...children){this.children.push(...children);}
  scrollIntoView(){calls.push('scroll');}
  focus(){calls.push('focus');}
 }
 const $=id=>nodes[id]||=(new Element());
 const context={$ ,el:()=>new Element(),info:{classification:true},safe:f=>f,
  request:async()=>{calls.push('save');return {};},loadReview:async()=>{},notice(){}};
 vm.createContext(context);vm.runInContext(source.slice(start,end),context);
 context.renderEnrichment({id:'asset',title:'Old',category:'',details:{},
  historical_recovery:true,enrichment:{id:'suggestion',payload:{values:{title:'New'},conflicts:[]}}});
 assert.equal($('historical-use-suggestions').hidden,false);
 assert.equal($('accept-recommended').hidden,false);
 $('historical-use-suggestions').onclick();
 assert.equal($('accepted-suggestions').open,true);
 assert.deepEqual(calls,['scroll','focus']);
});
