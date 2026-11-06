# Báo cáo hoàn thiện AI FashionAI 3.1–3.6

Ngày: 01/11/2026. **3.1–3.5 có thể bắt đầu tích hợp nội bộ với C# theo contract đã chuẩn bị. Chưa thể xác nhận toàn bộ AI sẵn sàng production: đánh giá chất lượng có ground truth, train Recommendation riêng và sinh ảnh VTO còn bị chặn.**

Tài liệu gửi Backend: [API_AI_31_36_CSHARP_VI.md](API_AI_31_36_CSHARP_VI.md), kèm [OpenAPI và response thật](examples/full_api/). Contract sản phẩm/Recommendation chi tiết: [API_RECOMMENDATION_35_CSHARP_VI.md](API_RECOMMENDATION_35_CSHARP_VI.md).

## DONE — đã hoàn thành và kiểm thử

| Phần | Đã chạy thật / thay đổi |
|---|---|
| 3.1 FashionNet | Nạp checkpoint local strict, tái sử dụng CLI architecture/preprocessing, API Top 3 loại/màu/họa tiết và embedding L2 256 chiều tùy chọn; kiểm tra lặp và vector hữu hạn |
| 3.2 YOLO Pose | API upload, mọi người/bbox/17 keypoint, thiếu điểm/không người/nhiều người; chặn output detection không hợp lệ |
| 3.3 YOLO Seg | API metadata và PNG mask người, đúng kích thước EXIF; chặn mask/bbox/confidence lỗi, giới hạn bộ nhớ/response |
| 3.4 hạ tầng đánh giá | Dùng lại registry/evidence/split/review/scoring hiện có, chạy audit và test; giữ unknown, không tạo nhãn/Accuracy giả |
| 3.5 baseline đa nguồn | Giữ SQL Server/Shopee/Lazada chung điểm số, Top 10, stock/filter/source-failure/dedup và contract cũ |
| 3.5 pipeline offline | Code preflight, pairwise optimization, validation selection, heldout comparison/lock và hashes; chặn dữ liệu rỗng, heuristic labels, evidence sai, user/time leakage, unjudged negatives |
| 3.6 API/prerequisites | API readiness/upload/error, validate replacement mask, local asset/license/offline checks, adapter subprocess có timeout; HTTP 503 rõ nguyên nhân khi chưa có runtime |
| FastAPI/HTTP | Schema mới, upload/MIME/size/errors, không lộ path; kiểm thử HTTP TCP và luồng nối FashionNet → preferences → Body Shape → Recommendation |

Không viết lại classifier/ranking/pose/segmentation đang chạy tốt. Không đổi weights, thresholds, embedding, preprocessing cũ hoặc kiến trúc model. Thay đổi Pose/Seg chỉ bổ sung kiểm tra output lỗi; API vision là adapter mới. Cache lịch sử giữ kiểm tra checksum code và từ chối tái sử dụng khi runtime source đã đổi.

## Bằng chứng kiểm thử cuối

- **464/464 test Python đạt**, 0 failure, 0 error, 0 skip, gồm tất cả `test_*.py` trong `ai-service/tests/`. [Summary](validation/full_ai_tests/20261101T155738_63f79a6f/summary.json), [log](validation/full_ai_tests/20261101T155738_63f79a6f/unittest.log).
- **32/32 HTTP toàn pipeline đạt**, model thật 3.1–3.5, VTO bị chặn đúng như thực trạng. [Summary](validation/full_ai_http/20261101T155358_8b1f338b/summary.json), [response tích hợp](validation/full_ai_http/20261101T155358_8b1f338b/integrated_response.json).
- **37/37 HTTP Recommendation/regression đạt**, đủ 5 nhánh dáng, thiếu ảnh/sản phẩm, stock, nguồn ngoài lỗi, gọi lặp/đồng thời và API cũ. [Summary](validation/recommendation_35/20261101T155502_ecb142c1/summary.json).
- Tổng hai bộ HTTP: **69/69**. Server do test tạo đã dừng; thư mục ảnh/trace request được dọn. Không gọi SQL Server, marketplace hoặc VTO provider thật; catalog mock do test đóng vai payload C#.
- Các test dùng fixture ảnh/mask/nhãn tạm chỉ để kiểm tra code; một số test training cũ có optimizer fixture tạm. Không xuất chúng thành dataset dự án, không dùng làm số liệu model, không tạo checkpoint dự án mới. Pipeline Recommendation mới chỉ được kiểm thử validator/toán; chưa được fit/export bằng nhãn thật.
- Lần chạy tổng trước phát hiện xung đột module CLI/test và một test cache giả định source không bao giờ đổi. Đã sửa test discovery và kiểm tra cả hai nhánh cache; lần cuối toàn bộ 464 test đạt. Giữ bằng chứng các lượt trước, không sửa/xóa log để che thất bại.

## PARTIAL — đã làm nhưng chưa hoàn chỉnh

**Chất lượng 3.1–3.3:** inference thật và cổng lỗi hoạt động, nhưng chưa có đánh giá heldout độc lập trên catalog/ảnh người FashionAI. Accuracy/Macro-F1 hiện tại của FashionNet, Pose mAP/OKS, Seg mask mAP/IoU trong miền ứng dụng chưa được đo. History FashionNet cũ chỉ là validation lịch sử; mask đúng kích thước không chứng minh mask đúng ngữ nghĩa. [Chi tiết và quy trình đánh giá](MODEL_QUALITY_31_34_VI.md).

**3.4:** reference ResNet18 chạy thật; vẫn có rủi ro quần áo rộng, che khuất, nền/tư thế, overfitting và confidence chưa hiệu chỉnh. API luôn ghi shape_verified=false. Quy trình đánh giá đã có, nhưng protocol nhãn chưa được chuyên môn phê duyệt. MobileNetV3 BodyM giữ nhánh tỷ lệ riêng, chưa có MAE RGB mới.

**3.5:** code train/evaluate đã chuẩn bị cho nhãn thật, chưa có model đã train hoặc kết quả so sánh mới/baseline. Mô hình đề xuất đầu tiên là ranker pairwise tuyến tính sáu feature sở thích; chưa là personalized multimodal encoder. Không tự triển khai model mới qua API. [Pipeline và schema dữ liệu](training/recommendation_v1/README_VI.md).

**3.6:** adapter worker và contract thành công PNG mới ở mức chuẩn bị. Không có inference VTO thành công, chưa xác minh tương thích dependency/weights trên GPU, chưa có đánh giá chất lượng, warm model cache hoặc job queue. API hiện chỉ kiểm chứng đường validation/readiness/503; không gọi overlay là thử đồ.

**Triển khai:** còn phụ thuộc catalog H&M trung gian ở endpoint ảnh; chưa tách image session khỏi catalog legacy để giữ behavior. Auth/gateway, rate limiting, crash cleanup, tải dài hạn, SLA và tích hợp C# thực tế chưa được xác minh. Ví dụ C# là code bàn giao, chưa compile/run trong Backend của nhóm.

**Scaffold còn lại trong cây mã:** `/analyze-body` và `/clip-score` vẫn 501; `clip_scorer`, training CLIP/YOLO và threshold-based `body_classifier.py` là scaffold cũ, không phải runtime ResNet/FashionNet hiện có. `app/core/config.py`/`logger.py` cũ chưa được dùng; service hiện dùng cấu hình cục bộ đã ghi trong contract và logging của Python/Uvicorn. Không biến những scaffold này thành kết quả model giả hoặc tự train thêm khi chưa có dữ liệu.

## BLOCKED — thiếu dữ liệu/tài nguyên/quyền

| Mục | Bằng chứng / điều kiện còn thiếu |
|---|---|
| Accuracy đáng tin cậy cho đủ 5 dáng | Registry RGB verified vẫn **0**, protocol draft; [audit mới](validation/body_shape_rgb_evaluation_v1/audit_full_completion_20261101.json). Accuracy/F1 giữ null |
| Train Recommendation và so sánh mới/cũ | Không có bộ relevance labels độc lập đủ tin cậy; [preflight](validation/recommendation_training/preflight_full_completion_20261101.json) báo blocked, 0 query/label trong template. Chỉ có template A/B cũ, chưa có reviewer hợp lệ |
| Sinh ảnh VTO | PyTorch CPU, CUDA unavailable, thiếu diffusion dependencies/repo/weights/base/VAE cache/license review/ảnh–mask đã duyệt; [preflight thật](validation/virtual_tryon_v1/preflight_20261101.json). Không tải weights, không sinh ảnh |
| VTO dùng thương mại | CatVTON/IDM-VTON công bố CC BY-NC-SA 4.0; chưa có model/provider được xác nhận quyền phù hợp. [Nguồn và phương án](experiments/virtual_tryon_v1/README_VI.md) |
| Marketplace thật | Chưa có connector/API access/credentials/catalog rights và mapping chuẩn từ Backend. Hiện chỉ dùng payload mock |

Máy có khoảng 13,69 GiB RAM và 11,74 GiB disk trống tại preflight; runtime PyTorch hiện không hỗ trợ CUDA. Không suy từ điều này rằng GPU vật lý chắc chắn không tồn tại; chưa đo VTO latency/memory trên GPU. SSIM/LPIPS/FID/human ratings của VTO đều null.

## Những việc còn chờ Backend C# và nhóm dữ liệu

1. Endpoint ứng dụng nhận ảnh/preferences, kiểm tra quyền và giới hạn upload; HttpClient gọi các endpoint v1 theo contract. Bắt đầu với 3.1–3.5 trên mạng nội bộ.
2. EF Core/SQL Server → product contract: bắt buộc product_id/source/name/availability; external thêm marketplace. Gửi giá, ảnh, URL và thuộc tính có thật; xử lý IsPublished, stock, freshness, variant/shop ID và connector lỗi.
3. Push catalog vào AI; không cần AI đọc DB hoặc thêm endpoint pull catalog để tích hợp ngay. Giữ product_key/source khi trả kết quả; kiểm tra lại giá/tồn kho trước mua.
4. Hiển thị warnings/unknown đúng nghĩa; không biến confidence thành Accuracy, không dùng nhãn AI làm training label. Khi readiness VTO blocked, trả trạng thái chưa sẵn sàng và không giả lập ảnh thành công.
5. Thu consent/snapshots/impressions và relevance review, chốt protocol/nhãn body shape. Dữ liệu này cần con người có thẩm quyền, không thể hoàn thiện bằng sửa code.
6. Bố trí GPU/môi trường VTO riêng và quyền model/dữ liệu phù hợp nếu muốn mở thử đồ; adapter chưa phải triển khai thương mại đã kiểm chứng.

## Bảo toàn dữ liệu và phạm vi

Chỉ sửa `ai-service`; không sửa FE/BE/DB, không commit/push. Working tree trước đó đã có thay đổi FE ở PreferenceForm, được giữ nguyên. Không reset/clean hoặc giải nén/chỉnh archive `ai-service.rar` ngoài phạm vi.

[Kiểm tra integrity cuối](validation/full_ai_completion/20261101T154742/integrity_after.json): **19.834 file có sẵn** trong models/weights/datasets/data_prep/training không mất file và không đổi size/mtime. **79 file model/weights/catalog và metadata** có SHA256 khớp snapshot bảo vệ trước đây. Những file pipeline mới được thêm vào thư mục mới; không xóa/ghi đè checkpoint/dataset/embedding cũ. Đây không phải hash toàn bộ 19.834 file, phân biệt rõ hai mức kiểm tra.

Lệnh tái hiện: `python -X utf8 -B validate_ai_service.py`, `test_full_ai_http.py`, `test_unified_recommendation_http.py` bằng `.venv` hiện có. Preflight thiếu dữ liệu/runtime cố ý trả exit 2; trạng thái đó là BLOCKED, không được báo như model đã chạy hoặc test inference đã đạt.
