# Rà soát baseline ResNet18 v1

Công cụ đọc `test_predictions.json`, `test_metrics.json`, confusion matrix,
history và hồ sơ cleaned_v1 đã đóng băng. Không load/execute classifier, không
train hoặc suy luận lại trên test hay 313 ảnh chờ. Nhãn luôn là tham khảo.

## Mở trang đã tạo

Từ thư mục gốc FashionAI:

```powershell
Set-Location .\ai-service
Invoke-Item .\models\body_shape_baseline\review_v1\index.html
Get-Content .\models\body_shape_baseline\review_v1\REPORT.md -Encoding UTF8
```

Không cần cài thư viện hoặc chạy server. Giữ nguyên vị trí báo cáo và dataset
để các đường dẫn ảnh tương đối hoạt động. Mở bằng trình duyệt trên máy Windows.
Không upload ảnh lên dịch vụ ngoài.

Output:

```text
models/body_shape_baseline/review_v1/
  index.html                # bảng 31 ảnh test và 313 ảnh chờ, bộ lọc/nhận xét
  REPORT.md                 # các nhầm lẫn, rủi ro và phương án phiên bản sau
  records.json              # một dòng dữ liệu cho mỗi ảnh, confidence và ghi chú
  summary.json              # thống kê, ưu tiên P0–P4, không phải quyết định giữ/loại
  integrity.json            # bằng chứng input không đổi; 0 inference mới
  contact_sheets/*.jpg       # ảnh xem nhanh, giữ tỷ lệ, không thay ảnh nguồn
```

Artifact nằm trong thư mục model đã được Git ignore. Code tái tạo nằm ở
`review_body_shape_baseline.py`, `review.py`, `review_template.html` và
`review_observations_v1.json` trong thư mục này. Các ghi chú của trợ lý được
ràng buộc hash ảnh; 52 ghi chú chi tiết là sàng lọc nội dung, không xác nhận nhãn.
Đã lướt cả 344 ảnh trên contact sheet, chưa kiểm tra bản gốc lớn của từng ảnh.

## Thực hiện rà soát

1. Mặc định xem 11 ảnh không khớp nhãn gốc. Bấm ảnh để phóng lớn; xem nhãn gốc,
   dự đoán, softmax top 1 và chênh lệch top 1–2. Sáu ảnh sai có confidence ≥90%.
2. Dùng nút **Ẩn dự đoán khi rà chất lượng** để giảm thiên kiến. Kiểm tra cả 20
   ảnh đúng: quần áo rộng, váy xòe, áo phom vai, tay/túi che thân, tư thế bước,
   xoay người, ảnh gương, người nền, độ đầy đủ và chi tiết ảnh.
3. Chuyển **313 ảnh chờ**. Rà P0 (2 mâu thuẫn nhãn) rồi P1 (50 nghi nguồn),
   tiếp theo P2 (83 nội dung/khung hình), P3 (96 mốc/che khuất), P4 (82 chỉ cờ
   sát mép). Mỗi ảnh có một mức ưu tiên, nhưng có thể có nhiều cờ gốc.
4. Mở **Lý do gốc / bằng chứng liên quan** để đối chiếu cặp nghi nguồn. Cờ Pose
   không phải kết luận chất lượng hoặc nhãn. Các ảnh chỉ cờ sát mép vẫn cần
   kiểm tra toàn bộ chất lượng, nguồn và chứng cứ nhãn.
5. Ghi nhận xét chất lượng và tình trạng chứng cứ nhãn, nhập tên/mã người rà
   soát, bấm **Tải JSON nhận xét đã ghi**. Trình duyệt tải file xuống theo thiết
   lập Downloads của bạn; trang không tự sửa file dự án. Chọn vị trí lưu riêng
   trong ai-service nếu muốn lưu cùng dự án. **Xuất trước khi đóng/tải lại
   trang** vì nhận xét đang nhập chỉ nằm trong bộ nhớ trang.
6. Có thể nhập JSON đã xuất để tiếp tục. Tool đối chiếu checkpoint, ID ảnh và
   SHA256, từ chối hồ sơ sai hash. Ghi chú không tạo nhãn mới, không tự chuyển
   ảnh vào train. Chưa có công cụ áp dụng các quyết định lên dataset.

Hai người nên rà độc lập, nhờ người thứ ba xử lý bất đồng. Không tự xác nhận
pear/apple/... từ ảnh. Khi thiếu protocol và hồ sơ số đo/mesh đáng tin cậy,
giữ nhãn chưa xác thực hoặc unknown trong phiên bản tương lai. Mâu thuẫn có hồ
sơ hiện hữu là `inverted_triangle_30_jpg` với `rectangle_52_jpg`; chưa biết nhãn
nào đúng. Không thay đổi cleaned_v1 hoặc kết quả test v1 khi rà lỗi.

## Kiểm thử và tạo báo cáo mới khi cần

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_body_shape_review.py -v
```

Đã chạy đạt 10 unit test: kiểm tra số học confusion matrix/probabilities, dữ
liệu dự đoán trùng, ưu tiên hàng chờ, hash ghi chú, HTML escape, giới hạn output.
Đối chiếu raw/cleaned/model run/file bảo vệ trước và sau tạo báo cáo đều giữ
nguyên. Kiểm tra tĩnh các liên kết ảnh và cú pháp JavaScript riêng.
Chưa xác nhận UI bằng trình duyệt tự động: môi trường công cụ chặn URL file://.

Nếu chỉ đọc kết quả, không cần chạy lại lệnh tạo báo cáo. Lệnh dưới đây chỉ tạo
báo cáo mới từ dự đoán cũ, không train/evaluate model. Phải chọn output mới:

```powershell
.\.venv\Scripts\python.exe -B .\review_body_shape_baseline.py --output .\models\body_shape_baseline\review_v2
```

Công cụ từ chối ghi đè output cũ, ghi vào dataset/model run đóng băng hoặc tiếp
tục khi input thay đổi so với snapshot của lần train. Mọi sửa nhãn/dataset sau
này phải là quy trình phiên bản mới có hồ sơ phê duyệt riêng.

## Không chọn model theo test đã xem

Giữ test v1 làm hồ sơ lịch sử/chẩn đoán. Không chọn siêu tham số, crop, ngưỡng
confidence/unknown hoặc calibration bằng các lỗi trong báo cáo này. Dùng
development/validation theo người/nguồn cho phiên bản sau; ngân sách thử nghiệm
và tiêu chí phải chốt trước. Báo cáo đầy đủ đề xuất thêm dữ liệu có chứng cứ,
ít layer trainable hơn và regularization chỉ như các thí nghiệm trên development.

Thu một bộ đánh giá mới độc lập với toàn bộ v1, có quyền sử dụng và protocol
nhãn đã xác nhận. Mục tiêu khởi đầu 100–150 người (20–30/lớp) cộng 20–30 trường
hợp unknown/không đủ điều kiện riêng; chưa phải bảo đảm độ tin cậy thống kê.
Giữ người/session/nguồn/mesh family độc lập, kiểm tra trùng trước khi khóa.
Chọn model trên development, khóa checkpoint rồi đánh giá test ngoài một lần.
Không dùng 313 ảnh chờ để tuyên bố là bộ test ngoài độc lập mới.

Phân nhóm theo người/nguồn phù hợp với hướng dẫn
[GroupShuffleSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupShuffleSplit.html).
Nguy cơ model học trang phục/nền là giả thuyết, chưa có attribution kiểm chứng;
xem cơ sở phương pháp [Shortcut Learning in Deep Neural Networks](https://arxiv.org/abs/2004.07780).
