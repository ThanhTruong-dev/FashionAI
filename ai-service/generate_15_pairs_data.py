import json
from pathlib import Path

ROOT = Path("ai-service")
DATA_DIR = ROOT / "datasets/body_shape_classification"
d = json.load(open(ROOT / "models/body_shape_baseline/test40_audit_details.json"))
records = d['records']

suspicious = [r for r in records if r['max_sim_train'] > 0.85]

# Find train path for each nearest file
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
        "similarity": r['max_sim_train'],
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

print(f"Processed {len(pairs_data)} pairs successfully.")
for p in pairs_data:
    print(f"{p['pair_id']} | Sim: {p['similarity']:.4f} | Test: {p['test']['label']} vs Train: {p['train']['label']}")

