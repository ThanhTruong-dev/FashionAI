# Demo hoàn chỉnh bước 3.4 → 3.5 (v2)

Một ảnh RGB → ResNet18 dự đoán dáng **tham khảo** → Recommendation nhận đúng nhãn và mức hỗ trợ → Top 10 H&M + ảnh phân tích + giải thích điểm trong HTML/JSON.

Không train, không sửa trọng số/tiền xử lý/ánh xạ nhãn, không sửa Backend/Frontend/CSDL và không làm Virtual Try-On. Không cần cài thêm thư viện. Giữ mặc định của CLI v1, model và bộ lọc RGB/silhouette cũ; bổ sung tham số review tùy chọn vào lớp điều phối v1 và đa dạng hóa riêng ở v2. API dùng lại v2, có thêm trường đa dạng hóa nhưng không đổi endpoint upload.

## Chạy bằng PowerShell

Từ thư mục dự án:

```powershell
Set-Location 'C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service'
```

Chọn ảnh bằng hộp thoại local, chạy và mở HTML:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_ai_stylist_v2.py --pick-image --open-report
```

Hoặc chạy một ảnh kèm sở thích mẫu:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_ai_stylist_v2.py .\uploads\body_test_01.jpg --preferences .\experiments\ai_stylist_v2\preferences.example.json --open-report
```

Bỏ `--preferences` nếu chưa có sở thích: nhãn tham khảo vẫn có thể tham gia xếp hạng. Nếu nhãn unknown và không có sở thích/sản phẩm yêu thích, kết quả là danh mục trung tính.

Demo 25 ảnh hiện có, bao gồm đủ 15 ảnh tổng hợp và 5 kiểm thử độc lập về quy tắc phối đồ:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_ai_stylist_v2.py --demo --open-report
```

Có thể thêm `--preferences <file.json>` để demo cùng một bộ sở thích do bạn chọn. JSON chỉ nhận sở thích/bộ lọc/ID sản phẩm yêu thích hoặc loại trừ; không cho chèn nhãn dáng, confidence hoặc reliability từ file này. Mẫu mặc định giống sở thích rộng đã dùng ở demo Recommendation v1: Dress/Blouse/Trousers/Skirt, Black/Dark Blue/White, Solid/Stripe, Ladieswear/Divided. Không chọn bộ lọc riêng cho từng ảnh để ép kết quả.

## Review chất lượng ảnh khi có bằng chứng

`--review <file.json>` nhận quan sát ảnh đã duyệt, gắn đúng SHA256, có tên người rà soát và ghi chú. Các dòng pending không được dùng làm bằng chứng. Review chỉ ghi `view`, `clothing`, `occlusion`, `shape_visibility`; không được gán nhãn dáng hoặc sửa confidence. `shape_visibility` có các giá trị `unknown`, `visible`, `partial`, `insufficient`.

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_ai_stylist_v2.py --demo --review .\validation\completion_34_35_v1\capture_quality_review.json --open-report
```

File mẫu trên có hai quan sát bằng mắt về ảnh tổng hợp đồ rộng, ghi rõ không phải nhãn/số đo cơ thể thật. Đây là chế độ có review, không phải bằng chứng AI tự nhận biết mọi đồ rộng. `clothing=loose` đơn thuần chỉ cảnh báo và giảm support; `shape_visibility=insufficient` đã review mới giữ unknown do thiếu thông tin nhìn thấy. Che khuất severe vẫn dùng cổng từ chối cũ. Các trường pose/subject/registry của mẫu đánh giá chỉ là provenance, không đi vào model.

`image_processing.reasons` phản ánh quyết định cuối của v2; cờ softmax từ ngưỡng v1 nằm riêng trong `legacy_v1_comparison.image_reasons_for_debug_only`. Hai cap reliability trong `policy.json` hiện được đọc và kiểm tra thực sự; không đổi ngưỡng model.

## Vì sao v1 toàn unknown?

Ba lớp chính sách cùng chặn nhãn:

1. `experiments/ai_stylist_v1/pipeline.py::recommendation_handoff` đòi nhãn được `publication()` đánh dấu trusted.
2. `experiments/body_observability_v1/checker.py::publication` luôn trả `trusted=false`, chỉ giữ nhãn nghiên cứu riêng.
3. `experiments/recommendation_v1/engine.py::_shape_policy` đặt ngân sách dáng bằng 0 khi observability uncertain/unsuitable hoặc confidence < 0.6. RGB flexible còn chuyển ứng viên thành unknown nếu softmax < 0.6 hoặc chênh top-2 < 0.15.

Đây là chính sách xuất kết quả, không phải lỗi truyền tensor hay đảo nhãn. V2 tách **dự đoán tham khảo** khỏi **nhãn kiểm chứng**: được dùng dự đoán tham khảo để gợi ý phong cách nhỏ mà không gọi nó là đúng về giải phẫu.

## Cách hoạt động

- Gọi nguyên `StylistSession` v1: giữ cách đọc EXIF/RGB, kiểm tra một người/thân/phần dưới cơ thể/độ nét, YOLO một lần mỗi model mỗi ảnh, và các trace đã có. Giữ đúng letterbox 224 + padding RGB + ImageNet normalization của ResNet18 đã train; constructor kiểm tra checkpoint và ánh xạ nhãn.
- Lấy nguyên 5 điểm softmax từ model đã nạp. Khi ảnh qua kiểm tra RGB cơ bản và top-1 duy nhất, xuất `predicted_shape` kể cả điểm thấp, kèm `confidence`, `reliability_level`, `warnings`, `image_status`. Điểm không được tăng hoặc hiệu chỉnh giả.
- `unknown` khi thiếu thông tin RGB nghiêm trọng, không có prediction, hòa top-1, hoặc có bằng chứng/khai báo hình thể bị che nghiêm trọng hay góc chụp đầy đủ nghiêng/lưng. Dữ liệu đầu ra model sai cấu trúc hoặc lỗi checkpoint/inference làm chương trình dừng, không giả làm lỗi ảnh.
- Tay sát thân/chống hông/chân chéo/hơi nghiêng không phải điều kiện tự chặn RGB. Cờ che khuất/đường viền không rõ hạ mức hỗ trợ và giữ cảnh báo. Không tuyên bố trang phục ôm hoặc hình thể quan sát được chỉ vì ảnh qua kiểm tra RGB.
- Nhánh MobileNetV3 giữ nguyên điều kiện cũ, độc lập với nhãn RGB. Bị `arms_touch_analysis_band` không tự xóa nhãn tham khảo RGB. Không đổi hai tỷ lệ thành 5 dáng hoặc kết hợp điểm model.

## Reliability và trọng số (giả thuyết kỹ thuật)

Chính sách nằm trong `policy.json`, được lưu checksum trước inference. Chưa hiệu chỉnh bằng ảnh RGB thật có nhãn chuẩn; không tối ưu trên 15 ảnh demo.

| Mức hỗ trợ | Điều kiện điểm thô ban đầu | Hệ số ngân sách dáng |
|---|---|---:|
| high | softmax ≥ 0.8 và top-2 gap ≥ 0.3 | 1.00 |
| medium | softmax ≥ 0.6 và gap ≥ 0.15 | 0.60 |
| low | Top-1 duy nhất nhưng yếu hơn, hoặc dấu hiệu che/thiếu bằng chứng | 0.25 |

Observability không suitable giới hạn tối đa medium; cờ có thể che vùng thân/đường viền rộng mơ hồ giới hạn low. Cờ tay chung đường viền không chứng minh áo rộng; không tự gán loại trang phục. High vẫn chỉ là mức hỗ trợ kỹ thuật, không phải nhãn đã xác nhận.

```text
ngân sách dáng = shape_budget_predicted_max trong rules.json × hệ số reliability × softmax gốc
```

`shape_budget_predicted_max` hiện bằng 0.05. Low có hệ số nhỏ nhưng dương; unknown có ngân sách 0. Mỗi sản phẩm nhận một phần ngân sách theo các quy tắc thật sự khớp loại sản phẩm + từ khóa mô tả. Nguyên thuật toán xếp hạng, tính điểm sở thích/embedding, lọc và loại trùng nhóm sản phẩm của engine v1 được tái sử dụng qua hook `_shape_policy` riêng từng yêu cầu; không sửa `rules.json` cũ.

Tổng mọi điểm phụ vẫn nhỏ hơn một đơn vị điểm sở thích; không ép kiểu đồ trái sở thích. Điểm dáng chủ yếu phân xử các sản phẩm có cùng mức khớp sở thích. Low và high có thể vẫn cùng danh sách khi chỉ khác độ lớn điểm cộng; không ép danh sách phải khác.

Mỗi sản phẩm có `shape_influence`: điểm thô cộng thêm, mã quy tắc khớp, hạng trong Top 10 nếu tắt dáng. `rank_without_shape_in_top10=null` chỉ nghĩa là không thuộc Top 10 đối chứng, không biết hạng chính xác ngoài Top 10. Báo cáo so sánh cùng sở thích/bộ lọc/embedding, chỉ đặt điểm dáng về 0. Không so điểm đã chuẩn hóa giữa hai yêu cầu như xác suất.

Top 10 hiện xét thêm phạt mềm embedding/tên quá giống trong pool tối đa 100 ứng viên, chỉ trong cùng mức khớp sở thích. `ranking_score` giữ điểm gốc; `selection_score` là điểm chọn sau phạt, có thang đo khác. Đối chứng có/không dùng dáng cùng chính sách đa dạng và giới hạn pool; thành viên pool có thể khác do điểm dáng. Xem [cách đa dạng hóa và giới hạn](README_DIVERSITY_VI.md). Không khẳng định cosine giảm nghĩa là gợi ý phù hợp hơn.

## Đầu ra và quay lại v1

```text
uploads/ai_stylist_v2/<timestamp_uuid>/
  index.html                 # tổng hợp, bấm từng ảnh để xem toàn bộ
  results.json               # predicted_shape, confidence, reliability, cảnh báo, sản phẩm, lý do
  five_shape_controls.json   # chỉ có 5 kiểm thử nhãn cố định ở chế độ --demo
  run_config.json            # chính sách, seed không dùng (inference xác định), CPU, checksum
  integrity.json
  01_<ten_anh>/index.html
  01_<ten_anh>/result.json
```

Trace v1 vẫn được lưu trong các thư mục **mới** của `uploads/ai_stylist_v1/` và `uploads/rgb_shape_flexible_v1/`; chúng vẫn báo unknown theo chính sách cũ. Kết quả demo mới là `uploads/ai_stylist_v2/`. Không ghi đè báo cáo cũ; giữ các thư mục trace khi sao chép báo cáo vì ảnh được liên kết tương đối.

Muốn quay lại hành vi v1:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_ai_stylist.py .\uploads\body_test_01.jpg --open-report
```

## Kiểm thử và giới hạn

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_ai_stylist_v2.py -v
```

Unit test có hình học tổng hợp chỉ kiểm tra nhánh code, không thêm vào dataset. Kiểm thử 5 nhãn cố định chỉ xác minh rules/ranking, không đánh giá ResNet18 nhận diện đủ 5 dáng từ ảnh. Khi lọc sản phẩm không có mô tả khớp quy tắc, engine giữ điểm dáng 0 và có thể giữ nguyên danh sách.

Áo rộng/váy rộng vẫn có thể nhận **dự đoán tham khảo kèm cảnh báo**, vì chưa có bộ phát hiện trang phục che hình thể đáng tin. Không có trường nào xác nhận chúng là đồ ôm hay nhãn đúng. Ảnh nghiêng/tay che có thể khiến model học đặc điểm quần áo, nền hoặc tư thế. Đầu ra rất yếu nhưng top-1 duy nhất vẫn có thể là low; cần dữ liệu thật để kiểm chứng chính sách unknown/reliability. Đây là thay đổi chính sách sử dụng dự đoán, không cải thiện độ chính xác model.

Cần bộ RGB thật có quyền sử dụng, nhãn/số đo được kiểm tra và nhãn mức che khuất, chia theo người; thêm tập đánh giá độc lập ngoài test cũ trước khi chọn ngưỡng, calibration hoặc fine-tune mới. Chưa train ở bước này. Dataset H&M lịch sử thiếu ảnh/giá/tồn kho; không tự tạo URL hay thông tin đó. Giới hạn này chưa đủ để triển khai sản phẩm thương mại đáng tin cậy.

## Kết quả cập nhật 27/10/2026

Xem [báo cáo hoàn thiện 3.4–3.5 và 173 test](../../validation/completion_34_35_v1/REPORT_VI.md). Các REPORT_VI.md/VALIDATION.json ngày 22/10 trong thư mục này được giữ làm lịch sử; báo cáo mới phân biệt rõ chạy tự động và có review, thêm đối chứng đa dạng hóa và dữ liệu đánh giá thật còn thiếu.
