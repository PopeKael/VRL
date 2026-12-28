const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

const source = fs.readFileSync(path.join(__dirname, '../irl/web/app_v4.js'), 'utf8');
const start = source.indexOf('function selectionGroups(');
const end = source.indexOf('function updateBatchActions(', start);
assert.ok(start >= 0 && end > start);
const groups = vm.runInNewContext(source.slice(start, end) + String.fromCharCode(10) + 'selectionGroups');
const plain = items => JSON.parse(JSON.stringify(groups(items)));

test('only unverified and indexed images can be analysed', () => {
  const result = plain([
    {id:'a', status:'unverified'}, {id:'b', status:'indexed'},
    {id:'c', root:'inbox', status:'needs_review'}, {id:'d', root:'inbox', status:'analysed'}
  ]);
  assert.deepEqual(result.analysis, ['a','b']);
  assert.deepEqual(result.review, ['c','d']);
});

test('filing previews accept only unfiled approved inbox images', () => {
  const result = plain([
    {id:'a', root:'inbox', status:'reviewed'},
    {id:'b', root:'inbox', status:'reviewed', linked_asset:'archive-id'},
    {id:'c', root:'archive', status:'reviewed'},
    {id:'d', root:'inbox', status:'source_removed'}
  ]);
  assert.deepEqual(result.filing, ['a']);
  assert.deepEqual(result.other, ['b','c','d']);
});

test('mixed and empty selections retain independent counts', () => {
  const items = Array.from({length:39}, (_, i) => ({id:String(i), status:'unverified'}));
  items.push({id:'portrait', root:'inbox', status:'needs_review'});
  const result = plain(items);
  assert.equal(result.analysis.length, 39);
  assert.deepEqual(result.review, ['portrait']);
  assert.deepEqual(plain([]), {analysis:[], review:[], filing:[], other:[]});
});

test('saved analysis is reviewed without another inference', () => {
  const result = plain([{id:'saved', root:'inbox', status:'indexed', has_suggestion:true},
    {id:'filed', root:'archive', status:'needs_review', has_suggestion:true}]);
  assert.deepEqual(result.analysis, []);
  assert.deepEqual(result.review, ['saved']);
  assert.deepEqual(result.other, ['filed']);
});
