// Contract tests against the real 395-pair snapshot; metadata fixtures stay in memory.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const C = require('./review-core.js');
const data = JSON.parse(fs.readFileSync(path.join(__dirname,'data.json'),'utf8'));
const r = data.items.find(a=>data.items.some(b=>a.article_id===b.article_id&&a.pair_id!==b.pair_id));
const sibling = data.items.find(x=>x.article_id===r.article_id && x.pair_id!==r.pair_id);
const args = {label:2,reason:'Kiểm thử, có "dấu nháy"\nDòng tiếng Việt thứ hai.',reviewer:'QA contract only',image_checked:true};
const json = s=>JSON.stringify(C.snapshot(s,data));

test('395 review pairs / 82 articles, empty state has no fabricated decisions',()=>{
  assert.equal(data.items.length,395);assert.equal(new Set(data.items.map(r=>r.article_id)).size,82);
  const s=C.summary(C.empty(data),data);assert.equal(s.reviewed,0);assert.equal(s.pending,395);
  assert.equal(Object.keys(data.suggestions).length,395);
  for(const s of Object.values(data.suggestions)) {assert.equal(s.confidence,null);assert.equal(s.visual_analysis,false);}
});
test('blind decision is kept when AI is revealed and label edited later',()=>{
  const s=C.empty(data);C.confirmDecision(s,data,r.pair_id,args);
  assert.equal(s.decisions[r.pair_id].ai_seen_at_decision,false);
  C.reveal(s,data,r.pair_id,args.reviewer);
  const label=(data.suggestions[r.pair_id].label+1)%3;
  C.confirmDecision(s,data,r.pair_id,{...args,label});
  assert.equal(s.decisions[r.pair_id].first_blind_decision.label,2);
  assert.equal(s.decisions[r.pair_id].ai_seen_at_decision,true);
  assert.equal(s.decisions[r.pair_id].action,'correct_ai');
});
test('revealing any body shape taints the entire article for later review',()=>{
  const s=C.empty(data);C.reveal(s,data,r.pair_id,args.reviewer);
  C.confirmDecision(s,data,sibling.pair_id,args);
  assert.equal(s.decisions[sibling.pair_id].ai_seen_at_decision,true);
  assert.equal(s.decisions[sibling.pair_id].first_blind_decision,null);
});
test('explicit agreement needs exposure, reviewer, reason and verified image',()=>{
  const s=C.empty(data), label=data.suggestions[r.pair_id].label;
  assert.throws(()=>C.confirmDecision(s,data,r.pair_id,{...args,label,action:'agree_ai'}));
  C.reveal(s,data,r.pair_id,args.reviewer);
  assert.throws(()=>C.confirmDecision(s,data,r.pair_id,{...args,label,action:'agree_ai',reason:''}));
  assert.throws(()=>C.confirmDecision(s,data,r.pair_id,{...args,label,action:'agree_ai',image_checked:false}));
  C.confirmDecision(s,data,r.pair_id,{...args,label,action:'agree_ai'});
  assert.equal(C.summary(s,data).agree_ai,1);
  assert.equal(C.snapshot(s,data).independent_final_test.length,0);
});
test('uncertain can be confirmed without pretending the image is sufficient',()=>{
  const s=C.empty(data);C.confirmDecision(s,data,r.pair_id,{...args,label:'uncertain',image_checked:false});
  assert.equal(C.summary(s,data).uncertain,1);assert.equal(C.summary(s,data).usable_reviewed,0);
});
test('exclude all source pairs for article, prevent confirmations, restore without losing labels',()=>{
  const s=C.empty(data);C.confirmDecision(s,data,r.pair_id,args);
  const before=JSON.stringify(s.decisions);
  const ids=C.exclude(s,data,r.article_id,'cropped','Không thấy hết chiều dài.',args.reviewer);
  assert.equal(ids.length,data.all_pairs.filter(x=>x.article_id===r.article_id).length);
  assert.equal(ids.length,5);
  assert.throws(()=>C.confirmDecision(s,data,sibling.pair_id,args));
  assert.equal(C.summary(s,data).quarantined_all_pairs,5);
  assert.equal(C.summary(s,data).usable_reviewed,0);
  C.restore(s,data,r.article_id,args.reviewer);
  assert.equal(C.summary(s,data).excluded_articles,0);
  assert.equal(JSON.stringify(s.decisions),before);
});
test('JSON round trip preserves decisions, blind snapshot, exposure, quarantine and drafts',()=>{
  const s=C.empty(data);s.reviewer=args.reviewer;
  C.confirmDecision(s,data,r.pair_id,args);C.reveal(s,data,r.pair_id,args.reviewer);
  C.exclude(s,data,r.article_id,'blurred','Mờ',args.reviewer);
  const imported=C.importProgress(C.empty(data),data,json(s),'json').state;
  for(const k of ['decisions','drafts','exposures','exclusions']) assert.deepEqual(imported[k],s[k]);
});
test('CSV round trip handles BOM, quotes, commas, multiline Vietnamese and leading-zero IDs',()=>{
  const s=C.empty(data);s.reviewer='=not_a_formula';
  C.confirmDecision(s,data,r.pair_id,args);C.reveal(s,data,r.pair_id,args.reviewer);
  C.exclude(s,data,r.article_id,'wrong_product','Sai "mẫu", cần xem lại\nKhông xóa.',args.reviewer);
  const csv=C.exportCSV(s,data), imported=C.importProgress(C.empty(data),data,csv,'csv').state;
  for(const k of ['decisions','drafts','exposures','exclusions']) assert.deepEqual(imported[k],s[k]);
  assert.equal(imported.reviewer,'=not_a_formula');assert.equal(imported.decisions[r.pair_id].article_id,r.article_id);
  assert.ok(imported.decisions[r.pair_id].article_id.startsWith('0'));
});
test('importing an older snapshot never erases newer AI exposure or silently restores a product',()=>{
  const s=C.empty(data);C.confirmDecision(s,data,r.pair_id,args);const older=json(s);
  C.reveal(s,data,r.pair_id,args.reviewer);C.exclude(s,data,r.article_id,'missing','',args.reviewer);
  const merged=C.importProgress(s,data,older,'json').state;
  assert.ok(C.seen(merged,r.article_id));assert.ok(C.isExcluded(merged,r.article_id));
  C.restore(merged,data,r.article_id,args.reviewer);
  const restored=json(merged);const excluded=C.copy(s);
  const conservative=C.importProgress(excluded,data,restored,'json').state;
  assert.ok(C.isExcluded(conservative,r.article_id));assert.ok(conservative.conflicts.length>0);
});
test('decision import conflicts preserve current decision and archive incoming instead of overwriting',()=>{
  const a=C.empty(data),b=C.empty(data);C.confirmDecision(a,data,r.pair_id,args);
  C.confirmDecision(b,data,r.pair_id,{...args,label:0});
  const result=C.importProgress(a,data,json(b),'json');
  assert.equal(result.state.decisions[r.pair_id].label,2);assert.equal(result.conflicts,1);
  assert.equal(result.state.conflicts[0].incoming.label,0);
});
test('malformed / foreign-dataset imports are atomic and do not change existing progress',()=>{
  const s=C.empty(data);C.confirmDecision(s,data,r.pair_id,args);const before=JSON.stringify(s);
  assert.throws(()=>C.importProgress(s,data,'{"schema":','json'));
  const foreign=C.snapshot(s,data);foreign.state.dataset_id='other';
  assert.throws(()=>C.importProgress(s,data,JSON.stringify(foreign),'json'));
  assert.throws(()=>C.importProgress(s,data,'"a","unterminated','csv'));
  assert.equal(JSON.stringify(s),before);
});
test('legacy V2 JSON/CSV labels are retained separately and never counted as independent confirmations',()=>{
  const source={pair_id:r.pair_id,human_decision:'1',reviewer_name:'Legacy reviewer',reviewer_reason:'Lý do, cũ',reviewed_at:'2026-11-01T00:00:00Z'};
  const s=C.importProgress(C.empty(data),data,JSON.stringify({decisions:[source]}),'json').state;
  assert.equal(C.summary(s,data).reviewed,0);assert.ok(s.legacy[r.pair_id]);
  const csv=C.csvEncode([Object.keys(source),Object.values(source)]);
  const imported=C.importProgress(C.empty(data),data,csv,'csv').state;
  assert.equal(imported.legacy[r.pair_id].human_decision,'1');assert.equal(C.summary(imported,data).reviewed,0);
});
test('V2 pending template uncertain values are not imported as completed decisions',()=>{
  const s=C.importProgress(C.empty(data),data,JSON.stringify({items:[{pair_id:r.pair_id,human_decision:'uncertain',reviewer_name:'',reviewed_at:''}]}),'json').state;
  assert.equal(C.summary(s,data).reviewed,0);assert.equal(Object.keys(s.legacy).length,0);
});
test('exports do not leak unseen AI suggestions or mark any current sample final-test eligible',()=>{
  const s=C.empty(data);C.confirmDecision(s,data,r.pair_id,args);
  const exportData=C.snapshot(s,data);
  assert.ok(exportData.decisions.every(r=>r.ai_suggestion===null));
  assert.ok(exportData.decisions.every(r=>r.independent_final_test_eligible===false));
  assert.deepEqual(exportData.independent_final_test,[]);
});
test('missing images trigger genuine uncertainty guard instead of a fabricated prediction',()=>{
  const cp=require('node:child_process'),input={...data,items:[{...r,image_status:'missing'}]};
  const filename=path.join(__dirname,'test-inference-input.json');
  fs.writeFileSync(filename,JSON.stringify(input));
  const result=JSON.parse(cp.execFileSync(process.execPath,[path.join(__dirname,'infer_rules.cjs'),filename],{encoding:'utf8'}));
  assert.equal(result[r.pair_id].label,'uncertain');assert.equal(result[r.pair_id].guard_applied,true);
});
