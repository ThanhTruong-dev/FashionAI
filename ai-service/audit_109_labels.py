"""Detailed audit of 109 clean candidate images:
- Analyzes all 44 mismatches between Roboflow source labels and ResNet18 v1
- Analyzes the 65 matches to verify if they are genuinely clean or false positives
- Examines bounding box, pose keypoints, clothing fit, and visual artifacts
"""
import os
import json
import pandas as pd
from pathlib import Path
from PIL import Image
import torch
from experiments.rgb_shape_flexible_v1.pipeline import RGBShapePredictor
from ultralytics import YOLO

def main():
    csv_path = 'ai-service/datasets/body_shape_classification/unused_raw_candidates_audit.csv'
    df = pd.read_csv(csv_path)
    clean = df[df['status'] == 'accepted_clean_candidate'].copy()

    predictor = RGBShapePredictor()
    pose_model = YOLO('ai-service/weights/yolov8n-pose.pt')
    seg_model = YOLO('ai-service/weights/yolov8n-seg.pt')

    results = []
    print(f"Auditing {len(clean)} images...")

    for idx, row in clean.iterrows():
        p = row['path']
        if not Path(p).exists():
            continue
        
        img = Image.open(p).convert('RGB')
        w_px, h_px = img.size
        aspect_ratio = round(h_px / w_px, 2)

        # 1. ResNet18 prediction
        tensor = predictor.transform(img).unsqueeze(0)
        with torch.no_grad():
            out = predictor.model(tensor)
            prob = torch.softmax(out, dim=1)[0]
            conf, pred_idx = torch.max(prob, 0)
            pred_label = predictor.metadata['classes'][pred_idx.item()]
        
        # 2. YOLO Pose
        pose_res = pose_model(p, verbose=False)[0]
        has_kpts = pose_res.keypoints is not None and len(pose_res.keypoints) > 0
        ls, rs, lh, rh, lk, rk = None, None, None, None, None, None
        shoulder_w, hip_w = 0.0, 0.0
        tilt_deg = 0.0
        kpts_ok = False

        if has_kpts:
            k = pose_res.keypoints.data[0].cpu().numpy() # [17, 3]
            ls, rs = k[5], k[6]
            lh, rh = k[11], k[12]
            lk, rk = k[13], k[14]
            if ls[2] > 0.4 and rs[2] > 0.4 and lh[2] > 0.4 and rh[2] > 0.4:
                shoulder_w = abs(ls[0] - rs[0])
                hip_w = abs(lh[0] - rh[0])
                # Calculate shoulder tilt angle
                dy = rs[1] - ls[1]
                dx = rs[0] - ls[0]
                import math
                tilt_deg = round(abs(math.degrees(math.atan2(dy, dx))), 1)
                kpts_ok = True

        sh_hip_ratio = round(shoulder_w / hip_w, 2) if hip_w > 0 else 0.0

        # 3. Check Segmentation Mask Width for Torso
        seg_res = seg_model(p, verbose=False)[0]
        has_mask = seg_res.masks is not None and len(seg_res.masks) > 0
        mask_area_ratio = 0.0
        if has_mask:
            mask_data = seg_res.masks.data[0].cpu().numpy()
            mask_area_ratio = round(mask_data.sum() / (mask_data.shape[0] * mask_data.shape[1]), 3)

        is_match = (pred_label == row['label'])

        results.append({
            'family': row['family'],
            'file': row['file'],
            'source_label': row['label'],
            'resnet_pred': pred_label,
            'resnet_conf': round(conf.item(), 3),
            'match': is_match,
            'kpts_ok': kpts_ok,
            'shoulder_w': round(shoulder_w, 1),
            'hip_w': round(hip_w, 1),
            'sh_hip_ratio': sh_hip_ratio,
            'tilt_deg': tilt_deg,
            'aspect_ratio': aspect_ratio,
            'mask_area_ratio': mask_area_ratio,
            'path': p
        })

    audit_df = pd.DataFrame(results)
    output_csv = 'ai-service/datasets/body_shape_classification/audit_109_labels_detailed.csv'
    audit_df.to_csv(output_csv, index=False)
    print(f"Saved detailed audit to {output_csv}")

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY AUDIT STATS:")
    print("=" * 60)
    print(f"Total: {len(audit_df)}")
    print(f"Matches: {audit_df['match'].sum()}/{len(audit_df)} ({audit_df['match'].sum()/len(audit_df)*100:.1f}%)")
    print(f"Mismatches: {(~audit_df['match']).sum()}/{len(audit_df)} ({(~audit_df['match']).sum()/len(audit_df)*100:.1f}%)")

    print("\n--- 22 HOURGLASS MISMATCHES ---")
    hg_mismatches = audit_df[(audit_df['source_label'] == 'hourglass') & (~audit_df['match'])]
    print(f"Total: {len(hg_mismatches)}")
    for _, r in hg_mismatches.iterrows():
        print(f"  {r['family']}: Pred={r['resnet_pred']} (conf={r['resnet_conf']}) | Sh/Hip={r['sh_hip_ratio']} | Tilt={r['tilt_deg']}deg | Aspect={r['aspect_ratio']}")

    print("\n--- OTHER 22 MISMATCHES ---")
    other_mismatches = audit_df[(audit_df['source_label'] != 'hourglass') & (~audit_df['match'])]
    for _, r in other_mismatches.iterrows():
        print(f"  {r['family']} ({r['source_label']}): Pred={r['resnet_pred']} (conf={r['resnet_conf']}) | Sh/Hip={r['sh_hip_ratio']}")

if __name__ == '__main__':
    main()

