const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const html=fs.readFileSync(path.join(__dirname,'../vrl/web/index.html'),'utf8');
const script=html.match(/<script id="vrl-navigation">([\s\S]*?)<\/script>/)[1];
function navigate(pathname,search){
 const links=[{hidden:true},{hidden:true},{hidden:true}],nav={hidden:true},characters={};
 const document={querySelector:s=>s==='.ariadne-return'?nav:characters,querySelectorAll:()=>links};
 const ctx={location:{origin:'https://example.test',pathname,search},document,URL,URLSearchParams,window:{}};
 vm.createContext(ctx);vm.runInContext(script,ctx);
 return {nav,links,characters,helper:ctx.window.vrlNavigation};
}
test('return survives asset, character and gallery navigation',()=>{
 const origin='/image-reference-library?view=inbox&status=ready_to_file';
 let page=navigate('/vrl/','?'+new URLSearchParams({asset:'asset-id',returnTo:origin}));
 assert.equal(page.nav.hidden,false);assert.equal(page.links[1].href,origin);
 const next=page.characters.href;page=navigate('/vrl/',next);
 assert.equal(page.links[0].href,origin);
 const profile=page.helper.href({character:'character-id'});page=navigate('/vrl/',profile);
 assert.equal(page.links[2].href,origin);
 page=navigate('/vrl/',page.helper.href({view:'characters'}));
 assert.equal(page.links[0].href,origin);
});
test('standalone has no return link and unsafe destinations fall back to Create',()=>{
 for(const raw of ['https://evil.test/','//evil.test/','/other','/image-reference-library/../other']){
  const page=navigate('/vrl/','?'+new URLSearchParams({returnTo:raw}));
  assert.equal(page.links[0].href,'/create');
 }
 assert.equal(navigate('/vrl/','').links[0].href,'/create');
 assert.equal(navigate('/','?returnTo=/image-reference-library').nav.hidden,true);
});
