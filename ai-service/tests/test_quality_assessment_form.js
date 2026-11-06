/* DOM logic checks only, no browser automation or real human ratings.
   Usage: node tests/test_quality_assessment_form.js reference.html comparison.html
   All entered values below are temporary SOFTWARE TEST FIXTURES in memory. */
'use strict';
const fs = require('fs'), vm = require('vm'), assert = require('assert');

class Element {
  constructor(tag, id) { this.tagName=tag; this.id=id; this.children=[]; this.value=''; this.textContent=''; }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children=[...items]; }
  click() { if(this.onclick)this.onclick(); }
}
function load(path) {
  const html=fs.readFileSync(path,'utf8');
  const data=html.match(/<script id="data" type="application\/json">([\s\S]*?)<\/script>/)[1];
  const code=html.match(/<\/script><script>([\s\S]*?)<\/script>/)[1];
  const ids={};
  for(const id of ['case','intro','reviewer','globalReviewerLabel','export','import','message','caseview','data'])ids[id]=new Element('div',id);
  ids.data.textContent=data;
  const blobs=[];
  const context=vm.createContext({
    document:{getElementById:id=>ids[id],createElement:tag=>new Element(tag),createTextNode:text=>({textContent:text})},
    structuredClone, console, Blob:class{constructor(parts){this.text=parts.join('');blobs.push(this);}},
    URL:{createObjectURL:()=> 'test-only:blob',revokeObjectURL:()=>{}},setTimeout:callback=>callback(),Date,
  });
  vm.runInContext(code,context,{timeout:10000});
  return {ids,context,blobs,html};
}
function descendants(e) {return [e,...e.children.flatMap(c=>c instanceof Element?descendants(c):[])];}
const [referencePath, comparisonPath]=process.argv.slice(2);
assert(referencePath&&comparisonPath,'Provide generated reference and comparison HTML paths');
let checks=0;
const ref=load(referencePath);
assert(descendants(ref.ids.caseview).some(e=>e.tagName==='img'&&e.src));checks++;
ref.ids.export.click();
const reference=JSON.parse(ref.blobs.at(-1).text);
assert(reference.images.every(r=>r.reference_label===null&&r.domain==='unknown'&&!r.independent_of_model));checks++;
assert(!ref.html.includes('predicted_shape'));checks++;
const pair=load(comparisonPath);
const selectors=descendants(pair.ids.caseview).filter(e=>e.tagName==='select');
assert.strictEqual(selectors.length,8);checks++;
assert(selectors[1].disabled&&selectors[5].disabled,'No independent body label -> shape-fit controls disabled');checks++;
assert(!descendants(pair.ids.caseview).some(e=>e.textContent==='before'||e.textContent==='after'));checks++;
pair.ids.export.click();
const blank=JSON.parse(pair.blobs.at(-1).text);
assert(blank.cases.every(c=>c.status==='pending'&&Object.values(c.scores).every(s=>Object.values(s).every(v=>v===null))));checks++;
pair.ids.case.value='1';pair.ids.case.onchange();
pair.ids.case.value='0';pair.ids.case.onchange();
pair.ids.export.click();
assert(JSON.parse(pair.blobs.at(-1).text).cases.every(c=>c.status==='pending'));checks++;
// Valid import and re-export, with temporary non-human ratings ONLY in memory.
async function runImport() {
 const sample=structuredClone(blank);sample.reviewer='SOFTWARE_TEST_NOT_HUMAN';
 sample.cases[0].status='reviewed';sample.cases[0].reviewed_at=new Date().toISOString();
 sample.cases[0].scores.A.diversity=3;sample.cases[0].scores.B.diversity=4;
 await pair.ids.import.onchange({target:{files:[{text:async()=>JSON.stringify(sample)}]}});
 pair.ids.export.click();const out=JSON.parse(pair.blobs.at(-1).text);
 assert.strictEqual(out.cases[0].scores.B.diversity,4);checks++;
 assert.strictEqual(blank.cases[0].scores.B.diversity,null);checks++;
 console.log(JSON.stringify({checks_passed:checks,scope:'Software DOM fixtures only; no real ratings saved or browser visual rendering claimed'}));
}
runImport().catch(error=>{console.error(error);process.exitCode=1;});
