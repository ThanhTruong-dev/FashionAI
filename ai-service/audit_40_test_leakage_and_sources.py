"""Deep Audit of the 40 New Test Images:
1. Leakage & Model/Source Independence check vs Train (201 clean orig) and Valid (32).
   Computes feature embedding cosine similarity to detect same models, photoshoots, or backgrounds.
2. Evaluates ResNet18 V1 and V2 on all 40 images.
3. Generates the interactive HTML tool review_40_new_test.html for human label verification.
"""
import glob
import json
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from pathlib import Path
import numpy as np
from PIL import Image
import torch
import torch.nn as nn
from torchvision.models import resnet18
import torchvision.transforms as transforms

ROOT = Path("ai-service").resolve()
TEST_DIR = ROOT / "datasets/body_shape_classification/new_unseen_test_set"
TRAIN_DIR = ROOT / "datasets/body_shape_classification/enriched_v2/train_original"
VALID_DIR = ROOT / "datasets/body_shape_classification/cleaned_v1/valid"

MODEL_V1_PATH = ROOT / "models/body_shape_baseline/resnet18_v1/best.pt"
MODEL_V2_PATH = ROOT / "models/body_shape_baseline/resnet18_v2/best.pt"

CLASSES = ["apple", "pear", "hourglass", "rectangle", "inverted_triangle"]
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}


class Letterbox:
    def __init__(self, size=224, fill=(124, 116, 104)):
        self.size = size
        self.fill = tuple(fill)

    def __call__(self, img):
        w, h = img.size
        scale = self.size / max(w, h)
        new_w, new_h = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
        resized = img.resize((new_w, new_h), Image.Resampling.BILINEAR)
        canvas = Image.new("RGB", (self.size, self.size), self.fill)
        canvas.paste(resized, ((self.size - new_w) // 2, (self.size - new_h) // 2))
        return canvas


def load_model(checkpoint_path):
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    model = resnet18(weights=None)
    model.fc = nn.Linear(model.fc.in_features, len(CLASSES))
    model.load_state_dict(checkpoint["model_state_dict"], strict=True)
    model.eval()
    return model


def get_feature_extractor():
    # Pretrained ResNet18 backbone without FC for feature embeddings
    model = resnet18(weights=None)
    weights_path = ROOT / "weights/resnet18-f37072fd.pth"
    if weights_path.exists():
        state = torch.load(weights_path, map_location="cpu", weights_only=False)
        model.load_state_dict(state, strict=False)
    model.fc = nn.Identity()
    model.eval()
    return model


def extract_embeddings(model, file_paths, transform):
    embeddings = []
    with torch.no_grad():
        for p in file_paths:
            try:
                with Image.open(p) as img:
                    img = img.convert("RGB")
                    tensor = transform(img).unsqueeze(0)
                    emb = model(tensor)[0].numpy()
                    norm = np.linalg.norm(emb)
                    if norm > 0:
                        emb = emb / norm
                    embeddings.append(emb)
            except Exception:
                embeddings.append(np.zeros(512))
    return np.array(embeddings)


def main():
    print("=" * 80)
    print("FashionAI AI 3.4 · KIỂM ĐỊNH TẬP TEST MỚI (40 ẢNH UNSEEN)")
    print("=" * 80)

    transform = transforms.Compose([
        Letterbox(224, (124, 116, 104)),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
    ])

    manifest_file = TEST_DIR / "manifest.json"
    with open(manifest_file, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    test_items = manifest["items"]
    print(f"Tổng số ảnh test mới: {len(test_items)}")

    # 1. Feature Extraction & Similarity Audit
    print("\n1. Trích xuất đặc trưng để kiểm tra rò rỉ người mẫu / bối cảnh với Train/Valid...")
    feature_model = get_feature_extractor()

    test_paths = [str(TEST_DIR / item["shape"] / item["filename"]) for item in test_items]
    test_embs = extract_embeddings(feature_model, test_paths, transform)

    # Collect train and valid paths
    train_paths = []
    for c in CLASSES:
        train_paths.extend([str(p) for p in (TRAIN_DIR / c).glob("*.*")])
    valid_paths = []
    for c in CLASSES:
        valid_paths.extend([str(p) for p in (VALID_DIR / c).glob("*.*")])

    print(f"  - Tập Train gốc sạch: {len(train_paths)} ảnh")
    print(f"  - Tập Valid độc lập: {len(valid_paths)} ảnh")

    train_embs = extract_embeddings(feature_model, train_paths, transform)
    valid_embs = extract_embeddings(feature_model, valid_paths, transform)

    # Compute maximum similarity for each test image
    max_sim_train = np.max(test_embs @ train_embs.T, axis=1)
    max_sim_valid = np.max(test_embs @ valid_embs.T, axis=1)

    # 2. Run Inference for V1 and V2
    print("\n2. Chạy suy luận ResNet18 V1 và V2 trên 40 ảnh...")
    model_v1 = load_model(MODEL_V1_PATH)
    model_v2 = load_model(MODEL_V2_PATH)

    softmax = nn.Softmax(dim=1)

    audit_records = []
    v1_correct_count = 0
    v2_correct_count = 0
    both_wrong_count = 0

    for idx, item in enumerate(test_items):
        img_path = str(TEST_DIR / item["shape"] / item["filename"])
        rel_path = f"new_unseen_test_set/{item['shape']}/{item['filename']}"
        true_label = item["shape"]
        true_idx = CLASS_TO_IDX[true_label]

        with Image.open(img_path) as img:
            img = img.convert("RGB")
            tensor = transform(img).unsqueeze(0)

            with torch.no_grad():
                out_v1 = softmax(model_v1(tensor))[0]
                pred_v1_idx = int(out_v1.argmax().item())
                conf_v1 = float(out_v1[pred_v1_idx].item())
                pred_v1_label = CLASSES[pred_v1_idx]

                out_v2 = softmax(model_v2(tensor))[0]
                pred_v2_idx = int(out_v2.argmax().item())
                conf_v2 = float(out_v2[pred_v2_idx].item())
                pred_v2_label = CLASSES[pred_v2_idx]

        v1_ok = (pred_v1_idx == true_idx)
        v2_ok = (pred_v2_idx == true_idx)

        if v1_ok:
            v1_correct_count += 1
        if v2_ok:
            v2_correct_count += 1
        if not v1_ok and not v2_ok:
            both_wrong_count += 1

        rec = {
            "id": f"test40_{idx+1:02d}",
            "family": item["family"],
            "filename": item["filename"],
            "rel_path": rel_path,
            "source_label": true_label,
            "v1_pred": pred_v1_label,
            "v1_conf": round(conf_v1, 4),
            "v1_correct": v1_ok,
            "v2_pred": pred_v2_label,
            "v2_conf": round(conf_v2, 4),
            "v2_correct": v2_ok,
            "both_wrong": (not v1_ok and not v2_ok),
            "max_sim_train": round(float(max_sim_train[idx]), 4),
            "max_sim_valid": round(float(max_sim_valid[idx]), 4),
            "nearest_train_idx": int(np.argmax(test_embs[idx] @ train_embs.T)),
            "nearest_train_file": Path(train_paths[int(np.argmax(test_embs[idx] @ train_embs.T))]).name
        }
        audit_records.append(rec)

    print(f"  V1 Đúng: {v1_correct_count}/40 ({v1_correct_count/40*100:.1f}%)")
    print(f"  V2 Đúng: {v2_correct_count}/40 ({v2_correct_count/40*100:.1f}%)")
    print(f"  Cả V1 và V2 đều sai: {both_wrong_count}/40 ({both_wrong_count/40*100:.1f}%)")

    # Check high similarity (possible leakage / duplicate model)
    suspicious = [r for r in audit_records if r["max_sim_train"] > 0.85]
    print(f"\nSố ảnh có độ tương đồng embedding cao (> 0.85) với ảnh train: {len(suspicious)}")
    for s in suspicious:
        print(f"  - {s['family']} (sim {s['max_sim_train']}) gần với {s['nearest_train_file']}")

    # 3. Generate HTML Review Tool for the 40 test images
    print("\n3. Tạo công cụ HTML review độc lập cho 40 ảnh test mới...")
    html_out = ROOT / "datasets/body_shape_classification/review_40_new_test.html"

    html_content = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>FashionAI · Thẩm Định 40 Ảnh Test Mới (ResNet18 V1 vs V2)</title>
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

.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 18px; }}
.card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; display: flex; flex-direction: column; transition: transform 0.15s, border-color 0.15s; }}
.card:hover {{ border-color: var(--primary); transform: translateY(-2px); }}
.card.both-wrong {{ border-left: 4px solid var(--danger); }}
.card.v1-ok {{ border-left: 4px solid var(--success); }}

.img-box {{ height: 270px; background: #020617; display: flex; align-items: center; justify-content: center; position: relative; overflow: hidden; }}
.img-box img {{ max-width: 100%; max-height: 100%; object-fit: contain; cursor: pointer; }}
.badge {{ position: absolute; top: 10px; left: 10px; padding: 4px 8px; border-radius: 5px; font-size: 11px; font-weight: 700; text-transform: uppercase; }}
.badge-err {{ background: #991b1b; color: #fee2e2; }}
.badge-ok {{ background: #166534; color: #dcfce7; }}
.badge-shape {{ position: absolute; top: 10px; right: 10px; background: rgba(0,0,0,0.75); color: #38bdf8; padding: 4px 8px; border-radius: 5px; font-size: 11px; font-weight: 600; text-transform: capitalize; border: 1px solid rgba(56, 189, 248, 0.4); }}

.card-body {{ padding: 14px; display: flex; flex-direction: column; gap: 8px; flex: 1; font-size: 13px; }}
.card-title {{ font-weight: 700; font-size: 13px; color: #38bdf8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.row {{ display: flex; justify-content: space-between; align-items: center; }}
.row-label {{ color: var(--text-muted); font-size: 12px; }}
.row-val {{ font-weight: 600; font-family: monospace; }}

.user-action-box {{ margin-top: auto; padding-top: 10px; border-top: 1px solid var(--surface-alt); display: flex; flex-direction: column; gap: 6px; }}
.action-btn {{ padding: 6px 10px; font-size: 11.5px; font-weight: 600; border-radius: 6px; border: 1px solid var(--border); cursor: pointer; background: #0f172a; color: white; transition: background 0.15s; }}
.action-btn:hover {{ background: #334155; }}
.action-btn.selected {{ background: var(--primary); border-color: var(--primary); }}
.action-btn.uncertain-btn.selected {{ background: var(--danger); border-color: var(--danger); }}

.modal {{ display: none; position: fixed; z-index: 1000; left: 0; top: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.85); align-items: center; justify-content: center; }}
.modal.open {{ display: flex; }}
.modal img {{ max-width: 90%; max-height: 90%; object-fit: contain; border-radius: 8px; }}
</style>
</head>
<body>

<div class="header">
  <h1>FashionAI · Thẩm Định 40 Ảnh Test Mới (ResNet18 V1 vs V2)</h1>
  <p>Công cụ rà soát nhãn test độc lập: Xem ảnh thực tế, nhãn gốc Roboflow, dự đoán của V1 và V2. Người dùng tự tay xác nhận nhãn thật hoặc gắn nhãn không rõ (uncertain); tuyệt đối không tự sửa nhãn theo AI.</p>
  <div class="stats-grid">
    <div class="stat-card" style="border-left: 4px solid var(--primary);">
      <div class="stat-num">40</div>
      <div class="stat-label">Tổng số ảnh test mới</div>
    </div>
    <div class="stat-card" style="border-left: 4px solid var(--success);">
      <div class="stat-num">{v1_correct_count} / 40 ({v1_correct_count/40*100:.1f}%)</div>
      <div class="stat-label">ResNet18 V1 Đoán Đúng</div>
    </div>
    <div class="stat-card" style="border-left: 4px solid var(--warning);">
      <div class="stat-num">{v2_correct_count} / 40 ({v2_correct_count/40*100:.1f}%)</div>
      <div class="stat-label">ResNet18 V2 Đoán Đúng</div>
    </div>
    <div class="stat-card" style="border-left: 4px solid var(--danger);">
      <div class="stat-num">{both_wrong_count}</div>
      <div class="stat-label">Cả V1 & V2 Cùng Đoán Sai</div>
    </div>
  </div>
</div>

<div class="tabs">
  <button class="tab-btn active" data-tab="all" onclick="switchTab('all', this)">Tất cả 40 Ảnh Test</button>
  <button class="tab-btn" data-tab="both_wrong" onclick="switchTab('both_wrong', this)">⚠ Cả 2 Model Đều Sai ({both_wrong_count} ảnh)</button>
  <button class="tab-btn" data-tab="v2_wrong" onclick="switchTab('v2_wrong', this)">V2 Sai ({40 - v2_correct_count} ảnh)</button>
  <button class="tab-btn" data-tab="v1_wrong" onclick="switchTab('v1_wrong', this)">V1 Sai ({40 - v1_correct_count} ảnh)</button>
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
  <button class="btn-export" onclick="exportDecisions()">
    📥 Xuất File Quyết Định Thẩm Định (JSON)
  </button>
  <div style="margin-left:auto; font-size:14px; font-weight:600; color:var(--text-muted);" id="counter"></div>
</div>

<div class="grid" id="itemsGrid"></div>

<div id="imgModal" class="modal" onclick="closeModal()">
  <img id="modalImg" src="" alt="Zoom Image">
</div>

<script>
const items = {json.dumps(audit_records, ensure_ascii=False)};
let currentTab = 'all';
const userDecisions = {{}};

// Load from localStorage if present
try {{
  const saved = localStorage.getItem('fashionai_test40_decisions');
  if (saved) Object.assign(userDecisions, JSON.parse(saved));
}} catch(e) {{}}

function switchTab(tab, btn) {{
  currentTab = tab;
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  if (btn) btn.classList.add('active');
  applyFilters();
}}

function applyFilters() {{
  const shape = document.getElementById('shapeFilter').value;
  
  let list = items;
  if (currentTab === 'both_wrong') {{
    list = items.filter(x => x.both_wrong);
  }} else if (currentTab === 'v2_wrong') {{
    list = items.filter(x => !x.v2_correct);
  }} else if (currentTab === 'v1_wrong') {{
    list = items.filter(x => !x.v1_correct);
  }}

  const filtered = list.filter(item => {{
    return (shape === 'all' || item.source_label === shape);
  }});

  document.getElementById('counter').innerText = `Hiển thị ${{filtered.length}} / ${{list.length}} ảnh`;
  renderGrid(filtered);
}}

function renderGrid(dataList) {{
  const grid = document.getElementById('itemsGrid');
  grid.innerHTML = '';

  dataList.forEach(item => {{
    const card = document.createElement('div');
    card.className = `card ${{item.both_wrong ? 'both-wrong' : (item.v1_correct ? 'v1-ok' : '')}}`;

    const decision = userDecisions[item.id] || {{ action: 'pending', label: item.source_label }};

    card.innerHTML = `
      <div class="img-box">
        <img src="${{item.rel_path}}" alt="${{item.filename}}" loading="lazy" onclick="openModal('${{item.rel_path}}')">
        ${{item.both_wrong ? '<span class="badge badge-err">Cả 2 đều sai</span>' : (item.v2_correct ? '<span class="badge badge-ok">V2 Đúng</span>' : '<span class="badge badge-err">V2 Sai</span>')}}
        <span class="badge-shape">${{item.source_label}}</span>
      </div>
      <div class="card-body">
        <div class="card-title" title="${{item.filename}}">${{item.family}}</div>
        
        <div class="row">
          <span class="row-label">Nhãn Roboflow:</span>
          <span class="row-val" style="color:#38bdf8; text-transform:capitalize;">${{item.source_label}}</span>
        </div>
        
        <div class="row">
          <span class="row-label">ResNet18 V1 đoán:</span>
          <span class="row-val" style="color:${{item.v1_correct ? '#86efac' : '#f87171'}}; text-transform:capitalize;">
            ${{item.v1_pred}} (${{Math.round(item.v1_conf*100)}}%)
          </span>
        </div>

        <div class="row">
          <span class="row-label">ResNet18 V2 đoán:</span>
          <span class="row-val" style="color:${{item.v2_correct ? '#86efac' : '#f87171'}}; text-transform:capitalize;">
            ${{item.v2_pred}} (${{Math.round(item.v2_conf*100)}}%)
          </span>
        </div>

        <div class="row" style="font-size:11px; color:#94a3b8; border-top:1px dashed #334155; padding-top:4px;">
          <span>Sim tối đa với Train:</span>
          <span>${{item.max_sim_train}}</span>
        </div>

        <div class="user-action-box">
          <div style="font-size:11.5px; font-weight:600; color:#cbd5e1;">Đánh giá của bạn:</div>
          <div style="display:grid; grid-template-columns: 1fr 1fr; gap:6px;">
            <button class="action-btn ${{decision.action === 'confirm_correct' ? 'selected' : ''}}" onclick="setDecision('${{item.id}}', 'confirm_correct', '${{item.source_label}}')">
              ✓ Nhãn gốc ĐÚNG
            </button>
            <button class="action-btn uncertain-btn ${{decision.action === 'mark_uncertain' ? 'selected' : ''}}" onclick="setDecision('${{item.id}}', 'mark_uncertain', 'uncertain')">
              ✗ Khó nhìn / Che dáng
            </button>
          </div>
          <div style="margin-top:4px; display:flex; gap:6px; align-items:center;">
            <label style="font-size:11px;">Sửa sang:</label>
            <select style="padding:3px 6px; font-size:12px; flex:1;" onchange="setDecision('${{item.id}}', 'correct_to', this.value)">
              <option value="">-- Chọn dáng nếu sai --</option>
              <option value="apple" ${{decision.label === 'apple' && decision.action === 'correct_to' ? 'selected' : ''}}>Apple</option>
              <option value="pear" ${{decision.label === 'pear' && decision.action === 'correct_to' ? 'selected' : ''}}>Pear</option>
              <option value="hourglass" ${{decision.label === 'hourglass' && decision.action === 'correct_to' ? 'selected' : ''}}>Hourglass</option>
              <option value="rectangle" ${{decision.label === 'rectangle' && decision.action === 'correct_to' ? 'selected' : ''}}>Rectangle</option>
              <option value="inverted_triangle" ${{decision.label === 'inverted_triangle' && decision.action === 'correct_to' ? 'selected' : ''}}>Inverted Triangle</option>
            </select>
          </div>
        </div>
      </div>
    `;
    grid.appendChild(card);
  }});
}}

function setDecision(id, action, label) {{
  userDecisions[id] = {{ action, label, timestamp: new Date().toISOString() }};
  try {{
    localStorage.setItem('fashionai_test40_decisions', JSON.stringify(userDecisions));
  }} catch(e) {{}}
  applyFilters();
}}

function exportDecisions() {{
  const fullExport = {{
    metadata: {{
      tool: 'FashionAI 40 Test Images Human Verification',
      exported_at: new Date().toISOString(),
      total_items: items.length,
      decisions_count: Object.keys(userDecisions).length
    }},
    decisions: userDecisions
  }};
  const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(fullExport, null, 2));
  const dlAnchor = document.createElement('a');
  dlAnchor.setAttribute("href", dataStr);
  dlAnchor.setAttribute("download", "test40_human_verified_labels.json");
  dlAnchor.click();
}}

function openModal(src) {{
  document.getElementById('modalImg').src = src;
  document.getElementById('imgModal').classList.add('open');
}}

function closeModal() {{
  document.getElementById('imgModal').classList.remove('open');
}}

applyFilters();
</script>
</body>
</html>
"""
    with open(html_out, "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"\n[OK] Đã tạo thành công công cụ HTML review tại: {html_out}")

    # 4. Save audit results to JSON
    report_json = ROOT / "models/body_shape_baseline/test40_audit_details.json"
    with open(report_json, "w", encoding="utf-8") as f:
        json.dump({
            "total": len(audit_records),
            "v1_accuracy": round(v1_correct_count / 40, 4),
            "v2_accuracy": round(v2_correct_count / 40, 4),
            "both_wrong_count": both_wrong_count,
            "suspicious_high_similarity_count": len(suspicious),
            "records": audit_records
        }, f, indent=2)
    print(f"Chi tiết kiểm định JSON đã lưu tại: {report_json}")

if __name__ == "__main__":
    main()
