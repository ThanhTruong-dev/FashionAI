# Đánh giá RGB độc lập cho 5 dáng người

Để thu nhãn **tham chiếu thủ công chưa verified** và chấm Recommendation A/B, dùng [phần bổ sung trên cùng CLI](../quality_assessment_v1/README_VI.md). Registry nghiêm ngặt và các lệnh trong tài liệu này được giữ nguyên; không tự nâng nhãn do một người nhập thành nhãn đã kiểm chứng.

Công cụ này đọc **kết quả đã lưu**, không chạy model, train, tạo ảnh hoặc tự gán nhãn. Nó dùng lại registry và các bộ kiểm tra chứng cứ trong `app/data_prep/body_shape_dataset.py`.

Hiện registry `datasets/body_shape_classification/manifest.json` chưa có ảnh đăng ký và protocol nhãn còn draft. Vì vậy hiện có **0 ảnh RGB thật có nhãn đã kiểm chứng**; Accuracy đáng tin cậy cho 5 dáng phải là `null`, không phải 0% hay 100%. Kết quả 31 ảnh test ResNet18 cũ chỉ được báo riêng là nhãn tham khảo chưa xác minh; không chạy lại test để chọn ngưỡng.

## Lệnh PowerShell

Chạy tại `ai-service`, dùng tên output mới để không ghi đè báo cáo cũ:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\evaluate_body_shape_rgb.py audit --output .\validation\body_shape_rgb_evaluation_v1\audit_20261027.json
```

Chuẩn bị bản review cho một lần chạy v2 đã có. Thay đường dẫn `results.json` bằng thư mục output của lần chạy bạn muốn đánh giá:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\evaluate_body_shape_rgb.py prepare-review --results .\uploads\ai_stylist_v2\20261022T144036_bd8ae273\results.json --output .\validation\body_shape_rgb_evaluation_v1\review_20261027.json
```

Review được khởi tạo `pending`; view, clothing, occlusion, shape_visibility và pose đều `unknown`. Công cụ không suy người thật/ảnh tổng hợp, subject, nhãn đúng hoặc mức che khuất từ tên file hay prediction.

Sau khi người rà soát đã ghi nhận bằng chứng, chấm kết quả đã lưu:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\evaluate_body_shape_rgb.py score --results .\uploads\ai_stylist_v2\20261022T144036_bd8ae273\results.json --review .\validation\body_shape_rgb_evaluation_v1\review_20261027.json --output .\validation\body_shape_rgb_evaluation_v1\score_20261027.json
```

Có thể thêm `--dataset <registry>` và `--splits <kế hoạch split đã khóa>` để kiểm tra tập test registry theo subject. Không sửa dataset gốc bằng các lệnh trên.

## Hai loại đánh giá riêng biệt

**Nhận diện đúng dáng người:** nhãn chỉ lấy từ registry đã qua kiểm tra quyền sử dụng, domain `real`, fingerprint ảnh, subject ID, protocol được duyệt, chứng cứ số đo gắn đúng subject và hai người duyệt độc lập. Review phải xác nhận nguồn/người thuộc tập đánh giá độc lập. Nhãn nguồn Roboflow, ảnh AI hoặc top-1 của model không trở thành ground truth. Các tư thế thông thường không bị bỏ khỏi đánh giá chỉ vì không đạt điều kiện train `standing_neutral`.

Ma trận có 5 hàng nhãn thật và 6 cột prediction, gồm unknown. Unknown được tính là abstention và không bị bỏ khỏi mẫu số Accuracy; báo riêng coverage và selective accuracy. Lớp thiếu mẫu có `not_evaluated` và chỉ số `null`; Macro-F1 đủ 5 lớp cũng `null` nếu còn thiếu lớp. Bộ kiểm tra chỉ xác minh tính đầy đủ/toàn vẹn chứng cứ được khai báo, không tự chứng minh người duyệt hoặc protocol đúng khoa học.

**Thiếu thông tin hình thể:** review ảnh đủ để ghi `shape_visibility=insufficient` không cần có nhãn dáng người thật. Vẫn cần SHA khớp, `review_status=reviewed`, reviewer có tên, `reviewed_at` ISO có múi giờ và notes mô tả bằng chứng. Mục `reviewed_insufficient_information_check` chỉ đếm ảnh đó có trả unknown hay không; đây là mức đồng thuận với review chất lượng ảnh, **không phải Accuracy/F1 hình thể**. Ảnh trùng trong nhiều kết quả không được đếm nhiều lần.

Ví dụ các trường review cần điền sau quan sát thật: `shape_visibility` là `unknown`, `visible`, `partial`, hoặc `insufficient`; `occlusion` là `unknown`, `none_or_minor`, hoặc `severe`. `pose_detail` có thể ghi tư thế cụ thể để phân nhóm. `registry_image_id` và `subject_id` chỉ liên kết sang hồ sơ thật đã có; không tự tạo ID rồi coi là bằng chứng nhãn. Không điền số đo hoặc nhãn 5 dáng vào sidecar review.

Review được khóa với hash của cả ảnh và file results. Nếu ảnh hoặc kết quả thay đổi, tạo review phiên bản mới. Các quyết định về chất lượng ảnh không xác minh đường viền cơ thể thật dưới quần áo và không sửa model.

## Xem lỗi lịch sử và kiểm thử

Đã có trang `models/body_shape_baseline/review_v1/index.html` để xem ảnh dự đoán khác nhãn nguồn và 313 ảnh chờ; không cần tạo lại trình xem. Các nguyên nhân tư thế/trang phục/nền chỉ là giả thuyết gây nhiễu khi chưa có nhãn chuẩn.

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_body_shape_rgb_evaluation.py -v
```

Test dùng chứng cứ và số đo mô phỏng **chỉ trong thư mục tạm của kiểm thử phần mềm**, tự dọn sau test; không thêm vào dataset thật hoặc báo chúng là dữ liệu người thật. Công cụ không cải thiện hay chứng minh độ chính xác model; cần bổ sung ảnh RGB thật có quyền sử dụng và nhãn có cơ sở trước khi quyết định fine-tuning.
