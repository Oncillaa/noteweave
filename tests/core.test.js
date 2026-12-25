import test from 'node:test';
import assert from 'node:assert/strict';
import { canonicalTags, FORMAT, inline, LIMIT, makeNote, matchingNotes, mergeVaults, normalizeVault, parseMarkdown, parseVault, safeLink, serializeVault, tagCounts, VaultError } from '../src/core.js';
import { seed } from '../src/demo.js';

const note = (id, fields={}) => ({...makeNote(id,1000),...fields});
const vault = notes => ({format:FORMAT,notes});
const reject = (candidate,code) => assert.throws(()=>normalizeVault(candidate),err=>err instanceof VaultError&&err.code===code);

test('empty vault and original synthetic samples round-trip exactly',()=>{
  assert.deepEqual(parseVault(serializeVault(vault([]))),vault([]));
  for(const lang of ['en','ru']){
    const v=seed(lang);assert.deepEqual(parseVault(serializeVault(v)),v);assert.equal(v.notes.length,3);
  }
  assert.deepEqual(parseVault('\uFEFF'+serializeVault(vault([]))),vault([]));
});
test('vault validates notes, times, duplicate ids and unknown fields',()=>{
  reject({},'format-invalid');
  reject(vault([note('same'),note('same')]),'duplicate-id');
  for(const id of ['','../../x','<img>',' with space',{},null])reject(vault([note(id)]),'note-invalid');
  reject(vault([note('x',{updated:999})]),'note-invalid');
  reject(vault([note('x',{created:9000000000000000})]),'note-invalid');
  const cleaned=normalizeVault({format:FORMAT,notes:[{...note('n'),html:'<script>',onclick:'alert(1)'}],arbitrary:'unsafe'});
  assert.deepEqual(cleaned,vault([note('n')]));
});
test('enforces input, title, body, tag count and field limits',()=>{
  reject(vault(Array.from({length:LIMIT.notes+1},(_,i)=>note('a'+i))),'note-limit');
  reject(vault([note('x',{title:'x'.repeat(LIMIT.title+1)})]),'title-limit');
  reject(vault([note('x',{title:'a\nb'})]),'title-limit');
  reject(vault([note('x',{markdown:'x'.repeat(LIMIT.body+1)})]),'body-limit');
  reject(vault([note('x',{tags:Array.from({length:LIMIT.tags+1},(_,i)=>'t'+i)})]),'tag-limit');
  reject(vault([note('x',{tags:['x,'.repeat(30)]})]),'tag-invalid');
  assert.throws(()=>parseVault('"'+ 'ю'.repeat(LIMIT.bytes/2) +'"'),{code:'vault-limit'});
  assert.throws(()=>parseVault('{not json}'),{code:'json-invalid'});
});
test('combined byte ceiling applies after canonical serialization',()=>{
  const notes=Array.from({length:50},(_,i)=>note('n'+i,{markdown:'x'.repeat(LIMIT.body)}));
  reject(vault(notes),'vault-limit');
});
test('canonical tags trim whitespace and deduplicate by lowercasing',()=>{
  assert.deepEqual(canonicalTags([' Rust ','rust','', 'Дизайн','дизайн','Review']),['Rust','Дизайн','Review']);
  assert.throws(()=>canonicalTags(['bad,comma']),{code:'tag-invalid'});
  assert.throws(()=>canonicalTags([1]),{code:'tag-invalid'});
  assert.throws(()=>canonicalTags(['a'.repeat(41)]),{code:'tag-invalid'});
});
test('vault output safely retains arbitrary Markdown and exact Unicode',()=>{
  const v=vault([note('n',{title:'Привет <b>',markdown:'<script>\r\n![image](https://bad.test/x.png)\n\u0000🧊',tags:['x']})]);
  assert.deepEqual(parseVault(serializeVault(v)),v);
});
test('merge skips identical and copies conflicting notes without mutating either input',()=>{
  const left=vault([note('x',{title:'Left'}),note('same')]);
  const right=vault([note('x',{title:'Right'}),note('same'),note('new')]);
  const merged=mergeVaults(left,right,used=>{assert.ok(used.has('x'));return 'copy';});
  assert.equal(merged.added,2);assert.equal(merged.skipped,1);assert.equal(merged.conflicts,1);
  assert.deepEqual(merged.vault.notes.map(n=>[n.id,n.title]),[['x','Left'],['same',''],['copy','Right'],['new','']]);
  assert.deepEqual(left.notes.map(n=>n.id),['x','same']);
  assert.deepEqual(right.notes.map(n=>n.id),['x','same','new']);
});
test('merge rejects ID generator collision and oversized combined vaults',()=>{
  assert.throws(()=>mergeVaults(vault([note('x')]),vault([note('x',{title:'edited'})]),()=> 'x'),{code:'duplicate-id'});
  const full=vault(Array.from({length:LIMIT.notes},(_,i)=>note('n'+i)));
  assert.throws(()=>mergeVaults(full,vault([note('extra')]),()=> 'copied'),{code:'note-limit'});
  assert.equal(full.notes.length,LIMIT.notes);
});
test('library search and sort operate on actual note data',()=>{
  const list=[note('a',{title:'Zeta',tags:['Code'],markdown:'alpha',updated:1002}),note('b',{title:'Aardvark',tags:['code','Ideas'],markdown:'beta',updated:1001}),note('c',{title:'Quiz',tags:['study'],markdown:'ALPHA',updated:1003})];
  assert.deepEqual(matchingNotes(list,{query:'aLpHa'}).map(n=>n.id),['c','a']);
  assert.deepEqual(matchingNotes(list,{tag:'CODE',ordering:'title'}).map(n=>n.id),['b','a']);
  assert.deepEqual(matchingNotes(list,{tag:'code',query:'beta'}).map(n=>n.id),['b']);
  assert.deepEqual(tagCounts(list).map(t=>[t.key,t.count]),[['code',2],['ideas',1],['study',1]]);
});
test('only explicit HTTP(S) links pass and credentials or hidden controls are refused',()=>{
  assert.equal(safeLink('https://example.test/a?x=1'),'https://example.test/a?x=1');
  assert.equal(safeLink('http://127.0.0.1/'),'http://127.0.0.1/');
  for(const url of ['javascript:alert(1)','data:text/html,a','//example.test','mailto:x@example.test','file:///tmp/x','https://user:pass@example.test','https://example.test/\nabc','https://',' https://example.test','https://example.test/ x'])assert.equal(safeLink(url),null,url);
});
test('inline tokens render safe subset and retain invalid links/images as literal text',()=>{
  const result=inline('**Bold** *italic* `a+b` [Read](https://example.test) ![Remote](https://example.test/image.png) [bad](javascript:alert) <b>HTML</b>');
  assert.deepEqual(result.tokens.filter(t=>t.kind!=='text'),[
    {kind:'strong',text:'Bold'},{kind:'em',text:'italic'},{kind:'code',text:'a+b'},{kind:'link',text:'Read',url:'https://example.test/'},
  ]);
  assert.ok(result.tokens.some(t=>t.text==='![Remote](https://example.test/image.png)'));
  assert.ok(result.tokens.some(t=>t.text==='[bad](javascript:alert)'));
});
test('escape sequences preserve literal punctuation and inline code does not execute markup',()=>{
  const result=inline('\\*not italic\\* `<script>**raw**</script>`');
  assert.equal(result.tokens.filter(t=>t.kind==='em').length,0);
  assert.equal(result.tokens.find(t=>t.kind==='code').text,'<script>**raw**</script>');
});
test('blocks support headings, paragraphs, ordered lists, tasks, quote, rule and fenced code',()=>{
  const source='# Heading\r\n\r\nParagraph **bold**\r\nline two\r\n\r\n- [x] Done\r\n- [ ] Todo\r\n- plain\r\n\r\n3. Three\r\n4. Four\r\n\r\n> quoted\r\n> second\r\n\r\n---\r\n\r\n~~~js\r\nconst text = "<b>";\r\n~~~';
  const p=parseMarkdown(source);
  assert.equal(p.shortened,false);
  assert.deepEqual(p.blocks.map(b=>b.kind),['heading','paragraph','list','list','quote','rule','codeblock']);
  assert.deepEqual(p.blocks[2].items.map(i=>i.done),[true,false,null]);
  assert.equal(p.blocks[3].start,3);
  assert.equal(p.blocks[5].kind,'rule');
  assert.equal(p.blocks[6].text,'const text = "<b>";');
});
test('fenced code supports longer matching marker and unclosed source',()=>{
  const p=parseMarkdown('````html\n<svg>\n```\n</svg>\n````\n\n```js\nunfinished');
  assert.equal(p.blocks.length,2);
  assert.equal(p.blocks[0].text,'<svg>\n```\n</svg>');
  assert.equal(p.blocks[1].text,'unfinished');
});
test('renderer token and block budgets flag shortened preview without changing source',()=>{
  const many='**x**'.repeat(12_000);
  const a=parseMarkdown(many);assert.equal(a.shortened,true);assert.ok(a.blocks.length<=LIMIT.blocks);
  const repeated=Array.from({length:LIMIT.blocks+5},()=> '# A').join('\n');
  const b=parseMarkdown(repeated);assert.equal(b.shortened,true);assert.equal(b.blocks.length,LIMIT.blocks);
  assert.equal(parseMarkdown('plain text').shortened,false);
});

test('empty list entries share one bounded render budget across list blocks',()=>{
  const text=Array.from({length:LIMIT.blocks*2},(_,i)=>i%20===19?'':'- ').join('\n');
  const view=parseMarkdown(text);
  assert.equal(view.shortened,true);
  assert.ok(view.blocks.reduce((n,b)=>n+(b.items?.length??0),0)<=LIMIT.blocks);
});

test('example backups decode to their original synthetic fixtures',async()=>{
  const {readFile}=await import('node:fs/promises');
  for(const lang of ['en','ru']) {
    const raw=await readFile(new URL('../examples/notebook-'+lang+'.json',import.meta.url),'utf8');
    assert.deepEqual(parseVault(raw),seed(lang));
  }
});
