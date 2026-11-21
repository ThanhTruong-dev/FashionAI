"""Offline human review form. Exported decisions do not silently promote images."""
import json
from .prepare import digest, read


def write_review_page(root):
    manifest = read(root / 'manifest.json')
    data = json.dumps({'dataset_version': root.name, 'manifest_sha256': digest(root / 'manifest.json'),
                       'items': manifest['items']}, ensure_ascii=False).replace('</', '<\\/')
    html = '''<!doctype html><html lang="vi"><meta charset="utf-8">
<title>Duyệt Body Shape P0 V3</title><style>
body{font:15px system-ui;margin:24px;background:#f5f6f8;color:#172033}h1{font-size:25px}
.notice{padding:16px;background:#fff1d6;border-left:5px solid #a45d00;line-height:1.6}
.toolbar{display:flex;gap:12px;flex-wrap:wrap;margin:20px 0;position:sticky;top:0;background:#f5f6f8;padding:12px 0}
input,select,textarea,button{padding:8px;border:1px solid #aab3c2;border-radius:5px;max-width:100%}
button{cursor:pointer;background:#183e83;color:white}#cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px}
article{background:white;padding:16px;border-radius:10px}img{width:100%;height:260px;object-fit:contain;background:#eee}
label{display:block;margin-top:10px}small{display:block;overflow-wrap:anywhere}textarea{width:94%}
</style><h1>Danh sách chờ duyệt Body Shape</h1>
<div class="notice">Ảnh dưới đây là <b>tham khảo đã bị Stretch</b>, không phải ảnh đã phục hồi tỷ lệ.
Chọn nhãn chỉ tạo quyết định review; không chạy train. Cần ảnh gốc, provenance, hash và nhóm nguồn/người
trước khi phát hành dữ liệu. Không suy nhãn đúng chỉ vì model đồng ý. Bộ test tham khảo này đã được xem, chưa là test độc lập.</div>
<div class="toolbar"><input id="search" placeholder="Tìm ID, family, group">
<select id="filter"><option value="all">Tất cả</option><option value="pending">Chưa duyệt</option><option value="conflict">Nhóm nhãn mâu thuẫn</option></select>
<button id="prev">Trang trước</button><button id="next">Trang sau</button><button id="export">Xuất quyết định JSON</button>
<label>Nạp lại JSON <input id="import" type="file" accept=".json"></label><span id="status"></span></div><div id="cards"></div>
<script>const DATA=__DATA__;let page=0;let decisions={};
const storageKey='FashionAI-review-'+DATA.manifest_sha256;
try{decisions=JSON.parse(localStorage.getItem(storageKey)||'{}')}catch(e){}
function save(){localStorage.setItem(storageKey,JSON.stringify(decisions))}
function field(parent,title,type,value,change){const label=document.createElement('label');label.textContent=title;
const el=document.createElement(type);el.value=value||'';el.addEventListener('change',()=>change(el.value));label.append(el);parent.append(label);return el}
function selected(){const term=document.getElementById('search').value.toLowerCase();const filter=document.getElementById('filter').value;
return DATA.items.filter(i=>(i.id+' '+i.family+' '+i.group_id).toLowerCase().includes(term)&&
(filter!=='pending'||!decisions[i.id]||decisions[i.id].decision==='pending')&&(filter!=='conflict'||i.group_reference_labels.length>1))}
function render(){const rows=selected();page=Math.min(page,Math.max(0,Math.ceil(rows.length/20)-1));const host=document.getElementById('cards');host.replaceChildren();
for(const item of rows.slice(page*20,(page+1)*20)){const card=document.createElement('article');const heading=document.createElement('h3');heading.textContent=item.id+' / '+item.family;card.append(heading);
const image=document.createElement('img');image.src=item.reference_image;image.alt=item.family;image.loading='lazy';card.append(image);
const detail=document.createElement('small');detail.textContent='Nhóm: '+item.group_id+' | kế hoạch: '+item.candidate_split+' | nhãn nguồn: '+item.reference_label+' | nhãn trong nhóm: '+item.group_reference_labels.join(', ');card.append(detail);
let d=decisions[item.id]||{id:item.id,reference_sha256:item.source_sha256,...item.review_fields};
const update=(k,v)=>{d[k]=v;decisions[item.id]=d;save()};
const decision=field(card,'Quyết định','select',null,v=>update('decision',v));
for(const [v,t]of [['pending','Chờ duyệt'],['approve_reference','Nhãn tham khảo đã duyệt'],['uncertain','Chưa chắc nhãn'],['reject','Loại khỏi phiên bản mới'],['needs_original','Cần ảnh gốc']]){const o=document.createElement('option');o.value=v;o.textContent=t;decision.append(o)}decision.value=d.decision;
const label=field(card,'Nhãn bạn duyệt','select',null,v=>update('approved_label',v||null));for(const v of ['',...__CLASSES__]){const o=document.createElement('option');o.value=v;o.textContent=v||'Chưa xác định';label.append(o)}label.value=d.approved_label||'';
for(const [key,title]of [['reviewer','Người duyệt'],['source_subject_group','Nhóm nguồn/người (ID giả danh)'],['original_image_path','Đường dẫn ảnh gốc trước Stretch'],['original_sha256','SHA-256 ảnh gốc'],['original_provenance','Bằng chứng nguồn ảnh gốc']])field(card,title,'input',d[key],v=>update(key,v));
field(card,'Ghi chú về nhãn, che khuất, ảnh ghép','textarea',d.notes,v=>update('notes',v));
const check=document.createElement('label');const box=document.createElement('input');box.type='checkbox';box.checked=!!d.geometry_verified;box.onchange=()=>update('geometry_verified',box.checked);check.append(box,document.createTextNode(' Tôi đã kiểm chứng ảnh gốc giữ đúng tỷ lệ'));card.append(check);host.append(card)}
document.getElementById('status').textContent=`${rows.length} mục; trang ${page+1}; ${Object.keys(decisions).length} mục có dữ liệu review`;}
for(const id of ['search','filter'])document.getElementById(id).oninput=()=>{page=0;render()};
document.getElementById('prev').onclick=()=>{page=Math.max(0,page-1);render()};document.getElementById('next').onclick=()=>{page++;render()};
document.getElementById('export').onclick=()=>{const result={dataset_version:DATA.dataset_version,manifest_sha256:DATA.manifest_sha256,decisions:DATA.items.map(i=>decisions[i.id]||{id:i.id,reference_sha256:i.source_sha256,...i.review_fields})};
const a=document.createElement('a');const url=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:'application/json'}));a.href=url;a.download='body_shape_review_decisions.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
document.getElementById('import').onchange=async e=>{try{const d=JSON.parse(await e.target.files[0].text());if(d.manifest_sha256!==DATA.manifest_sha256)throw Error('Manifest không khớp');
const known=new Map(DATA.items.map(i=>[i.id,i]));for(const r of d.decisions){if(!known.has(r.id)||known.get(r.id).source_sha256!==r.reference_sha256)throw Error('ID/hash không khớp')}
decisions=Object.fromEntries(d.decisions.map(r=>[r.id,r]));save();render()}catch(error){alert(error.message)}};render();</script></html>'''
    html = html.replace('__DATA__', data).replace('__CLASSES__', json.dumps(manifest['classes']))
    with (root / 'review.html').open('x', encoding='utf-8') as stream:
        stream.write(html)
