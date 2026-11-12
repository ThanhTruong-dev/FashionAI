# Thử nghiệm riêng: tay gần thân và vùng tay nhập vào mask

Không ghi đè `experiments/rgb_bodym_v1/`, Model 2.2 hoặc bất kỳ model/dataset/API nào. Tận dụng nguyên YOLO Pose, YOLO Segmentation, bộ kiểm tra đường viền và MobileNetV3 đã có. [Báo cáo thực tế](REPORT_VI.md).

## Nguyên tắc xử lý

1. Dùng vai–khuỷu–cổ tay để xác định **vùng ứng viên**, không coi đường xương/ống keypoint là ranh giới pixel của tay.
2. Nếu tay ở foreground riêng, còn khe nền với đoạn mask thân: xác định tay là gần/xuôi cạnh thân, không tự bắt phải dang tay. Các điều kiện cũ vẫn phải đạt.
3. Nếu tay và thân thuộc cùng đoạn foreground: chưa biết đó là chạm đường viền, mask lấp khe nền, hay che khuất. Chỉ thử sửa khi RGB còn một đường nền đủ bằng chứng qua toàn dải eo/hông.
4. Với nền đơn giản: dùng Lab float từ RGB đã chia 255, kiểm tra màu nền ngoài người, tương phản các hạt giống tay/thân, bề rộng khe, biên khe và kết nối nền phía trên/dưới dải. Chỉ gỡ pixel mask có bằng chứng là nền; không xóa da/tay theo capsule hoặc tô ra đường eo/hông dự đoán.
5. Chạy lại **nguyên toàn bộ bộ lọc cũ** trên mask đề xuất. Phải còn khe nền ở mọi hàng tay qua eo/hông, không cắt vùng bảo vệ quanh khớp, diện tích sửa nhỏ. Nếu một bên vẫn mơ hồ hoặc kiểm tra nào còn lỗi, hoàn tác toàn bộ.
6. Tay chống hông hoặc che thân: không dựng đường viền phía sau. Trả `cannot_estimate` với lý do cụ thể.

Đây là heuristic nghiên cứu chưa được xác thực, không phải đảm bảo phân đoạn giải phẫu. Màu nền giống quần áo, nền không đồng nhất, khe quá hẹp hoặc biên mờ có thể khiến một ảnh vẫn bị từ chối. Không nới ngưỡng theo body_test_01.

## Mask cho model và mask chỉ để debug

MobileNetV3 học từ silhouette **toàn người có tay**. Vì vậy bản thử vẫn đưa mask toàn người, bao gồm tay, qua cùng hàm letterbox/normalization. Không xóa cả tay rồi đưa torso-only vào checkpoint này.

Các đoạn tay quan sát tách biệt được bóc khỏi `torso_analysis_DEBUG_ONLY.png` để kiểm tra vùng thân, **không dùng ảnh đó làm đầu vào model**. `arm_candidate_NOT_verified.png` chỉ là ống keypoint ứng viên; không dùng nó làm mặt nạ xóa. Những vùng tay/thân dính nhau không được tự chia theo khớp.

Ngay cả mask sửa hợp lý vẫn có thể khác BodyM do tay xuôi, quần áo, camera, phối cảnh và cách tạo silhouette. JSON luôn ghi chưa xác minh cùng phân bố; khoảng calibration BodyM không được coi có độ phủ đã kiểm chứng trên RGB.

## Chạy PowerShell

Từ thư mục FashionAI:

```powershell
Set-Location "C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service"
.\.venv\Scripts\python.exe -X utf8 -B .\test_rgb_arm_separation.py .\uploads\body_test_01.jpg
```

Mặc định giữ `view=unknown`, `clothing=unknown`. Các khai báo này vẫn chặn dự đoán như pipeline cũ. Để kiểm tra riêng giới hạn tay với khai báo quan sát front/fitted:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_rgb_arm_separation.py .\uploads\body_test_01.jpg --view front --clothing fitted
```

Đây là khai báo của người thử, không phải góc chụp hay đường viền cơ thể được model xác minh. Ảnh body_test_01 vẫn bị từ chối khi dùng khai báo này; không có tùy chọn ép bỏ lỗi tay. Mã trả Python `2` là từ chối có lý do, `0` là có hai tỷ lệ nghiên cứu, `1` là lỗi chạy.

Kết quả mỗi lần trong thư mục mới `uploads/rgb_arm_separation_v1/<tên_ảnh>_<thời_gian>_<mã>/`:

- `inspection.html`, `experiment.json`: báo cáo tổng hợp và chi tiết bằng chứng/lý do theo từng bên, từng dải.
- `arm_comparison.png`: RGB, mask gốc, vùng tay ứng viên, mask sau.
- `original_arm_bands.png`: keypoint, dải proxy và giao tay/mask gốc.
- `mask_original.png`, `mask_after_full_person.png`: trước/sau; nếu không đủ bằng chứng thì giống nhau.
- `removed_background_committed.png`: chỉ pixel thực sự được sửa; `removed_background_proposal_ONLY.png` có thể là đề xuất chưa chấp nhận.
- `arm_evidenced_scanline_parts.png`, `torso_analysis_DEBUG_ONLY.png`: phần quan sát được trong dải, không phải nhãn giải phẫu đầy đủ.
- `silhouette_256.png`, `mobilenet_input_normalized.npy`: ứng viên theo đúng preprocessing cũ; ảnh từ chối không được chạy model.
- `silhouette_comparison.jpg`: đối chiếu với 8 ví dụ BodyM train/fit cố định, không dùng testA/testB.
- `result.json`, `integrity.json`: kết quả từ controller cũ và kiểm tra không đổi file cũ. Những lần chạy tiếp theo cũng ghi snapshot checksum trước chạy.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_rgb_arm_separation.py -v
```

12 test mới đã đạt. Fixture giả lập chỉ kiểm tra code: tay tách, tay xuôi nhập mask, chống hông, che eo, khe RGB rõ bị mask nối sai, nền/quần áo khó phân biệt, thiếu cổ tay, sửa một bên chưa đủ, bảo vệ cắt khung, giới hạn diện tích và đúng đầu vào toàn người cho model. Nhánh thành công được kiểm tra với checkpoint thật, không coi fixture là người thật hoặc bằng chứng MAE/RGB chính xác.

Các quy tắc cố định và SHA256 được lưu từ trước smoke trong `rules.json`. Không tải model mới, cài thư viện, train hoặc gán nhãn 5 dáng.
