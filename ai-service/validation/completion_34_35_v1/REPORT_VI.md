# Hoàn thiện 3.4 và 3.5 — kết quả ngày 27/10/2026

Đã tiếp tục các thay đổi của lượt bị ngắt, không viết lại model/pipeline. Đã hoàn tất các sửa lỗi và kiểm thử có thể kiểm chứng ở bước này. **Chưa đủ dữ liệu để kết luận độ chính xác hình thể hoặc chất lượng gợi ý thực tế đã tăng.**

## 3.4: phần đã xong và phần còn thiếu

Đã sửa hai lỗi thực thi: cap reliability trong `policy.json` nay được đọc/kiểm tra thực sự; lý do ở `image_processing.reasons` nay khớp quyết định cuối v2, trong khi cờ softmax v1 được giữ riêng để debug.

Đã nối quan sát ảnh có SHA256, reviewer, trạng thái reviewed và ghi chú qua v2 → v1 → RGB flexible. Hình thể nhìn thấy có trạng thái riêng `shape_information`, tách khỏi việc ảnh có xử lý được hay không. `clothing=loose` đơn thuần chỉ cảnh báo/giảm support; khi review ghi rõ `shape_visibility=insufficient`, nhãn dùng gợi ý trở thành unknown. Che khuất severe vẫn dùng cổng từ chối có sẵn. Không vẽ đường viền bị che hoặc tự gán dáng từ pose/mask.

Giữ nguyên model, preprocessing, ánh xạ 5 nhãn và các cổng Pose/Segmentation/silhouette. Không có bằng chứng cần nới ngưỡng chỉ vì tay sát thân/chống hông/chân chéo/nghiêng nhẹ; các tư thế này đã đi qua nhánh RGB trong bộ thử. MobileNetV3 giữ nhánh tỷ lệ độc lập, không cần vượt cổng tay để chạy ResNet18.

| Chế độ, cùng 25 file ảnh | Nhãn tham khảo dùng gợi ý | Unknown/chỉ sở thích | Trả Top 10 |
|---|---:|---:|---:|
| Tự động, không review thêm | 20 | 5 | 25/25 |
| Áp dụng 2 quan sát ảnh đồ rộng đã review | 18 | 7 | 25/25 |

25 ảnh gồm 15 ảnh tổng hợp AI và 10 đầu vào khác đã có. Chạy tự động cho 15/15 ảnh AI một nhãn tham khảo; đây không phải 15 dự đoán đúng. Bộ tự động dự đoán 11 inverted_triangle, 8 rectangle, 1 apple, 5 unknown; không có ví dụ pear/hourglass trong nhóm này, nên không thể dùng nó chứng minh model hoạt động tốt cả 5 dáng.

Hai ảnh `14_ao_rong_oversize.jpg`, `15_vay_rong.jpg` đã được xem trực tiếp: vải che đường viền eo/hông. File `capture_quality_review.json` chỉ chứa nhận xét chất lượng ảnh tổng hợp, **không chứa nhãn/số đo cơ thể thật**. Sau khi áp dụng review, cả hai giữ RGB/debug nhưng không đưa nhãn theo dáng sang Recommendation. Không có review, cả hai vẫn ra nhãn tham khảo. Đây là kiểm thử nhánh xử lý review, **không chứng minh AI đã tự phát hiện đồ rộng**.

## Đánh giá riêng 5 dáng: chỉ có kết quả lịch sử trên nhãn tham khảo

Công cụ mới kiểm tra registry thật và đọc lại số liệu đã lưu, không chạy lại test để tối ưu ngưỡng. Registry hiện có **0 ảnh RGB nhãn thật đã xác minh**, protocol vẫn draft; trusted Accuracy và F1 mới để `null`.

| Nhãn nguồn tham khảo | Support test cũ | Precision | Recall | F1 |
|---|---:|---:|---:|---:|
| apple | 8 | 0.6000 | 0.3750 | 0.4615 |
| pear | 5 | 1.0000 | 0.6000 | 0.7500 |
| hourglass | 5 | 1.0000 | 0.8000 | 0.8889 |
| rectangle | 7 | 0.5714 | 0.5714 | 0.5714 |
| inverted_triangle | 6 | 0.5000 | 1.0000 | 0.6667 |

Nguồn: `models/body_shape_baseline/resnet18_v1/test_metrics.json`, 31 nhãn nguồn chưa xác minh bằng số đo; Accuracy lịch sử 64.516%, Macro-F1 0.6677. Đây **không phải** độ chính xác dáng người thật. Nhầm nhiều: apple→rectangle 3, apple→inverted_triangle 2, rectangle→inverted_triangle 2. Có 6/11 lần không khớp nhãn nguồn vẫn softmax ≥90%.

Tư thế, vải rộng, che khuất và góc chụp là các giả thuyết gây nhiễu đã có trong review; không thể chứng minh riêng nguyên nhân hoặc nhãn nguồn đúng. Raw Roboflow đã stretch 640×640; letterbox sau đó không khôi phục tỷ lệ ảnh gốc. Nhãn chưa được chứng minh bằng số đo và baseline có overfitting. Vì vậy chưa có căn cứ để train tiếp chỉ nhằm tăng số demo thành công. Có thể xem lại ảnh sai/đúng và 313 ảnh chờ trong [review có sẵn](../../models/body_shape_baseline/review_v1/index.html).

Đã bổ sung `evaluate_body_shape_rgb.py` để audit, tạo review pending gắn hash, và chấm prediction đã lưu với registry có chứng cứ. Công cụ không tạo nhãn, không gọi model; chỉ tính metric khi có nhãn thật hợp lệ. Unknown được giữ trong confusion 5×6 và mẫu số, lớp thiếu mẫu trả `not_evaluated/null`. Review thiếu thông tin được kiểm tra riêng, không giả làm Accuracy cơ thể. Xem [hướng dẫn đánh giá](../body_shape_rgb_evaluation_v1/README_VI.md).

## 3.5: phần đã hoàn thiện chức năng

Tiếp tục dùng 105.100 sản phẩm H&M, embedding và rules v1. Cả 5 dáng, low, unknown, thiếu sở thích và bộ lọc rỗng được kiểm thử. Low giữ ngân sách dáng nhỏ nhưng dương; unknown có ngân sách 0; ưu tiên sở thích không bị đảo bởi điểm dáng hoặc đa dạng hóa.

Trước đây chỉ loại trùng `product_code`. Nay lấy pool tối đa 100 ứng viên đã qua ranker, chọn mềm theo độ giống embedding/tên **trong cùng mức điểm sở thích**. Không xóa cứng sản phẩm nghi giống hoặc nới bộ lọc. `ranking_score`/thuộc tính gốc không đổi; `selection_score` và `diversity` giải thích thứ tự chọn. Điểm gốc không nhất thiết giảm dần theo thứ tự mới; cả hai đều không phải xác suất.

Đối chứng có/không dùng dáng sử dụng cùng chính sách đa dạng và giới hạn pool; các thành viên pool có thể khác do điểm dáng. Cả 20 lượt có nhãn tự động thực sự có điểm dáng và Top 10 đổi so với tắt dáng. Kiểm thử riêng 5 nhãn cấp cố định, cùng sở thích, đều khớp đúng luật; đây là test Recommendation, không phải dự đoán nhãn từ ảnh.

| Kiểm thử quy tắc | Max cosine trước | Max cosine sau | Sản phẩm nhận điểm dáng | Top 10 khác unknown |
|---|---:|---:|---:|---|
| apple | 0.7668 | 0.7668 | 10 | Có |
| pear | 0.6026 | 0.6026 | 10 | Có |
| hourglass | 0.8032 | 0.6859 | 10 | Có |
| rectangle | 0.6440 | 0.6440 | 10 | Có |
| inverted_triangle | 0.8899 | 0.7399 | 10 | Có |

11/25 lượt tự động có max cosine trong Top 10 giảm; các trường hợp khác giữ nguyên. Không ép mọi danh sách phải khác hoặc mọi chỉ số phải giảm. Cosine giảm chỉ là bằng chứng thống kê embedding, **không chứng minh ảnh trùng được xử lý hoàn toàn hoặc người dùng thấy gợi ý tốt hơn**. Pool giới hạn và không có ảnh sản phẩm gốc để xác minh gần trùng bằng mắt. Không tạo giá, URL ảnh hoặc thuộc tính không có trong CSV.

## Kết quả kiểm thử và tài nguyên

- **173/173 unit/integration/regression đạt**, gồm review/cap, đánh giá dữ liệu thật, đa dạng hóa, v1/v2, observability, engine và API.
- **12/12 kiểm tra HTTP thật qua Uvicorn đạt**: low, unknown fallback, thiếu sở thích, file/JSON sai, dung lượng, đường dẫn server bị từ chối; `/health` và các route cũ giữ hành vi. Server kiểm thử đã dừng.
- Kiểm tra 52 HTML, 354 liên kết/ảnh local đều tồn tại; mã sản phẩm và dòng CSV/embedding khớp, một `product_code` mỗi Top 10, sở thích giữ ưu tiên.
- Đối chiếu checksum **19.989 file cũ**: model/trọng số/dataset/training code và Recommendation v1 không thay đổi, không thiếu file. Các chỉnh sửa giới hạn ở lớp điều phối/đánh giá/report/API và test/tài liệu AI.
- Không train, không đổi BE/FE/CSDL, không làm Git/Drive/Virtual Try-On.

Xem [HTML tự động 25 ảnh](../../uploads/ai_stylist_v2/20261027T041331_2b47445b/index.html), [HTML có áp dụng 2 review](../../uploads/ai_stylist_v2/20261027T042059_c2931fbf/index.html), [JSON tổng hợp kiểm chứng](SUMMARY_20261027.json), [JSON API thật](../api_analyze_and_recommend_v1/20261027T041321_c53d2181/actual_response.json), [checksum](integrity_after_20261027.json).

## Chạy lại và phần còn thiếu

Từ `ai-service`:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_ai_stylist_v2.py --demo --open-report
.\.venv\Scripts\python.exe -X utf8 -B .\test_ai_stylist_v2.py --demo --review .\validation\completion_34_35_v1\capture_quality_review.json --open-report
```

Cần ảnh RGB người thật có quyền sử dụng, chứng cứ nhãn/số đo và protocol đã được kiểm chứng, đa tư thế/trang phục/che khuất theo từng người, cùng tập đánh giá độc lập. Cần nhãn chất lượng ảnh/khả năng nhìn thấy hình thể để kiểm chứng tự động phát hiện thiếu thông tin. Recommendation cần đánh giá của người dùng/người có chuyên môn về mức phù hợp và đa dạng. Chỉ sau các bằng chứng đó mới quyết định calibration, ngưỡng hoặc fine-tuning. Chưa thể tuyên bố hoàn thiện chất lượng nhận diện thực tế hay tăng độ chính xác chỉ từ các test chức năng.
