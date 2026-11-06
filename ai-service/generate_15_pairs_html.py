"""Generates the interactive side-by-side visual comparison tool review_15_leakage_pairs.html.

Requirements satisfied:
1. Side-by-side visual display of Test image and Train image.
2. Neutral stance: does not assume similarity > 0.85 means same person.
3. 3-state classification: confirmed_same_subject, confirmed_different_subject, uncertain.
4. Auto-save to localStorage, JSON export.
"""
import json
from pathlib import Path

ROOT = Path("ai-service").resolve()
DATA_DIR = ROOT / "datasets/body_shape_classification"
HTML_OUT = DATA_DIR / "review_15_leakage_pairs.html"

d = json.load(open(ROOT / "models/body_shape_baseline/test40_audit_details.json"))
records = d['records']
suspicious = [r for r in records if r['max_sim_train'] > 0.85]

train_files = list((DATA_DIR / "enriched_v2/train_original").glob("*/*.*"))
train_map = {f.name: f for f in train_files}

pairs_data = []
for idx, r in enumerate(suspicious):
    train_fname = r['nearest_train_file']
    train_path = train_map.get(train_fname)
    if train_path:
        train_rel = f"enriched_v2/train_original/{train_path.parent.name}/{train_fname}"
        train_label = train_path.parent.name
    else:
        train_rel = ""
        train_label = "unknown"

    test_rel = r['rel_path']
    test_label = r['source_label']

    pairs_data.append({
        "pair_id": f"pair_{idx+1:02d}",
        "similarity": round(float(r['max_sim_train']), 4),
        "test": {
            "family": r['family'],
            "filename": r['filename'],
            "label": test_label,
            "v1_pred": r['v1_pred'],
            "v1_conf": r['v1_conf'],
            "v2_pred": r['v2_pred'],
            "v2_conf": r['v2_conf'],
            "rel_path": test_rel
        },
        "train": {
            "filename": train_fname,
            "label": train_label,
            "rel_path": train_rel
        }
    })

html_content = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FashionAI · So Sánh Trực Quan 15 Cặp Ảnh Nghi Trùng Người / Buổi Chụp</title>
<style>
:root {{
  --bg: #0f172a;
  --surface: #1e293b;
  --surface-alt: #334155;
  --text: #f8fafc;
  --text-muted: #94a3b8;
  --border: #475569;
  --primary: #3b82f6;
  --success: #22c55e;
  --warning: #f59e0b;
  --danger: #ef4444;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: var(--bg); color: var(--text); padding: 24px; }}
.header {{ background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%); padding: 24px 32px; border-radius: 14px; border: 1px solid var(--border); margin-bottom: 24px; }}
.header h1 {{ font-size: 24px; margin-bottom: 8px; }}
.header p {{ color: var(--text-muted); font-size: 14px; max-width: 950px; line-height: 1.5; }}
.stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-top: 18px; }}
.stat-card {{ background: rgba(255, 255, 255, 0.05); padding: 12px 16px; border-radius: 10px; border: 1px solid rgba(255, 255, 255, 0.1); }}
.stat-num {{ font-size: 24px; font-weight: 700; color: #fff; }}
.stat-label {{ font-size: 12px; color: #cbd5e1; }}

.controls {{ background: var(--surface); padding: 14px 20px; border-radius: 10px; border: 1px solid var(--border); margin-bottom: 20px; display: flex; flex-wrap: wrap; gap: 16px; align-items: center; }}
.btn-export {{ background: #059669; color: white; border: none; padding: 8px 16px; border-radius: 6px; font-weight: 600; cursor: pointer; display: flex; align-items: center; gap: 6px; }}
.btn-export:hover {{ background: #047857; }}

.pairs-container {{ display: flex; flex-direction: column; gap: 24px; }}
.pair-card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; overflow: hidden; padding: 20px; transition: border-color 0.2s; }}
.pair-card.same {{ border-color: var(--danger); box-shadow: 0 0 15px rgba(239, 68, 68, 0.15); }}
.pair-card.diff {{ border-color: var(--success); box-shadow: 0 0 15px rgba(34, 197, 94, 0.15); }}
.pair-card.unc {{ border-color: var(--warning); box-shadow: 0 0 15px rgba(245, 158, 11, 0.15); }}

.pair-header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--surface-alt); padding-bottom: 12px; margin-bottom: 16px; }}
.pair-title {{ font-size: 16px; font-weight: 700; color: #38bdf8; display: flex; align-items: center; gap: 10px; }}
.sim-badge {{ padding: 4px 10px; border-radius: 6px; font-weight: 700; font-size: 12px; }}
.sim-high {{ background: rgba(239, 68, 68, 0.2); color: #fca5a5; border: 1px solid #ef4444; }}

.comparison-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
@media (max-width: 768px) {{
  .comparison-grid {{ grid-template-columns: 1fr; }}
}}

.col-box {{ background: #0b1120; border: 1px solid var(--surface-alt); border-radius: 10px; padding: 14px; display: flex; flex-direction: column; gap: 10px; }}
.col-title {{ font-size: 13px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.5px; display: flex; justify-content: space-between; }}
.col-title.test {{ color: #38bdf8; }}
.col-title.train {{ color: #a78bfa; }}

.img-wrapper {{ height: 320px; background: #020617; display: flex; align-items: center; justify-content: center; border-radius: 8px; overflow: hidden; cursor: pointer; }}
.img-wrapper img {{ max-width: 100%; max-height: 100%; object-fit: contain; }}

.info-rows {{ display: flex; flex-direction: column; gap: 6px; font-size: 12.5px; }}
.info-row {{ display: flex; justify-content: space-between; }}
.info-label {{ color: var(--text-muted); }}
.info-val {{ font-weight: 600; font-family: monospace; }}

.decision-section {{ margin-top: 16px; padding-top: 14px; border-top: 1px solid var(--surface-alt); display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }}
.btn-choice {{ padding: 8px 14px; font-size: 12.5px; font-weight: 600; border-radius: 6px; border: 1px solid var(--border); cursor: pointer; background: #0f172a; color: white; transition: all 0.15s; }}
.btn-choice:hover {{ background: #334155; }}
.btn-choice.same.selected {{ background: #b91c1c; border-color: #ef4444; color: white; }}
.btn-choice.diff.selected {{ background: #15803d; border-color: #22c55e; color: white; }}
.btn-choice.unc.selected {{ background: #b45309; border-color: #f59e0b; color: white; }}

.notes-input {{ flex: 1; min-width: 200px; padding: 7px 12px; background: #0f172a; color: white; border: 1px solid var(--border); border-radius: 6px; font-size: 12.5px; }}

.modal {{ display: none; position: fixed; z-index: 1000; left: 0; top: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.85); align-items: center; justify-content: center; }}
.modal.open {{ display: flex; }}
.modal img {{ max-width: 90%; max-height: 90%; object-fit: contain; border-radius: 8px; }}
</style>
</head>
<body>

<div class="header">
  <h1>FashionAI · Thẩm Định 15 Cặp Ảnh Nghi Trùng Người / Buổi Chụp</h1>
  <p>So sánh trực quan cạnh nhau giữa ảnh trong tập Test mới và ảnh trong tập Train sạch có độ tương đồng đặc trưng > 0.85. <strong>Không mặc định hai ảnh cùng người chỉ vì similarity cao</strong>; người đánh giá quan sát khuôn mặt, trang phục, tóc, bối cảnh studio để phân loại khách quan.</p>
  <div class="stats-grid">
    <div class="stat-card" style="border-left: 4px solid var(--primary);">
      <div class="stat-num">15</div>
      <div class="stat-label">Tổng số cặp nghi vấn</div>
    </div>
    <div class="stat-card" style="border-left: 4px solid var(--danger);">
      <div class="stat-num" id="statSame">0</div>
      <div class="stat-label">Cùng Người / Buổi Chụp (Same Subject)</div>
    </div>
    <div class="stat-card" style="border-left: 4px solid var(--success);">
      <div class="stat-num" id="statDiff">0</div>
      <div class="stat-label">Khác Người (Different Subject)</div>
    </div>
    <div class="stat-card" style="border-left: 4px solid var(--warning);">
      <div class="stat-num" id="statUnc">0</div>
      <div class="stat-label">Chưa Rõ (Uncertain)</div>
    </div>
  </div>
</div>

<div class="controls">
  <button class="btn-export" onclick="exportDecisions()">
    📥 Xuất File Quyết Định Kiểm Định (JSON)
  </button>
  <input type="file" id="importJsonInput" accept=".json" style="display:none;" onchange="importDecisions(event)">
  <button class="btn-export" style="background:#475569;" onclick="document.getElementById('importJsonInput').click()">
    📂 Tải Lên JSON Đã Lưu
  </button>
  <div style="margin-left:auto; font-size:13px; color:var(--text-muted);" id="progressText">Đã thẩm định: 0 / 15 cặp</div>
</div>

<div class="pairs-container" id="pairsList"></div>

<div id="imgModal" class="modal" onclick="closeModal()">
  <img id="modalImg" src="" alt="Zoom Image">
</div>

<script>
const pairs = {json.dumps(pairs_data, ensure_ascii=False)};
const decisions = {{}};

// Load from localStorage if present
try {{
  const saved = localStorage.getItem('fashionai_15_pairs_decisions');
  if (saved) Object.assign(decisions, JSON.parse(saved));
}} catch(e) {{}}

function render() {{
  const container = document.getElementById('pairsList');
  container.innerHTML = '';

  let sameCount = 0;
  let diffCount = 0;
  let uncCount = 0;

  pairs.forEach(p => {{
    const d = decisions[p.pair_id] || {{ status: 'pending', notes: '' }};
    if (d.status === 'confirmed_same_subject') sameCount++;
    if (d.status === 'confirmed_different_subject') diffCount++;
    if (d.status === 'uncertain') uncCount++;

    const isCrossClass = p.test.label !== p.train.label;
    const card = document.createElement('div');
    let cardClass = 'pair-card';
    if (d.status === 'confirmed_same_subject') cardClass += ' same';
    if (d.status === 'confirmed_different_subject') cardClass += ' diff';
    if (d.status === 'uncertain') cardClass += ' unc';
    card.className = cardClass;

    card.innerHTML = `
      <div class="pair-header">
        <div class="pair-title">
          <span>${{p.pair_id.toUpperCase()}}</span>
          <span class="sim-badge sim-high">Cosine Sim: ${{p.similarity}}</span>
          ${{isCrossClass ? '<span style="background:#7f1d1d; color:#fecaca; font-size:11px; padding:3px 8px; border-radius:4px; font-weight:700;">⚠ MÂU THUẪN NHÃN GIỮA TEST VÀ TRAIN!</span>' : '<span style="background:#14532d; color:#bbf7d0; font-size:11px; padding:3px 8px; border-radius:4px;">Cùng nhãn (${{p.test.label}})</span>'}}
        </div>
      </div>

      <div class="comparison-grid">
        <!-- TEST IMAGE -->
        <div class="col-box">
          <div class="col-title test">
            <span>[TEST] ${{p.test.family}}</span>
            <span style="text-transform:capitalize;">Nhãn: ${{p.test.label}}</span>
          </div>
          <div class="img-wrapper" onclick="openModal('${{p.test.rel_path}}')">
            <img src="${{p.test.rel_path}}" alt="${{p.test.family}}" loading="lazy">
          </div>
          <div class="info-rows">
            <div class="info-row"><span class="info-label">File:</span><span class="info-val" title="${{p.test.filename}}">${{p.test.filename.substring(0, 24)}}...</span></div>
            <div class="info-row"><span class="info-label">ResNet18 V1:</span><span class="info-val" style="color:#38bdf8;">${{p.test.v1_pred}} (${{Math.round(p.test.v1_conf*100)}}%)</span></div>
            <div class="info-row"><span class="info-label">ResNet18 V2:</span><span class="info-val" style="color:#a78bfa;">${{p.test.v2_pred}} (${{Math.round(p.test.v2_conf*100)}}%)</span></div>
          </div>
        </div>

        <!-- TRAIN IMAGE -->
        <div class="col-box">
          <div class="col-title train">
            <span>[TRAIN SẠCH] ${{p.train.filename.split('.')[0]}}</span>
            <span style="text-transform:capitalize;">Nhãn: ${{p.train.label}}</span>
          </div>
          <div class="img-wrapper" onclick="openModal('${{p.train.rel_path}}')">
            <img src="${{p.train.rel_path}}" alt="${{p.train.filename}}" loading="lazy">
          </div>
          <div class="info-rows">
            <div class="info-row"><span class="info-label">File:</span><span class="info-val" title="${{p.train.filename}}">${{p.train.filename.substring(0, 24)}}...</span></div>
            <div class="info-row"><span class="info-label">Nguồn:</span><span class="info-val">enriched_v2/train_original/${{p.train.label}}</span></div>
            <div class="info-row"><span class="info-label">Trạng thái nhãn:</span><span class="info-val" style="color:#86efac;">Đã rà soát sạch</span></div>
          </div>
        </div>
      </div>

      <div class="decision-section">
        <span style="font-size:12px; font-weight:700; color:#94a3b8;">KẾT LUẬN:</span>
        <button class="btn-choice same ${{d.status === 'confirmed_same_subject' ? 'selected' : ''}}" onclick="setChoice('${{p.pair_id}}', 'confirmed_same_subject')">
          ⚠ Cùng Người / Cùng Buổi Chụp
        </button>
        <button class="btn-choice diff ${{d.status === 'confirmed_different_subject' ? 'selected' : ''}}" onclick="setChoice('${{p.pair_id}}', 'confirmed_different_subject')">
          ✓ Khác Người Mẫu
        </button>
        <button class="btn-choice unc ${{d.status === 'uncertain' ? 'selected' : ''}}" onclick="setChoice('${{p.pair_id}}', 'uncertain')">
          ? Chưa Thể Xác Định
        </button>
        <input type="text" class="notes-input" placeholder="Ghi chú thêm (khuôn mặt, góc chụp, trang phục...)" value="${{d.notes || ''}}" onchange="setNotes('${{p.pair_id}}', this.value)">
      </div>
    `;
    container.appendChild(card);
  }});

  document.getElementById('statSame').innerText = sameCount;
  document.getElementById('statDiff').innerText = diffCount;
  document.getElementById('statUnc').innerText = uncCount;
  document.getElementById('progressText').innerText = `Đã thẩm định: ${{sameCount + diffCount + uncCount}} / ${{pairs.length}} cặp`;
}}

function setChoice(pairId, status) {{
  if (!decisions[pairId]) decisions[pairId] = {{}};
  decisions[pairId].status = status;
  decisions[pairId].timestamp = new Date().toISOString();
  saveAndRender();
}}

function setNotes(pairId, notes) {{
  if (!decisions[pairId]) decisions[pairId] = {{ status: 'pending' }};
  decisions[pairId].notes = notes;
  saveAndRender();
}}

function saveAndRender() {{
  try {{
    localStorage.setItem('fashionai_15_pairs_decisions', JSON.stringify(decisions));
  }} catch(e) {{}}
  render();
}}

function exportDecisions() {{
  const exportData = {{
    metadata: {{
      tool: 'FashionAI 15 Leakage Pairs Side-by-Side Review',
      exported_at: new Date().toISOString(),
      total_pairs: pairs.length,
      reviewed_count: Object.keys(decisions).filter(k => decisions[k].status !== 'pending').length
    }},
    decisions: decisions
  }};
  const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(exportData, null, 2));
  const dlAnchor = document.createElement('a');
  dlAnchor.setAttribute("href", dataStr);
  dlAnchor.setAttribute("download", "pair_15_subject_review.json");
  dlAnchor.click();
}}

function importDecisions(evt) {{
  const file = evt.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = function(e) {{
    try {{
      const data = JSON.parse(e.target.result);
      const decs = data.decisions || data;
      Object.assign(decisions, decs);
      saveAndRender();
      alert('Đã nạp file quyết định thành công!');
    }} catch(err) {{
      alert('File JSON không hợp lệ: ' + err.message);
    }}
  }};
  reader.readAsText(file);
}}

function openModal(src) {{
  document.getElementById('modalImg').src = src;
  document.getElementById('imgModal').classList.add('open');
}}

function closeModal() {{
  document.getElementById('imgModal').classList.remove('open');
}}

render();
</script>
</body>
</html>
"""

with open(HTML_OUT, "w", encoding="utf-8") as f:
    f.write(html_content)

print(f"Tool created successfully at: {HTML_OUT}")

