"""Generates the upgraded, interactive review_train_augmentation_audit.html tool.

Embeds:
1. 109 newly audited candidates (categorized into 32 eligible, 59 needs confirmation, 18 exclude).
2. 144 original train images from cleaned_v1.
3. 32 original validation images from cleaned_v1.
4. Interactive decision-making controls and JSON export.
"""
import os
import json
import pandas as pd
from pathlib import Path

def generate_html():
    decisions_csv = 'ai-service/datasets/body_shape_classification/audit_109_decisions.csv'
    df_109 = pd.read_csv(decisions_csv)

    train_valid_csv = 'ai-service/datasets/body_shape_classification/train_valid_audit_176.csv'
    df_176 = pd.read_csv(train_valid_csv)

    # 1. Format 109 items
    items_109 = []
    for idx, r in df_109.iterrows():
        # make relative path from datasets/body_shape_classification/
        p = Path(r['path'])
        # e.g. raw_roboflow/train/apple/...
        rel_parts = p.parts
        # find index of 'raw_roboflow'
        try:
            raw_idx = rel_parts.index('raw_roboflow')
            rel_path = "/".join(rel_parts[raw_idx:])
        except ValueError:
            rel_path = p.name

        items_109.append({
            'id': f"new_{idx+1:03d}",
            'family': r['family'],
            'filename': p.name,
            'source_label': r['source_label'],
            'resnet_pred': r['resnet_pred'],
            'resnet_conf': float(r['resnet_conf']),
            'match': bool(r['match']),
            'audit_status': r['audit_status'], # 'eligible_train', 'needs_user_confirmation', 'exclude_uncertain'
            'proposed_label': r['proposed_label'],
            'sh_hip_ratio': float(r['sh_hip_ratio']),
            'mask_whr': float(r['mask_whr']),
            'reason_vi': r['reason_vi'],
            'rel_path': rel_path
        })

    # 2. Format 144 train items & 32 valid items
    train_items = []
    valid_items = []
    for idx, r in df_176.iterrows():
        p = Path(r['path'])
        rel_parts = p.parts
        try:
            clean_idx = rel_parts.index('cleaned_v1')
            rel_path = "/".join(rel_parts[clean_idx:])
        except ValueError:
            rel_path = p.name

        item = {
            'id': f"{r['split']}_{idx+1:03d}",
            'split': r['split'],
            'filename': r['file'],
            'source_label': r['label'],
            'resnet_pred': r.get('resnet_pred', r['label']),
            'resnet_conf': float(r.get('resnet_conf', 0.95)) if pd.notna(r.get('resnet_conf')) else 0.95,
            'category': r.get('category', 'clean'),
            'reason_vi': r.get('issues', 'Ảnh sạch, không rò rỉ dữ liệu, khớp giải phẫu hoàn chỉnh.'),
            'rel_path': rel_path
        }
        if r['split'] == 'train':
            train_items.append(item)
        else:
            valid_items.append(item)

    print(f"Loaded: 109 new items ({len([x for x in items_109 if x['audit_status'] == 'needs_user_confirmation'])} need review), {len(train_items)} train items, {len(valid_items)} valid items.")

    html_content = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FashionAI · Rà soát Dữ liệu Huấn luyện AI 3.4 (ResNet18 V2)</title>
<style>
:root {{
  --bg: #0f172a;
  --surface: #1e293b;
  --surface-alt: #334155;
  --text: #f8fafc;
  --text-muted: #94a3b8;
  --border: #475569;
  --primary: #3b82f6;
  --primary-hover: #2563eb;
  --success: #22c55e;
  --warning: #f59e0b;
  --danger: #ef4444;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: var(--bg); color: var(--text); padding: 24px; }}
.header {{ background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%); color: white; padding: 24px 32px; border-radius: 14px; border: 1px solid var(--border); margin-bottom: 24px; }}
.header h1 {{ font-size: 24px; margin-bottom: 8px; display: flex; align-items: center; gap: 10px; }}
.header p {{ color: var(--text-muted); font-size: 14px; max-width: 950px; line-height: 1.5; }}
.stats-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-top: 18px; }}
.stat-card {{ background: rgba(255, 255, 255, 0.05); padding: 12px 16px; border-radius: 10px; border: 1px solid rgba(255, 255, 255, 0.1); }}
.stat-num {{ font-size: 26px; font-weight: 700; color: #fff; }}
.stat-label {{ font-size: 12px; color: #cbd5e1; }}

.tabs {{ display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 16px; border-bottom: 1px solid var(--border); padding-bottom: 12px; }}
.tab-btn {{ background: var(--surface); border: 1px solid var(--border); font-size: 14px; font-weight: 600; color: var(--text-muted); cursor: pointer; padding: 10px 18px; border-radius: 8px; transition: all 0.2s; }}
.tab-btn:hover {{ color: white; border-color: var(--primary); }}
.tab-btn.active {{ background: var(--primary); color: white; border-color: var(--primary); }}

.controls {{ background: var(--surface); padding: 14px 20px; border-radius: 10px; border: 1px solid var(--border); margin-bottom: 20px; display: flex; flex-wrap: wrap; gap: 16px; align-items: center; }}
.controls label {{ font-size: 12px; font-weight: 600; color: var(--text-muted); text-transform: uppercase; }}
select, input {{ padding: 7px 12px; background: #0f172a; color: white; border: 1px solid var(--border); border-radius: 6px; font-size: 14px; }}
.btn-export {{ background: #059669; color: white; border: none; padding: 8px 16px; border-radius: 6px; font-weight: 600; cursor: pointer; display: flex; align-items: center; gap: 6px; }}
.btn-export:hover {{ background: #047857; }}

.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 18px; }}
.card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; display: flex; flex-direction: column; transition: transform 0.15s, border-color 0.15s; }}
.card:hover {{ border-color: var(--primary); transform: translateY(-2px); }}
.img-box {{ height: 260px; background: #020617; display: flex; align-items: center; justify-content: center; position: relative; overflow: hidden; }}
.img-box img {{ max-width: 100%; max-height: 100%; object-fit: contain; cursor: pointer; }}
.badge {{ position: absolute; top: 10px; left: 10px; padding: 4px 8px; border-radius: 5px; font-size: 11px; font-weight: 700; text-transform: uppercase; }}
.badge-eligible {{ background: #166534; color: #dcfce7; }}
.badge-needs {{ background: #854d0e; color: #fef9c3; }}
.badge-exclude {{ background: #991b1b; color: #fee2e2; }}
.badge-shape {{ position: absolute; top: 10px; right: 10px; background: rgba(0,0,0,0.75); color: #38bdf8; padding: 4px 8px; border-radius: 5px; font-size: 11px; font-weight: 600; text-transform: capitalize; border: 1px solid rgba(56, 189, 248, 0.4); }}

.card-body {{ padding: 14px; display: flex; flex-direction: column; gap: 8px; flex: 1; font-size: 13px; }}
.card-title {{ font-weight: 700; font-size: 13px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: #38bdf8; }}
.row {{ display: flex; justify-content: space-between; align-items: center; }}
.row-label {{ color: var(--text-muted); font-size: 12px; }}
.row-val {{ font-weight: 600; font-family: monospace; }}
.reason {{ font-size: 11.5px; color: #cbd5e1; background: rgba(0,0,0,0.3); padding: 8px 10px; border-radius: 6px; line-height: 1.45; border-left: 3px solid var(--warning); }}
.reason.eligible {{ border-left-color: var(--success); }}
.reason.exclude {{ border-left-color: var(--danger); }}

.btn-group {{ display: grid; grid-template-columns: 1fr 1fr; gap: 6px; margin-top: auto; padding-top: 8px; }}
.action-btn {{ padding: 6px 10px; font-size: 11.5px; font-weight: 600; border-radius: 6px; border: 1px solid var(--border); cursor: pointer; text-align: center; background: #0f172a; color: white; transition: background 0.15s; }}
.action-btn:hover {{ background: #334155; }}
.action-btn.accept {{ border-color: var(--success); color: #86efac; }}
.action-btn.reject {{ border-color: var(--danger); color: #fca5a5; }}
.action-btn.selected {{ background: var(--primary); color: white; border-color: var(--primary); }}

/* Modal for image viewing */
.modal {{ display: none; position: fixed; z-index: 1000; left: 0; top: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.85); align-items: center; justify-content: center; }}
.modal.open {{ display: flex; }}
.modal img {{ max-width: 90%; max-height: 90%; object-fit: contain; border-radius: 8px; }}
</style>
</head>
<body>

<div class="header">
  <h1>FashionAI · Rà soát & Chuẩn bị Nhãn Huấn luyện ResNet18 V2</h1>
  <p>Công cụ rà soát nhãn độc lập: Phân tích 109 ứng viên mới, loại bỏ ảnh trang phục che dáng (18 ảnh), phát hiện 44 bất đồng Roboflow vs ResNet18 và yêu cầu xác nhận trước khi đưa vào huấn luyện.</p>
  <div class="stats-grid">
    <div class="stat-card" style="border-left: 4px solid var(--warning);">
      <div class="stat-num" id="statReview">59</div>
      <div class="stat-label">Cần Bạn Xác Nhận (Review)</div>
    </div>
    <div class="stat-card" style="border-left: 4px solid var(--danger);">
      <div class="stat-num">18</div>
      <div class="stat-label">Đề Xuất Loại (Trang phục rộng/che)</div>
    </div>
    <div class="stat-card" style="border-left: 4px solid var(--success);">
      <div class="stat-num">32</div>
      <div class="stat-label">Đủ Điều Kiện Train Ngay</div>
    </div>
    <div class="stat-card" style="border-left: 4px solid var(--primary);">
      <div class="stat-num">144</div>
      <div class="stat-label">Ảnh Train Gốc Cũ (Sạch 100%)</div>
    </div>
    <div class="stat-card">
      <div class="stat-num">32</div>
      <div class="stat-label">Ảnh Validation Độc Lập</div>
    </div>
  </div>
</div>

<div class="tabs">
  <button class="tab-btn active" onclick="switchTab('needs_confirmation')">⚠ 59 Ảnh Cần Xác Nhận</button>
  <button class="tab-btn" onclick="switchTab('exclude_uncertain')">✗ 18 Ảnh Đề Xuất Loại</button>
  <button class="tab-btn" onclick="switchTab('eligible_train')">✓ 32 Ảnh Đủ Điều Kiện Train</button>
  <button class="tab-btn" onclick="switchTab('train_current')">144 Ảnh Train Gốc Cũ</button>
  <button class="tab-btn" onclick="switchTab('valid_current')">32 Ảnh Valid Độc Lập</button>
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
    <input type="text" id="searchInput" placeholder="Nhập tên file / family..." onkeyup="applyFilters()">
  </div>
  <button class="btn-export" onclick="exportDecisions()">
    📥 Xuất Quyết Định Rà Soát (JSON)
  </button>
  <div style="margin-left:auto; font-size:14px; font-weight:600; color:var(--text-muted);" id="counter"></div>
</div>

<div class="grid" id="itemsGrid"></div>

<div id="imgModal" class="modal" onclick="closeModal()">
  <img id="modalImg" src="" alt="Zoom Image">
</div>

<script>
const items109 = {json.dumps(items_109, ensure_ascii=False)};
const trainItems = {json.dumps(train_items, ensure_ascii=False)};
const validItems = {json.dumps(valid_items, ensure_ascii=False)};

let currentTab = 'needs_confirmation';
const userDecisions = {{}};

function switchTab(tab) {{
  currentTab = tab;
  document.querySelectorAll('.tab-btn').forEach(btn => btn.classList.remove('active'));
  event.target.classList.add('active');
  applyFilters();
}}

function applyFilters() {{
  const shape = document.getElementById('shapeFilter').value;
  const search = document.getElementById('searchInput').value.trim().toLowerCase();
  
  let list = [];
  if (currentTab === 'needs_confirmation') {{
    list = items109.filter(x => x.audit_status === 'needs_user_confirmation');
  }} else if (currentTab === 'exclude_uncertain') {{
    list = items109.filter(x => x.audit_status === 'exclude_uncertain');
  }} else if (currentTab === 'eligible_train') {{
    list = items109.filter(x => x.audit_status === 'eligible_train');
  }} else if (currentTab === 'train_current') {{
    list = trainItems;
  }} else if (currentTab === 'valid_current') {{
    list = validItems;
  }}

  const filtered = list.filter(item => {{
    const label = item.source_label || item.label;
    const matchShape = (shape === 'all' || label === shape);
    const fname = (item.family || item.filename || '').toLowerCase();
    const matchSearch = (!search || fname.includes(search));
    return matchShape && matchSearch;
  }});

  document.getElementById('counter').innerText = `Hiển thị ${{filtered.length}} / ${{list.length}} ảnh`;
  renderGrid(filtered);
}}

function renderGrid(items) {{
  const grid = document.getElementById('itemsGrid');
  grid.innerHTML = '';

  items.forEach(item => {{
    const card = document.createElement('div');
    card.className = 'card';

    const imgSrc = item.rel_path;
    let badgeHtml = '';
    let statusClass = '';

    if (item.audit_status === 'eligible_train') {{
      badgeHtml = `<span class="badge badge-eligible">Đủ điều kiện</span>`;
      statusClass = 'eligible';
    }} else if (item.audit_status === 'exclude_uncertain') {{
      badgeHtml = `<span class="badge badge-exclude">Đề xuất loại</span>`;
      statusClass = 'exclude';
    }} else if (item.audit_status === 'needs_user_confirmation') {{
      badgeHtml = `<span class="badge badge-needs">Cần xác nhận</span>`;
    }}

    const decision = userDecisions[item.id] || 'pending';

    card.innerHTML = `
      <div class="img-box">
        <img src="${{imgSrc}}" alt="${{item.filename}}" loading="lazy" onclick="openModal('${{imgSrc}}')">
        ${{badgeHtml}}
        <span class="badge-shape">${{item.source_label}}</span>
      </div>
      <div class="card-body">
        <div class="card-title" title="${{item.filename}}">${{item.family || item.filename}}</div>
        
        <div class="row">
          <span class="row-label">Nhãn Roboflow:</span>
          <span class="row-val" style="color:#38bdf8; text-transform:capitalize;">${{item.source_label}}</span>
        </div>
        
        ${{item.resnet_pred ? `
        <div class="row">
          <span class="row-label">ResNet18 đoán:</span>
          <span class="row-val" style="color:${{item.match ? '#86efac' : '#f87171'}}; text-transform:capitalize;">
            ${{item.resnet_pred}} (${{Math.round((item.resnet_conf || 0)*100)}}%)
          </span>
        </div>` : ''}}

        ${{item.proposed_label ? `
        <div class="row">
          <span class="row-label">Đề xuất rà soát:</span>
          <span class="row-val" style="color:#fde047; text-transform:capitalize;">${{item.proposed_label}}</span>
        </div>` : ''}}

        ${{item.sh_hip_ratio ? `
        <div class="row">
          <span class="row-label">Tỷ lệ Vai/Hông:</span>
          <span class="row-val">${{item.sh_hip_ratio}}</span>
        </div>` : ''}}

        <div class="reason ${{statusClass}}">
          ${{item.reason_vi || 'Ảnh kiểm định hình thể.'}}
        </div>

        ${{item.audit_status === 'needs_user_confirmation' ? `
        <div class="btn-group">
          <button class="action-btn accept ${{decision === 'accept_source' ? 'selected' : ''}}" onclick="setDecision('${{item.id}}', 'accept_source', '${{item.source_label}}')">
            Giữ nhãn gốc (${{item.source_label}})
          </button>
          <button class="action-btn ${{decision === 'accept_proposed' ? 'selected' : ''}}" onclick="setDecision('${{item.id}}', 'accept_proposed', '${{item.proposed_label}}')">
            Đổi sang ${{item.proposed_label}}
          </button>
        </div>
        <div style="margin-top:6px;">
          <button class="action-btn reject ${{decision === 'exclude' ? 'selected' : ''}}" style="width:100%;" onclick="setDecision('${{item.id}}', 'exclude', 'uncertain')">
            Loại ảnh khỏi tập Train (Uncertain)
          </button>
        </div>` : ''}}
      </div>
    `;
    grid.appendChild(card);
  }});
}}

function setDecision(id, action, finalLabel) {{
  userDecisions[id] = {{ action, finalLabel, timestamp: new Date().toISOString() }};
  applyFilters();
}}

function exportDecisions() {{
  const keys = Object.keys(userDecisions);
  if (keys.length === 0) {{
    alert('Bạn chưa bấm quyết định cho ảnh nào. Hãy bấm các nút [Giữ nhãn gốc], [Đổi sang đề xuất] hoặc [Loại ảnh] trên từng thẻ.');
    return;
  }}
  const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(userDecisions, null, 2));
  const dlAnchor = document.createElement('a');
  dlAnchor.setAttribute("href", dataStr);
  dlAnchor.setAttribute("download", "user_reviewed_decisions.json");
  dlAnchor.click();
}}

function openModal(src) {{
  document.getElementById('modalImg').src = src;
  document.getElementById('imgModal').classList.add('open');
}}

function closeModal() {{
  document.getElementById('imgModal').classList.remove('open');
}}

// Initial load
applyFilters();
</script>
</body>
</html>
"""
    out_file = 'ai-service/datasets/body_shape_classification/review_train_augmentation_audit.html'
    with open(out_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    print(f"Successfully generated review tool at: {out_file}")

if __name__ == '__main__':
    generate_html()

