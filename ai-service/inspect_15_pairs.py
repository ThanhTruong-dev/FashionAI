import json
from pathlib import Path

ROOT = Path("ai-service")
d = json.load(open(ROOT / "models/body_shape_baseline/test40_audit_details.json"))
suspicious = [r for r in d['records'] if r['max_sim_train'] > 0.85]

print(f"Total suspicious pairs: {len(suspicious)}")
for idx, r in enumerate(suspicious):
    print(f"{idx+1:02d} | Test: {r['family']} ({r['source_label']}) | Train: {r['nearest_train_file']} | Sim: {r['max_sim_train']:.4f}")

