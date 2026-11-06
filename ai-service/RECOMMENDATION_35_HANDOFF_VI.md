# Bàn giao AI 3.5 / FastAPI — 01/11/2026

**Sẵn sàng ghép Backend C# ở mức contract và thử nghiệm tích hợp.** Đã chạy model hiện có qua HTTP thật, xếp hạng chung catalog SQL Server/Shopee/Lazada mô phỏng. Chưa xác nhận độ chính xác trên người thật, chất lượng Recommendation do con người chấm, kết nối C# production hay marketplace thật.

Gửi nhóm Backend: [API_RECOMMENDATION_35_CSHARP_VI.md](API_RECOMMENDATION_35_CSHARP_VI.md), kèm [examples/recommendation_35](examples/recommendation_35/) chứa JSON, OpenAPI và mẫu HttpClient C#.

## Phần đã thực sự chạy

- `POST /v1/recommendations`: JSON catalog + sở thích + bộ lọc + dáng tự chọn nếu có. Không phụ thuộc model inference để xếp hạng.
- `POST /v1/analyze-and-recommend`: multipart ảnh + catalog + sở thích; dùng nguyên preprocessing/model/cổng kiểm tra ảnh hiện có rồi xếp hạng catalog nhận từ Backend.
- Top 10 chung có đủ `product_id`, `source`, `name`, `price`, `image_url`, `product_url`, `score`, `reason`; thêm marketplace, khóa sản phẩm, rank và điểm thành phần. Không thưởng riêng một nguồn. Thiếu thuộc tính không tạo lý do giả; thiếu sản phẩm trả ít hơn 10.
- Hết hàng/chưa rõ hàng bị loại, nguồn lỗi bị loại, catalog còn lại tiếp tục. Không lấy H&M thay cho một catalog request rỗng hoặc lỗi.
- `product_sources.py`: thêm marketplace vào khóa, chặn giá không hữu hạn; helper gắn metadata không chọn nhầm link khi ID trần trùng giữa các nguồn và xử lý được iterable một lần.
- `/analyze-and-recommend` cũ giữ nguyên request/response H&M. `/analyze-body` và `/clip-score` vẫn 501.

## Kiểm thử và bằng chứng

| Bộ kiểm tra | Kết quả cuối |
|---|---:|
| `tests/test_unified_recommendation.py` | 12/12 đạt |
| `tests/test_product_sources.py` | 8/8 đạt |
| `tests/test_analyze_recommend_api.py` — tương thích cũ | 22/22 đạt |
| `tests/test_ai_stylist_v2.py` — phân loại/chính sách/routing | 20/20 đạt |
| **Tổng test Python trong phạm vi trên** | **62/62 đạt** |
| `test_unified_recommendation_http.py` — Uvicorn, TCP, model thật | **37/37 đạt** |

Không tuyên bố đã chạy toàn bộ test trong repository. Log traceback ở các unit test 500/503 là lỗi chủ động mô phỏng để kiểm tra response, không phải inference thật bị lỗi. Có cảnh báo deprecation của TestClient/httpx trong môi trường hiện có, chưa đổi dependency ML/web của người dùng.

Bằng chứng HTTP cuối: [summary.json](validation/recommendation_35/20261101T102209_50808485/summary.json), [response ảnh thật](validation/recommendation_35/20261101T102209_50808485/actual_analyze_response.json), [response catalog](validation/recommendation_35/20261101T102209_50808485/actual_response.json), [log server](validation/recommendation_35/20261101T102209_50808485/uvicorn.log). Server do test tạo đã được dừng.

HTTP bao phủ catalog hỗn hợp, trùng ID khác nguồn, đủ 5 dáng, thiếu ảnh, thiếu trường products, catalog rỗng, ảnh có catalog rỗng, nguồn ngoài lỗi và dữ liệu cũ đi kèm, cả hai nguồn lỗi, hết hàng, không rõ tồn kho, ảnh hỏng/MIME sai/quá cỡ, JSON sai/quá cỡ, NaN, quá số sản phẩm, legacy và health. Unit test bao phủ 5 nhãn dự đoán giả lập đi qua route ảnh, giới hạn điểm dáng, ưu tiên sở thích, lọc giá, thiếu thuộc tính, trùng khóa, 500 và 503.

**Phân biệt phạm vi 5 dáng:** HTTP không ảnh kiểm tra năm `body_shape` do người dùng chọn; unit test giả lập năm đầu ra classifier kiểm tra handoff. Không có năm tập ảnh độc lập với ground truth để chứng minh model phân loại đúng cả năm lớp. Mock catalog là payload Backend sẽ gửi, không khởi động SQL Server thật hoặc một connector marketplace thật.

## Model 3.4 ổn định đến đâu?

Đã kiểm tra code/load path của ResNet18 phân loại 5 nhãn, YOLO pose/segmentation, nhánh MobileNetV3 tỷ lệ BodyM và baseline FashionNet/catalog embedding. Không thay trọng số/preprocessing/ngưỡng, không tải model mới, không train.

| Thành phần | Kết luận trong phạm vi lần kiểm tra |
|---|---|
| ResNet18 `models/body_shape_baseline/resnet18_v1/best.pt` | Session thực nạp và inference HTTP thành công; loader kiểm tra checksum model đã khóa, label mapping và preprocessing |
| YOLO pose/segmentation | Pipeline thực chạy; các ảnh kiểm tra không người/thiếu phần dưới/nhiều người trả unknown với lý do tương ứng; không đánh giá Accuracy pose/segmentation |
| MobileNetV3 BodyM | Giữ nhánh tỷ lệ và cổng an toàn cũ; không dùng hai tỷ lệ để suy 5 dáng; không đo lại MAE trên RGB thật |
| FashionNet và embedding H&M | Baseline legacy/catalog được dùng trong test; không train hay tái sinh embedding; không gán hàng embedding H&M cho sản phẩm ngoài |

Ảnh `body_test_01.jpg`: 3 lượt tuần tự + 2 request đồng thời cho cùng `rectangle`, confidence `0.5480589270591736`, reliability `low`, cùng Top 10. Trong lần cuối: request lạnh ~15,90 giây; hai lượt nóng ~1,11 và ~0,97 giây; hai request đồng thời ~1,89 và ~1,11 giây vì inference có lock. Lần chạy trước lạnh ~24,94 giây. Đây là smoke test laptop, **không phải SLA hay benchmark tải dài hạn**.

`no_person.png`, `upper_body.jpg`, `bus.jpg` đều unknown, không cộng điểm dáng; health vẫn trả 200 trong lúc inference. Sau test, không phát sinh thư mục `_api_*` còn sót. Metadata kích thước/mtime của 19.834 file trong models/weights/datasets/data_prep/training không đổi giữa trước và sau HTTP test; đây là kiểm tra metadata, không phải phép hash toàn bộ dữ liệu.

[Audit nhãn hiện tại](validation/body_shape_rgb_evaluation_v1/audit_integration_20261101.json): registry RGB thật có nhãn đáng tin cậy vẫn **0**, protocol draft, Trusted Accuracy = null. Kết quả ResNet18 lịch sử 31 mẫu: Accuracy 64,52%, Macro-F1 0,6677 chỉ trên nhãn nguồn chưa xác minh; không dùng số này để tuyên bố đúng hình thể người thật. Có 6 mẫu lịch sử softmax cao nhưng khác nhãn nguồn. Không chạy lại tập test để chọn ngưỡng.

Các giới hạn chưa giải quyết: overfitting đã được ghi nhận, quần áo rộng/nền/tư thế/che khuất có thể gây nhầm, cổng ảnh và reliability chưa được hiệu chỉnh trên RGB thật. Kết quả lặp lại ổn định không chứng minh dự đoán đúng. Không có phép đo mới về MAE tỷ lệ, robust accuracy, fairness hay chất lượng cảm nhận Recommendation.

## Dữ liệu train Recommendation riêng

[Chấm lại bộ rating hiện có](validation/quality_assessment_v1/recommendation_labels_integration_20261101.json): 25 trường hợp chờ đánh giá, **0 reviewer, 0 cặp ảnh/người chấm hợp lệ**, các mean đều null. Kiểm tra file rating trong validation chỉ thấy template hiện có, chưa thấy bộ nhãn tương tác/relevance đủ làm tập train. Catalog và embedding hiện có không phải nhãn người dùng thích/phù hợp.

Trước khi train cần thu và kiểm chứng:

1. Snapshot sản phẩm đa nguồn: `product_key`, timestamp, thuộc tính, ảnh có quyền sử dụng, giá/tiền tệ, tồn kho, nguồn/merchant. Chuẩn hóa danh mục, mapping variant và provenance; định nghĩa sản phẩm trùng qua nguồn.
2. Context người dùng có consent: ID giả danh, sở thích đã khai báo, phiên/session, thời gian. Chỉ dùng dáng nếu có cơ sở nhãn phù hợp; prediction hiện tại không thành ground truth.
3. Impression thực: request/session ID, product_key, vị trí, tập ứng viên, phiên bản engine và timestamp. Click/save/like/dislike/open/purchase nếu được phép phải liên kết đúng impression; không mặc định không click là dislike.
4. Relevance/pairwise/listwise labels do người dùng hoặc reviewer đánh giá: ID reviewer, thời gian, rubric, evidence, trường hợp N/A và chất lượng/đồng thuận. Bổ sung đánh giá đa nguồn, cold-start và sự phù hợp sở thích; không tự chấm bằng heuristic score.
5. Split theo user/subject và thời gian, kiểm tra leakage/trùng sản phẩm; quy tắc negative sampling và position/source/exposure bias. Khóa tập test, baseline so sánh và chỉ số NDCG/Recall@10 trước khi lựa chọn model.

Chưa có ngưỡng số mẫu tùy tiện để tuyên bố đủ. Cần xem độ phủ người dùng/nguồn/sở thích và độ tin cậy nhãn rồi thiết kế learning curve. **Không tạo nhãn giả, không train Recommendation Model riêng**, mock chỉ phục vụ phần mềm và không được đưa vào dataset huấn luyện. Chưa có NDCG/Recall@10 đáng tin cậy vì không có relevance labels độc lập.

## Backend làm gì tiếp và phần AI còn thiếu?

Backend triển khai endpoint cho ứng dụng (đề xuất `POST /api/v1/fashion/recommendations`), service lấy sản phẩm từ SQL Server/connector, chuẩn hóa contract rồi gọi `/v1/analyze-and-recommend` hoặc `/v1/recommendations`. Không cần AI đọc DB hoặc thêm endpoint pull catalog để ghép ngay. Field bắt buộc từng sản phẩm: `product_id`, `source`, `name`, `availability`; với external thêm `marketplace`. Giá/ảnh/link và thuộc tính nên gửi đủ để dùng thực tế. Backend xử lý xuất bản, tồn kho, freshness, quyền truy cập và lỗi connector.

Còn thiếu: connector Shopee/Lazada được cấp quyền và mapping thật, kiểm thử tích hợp C# thật, auth/gateway và tải production, dữ liệu đánh giá model 3.4, nhãn Recommendation đáng tin cậy, embedding có ánh xạ cho catalog đa nguồn, kiểm chứng chất lượng/diversity qua nguồn. Endpoint ảnh mới hiện còn phụ thuộc session H&M trung gian; nên tách lớp phân tích ảnh khỏi catalog legacy ở giai đoạn sau, trong khi giữ nguyên behavior đã kiểm thử.

Ví dụ C# là mã bàn giao; chưa compile/chạy với Backend C# của nhóm. Các URL mock không phải link mua hoạt động. HTTP runner không gọi API ngoài.

## Phạm vi thay đổi

Chỉ chỉnh AI service, test, ví dụ và tài liệu. Không sửa FE/BE/DB, không commit/push, không xóa model/dataset/checkpoint/embedding. Working tree đã có nhiều thay đổi từ trước, gồm `frontend/src/components/recommendation/PreferenceForm.jsx`; giữ nguyên các thay đổi đó. Không reset/clean repo.
