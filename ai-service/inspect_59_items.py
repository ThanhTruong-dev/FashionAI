import pandas as pd
import sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

df = pd.read_csv('ai-service/datasets/body_shape_classification/audit_109_decisions.csv')
needs = df[df['audit_status'] == 'needs_user_confirmation']

shapes = ['hourglass', 'pear', 'rectangle', 'apple', 'inverted_triangle']

print(f"Tổng số ảnh cần xác nhận: {len(needs)}")
for s in shapes:
    sub = needs[needs['source_label'] == s]
    print(f"\n=======================================================")
    print(f"--- {s.upper()} ({len(sub)} ảnh) ---")
    print(f"=======================================================")
    for idx, r in sub.iterrows():
        match_str = "ĐỒNG THUẬN" if r['match'] else "BẤT ĐỒNG"
        print(f"ID {idx+1:03d} | {r['family']:22s} | ResNet: {r['resnet_pred']:18s} ({r['resnet_conf']:.2f}) | {match_str:10s} | Sh/Hip: {r['sh_hip_ratio']:.2f} | WHR: {r['mask_whr']:.2f}")
        print(f"   Lý do: {r['reason_vi']}")

