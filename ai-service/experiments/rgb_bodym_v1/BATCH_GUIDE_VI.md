# Chạy batch RGB và xem kết quả

Batch gọi nguyên `run_pipeline` đã có. Không có nhánh bỏ qua bộ lọc, thay checkpoint, sửa mask hoặc ép ảnh được chấp nhận. Mỗi lần chạy ghi một thư mục kết quả mới; không thay ảnh nguồn.

## Chạy với một thư mục ảnh

PowerShell từ FashionAI:

```powershell
Set-Location "C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service"
.\.venv\Scripts\python.exe -X utf8 -B .\batch_test_rgb_bodym.py .\uploads\rgb_trial
```

Thay `rgb_trial` bằng thư mục đã có ảnh JPEG/PNG/WEBP. Lệnh quét **không đệ quy**, bỏ qua file khác định dạng và không vào dataset gốc/BodyM heldout. Có thể truyền nhiều thư mục. Lệnh đã dùng cho bộ thử hiện tại:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\batch_test_rgb_bodym.py .\uploads .\uploads\pose_test_inputs --reuse-previous
```

`--reuse-previous` chỉ dùng lại kết quả **từ chối** cũ khi ảnh gốc sao lưu có cùng SHA256, cùng khai báo, ngưỡng mặc định và core Pose/Seg/quality/weights khớp provenance. Không dùng lại cache cho ảnh đạt để thay việc chạy MobileNet mới. Không chỉnh JSON cũ.

Kết quả mặc định nằm ở `uploads/rgb_bodym_batch_results/<thời_gian>_<mã>/`:

- `inspection.html`: RGB, segmentation, silhouette, debug, tỷ lệ hoặc lý do từng ảnh; bấm ảnh để phóng to.
- `summary.json`: số đạt/từ chối/lỗi đọc, tỷ lệ qua lọc, số ảnh theo lý do, số cache dùng lại. Lý do có thể chồng nhau; không cộng chúng thành tổng ảnh.
- `results.csv`, `results.json`: bảng chi tiết, hai tỷ lệ nếu đạt; ảnh bị từ chối có tỷ lệ và khoảng là null.
- `debug/`: dải vai/eo/hông proxy, keypoint tay, điểm gây từ chối và JSON tất cả giao theo hàng ảnh.
- `review_template.json`: mẫu ghi nhận góc chụp/trang phục từng ảnh.
- `integrity.json`: checksum trước/sau của core, trọng số, dữ liệu model và ảnh đầu vào trong ai-service.

Ảnh hỏng được tính là `input_error`, tách khỏi ảnh đọc được nhưng bị bộ lọc từ chối. Lỗi model/pipeline nghiêm trọng dừng batch và ghi `batch_aborted.json`, không tự sửa dữ liệu hoặc tính như lỗi chất lượng ảnh. Tỷ lệ đạt chỉ mô tả bộ thử; không phải Accuracy, MAE hay số người độc lập.

## Xác nhận từng ảnh thay vì khai báo cả thư mục

Mặc định mọi ảnh có `view=unknown`, `clothing=unknown`. Nếu chưa rà ảnh, các điều kiện đó vẫn chặn dự đoán. Trong template, chỉ cập nhật ảnh đã xem thật:

```json
{
  "image_path": "GIU_NGUYEN_DUONG_DAN_DA_CO",
  "sha256": "GIU_NGUYEN_CHECKSUM_DA_CO",
  "view": "front",
  "clothing": "fitted",
  "review_status": "reviewed",
  "reviewer": "Ten nguoi da xem anh",
  "notes": "Chinh dien, trang phuc om vua theo quan sat; khong phai so do chuan"
}
```

Đây là một dòng trong mảng `images`, không phải toàn bộ file. Giữ `schema_version=1`, danh sách ảnh và checksum; không điền front/fitted cho ảnh không phù hợp để mong được nhận. Có thể ghi side/back/loose hoặc để unknown. Khai báo là quan sát, không xác nhận tự động hoặc nhãn cơ thể thật. Không dùng nhận xét này làm nhãn 5 dáng.

Chạy lại với file đã rà:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\batch_test_rgb_bodym.py .\uploads\rgb_trial --review-file "C:\duong-dan\review_template.json"
```

Tool kiểm tra SHA256 và yêu cầu `review_status=reviewed` cùng tên reviewer trước khi nhận khai báo khác unknown. Tay nhập vào mask, thiếu toàn thân, nhiều người... vẫn chặn. Với ảnh đạt, dùng nguyên checkpoint MobileNetV3; kết quả luôn mang tính nghiên cứu và khoảng từ BodyM không bảo đảm độ phủ trên RGB.

## Xem kết quả hiện tại và chạy kiểm thử

```powershell
Start-Process ".\uploads\rgb_bodym_batch_results\20261021T143816_d3f7c9a0\inspection.html"
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_rgb_bodym_usability.py -v
```

10 test mới kiểm tra debug khớp đúng quyết định đã lưu, nhánh từ chối, metadata/checksum, thống kê, cache, ảnh lỗi và nhánh thành công với checkpoint thật trên **fixture giả lập chỉ dùng cho test**. Fixture không tính vào tỷ lệ đạt của bộ RGB thực tế và không dùng để tuyên bố độ chính xác.
