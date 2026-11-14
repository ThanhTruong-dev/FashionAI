(function () {
  'use strict';
  const C = ReviewCore;
  const DATA = JSON.parse(document.getElementById('reviewPayload').textContent);
  const QA = new URLSearchParams(location.search).get('qa') === '1';
  const KEY = 'fashionai_recommendation_review_v3_'+DATA.dataset_id+(QA?'_qa':'');
  const $ = id => document.getElementById(id);
  const esc = s => String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const LABELS = {0:'0 · Ít phù hợp',1:'1 · Trung bình',2:'2 · Phù hợp',uncertain:'Uncertain · Chưa đủ cơ sở'};
  const SHAPES = {apple:'Apple · Quả táo',pear:'Pear · Quả lê',hourglass:'Hourglass · Đồng hồ cát',rectangle:'Rectangle · Chữ nhật',inverted_triangle:'Inverted Triangle · Tam giác ngược'};
  let state = C.empty(DATA), storageBroken = false, selected = DATA.items[0].pair_id;
  try {
    const raw=localStorage.getItem(KEY);
    if(raw) {const saved=JSON.parse(raw);C.validateIncoming(saved,DATA);state=saved;}
  } catch(error) {
    storageBroken=true;$('storageWarning').hidden=false;
    $('storageWarning').textContent='Không đọc được tiến độ cũ: '+error.message+'. Bản lưu cũ được giữ nguyên, không ghi đè. Hãy xuất JSON để bảo vệ tiến độ mới.';
  }
  function persist() {
    if(storageBroken) return;
    try { localStorage.setItem(KEY,JSON.stringify(state)); }
    catch(error) {storageBroken=true;$('storageWarning').hidden=false;$('storageWarning').textContent='Không tự lưu được vào trình duyệt. Tiến độ còn trong phiên này; hãy Xuất JSON ngay. '+error.message;}
  }
  function message(text) {$('message').textContent=text;}
  function act(fn) {try {fn();persist();render();} catch(error){message(error.message);}}
  $('reviewer').value=state.reviewer;
  $('mode').value=state.mode;
  if(QA) message('CHẾ ĐỘ KIỂM THỬ: bộ nhớ riêng, không dùng làm nhãn người duyệt.');
  function filtered() {
    const q=$('search').value.toLocaleLowerCase(), shape=$('shape').value, status=$('status').value;
    return DATA.items.filter(r=>{
      const d=state.decisions[r.pair_id], excluded=C.isExcluded(state,r.article_id);
      return (!shape||r.body_shape===shape) && (!q||[r.product_name,r.article_id,r.pair_id].join(' ').toLocaleLowerCase().includes(q)) &&
        (status==='all'||(status==='pending'&&!d&&!excluded)||(status==='reviewed'&&d)||
        (status==='uncertain'&&d?.label==='uncertain')||(status==='excluded'&&excluded)||
        (status==='blind'&&d?.first_blind_decision)||(status==='seen'&&C.seen(state,r.article_id)));
    });
  }
  function renderStats() {
    const s=C.summary(state,DATA);
    $('stats').innerHTML=[['Tổng số mẫu',s.total],['Đã duyệt',s.reviewed],['Chưa duyệt',s.pending],
      ['Đồng ý AI',s.agree_ai],['Sửa nhãn AI',s.corrected_ai],['Uncertain',s.uncertain],
      ['Sản phẩm bị loại',s.excluded_articles],['Đã chốt mù trước AI',s.blind_first]].map(([name,n])=>`<div class="stat"><span>${name}</span><b>${n}</b></div>`).join('');
    $('stats').title=`${s.quarantined_queue_pairs} mẫu trong hàng đợi / ${s.quarantined_all_pairs} mẫu toàn nguồn đang cách ly; ${s.imported_legacy_pending} quyết định cũ cần xác nhận; ${s.conflicts} xung đột nhập; final-test độc lập 0.`;
    $('undoLastExclusion').disabled=!Object.values(state.exclusions).some(e=>e.active);
  }
  function renderQueue(rows) {
    $('queueCount').textContent=`${rows.length} mẫu khớp bộ lọc · ${C.summary(state,DATA).quarantined_queue_pairs} mẫu cách ly`;
    $('queue').innerHTML=rows.map(r=>{
      const d=state.decisions[r.pair_id];
      const status=C.isExcluded(state,r.article_id)?'Cách ly':(d?(d.label==='uncertain'?'Uncertain':'Đã duyệt'):'Chưa duyệt');
      return `<button type="button" class="queue-item ${r.pair_id===selected?'active':''}" data-pair="${esc(r.pair_id)}" aria-current="${r.pair_id===selected}"><strong>${esc(r.product_name)}</strong><small>${esc(r.article_id)} · ${esc(SHAPES[r.body_shape])}<br>${status}</small></button>`;
    }).join('');
    $('queue').querySelectorAll('[data-pair]').forEach(button=>button.onclick=()=>{selected=button.dataset.pair;render();});
  }
  function draft(row) {
    if(!state.drafts[row.pair_id]) {
      const d=state.decisions[row.pair_id];
      state.drafts[row.pair_id]={label:d?.label??'',reason:d?.reason||'',image_checked:d?.image_checked||false};
    }
    return state.drafts[row.pair_id];
  }
  function render() {
    renderStats();
    const rows=filtered();
    if(!rows.some(r=>r.pair_id===selected) && rows.length) selected=rows[0].pair_id;
    renderQueue(rows);
    if(!rows.length) {$('detail').innerHTML='<h2>Không có mẫu phù hợp bộ lọc</h2><p>Đổi bộ lọc để tiếp tục.</p>';return;}
    const row=C.item(DATA,selected), image=DATA.articles[row.article_id], d=state.decisions[selected], dr=draft(row);
    const excluded=C.isExcluded(state,row.article_id), exposed=C.seen(state,row.article_id), suggestion=DATA.suggestions[selected];
    const fullCount=DATA.all_pairs.filter(r=>r.article_id===row.article_id).length;
    const ai = exposed ? `<div class="ai-box"><h3>AI đề xuất · Rule từ mô tả</h3><div class="suggestion">${LABELS[suggestion.label]}</div><p>${esc(suggestion.reason)}</p><p class="small">Engine: ${esc(suggestion.engine)} · Tin cậy: không có xác suất hiệu chuẩn.<br>${esc(suggestion.warning)}</p>${state.legacy[selected]?`<details><summary>Nhãn V2 nhập lại (chưa xác minh độc lập)</summary><pre>${esc(JSON.stringify(state.legacy[selected],null,2))}</pre></details>`:''}<button id="agreeAI" ${excluded?'disabled':''}>Đồng ý với AI</button></div>` :
      `<div class="ai-box blind"><h3>Đề xuất AI đang ẩn</h3><p>${state.mode==='blind'?'Hãy chốt đánh giá mù trước. Sau đó bạn có thể xem AI và sửa quyết định.':'Bấm để xem đề xuất. Toàn bộ article_id sẽ được ghi nhận đã xem AI.'}</p><button id="revealAI" ${state.mode==='blind'&&!d?'disabled':''}>${state.mode==='blind'?'Hiện AI sau đánh giá mù':'Xem AI đề xuất'}</button></div>`;
    $('detail').innerHTML=`<div class="detail-head"><div><div class="pair-code">${esc(row.pair_id)}</div><h2>${esc(row.product_name)}</h2><span class="chip">${esc(SHAPES[row.body_shape])}</span><span class="chip">${esc(row.product_type)} · ${esc(row.colour)}</span>${exposed?'<span class="chip caution">Đã xem AI / tham khảo theo article_id</span>':'<span class="chip">Chưa xem AI trong V3</span>'}</div><button id="excludeArticle" class="danger">${excluded?'Khôi phục sản phẩm':'Loại ảnh / cách ly sản phẩm'}</button></div>
      ${excluded?`<div class="blocked-banner"><strong>Đang cách ly ${fullCount} mẫu cùng article_id ${esc(row.article_id)} trong toàn bộ nguồn.</strong><br>Lý do: ${esc(state.exclusions[row.article_id].reason_code)} · ${esc(state.exclusions[row.article_id].note)}. Nhãn trước đó được giữ nguyên. <button id="undoExclude">Hoàn tác cách ly</button></div>`:''}
      <div class="review-grid"><div><div class="photo-box">${image.image_data?`<img id="productImage" src="${image.image_data}" alt="${esc(row.product_name)} — toàn bộ ảnh sản phẩm">`:'<p>Không có ảnh đọc được. Chọn Uncertain hoặc cách ly sản phẩm.</p>'}</div><div class="photo-actions"><button id="openFull" ${!image.image_data?'disabled':''}>Xem ảnh gốc đầy đủ</button><span class="small">${image.width||'—'} × ${image.height||'—'} px</span></div><div class="description"><strong>Mô tả gốc</strong><br>${esc(row.detail_desc)}<br><br>Article ID: ${esc(row.article_id)} · ${esc(row.pattern)}<br>Ảnh chứa toàn bộ file nguồn, không crop bởi giao diện. Chưa xác minh ảnh nguồn có bị cắt/mờ/sai sản phẩm hay không.</div></div>
      <div>${ai}<h3>Xác nhận của người duyệt</h3><div class="small">Chọn nhãn và ghi lý do riêng; lựa chọn chỉ được tính là đã duyệt sau khi bấm chốt.</div><div class="label-options">${[0,1,2,'uncertain'].map(v=>`<button class="label-choice ${dr.label===v?'selected':''}" data-label="${v}" ${excluded?'disabled':''}>${LABELS[v]}</button>`).join('')}</div><label>Lý do đánh giá (bắt buộc)<textarea id="humanReason" rows="4" placeholder="Nêu chi tiết quan sát trên sản phẩm và mức phù hợp với dáng người" ${excluded?'disabled':''}>${esc(dr.reason)}</textarea></label><label class="check-label"><input id="imageChecked" type="checkbox" ${dr.image_checked?'checked':''} ${excluded||image.image_status!=='decodable'?'disabled':''}>Tôi đã xem đủ ảnh đúng sản phẩm, không bị cắt/mờ đến mức không thể đánh giá.</label><div class="small">Thiếu cơ sở? Chọn Uncertain. Mô tả và rule không thay thế được ảnh hợp lệ.</div><div class="buttons"><button id="saveDecision" class="primary" ${excluded?'disabled':''}>${exposed?'Chốt / sửa nhãn của tôi':'Chốt đánh giá mù'}</button></div>
      ${d?`<div class="decision-record"><strong>Đã xác nhận: ${LABELS[d.label]}</strong><br>${esc(d.reason)}<br>${esc(d.reviewer)} · ${esc(d.at)}<br>${d.ai_seen_at_decision?'Quyết định này sau khi xem AI / tham khảo.':'Quyết định này trước khi xem AI trong V3.'}${d.first_blind_decision?`<br>Lần chốt mù đầu tiên được giữ: ${LABELS[d.first_blind_decision.label]}`:''}<br>Không tự coi là ground truth độc lập / final-test.</div>`:''}
      ${state.legacy[selected]&&!exposed?'<p class="small">Có tiến độ V2 nhập lại được giữ riêng. Chốt mù trước khi xem nhãn cũ; không tự nâng nhãn cũ thành quyết định V3.</p>':''}</div></div>
      <div class="pager"><button id="prevPair">← Mẫu trước</button><span>${rows.findIndex(r=>r.pair_id===selected)+1} / ${rows.length} · Final-test độc lập: 0</span><button id="nextPair">Mẫu tiếp →</button></div>`;
    function imageOpen() {
      $('fullImage').src=image.image_data;$('imageTitle').textContent=row.product_name+' · '+image.width+' × '+image.height+' px';
      $('imageDialog').querySelector('.image-scroll').classList.remove('native');$('zoomImage').textContent='Xem 100% pixel';$('imageDialog').showModal();
    }
    if($('productImage')) {$('productImage').onclick=imageOpen;$('productImage').onerror=()=>message('Ảnh không hiển thị. Chọn Uncertain hoặc cách ly; không suy nhãn từ mô tả.');}
    $('openFull').onclick=imageOpen;
    $('humanReason').oninput=e=>{dr.reason=e.target.value;persist();};
    $('imageChecked').onchange=e=>{dr.image_checked=e.target.checked;persist();};
    $('detail').querySelectorAll('[data-label]').forEach(b=>b.onclick=()=>{dr.label=b.dataset.label==='uncertain'?'uncertain':Number(b.dataset.label);persist();render();});
    if($('revealAI')) $('revealAI').onclick=()=>act(()=>{C.reveal(state,DATA,selected,$('reviewer').value);message('Đã ghi nhận xem AI cho toàn bộ article_id; nhãn mù đầu tiên được giữ.');});
    function save(action) {
      C.confirmDecision(state,DATA,selected,{...dr,reviewer:$('reviewer').value,action});
      message('Đã lưu xác nhận người duyệt. AI đề xuất vẫn được giữ riêng.');
    }
    $('saveDecision').onclick=()=>act(()=>save());
    if($('agreeAI')) $('agreeAI').onclick=()=>act(()=>{
      // A reason and image verification are still required; no bulk acceptance.
      dr.label=suggestion.label;save('agree_ai');
    });
    function restore() {act(()=>{C.restore(state,DATA,row.article_id,$('reviewer').value);message('Đã khôi phục toàn bộ mẫu cùng article_id; quyết định trước đó còn nguyên.');});}
    if($('undoExclude')) $('undoExclude').onclick=restore;
    $('excludeArticle').onclick=()=>{
      if(excluded) return restore();
      $('excludeScope').textContent=`Article ${row.article_id}: cách ly toàn bộ ${fullCount} mẫu ở nguồn 500 mẫu, kể cả mẫu không nằm trong hàng đợi 395. Không xóa file.`;
      $('excludeReason').value='';$('excludeNote').value='';$('excludeDialog').showModal();
    };
    function move(step) {const i=rows.findIndex(r=>r.pair_id===selected);selected=rows[(i+step+rows.length)%rows.length].pair_id;render();}
    $('prevPair').onclick=()=>move(-1);$('nextPair').onclick=()=>move(1);
  }
  $('reviewer').oninput=e=>{state.reviewer=e.target.value;persist();};
  $('mode').onchange=e=>{state.mode=e.target.value;persist();render();message('Chuyển chế độ không xóa dấu đã xem AI. Đề xuất chỉ hiện sau thao tác xem.');};
  for(const k of ['search','shape','status']) $(k).oninput=render;
  $('confirmExclude').onclick=()=>act(()=>{
    const r=C.item(DATA,selected);
    C.exclude(state,DATA,r.article_id,$('excludeReason').value,$('excludeNote').value,$('reviewer').value);
    $('excludeDialog').close();message('Đã cách ly toàn bộ article_id. Dùng Hoàn tác / Khôi phục để phục hồi.');
  });
  $('cancelExclude').onclick=()=>$('excludeDialog').close();
  $('undoLastExclusion').onclick=()=>act(()=>{
    const latest=Object.values(state.exclusions).filter(e=>e.active).sort((a,b)=>b.at.localeCompare(a.at))[0];
    if(latest) {C.restore(state,DATA,latest.article_id,$('reviewer').value);message('Đã hoàn tác loại article_id '+latest.article_id+'; nhãn trước đó được giữ nguyên.');}
  });
  $('closeImage').onclick=()=>$('imageDialog').close();
  $('zoomImage').onclick=()=>{const on=$('imageDialog').querySelector('.image-scroll').classList.toggle('native');$('zoomImage').textContent=on?'Vừa khung, không cắt ảnh':'Xem 100% pixel';};
  function download(content,type,ext) {
    const url=URL.createObjectURL(new Blob([content],{type})),a=document.createElement('a');
    a.href=url;a.download=`fashionai_recommendation_review_v3${QA?'_QA':''}_${new Date().toISOString().replaceAll(':','-')}.${ext}`;
    a.click();setTimeout(()=>URL.revokeObjectURL(url),5000);
    message('Đã xuất tiến độ. File không chỉnh sửa dataset V2 và không tạo final-test.');
  }
  $('exportJson').onclick=()=>download(JSON.stringify(C.snapshot(state,DATA),null,2),'application/json;charset=utf-8','json');
  $('exportCsv').onclick=()=>download(C.exportCSV(state,DATA),'text/csv;charset=utf-8','csv');
  $('importFile').onchange=async e=>{
    const f=e.target.files[0];if(!f)return;
    try {
      const result=C.importProgress(state,DATA,await f.text(),f.name.toLowerCase().endsWith('.csv')?'csv':'json');
      state=result.state;$('reviewer').value=state.reviewer;$('mode').value=state.mode;
      persist();render();message(`Đã nhập ${result.added} xác nhận V3, giữ riêng ${result.legacy} nhãn cũ, ${result.conflicts} xung đột được giữ cả hai bản. Không ghi đè nhãn hiện có.`);
    }catch(error){message('Không nhập được; tiến độ hiện tại giữ nguyên. '+error.message);}
    e.target.value='';
  };
  window.addEventListener('storage',e=>{
    if(e.key!==KEY||!e.newValue)return;
    try {state=C.importProgress(state,DATA,JSON.stringify({schema:C.SCHEMA,state:JSON.parse(e.newValue)}),'json').state;render();message('Đã nhận tiến độ từ tab khác; xung đột được giữ riêng. Nên duyệt trong một tab.');}
    catch(error){message('Tiến độ tab khác chưa được nhập: '+error.message);}
  });
  window.addEventListener('beforeunload',persist);
  render();
})();
