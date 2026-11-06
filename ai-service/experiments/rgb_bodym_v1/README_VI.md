# Pipeline thử nghiệm RGB → YOLO → silhouette → MobileNetV3

Đã nối pipeline và chạy smoke trên ảnh có sẵn; chưa có ảnh RGB thực tế trong lần này vượt mọi điều kiện để nhận tỷ lệ. Xem [báo cáo thực tế](REPORT_VI.md) và [trang xem ảnh smoke](smoke_20261021T140412_3336c96d/inspection.html).

## Chạy một ảnh

PowerShell từ thư mục FashionAI:

```powershell
Set-Location "C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service"
.\.venv\Scripts\python.exe -X utf8 -B .\test_rgb_bodym.py .\uploads\body.jpg
```

Mặc định `view=unknown`, `clothing=unknown`; chương trình không tự khẳng định ảnh chính diện hoặc trang phục ôm vừa. Hai điều kiện chưa xác nhận sẽ chặn dự đoán, cùng các kiểm tra pose/mask/tay khác đã có trong Model 2.2. Đây là giới hạn của prototype hiện tại, chưa phải luồng tự động chỉ cần ảnh trên website.

Với một ảnh khác mà người thử **đã kiểm tra thực sự chính diện và trang phục ôm vừa**, có thể khai báo:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_rgb_bodym.py "C:\duong-dan\anh-toan-than.jpg" --view front --clothing fitted
```

Không dùng khai báo để cố ép ảnh không phù hợp vượt kiểm tra. Khai báo không thay thế bằng chứng: tay che thân, nhiều người, thiếu keypoint, chạm khung, mask lỗi... vẫn chặn MobileNet. Pipeline giữ nguyên toàn bộ điều kiện của `estimate_visible_outline`; chưa kiểm chứng các điều kiện này là tối ưu riêng cho hồi quy toàn silhouette.

Ảnh và JSON được lưu trong thư mục **mới mỗi lần**:

`ai-service/uploads/rgb_bodym_results/<tên_ảnh>_<thời_gian>_<mã>/`

Các tệp chính:

- `source_original.*`: bản sao đúng byte của ảnh nguồn; `rgb_exif_corrected.png`: RGB sau chỉnh hướng EXIF.
- `pose.png`, `segmentation.png`: keypoint và lớp phủ mask. Nếu không có đúng một mask hợp lệ, lớp phủ ghi rõ không chọn mask duy nhất.
- `person_mask_native.png`: nền đen 0, người trắng 255, giữ khung gốc.
- `silhouette_256.png`: silhouette ứng viên sau đúng letterbox lúc train. Với ảnh từ chối, đây chỉ là preview, **không được đưa vào MobileNet**.
- `mobilenet_input_normalized.npy`: tensor float32 `[3,256,256]` đã chuẩn hóa, dùng để đối chiếu preprocessing.
- `result.json`: status, lý do, cảnh báo, pose/segmentation, preprocessing, tỷ lệ và khoảng nếu đủ điều kiện.
- `silhouette_comparison.jpg`, `format_comparison.json`, `bodym_fit_reference_*.png`: so sánh với 8 ảnh fit BodyM cố định. Chỉ ảnh source train/fit được đọc; không dùng testA/testB và không chọn lại ngưỡng.

Mã thoát của chương trình Python: `0` có dự đoán thử nghiệm, `2` ảnh bị từ chối có lý do, `1` lỗi chạy/đường dẫn/trọng số. Khi từ chối, `ratios=null`, `intervals=null`, `mobilenet_invoked=false`.

## Preprocessing và ý nghĩa kết quả

Pipeline gọi trực tiếp `training/bodym_ratio_baseline_v1/data.py::letterbox_tensor` đã dùng khi train: chuyển L, resize nearest giữ tỷ lệ về cạnh dài 256, padding đen ở giữa, chia 255, lặp thành 3 kênh, chuẩn hóa mean `[0.485,0.456,0.406]`, std `[0.229,0.224,0.225]`. Không flip lúc suy luận, không stretch/crop/recenter hoặc lấp lỗ mask. Kiểm tra hash code preprocessing với bản ghi của lần train.

Checkpoint được kiểm tra SHA256 với khóa chọn model, nạp `eval()`/`inference_mode()`, không cập nhật gradient. Hai đầu ra được đảo chuẩn hóa bằng scaler fit và lấy exp, thành `waist_hip`, `chest_hip`. Đây là **dự đoán tỷ lệ chu vi theo đích BodyM**, không phải tỷ lệ bề ngang pixel, số cm thực hoặc nhãn dáng người.

Calibration dùng lại hai nửa độ rộng BodyM ±0,07185 và ±0,06603 nếu cùng model và cấu trúc tương thích. JSON ghi `coverage_guaranteed_for_rgb=false`, `rgb_coverage=unknown`. Không gọi đây là khoảng đã được kiểm chứng 90% trên ảnh RGB hoặc đồng thời cả hai tỷ lệ. Không có file calibration thì không tự tạo khoảng.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_rgb_bodym_pipeline.py -v
```

12 unit test đã đạt, gồm khớp tensor preprocessing, mask lỗi, thiếu toàn thân, nhiều người, cắt khung, khai báo thiếu/sai, chặn model cho ảnh bị từ chối, bảo vệ checkpoint và nhánh nối hoàn chỉnh với checkpoint thật. Hình học giả lập trong unit test chỉ kiểm tra code, không phải ảnh người thật hoặc dữ liệu kiểm chứng chất lượng model; tệp tạm của test được dọn trong thư mục riêng.

Smoke đã có tại thư mục được liên kết đầu trang, không cần chạy lại để xem. Nếu chủ động cần kiểm tra các ảnh âm tính cục bộ lần nữa:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m experiments.rgb_bodym_v1.smoke
```

Script tái sử dụng kết quả `body.jpg` mặc định đã có; chạy thêm các ảnh âm tính cục bộ, kiểm tra riêng regressor bằng một silhouette BodyM fit và ghi vào thư mục smoke mới. Không tạo dữ liệu train, không tải ảnh/weights, không cài thư viện hoặc train.
