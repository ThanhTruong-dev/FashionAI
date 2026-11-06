# Kết quả demo bước 3.4–3.5 — 22/10/2026

**Đã truyền được dáng dự đoán thực từ RGB sang Recommendation**, dưới dạng nhãn tham khảo chưa kiểm chứng. Đã dùng chính nhãn đó để cộng điểm theo quy tắc hiện có và thay đổi Top 10. Không train, tăng softmax, sửa trọng số hay sửa các model/dataset/pipeline cũ.

## Kết quả ảnh thực sự chạy bằng model

| Nhóm kiểm thử | Số ảnh | Nhãn tham khảo | Unknown | Lượt dùng dáng khi gợi ý |
|---|---:|---:|---:|---:|
| 15 ảnh tổng hợp AI nhiều tư thế | 15 | 15 | 0 | 15 |
| Ảnh RGB khác trong uploads | 6 | 4 | 2 | 4 |
| Bộ đầu vào pose (có cả ảnh âm tính) | 4 | 1 | 3 | 1 |
| Tổng | **25** | **20** | **5** | **20** |

25 file riêng biệt, không đếm một ảnh nhiều lần. 20 nhãn tham khảo gồm high: 1, medium: 10, low: 9. Cả 25 lượt trả 10 sản phẩm H&M có thật với cùng bộ sở thích mẫu. 20 lượt có dáng đều có sản phẩm nhận điểm dáng và thứ tự/thành viên Top 10 khác so với tắt điểm dáng. 5 lượt unknown chỉ dùng sở thích, điểm dáng bằng 0.

Các tư thế tay xuôi/sát thân, chống hông, bắt chéo chân và nghiêng nhẹ trong bộ 15 ảnh đã chạy qua RGB. Không tính Accuracy: bộ này là ảnh AI, không có nhãn/số đo chuẩn. Các ảnh khác cũng không có ground truth hình thể.

5 ảnh giữ unknown: `ao.jpg` thiếu bằng chứng phần dưới, `ao1.png` thiếu bằng chứng vùng thân (ảnh áo sản phẩm), `no_person.png` không có người, `bus.jpg` nhiều người, `upper_body.jpg` thiếu phần dưới. Không chọn người chính hoặc tự bịa phần cơ thể bị thiếu.

`body_test_01.jpg`: trước đây processed_unknown theo ngưỡng cũ; nay `predicted_shape=rectangle`, confidence gốc **0.5480589271**, reliability **low**. Engine nhận đúng rectangle/low, ngân sách dáng **0.0068507366**, không chuyển nhãn thành đã xác minh. Đã chạy thêm lệnh một ảnh không có sở thích và vẫn trả Top 10 có điểm dáng.

Ảnh `14_ao_rong_oversize.jpg` vẫn có dự đoán apple/medium và `15_vay_rong.jpg` có inverted_triangle/low, đều `clothing_fit=not_verified`, `shape_verified=false`, cảnh báo về trang phục/che khuất. Đây là giới hạn thật: thuật toán chưa xác nhận được hình thể dưới đồ rộng, không phải bằng chứng nhãn của hai ảnh đúng hoặc trang phục được chấp thuận. Không dùng tên file làm tín hiệu dự đoán hay gán nhãn bằng mắt.

MobileNetV3 vẫn bị bỏ qua ở bộ demo theo điều kiện cũ. Việc này không chặn nhãn RGB hoặc Recommendation; không lấy tỷ lệ để suy 5 dáng.

## Bằng chứng Recommendation thực sự dùng dáng

Kiểm thử độc lập cấp lần lượt 5 nhãn với **cùng** sở thích, confidence 0.8 và reliability medium:

| Dáng cấp vào kiểm thử | Ngân sách dáng | Sản phẩm Top 10 nhận điểm dáng | Top 10 đổi so với unknown |
|---|---:|---:|---|
| apple | 0.024 | 10 | Có |
| pear | 0.024 | 10 | Có |
| hourglass | 0.024 | 10 | Có |
| rectangle | 0.024 | 10 | Có |
| inverted_triangle | 0.024 | 10 | Có |

Đây là kiểm thử luật xếp hạng với nhãn cấp sẵn, không phải chứng minh ResNet18 nhận diện đúng cả 5 dáng. Engine thừa kế nguyên `RecommendationEngine.recommend()` và dùng nguyên `recommendation_v1/rules.json`; adapter chỉ thay chính sách ngân sách dáng.

Test riêng bộ lọc chỉ T-shirt + rectangle (rules rectangle không chứa T-shirt): ngân sách được cấp nhưng không sản phẩm nào khớp luật, điểm dáng 0, danh sách giữ nguyên. Không tạo lý do giả hoặc ép danh sách khác nhau.

Ngân sách low nhỏ hơn high nhưng dương khi nhãn tham khảo hợp lệ. Sở thích vẫn có ưu tiên cao hơn tổng mọi điểm phụ. HTML/JSON mỗi sản phẩm ghi điểm thô do dáng, mã quy tắc khớp và đối chứng Top 10 khi tắt dáng. Điểm chuẩn hóa 100 không phải 100% phù hợp hay confidence.

## Báo cáo và kiểm thử

- [HTML tổng hợp 25 ảnh, từng ảnh và 5 kiểm thử quy tắc](../../uploads/ai_stylist_v2/20261022T144036_bd8ae273/index.html).
- [JSON tổng hợp](../../uploads/ai_stylist_v2/20261022T144036_bd8ae273/results.json).
- [body_test_01.jpg, chạy riêng không sở thích](../../uploads/ai_stylist_v2/20261022T144148_b5942e39/01_body_test_01/index.html).
- [Hướng dẫn chạy và giải thích chính sách](README_VI.md).
- `VALIDATION.json`: 20/20 kiểm thử mới, 82/82 hồi quy cũ, tổng **102/102 đạt**.
- 26 HTML trong demo được kiểm tra cấu trúc, 177 liên kết/ảnh local tồn tại; đối chiếu confidence/top-1 với trace v1, nhãn thật sự đưa vào engine, điểm dáng, không bịa giá/ảnh, mã sản phẩm/dòng embedding.
- `integrity_after.json`: đối chiếu checksum file cũ với `protected_inputs_before.json`; các trọng số/dữ liệu/code cũ được giữ nguyên.

Lượt demo đầu tiên dừng trước inference do checksum quét vào thư mục tạm của kiểm thử chạy song song. CLI v2 đã loại thư mục tạm khỏi danh sách khóa nguồn; lượt đầy đủ sau đó đạt. Không sửa dữ liệu để vượt lỗi.

## File mới và phạm vi

`test_ai_stylist_v2.py`; `tests/test_ai_stylist_v2.py`; trong `experiments/ai_stylist_v2/`: `classification.py`, `recommendation.py`, `pipeline.py`, `report.py`, `policy.json`, `preferences.example.json`, tài liệu và bằng chứng kiểm thử/checksum. Các lần chạy sinh thư mục mới trong uploads, không ghi đè kết quả cũ.

Chưa có dữ liệu RGB thật đủ để đánh giá Accuracy, hiệu chỉnh softmax/reliability hoặc xác minh automatic unknown. Baseline có overfitting và nhãn train tham khảo; thay đổi chính sách không làm model chính xác hơn. Cần ảnh người thật có quyền sử dụng, nhãn hình thể/số đo có cơ sở, nhãn che khuất/trang phục và tập đánh giá độc lập theo subject trước khi kết luận cần fine-tune hay chọn ngưỡng mới. Chưa train, chưa API, chưa sửa React/C#/SQL Server, chưa Virtual Try-On.
