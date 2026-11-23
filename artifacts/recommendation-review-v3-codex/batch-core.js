(function(root,factory){
  const api=factory();
  if(typeof module==='object'&&module.exports)module.exports=api;else root.BatchReview=api;
})(globalThis,function(){
  'use strict';
  const SCHEMA='fashionai-recommendation-review-v3', VERSION='3.1-batch';
  const clone=x=>JSON.parse(JSON.stringify(x));
  const valid=v=>[0,1,2,'uncertain'].includes(v);
  const stamp=()=>new Date().toISOString();
  const uid=()=>globalThis.crypto?.randomUUID?.()||`${Date.now()}-${Math.random().toString(16).slice(2)}`;
  const own=(o,k)=>Object.prototype.hasOwnProperty.call(o,k);
  function fresh(data){return {schema:SCHEMA,format_version:VERSION,dataset_id:data.dataset_id,
    reviewer:'',ai:{},corrections:{},confirmations:{},viewed_samples:{},legacy_rows:{},exclusions:{},exposures:{},image_failures:{},
    history:[],conflicts:[],legacy_archives:[],batch_runs:[]};}
  function ensureOptionalTables(s){
    if(!s.confirmations||typeof s.confirmations!=='object'||Array.isArray(s.confirmations))s.confirmations={};
    if(!s.viewed_samples||typeof s.viewed_samples!=='object'||Array.isArray(s.viewed_samples))s.viewed_samples={};
    return s;
  }
  function row(data,id){const r=data.items.find(r=>r.pair_id===id);if(!r)throw Error('sample_id không thuộc 395 mẫu');return r;}
  function article(data,id){if(!data.all_pairs.some(r=>r.article_id===id))throw Error('article_id không hợp lệ');}
  function log(s,type,details){s.history.push({id:uid(),at:stamp(),type,...clone(details)});}
  function excluded(s,id){return s.exclusions[id]?.active===true;}
  function propose(item,evaluate,data,imageFailed=false){
    const result=evaluate(item)[item.body_shape];
    const enough=item.image_status==='decodable'&&!imageFailed&&String(item.detail_desc||'').trim().length>=20&&valid(result?.label);
    return {label:enough?result.label:'uncertain',reason:enough?result.reason:'Chưa đủ cơ sở: thiếu ảnh đọc được hoặc mô tả sản phẩm không đủ.',
      engine:data.engine.id,engine_type:'existing_metadata_rule',rule_sha256:data.engine.extracted_function_sha256,
      confidence:null,visual_analysis:false,guard_applied:!enough,at:stamp()};
  }
  function evaluateAll(s,data,evaluate){
    // Calculate the complete batch first; a rule error cannot leave a half-written batch.
    const next={};for(const r of data.items)next[r.pair_id]=propose(r,evaluate,data,!!s.image_failures[r.article_id]);
    s.ai=next;const at=stamp();
    for(const r of data.items)if(!s.exposures[r.article_id])s.exposures[r.article_id]={article_id:r.article_id,first_seen_at:at,kind:'batch_ai_visible'};
    s.batch_runs.push({id:uid(),at,count:data.items.length,engine:data.engine.id,rule_sha256:data.engine.extracted_function_sha256});
    log(s,'batch_evaluated',{count:data.items.length,preserved_corrections:Object.keys(s.corrections).length});
    return data.items.length;
  }
  function correct(s,data,id,label,reason){
    ensureOptionalTables(s);
    const r=row(data,id);
    if(!valid(label))throw Error('Nhãn không hợp lệ');
    if(excluded(s,r.article_id))throw Error('Sản phẩm đang bị loại; hãy hoàn tác trước.');
    if(!s.ai[id])throw Error('Bấm AI đánh giá tất cả trước khi sửa nhãn.');
    const previous=s.corrections[id]||null;
    if(s.confirmations[id])delete s.confirmations[id];
    s.viewed_samples[id]=s.viewed_samples[id]||{sample_id:id,at:stamp(),via:'correction'};
    s.corrections[id]={label,reason:reason??previous?.reason??'',at:stamp(),reviewer:s.reviewer||null,
      label_source:'human_corrected_after_ai',review_status:label==='uncertain'?'uncertain':'human_corrected_unverified',
      ai_label_at_correction:s.ai[id].label,independent_final_test_eligible:false};
    log(s,'human_corrected',{sample_id:id,previous,correction:s.corrections[id]});
  }
  function markViewed(s,data,ids){
    ensureOptionalTables(s);
    const list=Array.isArray(ids)?ids:[ids],at=stamp();let added=0;
    for(const id of list){
      row(data,id);
      if(!s.viewed_samples[id]){s.viewed_samples[id]={sample_id:id,at,via:'page_view'};added++;}
    }
    return added;
  }
  function markAllViewed(s,data){
    const added=markViewed(s,data,data.items.map(r=>r.pair_id));
    log(s,'all_samples_viewed',{total:data.items.length,newly_viewed:added});
    return added;
  }
  function confirmSample(s,data,id,reason){
    ensureOptionalTables(s);
    const r=row(data,id);
    if(excluded(s,r.article_id))throw Error('Sản phẩm đang bị loại; hãy hoàn tác trước.');
    if(!s.ai[id])throw Error('Bấm AI đánh giá tất cả trước khi xác nhận nhãn.');
    const c=s.corrections[id],l=s.legacy_rows[id],a=s.ai[id];
    const label=c?.label??l?.label??a?.label??null;
    if(![0,1,2].includes(label))throw Error('Chỉ xác nhận human_verified cho mẫu có nhãn 0, 1 hoặc 2 (không áp dụng cho Uncertain).');
    s.viewed_samples[id]=s.viewed_samples[id]||{sample_id:id,at:stamp(),via:'confirm_single'};
    const previous=s.confirmations[id]||null;
    s.confirmations[id]={sample_id:id,label,reason:reason??c?.reason??l?.reason??a?.reason??'',
      at:stamp(),reviewer:s.reviewer||null,
      mode:c?'confirmed_after_correction':'confirmed_ai_suggestion',
      ai_label_at_confirm:a.label,human_verified:true,independent_final_test_eligible:false};
    log(s,'human_confirmed_sample',{sample_id:id,previous,confirmation:s.confirmations[id]});
    return s.confirmations[id];
  }
  function confirmationStats(s,data){
    ensureOptionalTables(s);
    const activeItems=data.items.filter(r=>!excluded(s,r.article_id));
    const viewedItems=activeItems.filter(r=>Boolean(s.viewed_samples[r.pair_id]||s.corrections[r.pair_id]||s.confirmations[r.pair_id]));
    const unviewedItems=activeItems.filter(r=>!s.viewed_samples[r.pair_id]&&!s.corrections[r.pair_id]&&!s.confirmations[r.pair_id]);
    const out=data.items.map(r=>effective(s,data,r.pair_id));
    const humanVerifiedCount=out.filter(r=>!r.excluded&&r.human_verified).length;
    const unconfirmedAiCount=out.filter(r=>!r.excluded&&!r.human_verified&&[0,1,2].includes(r.final_label)).length;
    const allEvaluated=Object.keys(s.ai).length===data.items.length;
    return {
      total_active:activeItems.length,
      viewed_count:viewedItems.length,
      unviewed_count:unviewedItems.length,
      all_viewed:activeItems.length>0&&unviewedItems.length===0,
      human_verified_count:humanVerifiedCount,
      unconfirmed_ai_count:unconfirmedAiCount,
      can_confirm_remaining:allEvaluated&&activeItems.length>0&&unviewedItems.length===0&&unconfirmedAiCount>0
    };
  }
  function confirmRemainingAI(s,data){
    ensureOptionalTables(s);
    if(Object.keys(s.ai).length!==data.items.length)throw Error('Bấm "AI đánh giá tất cả 395 mẫu" trước khi xác nhận các nhãn AI còn lại.');
    const st=confirmationStats(s,data);
    if(!st.all_viewed)throw Error(`Bạn cần xem qua toàn bộ các mẫu trước khi xác nhận hàng loạt (đã xem ${st.viewed_count}/${st.total_active} mẫu).`);
    const at=stamp();let confirmedCount=0;
    for(const r of data.items){
      if(excluded(s,r.article_id)||s.confirmations[r.pair_id])continue;
      const c=s.corrections[r.pair_id],l=s.legacy_rows[r.pair_id],a=s.ai[r.pair_id];
      const label=c?.label??l?.label??a?.label??null;
      if(![0,1,2].includes(label))continue;
      s.confirmations[r.pair_id]={sample_id:r.pair_id,label,reason:c?.reason??l?.reason??a?.reason??'',
        at,reviewer:s.reviewer||null,
        mode:c?'batch_confirmed_after_correction':'batch_confirmed_remaining_ai',
        ai_label_at_confirm:a.label,human_verified:true,independent_final_test_eligible:false};
      confirmedCount++;
    }
    log(s,'batch_confirmed_remaining_ai',{confirmed_count:confirmedCount,total_verified:Object.keys(s.confirmations).length});
    return confirmedCount;
  }
  function note(s,data,id,text){
    ensureOptionalTables(s);row(data,id);
    if(s.corrections[id]){s.corrections[id].reason=text;log(s,'human_reason_edited',{sample_id:id,reason:text});}
    if(s.confirmations[id])s.confirmations[id].reason=text;
  }
  function exclude(s,data,id,code,note=''){
    article(data,id);
    if(!['missing','blurred','cropped','wrong_product','insufficient_view','other'].includes(code))throw Error('Chọn lý do loại ảnh');
    const previous=s.exclusions[id]||null;
    s.exclusions[id]={article_id:id,active:true,reason_code:code,note,at:stamp(),reviewer:s.reviewer||null};
    log(s,'article_excluded',{article_id:id,previous,record:s.exclusions[id]});
    return data.all_pairs.filter(r=>r.article_id===id).length;
  }
  function restore(s,data,id){
    article(data,id);if(!excluded(s,id))throw Error('Sản phẩm không bị loại');
    s.exclusions[id]={...s.exclusions[id],active:false,restored_at:stamp(),restored_by:s.reviewer||null};
    log(s,'article_restored',{article_id:id,record:s.exclusions[id]});
  }
  function effective(s,data,id){
    ensureOptionalTables(s);
    const r=row(data,id),a=s.ai[id],c=s.corrections[id],l=s.legacy_rows[id],conf=s.confirmations[id];
    const label=c?.label??l?.label??a?.label??null;
    const isExcluded=excluded(s,r.article_id);
    const isVerified=!isExcluded&&Boolean(conf)&&[0,1,2].includes(label);
    let source=isVerified?'human_verified':c?'human_corrected_after_ai':l?'legacy_human_review_unverified':a?'ai_suggested':'pending';
    let status=isVerified?(c?'human_verified_after_correction':'human_verified_ai_confirmed'):
      c?(label==='uncertain'?'uncertain':'human_corrected_unverified'):
      l?'legacy_import_requires_review':a?(label==='uncertain'?'uncertain':'ai_suggested_unverified'):'not_evaluated';
    let reason=conf?.reason??c?.reason??l?.reason??a?.reason??'';
    if(isExcluded){status='excluded_article';reason=`[${s.exclusions[r.article_id].reason_code}] ${s.exclusions[r.article_id].note||''}${reason?' | '+reason:''}`;}
    return {sample_id:id,article_id:r.article_id,body_shape:r.body_shape,ai_label:a?.label??null,
      final_label:isExcluded?null:label,label_source:source,
      original_label_source:c?'human_corrected_after_ai':l?'legacy_human_review_unverified':a?'ai_suggested':null,
      confirmation_source:isVerified?(conf.confirmation_source||conf.mode||'human_confirmed'):null,
      review_status:status,reason,
      excluded:isExcluded,retained_label_before_exclusion:isExcluded?label:null,
      independent_final_test_eligible:false,human_verified:isVerified,confidence:null,
      ai_reason:a?.reason||'',engine:a?.engine||null};
  }
  function summary(s,data){
    ensureOptionalTables(s);
    const out=data.items.map(r=>effective(s,data,r.pair_id));
    return {total:out.length,ai_evaluated:Object.keys(s.ai).length,
      pending:out.filter(r=>!s.ai[r.sample_id]).length,
      ai_only:out.filter(r=>r.label_source==='ai_suggested'&&!r.excluded).length,
      human_verified:out.filter(r=>!r.excluded&&r.human_verified).length,
      corrected:out.filter(r=>Boolean(s.corrections[r.sample_id])&&!r.excluded).length,
      uncertain:out.filter(r=>r.final_label==='uncertain').length,
      excluded_pairs:out.filter(r=>r.excluded).length,
      excluded_articles:Object.values(s.exclusions).filter(r=>r.active).length,
      excluded_all_source_pairs:data.all_pairs.filter(r=>excluded(s,r.article_id)).length,
      legacy_retained:Object.keys(s.legacy_rows).length,conflicts:s.conflicts.length,
      not_human_verified:out.filter(r=>!r.excluded&&r.final_label!==null&&!r.human_verified).length,
      independent_verified:0,independent_final_test:0,ready_for_high_quality_training:false};
  }
  function snapshot(s,data){
    ensureOptionalTables(s);
    const st=confirmationStats(s,data);
    const syncEvent=s.history.find(h=>h.type==='manual_review_confirmation_synced')||null;
    return {schema:SCHEMA,format_version:VERSION,dataset_id:data.dataset_id,exported_at:stamp(),
      state:clone(s),labels:data.items.map(r=>effective(s,data,r.pair_id)),summary:summary(s,data),
      confirmation_summary:st,
      audit_metadata:{
        original_label_source:'ai_suggested',
        original_ai_engine:data.engine?.id||null,
        original_ai_rule_sha256:data.engine?.extracted_function_sha256||null,
        confirmation_source:syncEvent?.confirmation_source||(st.human_verified_count>0?'user_explicit_confirmation':'none'),
        confirmation_note:syncEvent?.note||null,
        human_verified_count:st.human_verified_count,
        corrected_count:Object.keys(s.corrections).length
      },
      independent_final_test:[],ready_for_high_quality_training:false,
      warning:'AI chưa sửa và chưa xác nhận là nhãn yếu. Chỉ chuyển sang human_verified khi người duyệt chủ động xác nhận. Chưa có nhãn đủ điều kiện final-test độc lập.'};
  }
  function syncPreconfirmedState(current,data){
    ensureOptionalTables(current);
    const pre=data?.preconfirmed_state;
    if(!pre||typeof pre!=='object')return {state:current,synced:false};
    const syncId='sync-395-user-confirmed-pre-feature-20261110';
    if(Array.isArray(current.history)&&current.history.some(h=>h&&h.id===syncId)&&Object.keys(current.confirmations).length===data.items.length){
      return {state:current,synced:false};
    }
    const s=clone(current);
    ensureOptionalTables(s);
    if(!s.reviewer&&pre.reviewer)s.reviewer=pre.reviewer;
    for(const [id,a]of Object.entries(pre.ai||{}))if(!s.ai[id])s.ai[id]=clone(a);
    for(const [aid,e]of Object.entries(pre.exclusions||{}))if(!s.exclusions[aid])s.exclusions[aid]=clone(e);
    for(const [aid,e]of Object.entries(pre.exposures||{}))if(!s.exposures[aid])s.exposures[aid]=clone(e);
    for(const k of ['batch_runs','legacy_archives','history']){
      const known=new Set((s[k]||[]).map(x=>x.id||JSON.stringify(x)));
      for(const e of (pre[k]||[])){
        const key=e.id||JSON.stringify(e);
        if(!known.has(key)){s[k].push(clone(e));known.add(key);}
      }
    }
    for(const r of data.items){
      const id=r.pair_id;
      if(!s.viewed_samples[id]&&pre.viewed_samples?.[id])s.viewed_samples[id]=clone(pre.viewed_samples[id]);
      if(!s.corrections[id]&&!excluded(s,r.article_id)&&pre.confirmations?.[id]){
        s.confirmations[id]=clone(pre.confirmations[id]);
      }
    }
    validate(s,data);
    return {state:s,synced:true};
  }
  function validate(s,data){
    if(s.schema!==SCHEMA||s.dataset_id!==data.dataset_id||s.format_version!==VERSION)throw Error('Tiến độ khác dataset / phiên bản');
    ensureOptionalTables(s);
    for(const k of ['ai','corrections','confirmations','viewed_samples','legacy_rows','exclusions','exposures','image_failures']){
      if(!s[k]||typeof s[k]!=='object'||Array.isArray(s[k]))throw Error('Thiếu bảng '+k);
      for(const key of Object.keys(s[k])){
        if(['__proto__','constructor','prototype'].includes(key))throw Error('Khóa không an toàn');
        if(['ai','corrections','confirmations','viewed_samples','legacy_rows'].includes(k))row(data,key);else article(data,key);
      }
    }
    for(const k of ['ai','corrections','legacy_rows'])for(const v of Object.values(s[k]))if(!valid(v.label))throw Error('Nhãn nhập không hợp lệ');
    for(const [id,v]of Object.entries(s.confirmations))if(!s.ai[id]||![0,1,2].includes(v.label)||!v.at)throw Error('Bản ghi xác nhận thiếu provenance hợp lệ');
    for(const [id,v]of Object.entries(s.corrections))if(!s.ai[id]||!v.at)throw Error('Nhãn sửa thiếu provenance AI');
    for(const v of Object.values(s.ai))if(v.rule_sha256!==data.engine.extracted_function_sha256||v.engine!==data.engine.id)throw Error('Không khớp rule nguồn');
    for(const [id,v]of Object.entries(s.exclusions))if(v.article_id!==id||typeof v.active!=='boolean')throw Error('Cách ly nhập không hợp lệ');
    for(const k of ['history','conflicts','legacy_archives','batch_runs'])if(!Array.isArray(s[k]))throw Error('Thiếu lịch sử '+k);
  }
  function migrateLegacy(old,data){
    if(old.dataset_id&&old.dataset_id!==data.dataset_id)throw Error('Tiến độ cũ khác dataset');
    const s=fresh(data);s.reviewer=old.reviewer||'';
    s.legacy_archives.push({at:stamp(),kind:'original_v3_progress_preserved',raw:clone(old)});
    const ds=old.decisions||{};
    for(const r of data.items){
      const d=ds[r.pair_id];if(d&&valid(d.label))s.legacy_rows[r.pair_id]={label:d.label,reason:d.reason||'',at:d.at||null,raw:clone(d)};
    }
    for(const [aid,e]of Object.entries(old.exclusions||{})){article(data,aid);s.exclusions[aid]=clone(e);}
    for(const [aid,e]of Object.entries(old.exposures||{})){article(data,aid);s.exposures[aid]=clone(e);}
    log(s,'legacy_v3_migrated',{retained:Object.keys(s.legacy_rows).length});return s;
  }
  function merge(current,incoming,data){
    ensureOptionalTables(current);ensureOptionalTables(incoming);
    validate(incoming,data);const s=clone(current);let added=0,conflicts=0;
    if(!s.reviewer)s.reviewer=incoming.reviewer||'';
    for(const [id,a]of Object.entries(incoming.ai))if(!s.ai[id])s.ai[id]=clone(a);
    for(const [id,v]of Object.entries(incoming.viewed_samples||{}))if(!s.viewed_samples[id])s.viewed_samples[id]=clone(v);
    for(const field of ['corrections','confirmations','legacy_rows'])for(const [id,v]of Object.entries(incoming[field]||{})){
      if(!s[field][id]){s[field][id]=clone(v);added++;}
      else if(JSON.stringify(s[field][id])!==JSON.stringify(v)){
        s.conflicts.push({id:uid(),at:stamp(),type:'label_import_conflict',sample_id:id,table:field,existing:clone(s[field][id]),incoming:clone(v)});conflicts++;
      }
    }
    for(const [aid,e]of Object.entries(incoming.exclusions)){
      const before=s.exclusions[aid];
      if(!before)s.exclusions[aid]=clone(e);
      else if(JSON.stringify(before)!==JSON.stringify(e)){
        s.exclusions[aid]={...(e.active?e:before),active:before.active||e.active};
        s.conflicts.push({id:uid(),at:stamp(),type:'exclusion_import_conflict',article_id:aid,existing:clone(before),incoming:clone(e)});conflicts++;
      }
    }
    for(const [aid,e]of Object.entries(incoming.exposures))if(!s.exposures[aid])s.exposures[aid]=clone(e);
    for(const [aid,e]of Object.entries(incoming.image_failures))if(!s.image_failures[aid])s.image_failures[aid]=clone(e);
    for(const k of ['history','conflicts','batch_runs','legacy_archives']){
      const known=new Set(s[k].map(x=>x.id||JSON.stringify(x)));
      for(const e of incoming[k]){const key=e.id||JSON.stringify(e);if(!known.has(key)){s[k].push(clone(e));known.add(key);}}
    }
    log(s,'progress_imported',{added,conflicts});return {state:s,added,conflicts};
  }
  const COLUMNS=['sample_id','article_id','body_shape','ai_label','final_label','label_source','review_status','reason'];
  // Spreadsheet formula guard for free-text cells; reversed on import so reasons round-trip exactly.
  const csvSafe=v=>{const t=String(v??'');return /^[=+\-@\t\r]/.test(t)?"'"+t:t;};
  const csvUnsafe=v=>{const t=String(v??'');return /^'[=+\-@\t\r]/.test(t)?t.slice(1):t;};
  function exportCSV(s,data,legacyCore){
    ensureOptionalTables(s);
    const rows=[COLUMNS.concat(['dataset_id','format_version','record_json','session_json'])];
    const session={reviewer:s.reviewer,batch_runs:s.batch_runs,history:s.history,conflicts:s.conflicts,legacy_archives:s.legacy_archives};
    data.items.forEach((r,i)=>{
      const e=effective(s,data,r.pair_id);
      const rec={ai:s.ai[r.pair_id]||null,correction:s.corrections[r.pair_id]||null,
        confirmation:s.confirmations[r.pair_id]||null,viewed:s.viewed_samples[r.pair_id]||null,
        legacy:s.legacy_rows[r.pair_id]||null,
        exclusion:s.exclusions[r.article_id]||null,exposure:s.exposures[r.article_id]||null,image_failure:s.image_failures[r.article_id]||null};
      rows.push(COLUMNS.map(k=>k==='reason'?csvSafe(e[k]):(e[k]??'')).concat([data.dataset_id,VERSION,JSON.stringify(rec),i===0?JSON.stringify(session):'']));
    });return legacyCore.csvEncode(rows);
  }
  function parseLabel(v,nullable=true){if(v===''||v===null||v===undefined){if(nullable)return null;throw Error('Thiếu nhãn');}if(v==='uncertain')return v;if(['0','1','2',0,1,2].includes(v))return Number(v);throw Error('Nhãn phải là 0/1/2/uncertain');}
  function importCSV(text,data,legacyCore){
    const rows=legacyCore.csvParse(text);if(!rows.length)throw Error('CSV rỗng');
    const head=rows.shift();
    if(!head.includes('sample_id'))return {legacy:true};
    if(!COLUMNS.every(c=>head.includes(c)))throw Error('CSV thiếu cột bắt buộc');
    const s=fresh(data),ids=new Set();
    for(const values of rows){
      if(values.length!==head.length)throw Error('Số cột CSV không khớp');
      const d=Object.fromEntries(head.map((k,i)=>[k,values[i]]));
      d.reason=csvUnsafe(d.reason);
      const r=row(data,d.sample_id);if(ids.has(d.sample_id))throw Error('sample_id lặp');ids.add(d.sample_id);
      if(d.article_id!==r.article_id||d.body_shape!==r.body_shape)throw Error('article_id/body_shape không khớp sample_id');
      if(d.dataset_id&&d.dataset_id!==data.dataset_id)throw Error('CSV khác dataset');
      const parsedRec=d.record_json?JSON.parse(d.record_json):null;
      if(d.label_source==='human_verified'&&!parsedRec?.confirmation)throw Error('Không nhận nguồn human_verified khi chưa có bản ghi xác nhận chủ động của người duyệt');
      if(parsedRec){
        if(parsedRec.ai)s.ai[d.sample_id]=parsedRec.ai;
        if(parsedRec.correction)s.corrections[d.sample_id]=parsedRec.correction;
        if(parsedRec.confirmation)s.confirmations[d.sample_id]=parsedRec.confirmation;
        if(parsedRec.viewed)s.viewed_samples[d.sample_id]=parsedRec.viewed;
        if(parsedRec.legacy)s.legacy_rows[d.sample_id]=parsedRec.legacy;
        if(parsedRec.exclusion)s.exclusions[r.article_id]=parsedRec.exclusion;
        if(parsedRec.exposure)s.exposures[r.article_id]=parsedRec.exposure;
        if(parsedRec.image_failure)s.image_failures[r.article_id]=parsedRec.image_failure;
      }else{
        const a=parseLabel(d.ai_label);if(a!==null)s.ai[d.sample_id]={label:a,reason:'Đề xuất nhập từ CSV, cần đối chiếu provenance.',engine:data.engine.id,rule_sha256:data.engine.extracted_function_sha256,confidence:null,at:stamp()};
      }
      if(d.session_json){const meta=JSON.parse(d.session_json);for(const k of ['reviewer','batch_runs','history','conflicts','legacy_archives'])if(meta[k]!==undefined)s[k]=meta[k];}
      const final=parseLabel(d.final_label),prior=effective(s,data,d.sample_id);
      if(d.review_status==='excluded_article'){
        if(!s.exclusions[r.article_id])s.exclusions[r.article_id]={article_id:r.article_id,active:true,reason_code:'other',note:d.reason,at:stamp()};
      }else if(final!==null&&(final!==prior.final_label||(!d.record_json&&d.label_source==='human_corrected_after_ai'))){
        if(s.ai[d.sample_id])correct(s,data,d.sample_id,final,d.reason);
        else s.legacy_rows[d.sample_id]={label:final,reason:d.reason,at:stamp(),source:'CSV without AI provenance'};
      }else if(s.corrections[d.sample_id]&&s.corrections[d.sample_id].reason!==d.reason)s.corrections[d.sample_id].reason=d.reason;
    }
    return {state:s};
  }
  function importProgress(current,data,text,format,legacyCore){
    let incoming;
    if(format==='csv'){
      const parsed=importCSV(text,data,legacyCore);
      if(!parsed.legacy)incoming=parsed.state;
    }else{
      const p=JSON.parse(text.replace(/^\uFEFF/,''));
      if(p.schema===SCHEMA){const candidate=p.state||p;incoming=candidate.format_version===VERSION?candidate:migrateLegacy(candidate,data);}
    }
    if(!incoming){
      const old=legacyCore.importProgress(legacyCore.empty(data),data,text,format).state;
      incoming=migrateLegacy(old,data);
      // Keep legacy imported decisions as pending provenance, never auto-verify them.
      for(const [id,d]of Object.entries(old.legacy||{})){
        const label=parseLabel(d.human_decision??d.suitability_label??d.label);
        if(label!==null)incoming.legacy_rows[id]={label,reason:d.reviewer_reason||d.reason||'',raw:d,source:'V2 import unverified'};
      }
    }
    return merge(current,incoming,data);
  }
  return {SCHEMA,VERSION,COLUMNS,fresh,row,clone,valid,excluded,propose,evaluateAll,correct,
    markViewed,markAllViewed,confirmSample,confirmRemainingAI,confirmationStats,syncPreconfirmedState,
    note,exclude,restore,effective,summary,snapshot,validate,migrateLegacy,merge,exportCSV,importProgress};
});
