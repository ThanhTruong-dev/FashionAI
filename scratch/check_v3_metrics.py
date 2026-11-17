import json

with open("ai-service/models/body_shape_ensemble_v3/evaluation_report_v3.json", "r") as f:
    d = json.load(f)

h2h = d.get("head_to_head_comparisons", {})
for split, models in h2h.items():
    print(f"=== Split: {split} ===")
    for mname, mdata in models.items():
        if mname in ["resnet18_v1_uncropped", "resnet18_v1_person_crop", "body_shape_ensemble_v3", "v3_vision_balanced_soft_stack"]:
            acc = mdata.get("accuracy", 0)
            bal = mdata.get("balanced_accuracy", 0)
            f1 = mdata.get("macro_f1", 0)
            ece = mdata.get("ece_10bin", 0)
            print(f"  {mname:30s}: Acc={acc:.4f}, BalAcc={bal:.4f}, MacroF1={f1:.4f}, ECE={ece:.4f}")
