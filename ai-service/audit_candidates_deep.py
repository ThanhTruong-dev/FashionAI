"""Comprehensive Multi-Factor Image Audit for all 109 candidates.

Evaluates:
1. 44 Mismatch Images (including 22 Hourglass): analyzes why model disagreed with Roboflow.
2. 65 Match Images: audits for false agreements, baggy clothing, and occlusions.
3. Categorizes each image into:
   - 'eligible_train': High-quality, uncontaminated, trustworthy for training.
   - 'exclude_uncertain': Baggy clothing, heavy coat, arms blocking waist, or poor angle.
   - 'needs_user_confirmation': Disagreement where visual shape could be either class.
"""
import os
import json
import numpy as np
import pandas as pd
from pathlib import Path
from PIL import Image
import torch
from experiments.rgb_shape_flexible_v1.pipeline import RGBShapePredictor
from ultralytics import YOLO

def analyze_candidates():
    csv_path = 'ai-service/datasets/body_shape_classification/audit_109_labels_detailed.csv'
    df = pd.read_csv(csv_path)

    pose_model = YOLO('ai-service/weights/yolov8n-pose.pt')
    seg_model = YOLO('ai-service/weights/yolov8n-seg.pt')
    predictor = RGBShapePredictor()

    detailed_records = []

    for idx, row in df.iterrows():
        p = row['path']
        src_label = row['source_label']
        res_pred = row['resnet_pred']
        res_conf = row['resnet_conf']
        is_match = row['match']
        family = row['family']

        img = Image.open(p).convert('RGB')
        w, h = img.size

        # Run Pose
        pose_res = pose_model(p, verbose=False)[0]
        kpts = pose_res.keypoints.data[0].cpu().numpy() if (pose_res.keypoints is not None and len(pose_res.keypoints) > 0) else None

        # Run Seg
        seg_res = seg_model(p, verbose=False)[0]
        mask = seg_res.masks.data[0].cpu().numpy() if (seg_res.masks is not None and len(seg_res.masks) > 0) else None

        # Compute torso geometry and arm separation indicators
        # Keypoints: 5=l_shoulder, 6=r_shoulder, 11=l_hip, 12=r_hip, 9=l_wrist, 10=r_wrist
        sh_w, hip_w = 0.0, 0.0
        wrist_torso_dist = 999.0
        tilt = 0.0

        if kpts is not None:
            ls, rs = kpts[5], kpts[6]
            lh, rh = kpts[11], kpts[12]
            lw, rw = kpts[9], kpts[10]

            if ls[2] > 0.3 and rs[2] > 0.3:
                sh_w = abs(ls[0] - rs[0])
            if lh[2] > 0.3 and rh[2] > 0.3:
                hip_w = abs(lh[0] - rh[0])

            # Check if wrists are near waist (blocking contour)
            if lh[2] > 0.3 and rh[2] > 0.3:
                mid_hip_y = (lh[1] + rh[1]) / 2.0
                mid_sh_y = (ls[1] + rs[1]) / 2.0
                waist_y = mid_sh_y + (mid_hip_y - mid_sh_y) * 0.6
                
                # Check wrists near waist
                if lw[2] > 0.3:
                    wrist_torso_dist = min(wrist_torso_dist, abs(lw[1] - waist_y))
                if rw[2] > 0.3:
                    wrist_torso_dist = min(wrist_torso_dist, abs(rw[1] - waist_y))

        # Check mask width profile at waist level (if mask available)
        mask_waist_w, mask_hip_w, mask_sh_w = 0.0, 0.0, 0.0
        mask_whr = 1.0
        has_flared_clothing = False

        if mask is not None and kpts is not None:
            # Scale keypoints to mask dimensions
            mh, mw = mask.shape
            scale_y, scale_x = mh / h, mw / w
            m_ls_y, m_lh_y = kpts[5][1] * scale_y, kpts[11][1] * scale_y
            
            sh_row = int(np.clip(m_ls_y, 0, mh - 1))
            hip_row = int(np.clip(m_lh_y, 0, mh - 1))
            waist_row = int(np.clip(sh_row + (hip_row - sh_row) * 0.6, 0, mh - 1))

            if 0 <= sh_row < mh:
                mask_sh_w = mask[sh_row, :].sum() * (w / mw)
            if 0 <= hip_row < mh:
                mask_hip_w = mask[hip_row, :].sum() * (w / mw)
            if 0 <= waist_row < mh:
                mask_waist_w = mask[waist_row, :].sum() * (w / mw)

            if mask_hip_w > 0:
                mask_whr = round(mask_waist_w / mask_hip_w, 2)
                # If mask at hip or skirt is huge compared to shoulder
                if mask_hip_w > mask_sh_w * 1.5:
                    has_flared_clothing = True

        # AUDIT CLASSIFICATION RULES:
        # 1. Check for severe occlusions / baggy clothing
        is_baggy_or_occluded = False
        audit_status = 'eligible_train'
        proposed_label = src_label
        reason_vi = ""

        # Baggy / dress / posture check
        arms_covering_waist = (wrist_torso_dist < 40.0) # wrists resting right on hips/waist
        if has_flared_clothing:
            is_baggy_or_occluded = True
            reason_vi = "Trang phục xòe rộng (váy tùng/áo khoác) che mất đường viền hông thực tế."
        elif arms_covering_waist:
            is_baggy_or_occluded = True
            reason_vi = "Cánh tay/bàn tay chống hông che khuất điểm thắt eo tự nhiên."

        # Case 1: Mismatches (44 images)
        if not is_match:
            if is_baggy_or_occluded:
                audit_status = 'exclude_uncertain'
                proposed_label = 'uncertain'
                reason_vi += f" ResNet18 dự đoán {res_pred} (conf {res_conf*100:.0f}%) nhưng nhãn Roboflow là {src_label}. Không đủ bằng chứng để khẳng định."
            else:
                # Body contours visible but model and Roboflow disagree
                if src_label == 'hourglass' and res_pred == 'inverted_triangle':
                    # Shoulder appears wider than hips or no distinct waist indent
                    if sh_w > hip_w * 1.35 or mask_whr >= 0.80:
                        audit_status = 'needs_user_confirmation'
                        proposed_label = 'inverted_triangle'
                        reason_vi = f"Vai rộng hơn hông rõ rệt (tỷ lệ vai/hông: {sh_w/hip_w:.2f}), eo ít thắt; ResNet18 đoán {res_pred} ({res_conf*100:.0f}%). Đề xuất đổi sang Inverted Triangle hoặc loại."
                    else:
                        audit_status = 'needs_user_confirmation'
                        proposed_label = 'hourglass'
                        reason_vi = f"Dáng đồng hồ cát với eo thắt rõ nhưng ResNet18 bị nhầm do phông nền hoặc áo trên. Đề xuất giữ Hourglass."

                elif src_label == 'hourglass' and res_pred == 'pear':
                    audit_status = 'needs_user_confirmation'
                    proposed_label = 'pear'
                    reason_vi = f"Phần hông/đùi nở nang hơn vai rõ rệt; ResNet18 dự đoán {res_pred} ({res_conf*100:.0f}%). Đề xuất đổi sang Pear hoặc giữ nếu eo thắt sâu."

                elif src_label == 'hourglass' and res_pred in ('apple', 'rectangle'):
                    audit_status = 'exclude_uncertain'
                    proposed_label = 'uncertain'
                    reason_vi = f"Nhãn gốc Hourglass nhưng tỷ lệ eo/hông phẳng (WHR mask: {mask_whr}), ResNet18 đoán {res_pred}. Nghi ngờ trang phục rộng hoặc nhãn sai."

                elif src_label == 'pear' and res_pred in ('apple', 'inverted_triangle'):
                    if is_baggy_or_occluded:
                        audit_status = 'exclude_uncertain'
                        proposed_label = 'uncertain'
                        reason_vi = f"Áo khoác hoặc tùng áo che hông; ResNet18 dự đoán {res_pred}. Đề xuất loại."
                    else:
                        audit_status = 'needs_user_confirmation'
                        proposed_label = res_pred
                        reason_vi = f"Tỷ lệ vai/ngực rộng hơn hông, trái ngược với dáng Pear; ResNet18 đoán {res_pred} ({res_conf*100:.0f}%). Cần người xác nhận."

                elif src_label == 'rectangle' and res_pred in ('inverted_triangle', 'apple'):
                    audit_status = 'needs_user_confirmation'
                    proposed_label = res_pred
                    reason_vi = f"Nhãn gốc Rectangle nhưng ResNet18 nhận diện vai rộng/thân giữa dày ({res_pred}, {res_conf*100:.0f}%). Cần người kiểm tra form áo."

                else:
                    audit_status = 'needs_user_confirmation'
                    proposed_label = src_label
                    reason_vi = f"Bất đồng giữa nhãn nguồn ({src_label}) và ResNet18 ({res_pred}, {res_conf*100:.0f}%). Giữ trạng thái cần xác minh."

        # Case 2: Matches (65 images) - Do NOT assume all are correct!
        else:
            if is_baggy_or_occluded:
                # False agreement or unreliable
                audit_status = 'needs_user_confirmation'
                proposed_label = src_label
                reason_vi = f"Model đồng thuận với Roboflow ({src_label}) nhưng phát hiện trang phục rộng/tay che eo. Cần người xác nhận lại trước khi train."
            elif res_conf < 0.65:
                # Weak agreement
                audit_status = 'needs_user_confirmation'
                proposed_label = src_label
                reason_vi = f"Model đồng thuận ({src_label}) nhưng độ tin cậy yếu ({res_conf*100:.0f}%). Cần người xác nhận đường nét."
            else:
                # Clean, uncontaminated agreement
                audit_status = 'eligible_train'
                proposed_label = src_label
                reason_vi = f"Nhãn nguồn và ResNet18 đồng thuận mạnh ({res_conf*100:.0f}%), tư thế chuẩn, không bị trang phục che dáng."

        detailed_records.append({
            'family': family,
            'source_label': src_label,
            'resnet_pred': res_pred,
            'resnet_conf': res_conf,
            'match': is_match,
            'audit_status': audit_status,
            'proposed_label': proposed_label,
            'sh_hip_ratio': round(sh_w / hip_w, 2) if hip_w > 0 else 0.0,
            'mask_whr': mask_whr,
            'reason_vi': reason_vi,
            'path': p
        })

    out_df = pd.DataFrame(detailed_records)
    out_csv = 'ai-service/datasets/body_shape_classification/audit_109_decisions.csv'
    out_df.to_csv(out_csv, index=False, encoding='utf-8')
    print(f"Saved decisions to {out_csv}")

    print("\n" + "=" * 60)
    print("AUDIT DECISIONS BREAKDOWN:")
    print("=" * 60)
    print(out_df['audit_status'].value_counts())
    print("\nBy Source Label & Audit Status:")
    print(pd.crosstab(out_df['source_label'], out_df['audit_status'], margins=True))

if __name__ == '__main__':
    analyze_candidates()

