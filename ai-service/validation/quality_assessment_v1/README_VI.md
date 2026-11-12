# Đánh giá chất lượng 3.4 và 3.5 bằng dữ liệu con người

Bổ sung vào **cùng CLI `evaluate_body_shape_rgb.py`**, dùng lại reader kết quả v2, bộ kiểm tra ảnh/hash, confusion matrix, registry chứng cứ và catalog. Không tạo model, dataset train hoặc trình xem ảnh sai trùng với trang review ResNet18 đã có.

Hiện **0 nhãn RGB thật đã xác minh, 0 nhãn tham chiếu thủ công hợp lệ và 0 cặp điểm chấm Recommendation** trong bộ mẫu. Các ô bắt đầu trống; báo cáo để `null`, không tự tạo điểm hay nhãn từ AI. 25 ảnh trước/sau chỉ dùng kiểm tra ghép dữ liệu và thống kê proxy; gồm ảnh AI và ảnh chưa có hồ sơ nguồn/nhãn, không phải benchmark người thật.

## 1. Nhập ảnh và nhãn tham chiếu độc lập

Đặt ảnh RGB người thật có quyền sử dụng vào thư mục riêng trong `ai-service/uploads/rgb_real_eval/`. Không sửa ảnh/dataset gốc. Cùng người ở nhiều tư thế dùng cùng mã subject giả danh. Không đánh dấu ảnh AI là `real`.

Từ PowerShell tại `ai-service`, tạo biểu mẫu **trước khi người gán nhãn xem dự đoán**:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\evaluate_body_shape_rgb.py reference-form --image .\uploads\rgb_real_eval\person_001.jpg --output .\validation\quality_assessment_v1\real_batch_01
```

Có thể lặp `--image` để nhập thêm ảnh. Tool chỉ đọc/kiểm tra ảnh, không copy, không chạy model, không tự suy domain, subject hoặc nhãn.

Mở `real_batch_01/review.html` bằng trình duyệt. Điền nguồn ảnh real, subject, người gán nhãn, quyền sử dụng, nhãn do bạn đánh giá, cơ sở/ghi chú và xác nhận nhãn độc lập với model. Chọn hoàn tất rồi **Tải JSON đã nhập**. Lưu `human_references.json` vào cùng thư mục trong dự án. Nhập lại JSON bằng nút trên trang để tiếp tục; trang không gửi dữ liệu qua mạng, không tự lưu khi đóng tab.

Một ảnh chưa đủ căn cứ xác định có thể để nhãn unknown hoặc pending; không ép thành một trong 5 dáng. Nhãn đó không đi vào metric 5 lớp. Không nhập nhãn/số đo giả cho đủ lớp.

Đã tạo [phiếu mẫu một ảnh, nhãn vẫn trống](reference_pilot/review.html) từ ảnh có sẵn chỉ để kiểm tra kỹ thuật. Người dùng vẫn phải xác minh nguồn/quyền sử dụng; tool không coi ảnh mẫu là ground truth.

## 2. Chạy model và chấm 3.4

Dùng CLI v2 hiện có để tạo kết quả cho ảnh thật; không train lại. Kết quả một ảnh cũng có `results.json` theo cùng schema:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_ai_stylist_v2.py .\uploads\rgb_real_eval\person_001.jpg --preferences .\experiments\ai_stylist_v2\preferences.example.json
```

Sau khi có file nhãn do người đánh giá xuất:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\evaluate_body_shape_rgb.py score-reference --results .\uploads\ai_stylist_v2\YOUR_RUN\results.json --references .\validation\quality_assessment_v1\real_batch_01\human_references.json --output .\validation\quality_assessment_v1\real_batch_01\reference_score.json
```

`score-reference` chỉ báo **mức khớp nhãn tham chiếu thủ công chưa xác minh bằng số đo**: từng lớp đúng/khác nhãn/unknown, precision/recall/F1 theo tham chiếu, confusion 5×6, coverage. Unknown không bị bỏ khỏi mẫu số; lớp thiếu mẫu có `not_evaluated/null`, Macro-F1 đủ 5 lớp cũng null khi thiếu lớp. Không gọi các số đó là Accuracy cơ thể thật. Ảnh không khai báo real, thiếu quyền sử dụng/subject/reviewer/cơ sở hoặc nhãn lấy từ model bị loại và ghi lý do. Xung đột nhãn cùng subject, ảnh lặp/pixel trùng và ảnh/hash thay đổi được phát hiện.

Nếu có nhãn **đã kiểm chứng bằng protocol và chứng cứ độc lập**, tiếp tục dùng registry, `manage_body_shape_dataset.py` và lệnh `score` nghiêm ngặt đã có. Xem [hướng dẫn đánh giá registry](../body_shape_rgb_evaluation_v1/README_VI.md). Nhãn thủ công không tự trở thành nhãn verified khi chọn một checkbox; thông tin trong JSON chỉ là lời khai có thể kiểm tra tính đầy đủ/toàn vẹn, chưa tự chứng minh đúng khoa học.

## 3. So sánh trước/sau trên cùng dữ liệu

Giữ nguyên ảnh, sở thích/bộ lọc/liked IDs, số Top K, catalog và đầu vào review. Tool ghép bằng SHA ảnh, từ chối thiếu ảnh/trùng ảnh hoặc thay đầu vào; không âm thầm chỉ lấy phần giao. Thay đổi model/policy được đánh giá nhưng không được thay dữ liệu để ép kết quả.

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\evaluate_body_shape_rgb.py compare-reference --before .\uploads\ai_stylist_v2\BEFORE\results.json --after .\uploads\ai_stylist_v2\AFTER\results.json --references .\validation\quality_assessment_v1\real_batch_01\human_references.json --output .\validation\quality_assessment_v1\real_batch_01\body_comparison.json
```

Không dùng bộ có review bổ sung ở một phía và không review ở phía kia để tuyên bố AI tự phát hiện đồ rộng tốt hơn. Không chọn ngưỡng/hyperparameter lặp lại trên test cũ. Tập mới phải tách người/nguồn khỏi dữ liệu đã phát triển model.

## 4. Phiếu chấm thủ công Top 10 (A/B)

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\evaluate_body_shape_rgb.py prepare-comparison --before .\uploads\ai_stylist_v2\BEFORE\results.json --after .\uploads\ai_stylist_v2\AFTER\results.json --references .\validation\quality_assessment_v1\real_batch_01\human_references.json --output .\validation\quality_assessment_v1\real_batch_01\top10_review
```

`--references` là tùy chọn. Khi không có nhãn độc lập hợp lệ, phiếu **khóa điểm phù hợp dáng**; không lấy dự đoán ResNet18 để tự chấm chính Recommendation. Không có sở thích thì không chấm phù hợp sở thích. Vẫn có thể chấm độ đa dạng và tính rõ/có căn cứ của lý do nếu đủ thông tin.

Mở `top10_review/review.html`: tên phiên bản được ẩn dưới A/B; xem cùng ảnh/sở thích và danh sách sản phẩm thật. Chấm mỗi danh sách trên thang 1–5:

| Tiêu chí | Người đánh giá nên xem |
|---|---|
| Phù hợp sở thích | Loại/màu/họa tiết/từ khóa có đáp ứng sở thích đã ghi, không chỉ sở thích riêng ngoài đề bài |
| Phù hợp dáng tham chiếu | Đánh giá dựa trên nhãn độc lập và kiến thức/cơ sở có thể giải thích; thiếu căn cứ thì không chấm |
| Đa dạng | Có quá nhiều món giống nhau về kiểu/màu/chức năng; có lựa chọn hữu ích trong phạm vi sở thích không |
| Lý do gợi ý | Dễ hiểu, khớp thuộc tính/mô tả nguồn, không biến nhãn tham khảo hoặc score thành lời khẳng định chắc chắn |

1 = rất kém, 3 = trung bình, 5 = rất tốt. **Chưa thể chấm = null, không phải 0.** Ghi chú mã sản phẩm cần xem lại. Thiếu ảnh sản phẩm có thể khiến việc chấm kiểu dáng không đủ căn cứ; phiếu chỉ có text từ H&M, không tự tạo URL/giá.

Nhập mã người chấm, chọn hoàn tất các ảnh đã xem, xuất `recommendation_ratings.json` và lưu trong dự án. Có thể chấm một phần rồi nhập lại file để tiếp tục. A/B che tên phiên bản trong giao diện, không ngăn người xem JSON/nhận ra đặc điểm từng phiên bản; không tuyên bố thử nghiệm mù tuyệt đối.

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\evaluate_body_shape_rgb.py score-recommendations --comparison .\validation\quality_assessment_v1\real_batch_01\top10_review\comparison.json --ratings .\validation\quality_assessment_v1\real_batch_01\top10_review\recommendation_ratings.json --output .\validation\quality_assessment_v1\real_batch_01\top10_score.json
```

Lặp `--ratings` cho nhiều người chấm. Không nhập hai bản sửa của cùng reviewer/ảnh để đếm hai lần. Mỗi delta chỉ dùng cặp trước/sau **cùng ảnh, cùng người chấm và cùng tiêu chí đều có điểm**. Một phía trống không thành 0 và không trộn hai nhóm mẫu khác nhau. Chưa có điểm thì trung bình/delta null; không tự điền điểm dựa vào embedding hoặc score của engine.

## 5. Bộ chuẩn bị hiện tại và kiểm thử

- [Phiếu A/B sẵn cho 25 ảnh cũ](paired_pilot/review.html), [JSON so sánh](paired_pilot/comparison.json), [điểm mẫu trống](paired_pilot/ratings.template.json).
- [Kết quả 3.4 chưa có nhãn](reference_assessment.json), [so sánh 3.4 chưa đo được thay đổi](reference_before_after.json), [kết quả 3.5 chưa có người chấm](recommendation_assessment.json).
- [Báo cáo tình trạng và lỗi cần giải quyết](REPORT_VI.md).

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_quality_assessment.py -v
node .\tests\test_quality_assessment_form.js .\validation\quality_assessment_v1\reference_pilot\review.html .\validation\quality_assessment_v1\paired_pilot\review.html
```

Nhãn/điểm trong test chỉ là fixture phần mềm tạm, không lưu vào dataset hoặc báo thành chất lượng thật. Không chạy hoặc train model trong các lệnh đánh giá. Regression toàn bộ và HTTP checks được báo riêng; chúng chứng minh chức năng còn chạy, không chứng minh độ chính xác/phù hợp đã tăng.
