(function(){
  'use strict';
  const B=BatchReview,L=ReviewCore,$=id=>document.getElementById(id);
  const data=JSON.parse($('reviewPayload').textContent);
  const QA=new URLSearchParams(location.search).get('qa')==='1';
  const key='fashionai_recommendation_review_v3_'+data.dataset_id+(QA?'_batch_qa':'');
  const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const names={0:'0 · Ít phù hợp',1:'1 · Trung bình',2:'2 · Phù hợp',uncertain:'Uncertain',null:'Chưa đánh giá'};
  const shapes={apple:'Apple · Quả táo',pear:'Pear · Quả lê',hourglass:'Hourglass · Đồng hồ cát',rectangle:'Rectangle · Chữ nhật',inverted_triangle:'Inverted Triangle · Tam giác ngược'};
  let state=B.fresh(data),page=0,blocked=false,busy=false,exportType='',excludeArticle=null;
  const perPage=12;
  function say(s){$('message').textContent=s;}
  function storageError(e){blocked=true;$('storageWarning').hidden=false;$('storageWarning').textContent='Không thể tự lưu vào trình duyệt. Tiến độ còn trong phiên này; hãy xuất JSON ngay. Bản lưu cũ không bị ghi đè. '+e.message;}
  try{
    const raw=localStorage.getItem(key);
    if(raw){
      const old=JSON.parse(raw);
      if(old.format_version===B.VERSION){B.validate(old,data);state=old;}
      else{
        state=B.migrateLegacy(old,data);
        const backupKey=key+'_backup_before_batch';
        if(!localStorage.getItem(backupKey))localStorage.setItem(backupKey,raw);
      }
    }
    if(!QA&&data.preconfirmed_state&&typeof B.syncPreconfirmedState==='function'){
      const preSyncBackupKey=key+'_backup_before_confirm_sync_20261110';
      if(raw&&!localStorage.getItem(preSyncBackupKey))localStorage.setItem(preSyncBackupKey,raw);
      const syncRes=B.syncPreconfirmedState(state,data);
      state=syncRes.state;
    }
  }catch(e){storageError(e);}
  function persist(){if(!blocked)try{localStorage.setItem(key,JSON.stringify(state));}catch(e){storageError(e);}}
  function action(fn){try{fn();persist();render();}catch(e){say(e.message);}}
  function filtered(){
    const search=$('search').value.toLocaleLowerCase(),shape=$('shape').value,status=$('filter').value;
    return data.items.filter(r=>{
      const e=B.effective(state,data,r.pair_id);
      return (!search||[r.pair_id,r.article_id,r.product_name].join(' ').toLocaleLowerCase().includes(search))&&
        (!shape||r.body_shape===shape)&&
        (status==='all'||(status==='pending'&&!state.ai[r.pair_id]&&!e.excluded)||
        (status==='ai'&&!!state.ai[r.pair_id]&&!e.excluded)||
        (status==='corrected'&&!!state.corrections[r.pair_id]&&!e.excluded)||
        (status==='verified'&&e.human_verified&&!e.excluded)||
        (status==='uncertain'&&e.final_label==='uncertain')||(status==='excluded'&&e.excluded));
    });
  }
  function renderStats(){
    const s=B.summary(state,data),cs=B.confirmationStats(state,data);
    $('stats').innerHTML=[['Tổng số mẫu',s.total],['AI đã đánh giá',s.ai_evaluated],['Chưa đánh giá',s.pending],
      ['Tôi đã sửa',s.corrected],['Đã xem',`${cs.viewed_count}/${cs.total_active}`],['Đã xác nhận',cs.human_verified_count],
      ['Uncertain',s.uncertain],['Sản phẩm đã loại',s.excluded_articles]].map(([t,n])=>`<div class="stat"><span>${t}</span><b>${n}</b></div>`).join('');
    $('undoExclude').disabled=!s.excluded_articles;
    const confirmBtn=$('confirmRemainingAI');
    if(confirmBtn){
      confirmBtn.disabled=!cs.can_confirm_remaining;
      if(cs.total_active>0&&cs.human_verified_count===cs.total_active){
        confirmBtn.textContent=`✅ Đã xác nhận đủ ${cs.human_verified_count}/${cs.total_active} nhãn`;
        confirmBtn.title=`Toàn bộ ${cs.total_active} mẫu hợp lệ đã được người dùng xác nhận human_verified`;
      }else{
        confirmBtn.textContent='✅ Xác nhận các nhãn AI còn lại';
        confirmBtn.title=cs.can_confirm_remaining
          ?`Xác nhận ${cs.unconfirmed_ai_count} nhãn còn lại thành human_verified`
          :`Cần chạy AI và xem đủ ${cs.total_active} mẫu trước khi xác nhận hàng loạt (hiện đã xem ${cs.viewed_count}/${cs.total_active})`;
      }
    }
    $('migrationNote').hidden=!s.legacy_retained;
    $('migrationNote').textContent=`Giữ nguyên ${s.legacy_retained} quyết định từ V3/V2 cũ. Chúng không bị ghi đè khi chạy AI; chọn lại nhãn trên thẻ nếu muốn sửa. Lịch sử gốc được lưu trong JSON.`;
    $('conflictsPanel').hidden=!s.conflicts;
    $('conflictsText').textContent=s.conflicts?JSON.stringify(state.conflicts,null,2):'';
  }
  function render(){
    const rows=filtered(),pages=Math.max(1,Math.ceil(rows.length/perPage));page=Math.min(page,pages-1);
    const visible=rows.slice(page*perPage,(page+1)*perPage);
    if(Object.keys(state.ai).length===data.items.length&&visible.length){
      if(B.markViewed(state,data,visible.map(r=>r.pair_id))>0)persist();
    }
    renderStats();
    const cs=B.confirmationStats(state,data);
    $('count').textContent=`${rows.length} / 395 mẫu · Đã xem ${cs.viewed_count}/${cs.total_active} · Đã xác nhận ${cs.human_verified_count} · ${B.summary(state,data).excluded_pairs} mẫu đã loại`;
    $('pageInfo').textContent=`${page+1} / ${pages}`;$('prevPage').disabled=page===0;$('nextPage').disabled=page>=pages-1;
    $('cards').innerHTML=visible.map(r=>{
      const a=state.ai[r.pair_id],e=B.effective(state,data,r.pair_id),im=data.articles[r.article_id],c=state.corrections[r.pair_id];
      const source=e.label_source==='human_verified'?'human_verified · Đã xác nhận chủ động':e.label_source==='ai_suggested'?'ai_suggested · Nhãn yếu':e.label_source==='human_corrected_after_ai'?'human_corrected_after_ai':e.label_source==='pending'?'Chưa có nhãn':'Nhãn cũ được giữ · chưa xác minh';
      const label=e.excluded?e.retained_label_before_exclusion:e.final_label;
      return `<article class="card ${e.excluded?'excluded':''}" data-sample="${esc(r.pair_id)}"><div class="photo">${im.image_data?`<img data-photo="${esc(r.article_id)}" loading="lazy" src="${im.image_data}" alt="${esc(r.product_name)} — ảnh đầy đủ">`:'<span class="no-photo">Thiếu ảnh · có thể loại sản phẩm</span>'}</div>
        <div class="photo-actions"><button data-action="full" data-id="${esc(r.article_id)}" ${!im.image_data?'disabled':''}>Xem ảnh gốc</button><small>${im.width||'—'} × ${im.height||'—'} px</small><button class="remove" data-action="${e.excluded?'restore':'exclude'}" data-id="${esc(r.article_id)}">${e.excluded?'Hoàn tác loại':'Loại ảnh'}</button></div>
        <div class="card-body"><div class="pair-id">${esc(r.pair_id)}</div><h3>${esc(r.product_name)}</h3><span class="tag">${esc(shapes[r.body_shape])}</span><span class="tag">${esc(r.product_type)}</span><span class="tag">${esc(r.colour)}</span>
        ${e.excluded?`<div class="excluded-box">Đã loại toàn bộ ${data.all_pairs.filter(x=>x.article_id===r.article_id).length} mẫu cùng article_id ${esc(r.article_id)} · ${esc(state.exclusions[r.article_id].reason_code)}. Nhãn cũ vẫn được giữ để hoàn tác.</div>`:''}
        <div class="ai-section">${a?`<strong>AI đề xuất: ${names[a.label]}</strong><p>${esc(a.reason)}</p><small>Rule từ mô tả · chưa kiểm tra ảnh · không có confidence hiệu chuẩn</small>`:'<strong>Chưa có đánh giá AI</strong><p>Bấm nút đánh giá tất cả ở đầu trang để chạy rule thực tế cho 395 mẫu.</p>'}</div>
        <div class="label-heading">${e.excluded?'Nhãn được giữ trước khi loại':'Nhãn cuối cùng · chọn để sửa, tự lưu ngay'}</div><div class="choices">${[0,1,2,'uncertain'].map(v=>`<button class="choice ${label===v?'selected':''}" data-action="label" data-id="${esc(r.pair_id)}" data-label="${v}" ${!a||e.excluded?'disabled':''}>${names[v]}</button>`).join('')}</div>
        <button class="confirm-one ${e.human_verified?'confirmed':''}" type="button" data-action="confirm" data-id="${esc(r.pair_id)}" ${!a||e.excluded||![0,1,2].includes(label)?'disabled':''}>${e.human_verified?'✓ Đã xác nhận (human_verified)':'✓ Đồng ý / Xác nhận nhãn này'}</button>
        <div class="source-note"><span class="tag ${e.human_verified||e.label_source==='human_corrected_after_ai'?'human':'weak'}">${esc(source)}</span><br>Không phải nhãn xác minh độc lập / final-test.</div>
        <details><summary>Mô tả sản phẩm & ghi chú tùy chọn</summary><p>${esc(r.detail_desc)}</p><p>Article ID: ${esc(r.article_id)}</p><label>Lý do sửa (không bắt buộc)<textarea rows="2" data-note="${esc(r.pair_id)}" ${!c||e.excluded?'disabled':''} placeholder="Có thể để trống">${esc(c?.reason||'')}</textarea></label></details></div></article>`;
    }).join('')||'<div class="empty">Không có mẫu phù hợp bộ lọc.</div>';
  }
  $('reviewer').value=state.reviewer;
  $('reviewer').addEventListener('input',e=>{state.reviewer=e.target.value;persist();});
  for(const id of ['search','shape','filter'])$(id).addEventListener('input',()=>{page=0;render();});
  $('prevPage').addEventListener('click',()=>{page=Math.max(0,page-1);render();});
  $('nextPage').addEventListener('click',()=>{page++;render();});
  $('top').addEventListener('click',()=>window.scrollTo({top:0,behavior:'smooth'}));
  $('runAll').addEventListener('click',async()=>{
    if(busy)return;busy=true;$('runAll').disabled=true;$('batchProgress').textContent='Đang chạy rule cho toàn bộ 395 mẫu…';
    // Let the browser paint progress before the small, deterministic inference loop.
    await new Promise(resolve=>requestAnimationFrame(resolve));
    try{
      const n=B.evaluateAll(state,data,evaluateStylingInBrowser);persist();render();
      const cs=B.confirmationStats(state,data);
      $('batchProgress').textContent=`Đã đánh giá ${n} / 395 mẫu · Đã xem ${cs.viewed_count}/${cs.total_active} mẫu. Giữ nguyên ${Object.keys(state.corrections).length} nhãn bạn đã sửa. Mọi đề xuất chưa xác nhận vẫn là nhãn yếu.`;
      say('Nhãn AI và lý do đã hiện trên toàn bộ thẻ. Xem hết các trang để bật nút "Xác nhận các nhãn AI còn lại" hoặc bấm xác nhận trên từng thẻ.');
    }catch(e){say('Không chạy được rule: '+e.message);$('batchProgress').textContent='Đánh giá chưa hoàn tất; tiến độ trước đó được giữ.';}
    finally{busy=false;$('runAll').disabled=false;}
  });
  const confirmAllBtn=$('confirmRemainingAI');
  if(confirmAllBtn){
    confirmAllBtn.addEventListener('click',()=>action(()=>{
      const n=B.confirmRemainingAI(state,data);
      const cs=B.confirmationStats(state,data);
      $('batchProgress').textContent=`Đã chủ động xác nhận ${n} nhãn còn lại · Tổng ${cs.human_verified_count} mẫu human_verified.`;
      say(`Đã xác nhận hàng loạt ${n} nhãn AI còn lại thành human_verified (tổng ${cs.human_verified_count} mẫu).`);
    }));
  }
  function fullImage(aid){
    const r=data.items.find(x=>x.article_id===aid),im=data.articles[aid];
    if(!im?.image_data)throw Error('Không có ảnh để phóng to');
    $('fullImage').src=im.image_data;$('imageTitle').textContent=`${r.product_name} · ${im.width} × ${im.height} px`;
    $('imageScroll').classList.remove('native');$('zoomImage').textContent='Xem 100% pixel';$('imageDialog').showModal();
  }
  // Event delegation survives every card rerender and avoids stale per-card handlers.
  $('cards').addEventListener('click',e=>{
    const photo=e.target.closest('[data-photo]');if(photo)return action(()=>fullImage(photo.dataset.photo));
    const button=e.target.closest('button[data-action]');if(!button||button.disabled)return;
    const id=button.dataset.id;
    action(()=>{
      if(button.dataset.action==='label'){
        B.correct(state,data,id,button.dataset.label==='uncertain'?'uncertain':Number(button.dataset.label));
        say('Đã tự lưu nhãn bạn chọn · human_corrected_after_ai. Bấm "✓ Đồng ý / Xác nhận nhãn này" nếu muốn chốt human_verified.');
      }else if(button.dataset.action==='confirm'){
        B.confirmSample(state,data,id);
        say('Đã xác nhận chủ động mẫu '+id+' thành human_verified.');
      }else if(button.dataset.action==='full')fullImage(id);
      else if(button.dataset.action==='restore'){B.restore(state,data,id);say('Đã hoàn tác loại article_id '+id+'. Nhãn được phục hồi nguyên trạng.');}
      else if(button.dataset.action==='exclude'){
        excludeArticle=id;$('excludeScope').textContent=`Article ${id}: loại ${data.all_pairs.filter(x=>x.article_id===id).length} mẫu trong toàn nguồn 500 mẫu, kể cả mẫu ngoài hàng đợi 395.`;
        $('excludeDialog').showModal();
      }
    });
  });
  $('cards').addEventListener('change',e=>{if(e.target.dataset.note)action(()=>{B.note(state,data,e.target.dataset.note,e.target.value);say('Đã lưu ghi chú tùy chọn.');});});
  $('cards').addEventListener('error',e=>{
    const aid=e.target.dataset?.photo;if(!aid)return;
    state.image_failures[aid]={at:new Date().toISOString(),reason:'browser_image_decode_failed'};persist();
    say('Ảnh '+aid+' không hiển thị; hãy loại hoặc chọn Uncertain. Chạy lại AI sẽ áp dụng guard thiếu ảnh.');
  },true);
  $('excludeDialog').addEventListener('click',e=>{
    const b=e.target.closest('[data-exclude]');if(!b)return;
    action(()=>{const n=B.exclude(state,data,excludeArticle,b.dataset.exclude);$('excludeDialog').close();say(`Đã loại ${n} mẫu cùng article_id. Không xóa dữ liệu; có thể hoàn tác.`);});
  });
  $('cancelExclude').addEventListener('click',()=>$('excludeDialog').close());
  $('undoExclude').addEventListener('click',()=>action(()=>{
    const last=Object.values(state.exclusions).filter(e=>e.active).sort((a,b)=>String(b.at).localeCompare(String(a.at)))[0];
    if(last){B.restore(state,data,last.article_id);say('Đã hoàn tác loại '+last.article_id+'. Các nhãn sửa vẫn còn nguyên.');}
  }));
  $('closeImage').addEventListener('click',()=>$('imageDialog').close());
  $('zoomImage').addEventListener('click',()=>{const on=$('imageScroll').classList.toggle('native');$('zoomImage').textContent=on?'Vừa khung, không cắt':'Xem 100% pixel';});
  function exportWarning(format){
    exportType=format;const s=B.summary(state,data),cs=B.confirmationStats(state,data);
    $('exportWarning').innerHTML=`<p><strong>${s.ai_only} nhãn vẫn là AI đề xuất chưa được người xác minh.</strong></p><p>Đã xác nhận chủ động (<code>human_verified</code>): <strong>${cs.human_verified_count}</strong> mẫu · Đã xem: <strong>${cs.viewed_count}/${cs.total_active}</strong> mẫu.</p><p>${s.corrected} mẫu đã được bạn chọn lại sau khi xem AI; ${s.legacy_retained} quyết định cũ được giữ.</p><p>Tổng ${s.not_human_verified} nhãn cuối đang sử dụng chưa có xác minh của người duyệt; ${s.pending} mẫu chưa đánh giá; ${s.excluded_pairs} mẫu bị loại sẽ có final_label trống. Nhãn đủ điều kiện final-test độc lập: <strong>0</strong>.</p>`;
    $('exportDialog').showModal();
  }
  $('exportJSON').addEventListener('click',()=>exportWarning('json'));
  $('exportCSV').addEventListener('click',()=>exportWarning('csv'));
  $('cancelExport').addEventListener('click',()=>$('exportDialog').close());
  $('confirmExport').addEventListener('click',()=>action(()=>{
    const content=exportType==='json'?JSON.stringify(B.snapshot(state,data),null,2):B.exportCSV(state,data,L);
    const blob=new Blob([content],{type:exportType==='json'?'application/json;charset=utf-8':'text/csv;charset=utf-8'});
    const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;
    a.download=`fashionai_review_v3_batch${QA?'_QA':''}_${new Date().toISOString().replaceAll(':','-')}.${exportType}`;
    a.click();setTimeout(()=>URL.revokeObjectURL(url),10000);$('exportDialog').close();
    say('Đã xuất tất cả 395 dòng nhãn cuối và provenance. AI chưa sửa vẫn là nhãn yếu, không phải human_verified.');
  }));
  $('importFile').addEventListener('change',async e=>{
    const file=e.target.files[0];if(!file)return;
    try{
      const result=B.importProgress(state,data,await file.text(),file.name.toLowerCase().endsWith('.csv')?'csv':'json',L);
      state=result.state;persist();$('reviewer').value=state.reviewer;render();
      say(`Đã nhập ${result.added} quyết định; ${result.conflicts} xung đột giữ riêng, không ghi đè nhãn đang có. Nhãn AI nhập lại vẫn là nhãn yếu.`);
    }catch(error){say('Nhập không thành công, tiến độ hiện tại được giữ nguyên: '+error.message);}
    e.target.value='';
  });
  window.addEventListener('storage',e=>{
    if(e.key!==key||!e.newValue)return;
    try{const raw=JSON.parse(e.newValue),incoming=raw.format_version===B.VERSION?raw:B.migrateLegacy(raw,data);state=B.merge(state,incoming,data).state;render();say('Đã nhận tiến độ từ tab khác; xung đột được giữ riêng. Nên duyệt trong một tab.');}
    catch(error){say('Không nhập thay đổi từ tab khác: '+error.message);}
  });
  window.addEventListener('beforeunload',()=>{if(!blocked&&!QA)persist();});
  render();persist();
  const initCs=B.confirmationStats(state,data);
  if(!QA&&initCs.total_active>0&&initCs.human_verified_count===initCs.total_active){
    $('batchProgress').textContent=`Đã xác nhận đủ ${initCs.human_verified_count}/${initCs.total_active} mẫu (human_verified) · Đã xem ${initCs.viewed_count}/${initCs.total_active} mẫu · Tôi đã sửa: ${B.summary(state,data).corrected}.`;
    say('Đã đồng bộ trạng thái xác nhận thủ công cho toàn bộ 395 mẫu (human_verified = true, giữ nguyên 100% nhãn hiện tại).');
  }
  if(QA)say('CHẾ ĐỘ QA: bộ nhớ riêng, không ghi vào tiến độ duyệt của người dùng.');
  document.body.dataset.appReady='batch-v3.1';
})();
