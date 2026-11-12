import csv
import json
from pathlib import Path

ROOT = Path("ai-service").resolve()

# 1. Load train_valid_audit_176.csv
tv_csv = ROOT / "datasets/body_shape_classification/train_valid_audit_176.csv"
tv_items = []
with open(tv_csv, encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        tv_items.append(row)

# 2. Load unused_raw_candidates_audit.csv
unused_csv = ROOT / "datasets/body_shape_classification/unused_raw_candidates_audit.csv"
unused_items = []
with open(unused_csv, encoding="utf-8-sig") as f:
    for row in csv.DictReader(f):
        unused_items.append(row)

html_content = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FashionAI · Rà soát Dữ liệu Huấn luyện & Bổ sung AI 3.4</title>
<style>
:root {{
  --bg: #f8fafc;
  --surface: #ffffff;
  --text: #0f172a;
  --text-muted: #64748b;
  --border: #e2e8f0;
  --primary: #2563eb;
  --primary-hover: #1d4ed8;
  --success: #16a34a;
  --warning: #d97706;
  --danger: #dc2626;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: var(--bg); color: var(--text); padding: 24px; }}
.header {{ background: #1e293b; color: white; padding: 24px 32px; border-radius: 12px; margin-bottom: 24px; }}
.header h1 {{ font-size: 24px; margin-bottom: 8px; display: flex; align-items: center; gap: 10px; }}
.header p {{ color: #94a3b8; font-size: 14px; max-width: 900px; }}
.stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; margin-top: 16px; }}
.stat-card {{ background: rgba(255, 255, 255, 0.08); padding: 12px 16px; border-radius: 8px; border: 1px solid rgba(255, 255, 255, 0.1); }}
.stat-num {{ font-size: 24px; font-weight: 700; color: #fff; }}
.stat-label {{ font-size: 12px; color: #cbd5e1; }}

.tabs {{ display: flex; gap: 12px; margin-bottom: 16px; border-bottom: 2px solid var(--border); padding-bottom: 8px; }}
.tab-btn {{ background: none; border: none; font-size: 15px; font-weight: 600; color: var(--text-muted); cursor: pointer; padding: 8px 16px; border-radius: 6px; }}
.tab-btn.active {{ background: var(--primary); color: white; }}

.controls {{ background: var(--surface); padding: 14px 20px; border-radius: 10px; border: 1px solid var(--border); margin-bottom: 20px; display: flex; flex-wrap: wrap; gap: 16px; align-items: center; }}
.controls label {{ font-size: 12px; font-weight: 600; color: var(--text-muted); text-transform: uppercase; }}
select, input {{ padding: 6px 12px; border: 1px solid var(--border); border-radius: 6px; font-size: 14px; }}

.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 16px; }}
.card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 10px; overflow: hidden; display: flex; flex-direction: column; }}
.img-box {{ height: 240px; background: #0f172a; display: flex; align-items: center; justify-content: center; position: relative; }}
.img-box img {{ max-width: 100%; max-height: 100%; object-fit: contain; }}
.badge {{ position: absolute; top: 8px; left: 8px; padding: 4px 8px; border-radius: 4px; font-size: 11px; font-weight: 700; text-transform: uppercase; }}
.badge-clean {{ background: #dcfce7; color: #15803d; }}
.badge-sus {{ background: #fef3c7; color: #b45309; }}
.badge-rej {{ background: #fee2e2; color: #b91c1c; }}
.badge-cat {{ position: absolute; top: 8px; right: 8px; background: rgba(0,0,0,0.7); color: white; padding: 3px 6px; border-radius: 4px; font-size: 11px; }}

.card-body {{ padding: 12px; display: flex; flex-direction: column; gap: 6px; flex: 1; font-size: 13px; }}
.card-title {{ font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.row {{ display: flex; justify-content: space-between; }}
.row-label {{ color: var(--text-muted); }}
.row-val {{ font-weight: 600; }}
.reason {{ font-size: 11px; color: #475569; background: #f1f5f9; padding: 4px 6px; border-radius: 4px; }}
</style>
</head>
<body>

<div class="header">
  <h1>FashionAI · Rà soát Dữ liệu Huấn luyện & Đề xuất Bổ sung</h1>
  <p>Công cụ rà soát nhãn và kiểm định chất lượng dữ liệu huấn luyện AI 3.4. Tuyệt đối không tự sửa nhãn theo AI khi chưa có bằng chứng số đo.</p>
  <div class="stats-grid">
    <div class="stat-card">
      <div class="stat-num">144</div>
      <div class="stat-label">Ảnh Train Gốc Hiện Tại</div>
    </div>
    <div class="stat-card">
      <div class="stat-num">32</div>
      <div class="stat-label">Ảnh Validation Độc Lập</div>
    </div>
    <div class="stat-card">
      <div class="stat-num">109</div>
      <div class="stat-label">Ảnh Gốc Mới Hợp Lệ (Clean)</div>
    </div>
    <div class="stat-card">
      <div class="stat-num">253</div>
      <div class="stat-label">Tổng Train Sau Bổ Sung</div>
    </div>
    <div class="stat-card">
      <div class="stat-num">0%</div>
      <div class="stat-label">Rò rỉ dữ liệu (Leakage)</div>
    </div>
  </div>
</div>

<div class="tabs">
  <button class="tab-btn active" onclick="switchTab('new_clean')">109 Ứng Viên Mới Hợp Lệ (Bổ Sung)</button>
  <button class="tab-btn" onclick="switchTab('train_current')">144 Ảnh Train Hiện Tại</button>
  <button class="tab-btn" onclick="switchTab('valid_current')">32 Ảnh Valid Hiện Tại</button>
  <button class="tab-btn" onclick="switchTab('rejected_candidates')">55 Ứng Viên Bị Loại</button>
</div>

<div class="controls">
  <div>
    <label>Lọc Dáng Người: </label>
    <select id="shapeFilter" onchange="applyFilters()">
      <option value="all">Tất cả các dáng (All)</option>
      <option value="apple">Apple</option>
      <option value="pear">Pear</option>
      <option value="hourglass">Hourglass</option>
      <option value="rectangle">Rectangle</option>
      <option value="inverted_triangle">Inverted Triangle</option>
    </select>
  </div>
  <div>
    <label>Tìm kiếm Tên File: </label>
    <input type="text" id="searchInput" placeholder="Nhập tên file..." onkeyup="applyFilters()">
  </div>
  <div style="margin-left:auto; font-size:14px; font-weight:600; color:var(--text-muted);" id="counter"></div>
</div>

<div class="grid" id="itemsGrid"></div>

<script>
const tvItems = {json.dumps(tv_items, ensure_ascii=False)};
const unusedItems = {json.dumps(unused_items, ensure_ascii=False)};

let currentTab = 'new_clean';

function switchTab(tab) {{
  currentTab = tab;
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  event.target.classList.add('active');
  applyFilters();
}}

function getFilteredData() {{
  let list = [];
  if (currentTab === 'train_current') {{
    list = tvItems.filter(i => i.split === 'train');
  }} else if (currentTab === 'valid_current') {{
    list = tvItems.filter(i => i.split === 'valid');
  }} else if (currentTab === 'new_clean') {{
    list = unusedItems.filter(i => i.status === 'accepted_clean_candidate');
  }} else if (currentTab === 'rejected_candidates') {{
    list = unusedItems.filter(i => i.status !== 'accepted_clean_candidate');
  }}
  return list;
}}

function applyFilters() {{
  const shape = document.getElementById('shapeFilter').value;
  const search = document.getElementById('searchInput').value.toLowerCase();
  const rawList = getFilteredData();

  const filtered = rawList.filter(item => {{
    const label = (item.ground_truth || item.label || '').toLowerCase();
    const fname = (item.filename || item.file || item.family || '').toLowerCase();
    if (shape !== 'all' && label !== shape) return false;
    if (search && !fname.includes(search)) return false;
    return true;
  }});

  document.getElementById('counter').innerText = `Hiển thị ${{filtered.length}} / ${{rawList.length}} mục`;

  const grid = document.getElementById('itemsGrid');
  grid.innerHTML = '';

  filtered.forEach(item => {{
    const card = document.createElement('div');
    card.className = 'card';

    const fname = item.filename || item.file || item.family;
    const label = item.ground_truth || item.label;
    const status = item.category || item.status;
    const path = item.absolute_path || item.path;
    const reason = item.issues || item.reason || 'none';

    let badgeClass = 'badge-clean';
    let badgeText = 'HỢP LỆ';
    if (status.includes('rejected') || status === 'invalid_geometry') {{
      badgeClass = 'badge-rej'; badgeText = 'LOẠI BỎ';
    }} else if (status === 'suspicious_label' || status === 'obscured_clothing') {{
      badgeClass = 'badge-sus'; badgeText = 'NGHI NGỜ';
    }}

    // Local file path relative
    const imgSrc = path.replace(/\\\\/g, '/');

    card.innerHTML = `
      <div class="img-box">
        <span class="badge ${{badgeClass}}">${{badgeText}}</span>
        <span class="badge-cat">${{label.toUpperCase()}}</span>
        <img src="file:///${{imgSrc}}" alt="${{fname}}" loading="lazy" onerror="this.src=''; this.alt='Không hiển thị được preview';"/>
      </div>
      <div class="card-body">
        <div class="card-title" title="${{fname}}">${{fname}}</div>
        <div class="row">
          <span class="row-label">Nhãn nguồn:</span>
          <span class="row-val">${{label}}</span>
        </div>
        ${{item.resnet_pred ? `
        <div class="row">
          <span class="row-label">ResNet18:</span>
          <span class="row-val">${{item.resnet_pred}} (${{item.resnet_conf}})</span>
        </div>` : ''}}
        <div class="reason">Lý do: ${{reason}}</div>
      </div>
    `;
    grid.appendChild(card);
  }});
}}

window.onload = () => applyFilters();
</script>

</body>
</html>
"""

out_html = ROOT / "datasets/body_shape_classification/review_train_augmentation_audit.html"
out_html.write_text(html_content, encoding="utf-8")
print(f"Interactive review tool generated at: {out_html}")

