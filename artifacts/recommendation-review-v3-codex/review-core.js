(function (root, factory) {
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.ReviewCore = api;
})(typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';
  const SCHEMA = 'fashionai-recommendation-review-v3';
  const labels = [0, 1, 2, 'uncertain'];
  const copy = x => JSON.parse(JSON.stringify(x));
  const now = () => new Date().toISOString();
  const id = () => (globalThis.crypto?.randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`);
  const own = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);
  function empty(data) {
    return {schema: SCHEMA, dataset_id: data.dataset_id, reviewer: '', mode: 'blind',
      decisions: {}, drafts: {}, exposures: {}, exclusions: {}, legacy: {}, events: [], conflicts: []};
  }
  function item(data, pair) {
    const row = data.items.find(r => r.pair_id === pair);
    if (!row) throw Error('pair_id không thuộc 395 mẫu');
    return row;
  }
  function article(data, aid) {
    if (!data.all_pairs.some(r => r.article_id === aid)) throw Error('article_id không hợp lệ');
  }
  function event(state, type, value, at = now()) {
    state.events.push({id: id(), type, at, ...copy(value)});
  }
  function isExcluded(state, aid) { return state.exclusions[aid]?.active === true; }
  function seen(state, aid) { return !!state.exposures[aid]; }
  function reveal(state, data, pair, reviewer, type = 'ai_revealed') {
    const row = item(data, pair);
    const at = now();
    if (!state.exposures[row.article_id]) {
      state.exposures[row.article_id] = {article_id: row.article_id, first_seen_at: at,
        first_pair_id: pair, reviewer: reviewer || '', kind: type};
    }
    event(state, type, {pair_id: pair, article_id: row.article_id, reviewer: reviewer || ''}, at);
  }
  function confirmDecision(state, data, pair, args) {
    const row = item(data, pair);
    if (isExcluded(state, row.article_id)) throw Error('Sản phẩm đang cách ly. Khôi phục trước khi duyệt.');
    if (!labels.includes(args.label)) throw Error('Nhãn không hợp lệ');
    if (!args.reviewer?.trim() || !args.reason?.trim()) throw Error('Cần tên người duyệt và lý do.');
    if (args.label !== 'uncertain' && (!args.image_checked || row.image_status !== 'decodable'))
      throw Error('Cần xem đủ ảnh hợp lệ; nếu chưa đủ cơ sở hãy chọn Uncertain.');
    const assisted = seen(state, row.article_id);
    const suggestion = data.suggestions[pair];
    let action = args.label === 'uncertain' ? 'uncertain' : (assisted ? 'correct_ai' : 'blind');
    if (args.action === 'agree_ai') {
      if (!assisted || args.label !== suggestion.label) throw Error('Cần xem AI và giữ đúng nhãn đề xuất để đồng ý.');
      action = 'agree_ai';
    } else if (assisted && args.label === suggestion.label && args.label !== 'uncertain') {
      action = 'same_as_ai_manual';
    }
    const at = now();
    const previous = state.decisions[pair];
    const blindSnapshot = previous?.first_blind_decision || (!assisted ? {
      label: args.label, reviewer: args.reviewer.trim(), reason: args.reason.trim(), at,
      before_ai_in_this_tool: true} : null);
    const result = {pair_id: pair, article_id: row.article_id, body_shape: row.body_shape,
      label: args.label, action, reviewer: args.reviewer.trim(), reason: args.reason.trim(), at,
      ai_seen_at_decision: assisted, exposure_at: state.exposures[row.article_id]?.first_seen_at || null,
      first_blind_decision: blindSnapshot, image_checked: !!args.image_checked,
      suggestion_at_confirmation: assisted ? copy(suggestion) : null,
      historical_ai_label_present: row.historical_ai_label_present,
      independent_ground_truth: false, independent_final_test_eligible: false};
    state.decisions[pair] = result;
    state.drafts[pair] = {label: args.label, reason: args.reason, image_checked: !!args.image_checked};
    event(state, 'human_confirmed', {pair_id: pair, previous: previous || null, decision: result}, at);
    return result;
  }
  function exclude(state, data, aid, reasonCode, note, reviewer) {
    article(data, aid);
    if (!['missing','cropped','blurred','wrong_product','insufficient_view','other'].includes(reasonCode))
      throw Error('Chọn lý do loại ảnh');
    if (!reviewer?.trim()) throw Error('Cần tên người thực hiện');
    if (reasonCode === 'other' && !note?.trim()) throw Error('Ghi rõ lý do khác');
    const prior = state.exclusions[aid] || null;
    const record = {article_id: aid, active: true, reason_code: reasonCode, note: note || '',
      reviewer: reviewer.trim(), at: now()};
    state.exclusions[aid] = record;
    event(state, 'article_excluded', {article_id: aid, previous: prior, record});
    return data.all_pairs.filter(r => r.article_id === aid).map(r => r.pair_id);
  }
  function restore(state, data, aid, reviewer) {
    article(data, aid);
    if (!isExcluded(state, aid)) throw Error('Sản phẩm không bị cách ly');
    if (!reviewer?.trim()) throw Error('Cần tên người thực hiện');
    const previous = copy(state.exclusions[aid]);
    state.exclusions[aid] = {...previous, active: false, restored_by: reviewer.trim(), restored_at: now()};
    event(state, 'article_restored', {article_id: aid, previous, record: state.exclusions[aid]});
  }
  function summary(state, data) {
    const ds = data.items.map(r => state.decisions[r.pair_id]).filter(Boolean);
    const excludedArticles = Object.values(state.exclusions).filter(r => r.active).map(r => r.article_id);
    return {total: data.items.length, reviewed: ds.length, pending: data.items.length-ds.length,
      agree_ai: ds.filter(d => d.action === 'agree_ai').length,
      corrected_ai: ds.filter(d => d.action === 'correct_ai').length,
      uncertain: ds.filter(d => d.label === 'uncertain').length,
      blind_first: ds.filter(d => d.first_blind_decision).length,
      ai_seen_pairs: data.items.filter(r => seen(state,r.article_id)).length,
      excluded_articles: excludedArticles.length,
      quarantined_queue_pairs: data.items.filter(r => excludedArticles.includes(r.article_id)).length,
      quarantined_all_pairs: data.all_pairs.filter(r => excludedArticles.includes(r.article_id)).length,
      usable_reviewed: ds.filter(d => !excludedArticles.includes(d.article_id) && d.label !== 'uncertain').length,
      imported_legacy_pending: Object.keys(state.legacy).filter(k => !state.decisions[k]).length,
      conflicts: state.conflicts.length, independent_final_test: 0};
  }
  function snapshot(state, data) {
    return {schema: SCHEMA, dataset_id: data.dataset_id, exported_at: now(),
      state: copy(state), summary: summary(state, data),
      decisions: data.items.map(r => ({pair_id: r.pair_id, article_id: r.article_id,
        body_shape: r.body_shape, ai_suggestion: seen(state,r.article_id) ? copy(data.suggestions[r.pair_id]) : null,
        human_confirmation: state.decisions[r.pair_id] || null,
        quarantined: isExcluded(state, r.article_id),
        ai_seen_any_shape_for_article: seen(state, r.article_id),
        independent_final_test_eligible: false})),
      article_quarantines: copy(state.exclusions),
      quarantined_pairs_all_source: data.all_pairs.filter(r => isExcluded(state,r.article_id)),
      independent_final_test: [],
      note: 'Đề xuất AI, xác nhận người duyệt và provenance được lưu riêng; không tự phê duyệt ground truth/final-test.'};
  }
  function csvEncode(rows) {
    return '\uFEFF'+rows.map(row => row.map(v => '"'+String(v??'').replaceAll('"','""')+'"').join(',')).join('\r\n');
  }
  function csvParse(text) {
    text = text.replace(/^\uFEFF/,'');
    const rows = []; let row=[], value='', quoted=false;
    for (let i=0;i<text.length;i++) {
      const c=text[i];
      if (quoted) {
        if (c==='"' && text[i+1]==='"') { value+='"';i++; }
        else if (c==='"') quoted=false;
        else value+=c;
      } else if (c==='"') {
        if (value) throw Error('CSV có dấu ngoặc kép sai vị trí');
        quoted=true;
      } else if (c===',') { row.push(value);value=''; }
      else if (c==='\n' || c==='\r') {
        if(c==='\r' && text[i+1]==='\n') i++;
        row.push(value);rows.push(row);row=[];value='';
      } else value+=c;
    }
    if (quoted) throw Error('CSV chưa đóng dấu ngoặc kép');
    if (value || row.length) { row.push(value);rows.push(row); }
    return rows.filter(r => r.some(v => v!==''));
  }
  const csvSafe = v => /^[=+\-@\t\r]/.test(String(v??'')) ? "'"+v : v;
  function exportCSV(state, data) {
    const rows=[['schema','dataset_id','record_type','record_key','human_label','reviewer','reason','record_json']];
    const add=(type,key,value)=>rows.push([SCHEMA,data.dataset_id,type,key,
      value?.label??'',csvSafe(value?.reviewer||''),csvSafe(value?.reason||''),JSON.stringify(value)]);
    add('meta','settings',{reviewer:state.reviewer,mode:state.mode});
    for (const [type,key] of [['decision','decisions'],['draft','drafts'],['exposure','exposures'],['exclusion','exclusions'],['legacy','legacy']])
      for (const [k,v] of Object.entries(state[key])) add(type,k,v);
    for(const e of state.events) add('event',e.id,e);
    state.conflicts.forEach((e,i)=>add('conflict',String(i),e));
    return csvEncode(rows);
  }
  function fromCSV(text, data) {
    const rows=csvParse(text);
    if(!rows.length) throw Error('CSV rỗng');
    const head=rows.shift();
    if(!head.includes('record_type')) return {legacy: rows.map(row=>Object.fromEntries(head.map((h,i)=>[h,row[i]||''])))};
    const state=empty(data), map={decision:'decisions',draft:'drafts',exposure:'exposures',exclusion:'exclusions',legacy:'legacy'};
    for(const row of rows) {
      if(row.length!==head.length) throw Error('Số cột CSV không hợp lệ');
      const r=Object.fromEntries(head.map((h,i)=>[h,row[i]]));
      if(r.schema!==SCHEMA || r.dataset_id!==data.dataset_id) throw Error('CSV khác phiên bản/dataset');
      if(['__proto__','prototype','constructor'].includes(r.record_key)) throw Error('Khóa không hợp lệ');
      const v=JSON.parse(r.record_json);
      if(map[r.record_type]) {
        if(own(state[map[r.record_type]],r.record_key)) throw Error('CSV có bản ghi lặp');
        state[map[r.record_type]][r.record_key]=v;
      } else if(r.record_type==='event') state.events.push(v);
      else if(r.record_type==='conflict') state.conflicts.push(v);
      else if(r.record_type==='meta') { state.reviewer=v.reviewer||'';state.mode=v.mode||'blind'; }
      else throw Error('Loại bản ghi CSV không hỗ trợ');
    }
    return {native: state};
  }
  function validateIncoming(incoming, data) {
    if(incoming.schema!==SCHEMA || incoming.dataset_id!==data.dataset_id) throw Error('JSON khác dataset/phiên bản');
    for(const k of ['decisions','drafts','exposures','exclusions','legacy']) {
      if(!incoming[k] || Array.isArray(incoming[k]) || typeof incoming[k]!=='object') throw Error('Thiếu bảng '+k);
      for(const key of Object.keys(incoming[k])) {
        if(['__proto__','constructor','prototype'].includes(key)) throw Error('Khóa không hợp lệ');
        if(['exposures','exclusions'].includes(k)) article(data,key); else item(data,key);
      }
    }
    if(!Array.isArray(incoming.events) || !Array.isArray(incoming.conflicts)) throw Error('Thiếu nhật ký');
    for(const [key,d] of Object.entries(incoming.decisions)) {
      const r=item(data,key);
      if(!labels.includes(d.label) || !d.reviewer?.trim() || !d.reason?.trim() || !d.at ||
          d.pair_id!==key || d.article_id!==r.article_id || d.body_shape!==r.body_shape ||
          typeof d.ai_seen_at_decision!=='boolean') throw Error('Xác nhận nhập vào không hợp lệ: '+key);
    }
    for(const [aid,e] of Object.entries(incoming.exposures))
      if(e.article_id!==aid || !e.first_seen_at) throw Error('Provenance xem AI không hợp lệ');
    for(const [aid,e] of Object.entries(incoming.exclusions))
      if(e.article_id!==aid || typeof e.active!=='boolean' || !e.at) throw Error('Cách ly nhập vào không hợp lệ');
  }
  function mergeNative(current, incoming, data) {
    validateIncoming(incoming,data);
    const next=copy(current); let added=0, conflicts=0;
    if(!next.reviewer) next.reviewer=incoming.reviewer||'';
    for(const [aid,e] of Object.entries(incoming.exposures)) {
      if(!next.exposures[aid] || e.first_seen_at<next.exposures[aid].first_seen_at) next.exposures[aid]=copy(e);
    }
    for(const [key,d] of Object.entries(incoming.decisions)) {
      const safe={...copy(d),independent_ground_truth:false,independent_final_test_eligible:false};
      if(d.ai_seen_at_decision && !next.exposures[d.article_id])
        next.exposures[d.article_id]={article_id:d.article_id,first_seen_at:d.exposure_at||d.at,kind:'imported_exposure'};
      if(!next.decisions[key]) { next.decisions[key]=safe;added++; }
      else if(JSON.stringify(next.decisions[key])!==JSON.stringify(safe)) {
        next.conflicts.push({id:id(),type:'decision_import_conflict',pair_id:key,existing:copy(next.decisions[key]),incoming:safe,at:now()});conflicts++;
      }
    }
    for(const k of ['drafts','legacy'])
      for(const [key,v] of Object.entries(incoming[k])) if(!own(next[k],key)) next[k][key]=copy(v);
    for(const [aid,e] of Object.entries(incoming.exclusions)) {
      const existing=next.exclusions[aid];
      if(!existing) next.exclusions[aid]=copy(e);
      else if(JSON.stringify(existing)!==JSON.stringify(e)) {
        // Conservative union: importing cannot silently restore an excluded article.
        next.exclusions[aid]={...(e.active ? e : existing),active:existing.active||e.active};
        next.conflicts.push({id:id(),type:'exclusion_import_conflict',article_id:aid,existing:copy(existing),incoming:copy(e),at:now()});conflicts++;
      }
    }
    const ids=new Set(next.events.map(e=>e.id));
    for(const e of incoming.events) if(!ids.has(e.id)) {next.events.push(copy(e));ids.add(e.id);}
    const conflictStrings=new Set(next.conflicts.map(e=>JSON.stringify(e)));
    for(const e of incoming.conflicts) if(!conflictStrings.has(JSON.stringify(e))) next.conflicts.push(copy(e));
    event(next,'progress_imported',{added_decisions:added,conflicts});
    return {state:next,added,conflicts,legacy:0};
  }
  function importProgress(current, data, text, format) {
    let parsed;
    if(format==='csv') parsed=fromCSV(text,data);
    else {
      const obj=JSON.parse(text.replace(/^\uFEFF/,''));
      if(obj.schema===SCHEMA) parsed={native:obj.state||obj};
      else parsed={legacy:Array.isArray(obj)?obj:(obj.decisions||obj.items||obj.pairs)};
    }
    if(parsed.native) return mergeNative(current,parsed.native,data);
    if(!Array.isArray(parsed.legacy)) throw Error('Không tìm thấy danh sách quyết định');
    const next=copy(current);let legacy=0,ignored=0;
    const validIds=new Set(data.items.map(r=>r.pair_id));
    for(const row of parsed.legacy) {
      if(!validIds.has(row.pair_id)) {ignored++;continue;}
      const label=row.human_decision??row.suitability_label??row.label;
      if(!['0','1','2','uncertain',0,1,2].includes(label)) continue;
      const reviewer=row.reviewer_name||row.reviewer||'';
      // The V2 template uses 'uncertain' before review: do not turn it into reviewed data.
      if(!row.reviewed_at && !row.at && !reviewer) {ignored++;continue;}
      if(!next.legacy[row.pair_id]) {next.legacy[row.pair_id]={...copy(row),import_provenance:'legacy_unverified',requires_reconfirmation:true};legacy++;}
      else if(JSON.stringify(next.legacy[row.pair_id])!==JSON.stringify(row)) {
        next.conflicts.push({id:id(),type:'legacy_import_conflict',pair_id:row.pair_id,incoming:copy(row),at:now()});
      }
    }
    event(next,'legacy_progress_imported',{legacy,ignored});
    return {state:next,added:0,conflicts:0,legacy,ignored};
  }
  return {SCHEMA,empty,copy,item,seen,isExcluded,reveal,confirmDecision,exclude,restore,summary,
    snapshot,csvEncode,csvParse,exportCSV,importProgress,validateIncoming};
});
