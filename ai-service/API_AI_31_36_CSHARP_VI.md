# FastAPI FashionAI 3.1–3.6 — bàn giao C#

Ngày cập nhật: 01/11/2026. API inference 3.1–3.5 đã chạy local qua HTTP với models hiện có; catalog SQL Server/Shopee/Lazada dùng dữ liệu mock. 3.6 có API kiểm tra điều kiện và xử lý lỗi, **chưa sinh được ảnh VTO trên máy hiện tại**. Xem [báo cáo trạng thái](AI_31_36_STATUS_VI.md).

## Khởi động và endpoint

Tại `ai-service`, môi trường ML hiện có:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

| Stage | Endpoint | Input / Output | Trạng thái |
|---|---|---|---|
| 3.1 | `POST /v1/fashionnet/analyze` | Ảnh sản phẩm → thuộc tính + embedding tùy chọn | Chạy model thật |
| 3.2 | `POST /v1/pose` | Ảnh người → người/bbox/17 keypoint | Chạy model thật |
| 3.3 | `POST /v1/segment` | Ảnh → mask người hoặc metadata | Chạy model thật |
| 3.4–3.5 | `POST /v1/analyze-and-recommend` | Ảnh người + preferences + products → dự đoán tham khảo/Top 10 | Chạy model thật, catalog mock |
| 3.5 | `POST /v1/recommendations` | JSON catalog + preferences → Top 10 không ảnh | Chạy được |
| 3.6 | `GET /v1/virtual-try-on/readiness` | Điều kiện runtime/model/license → JSON | Chạy được; hiện blocked |
| 3.6 | `POST /v1/virtual-try-on` | Ảnh người + sản phẩm + replacement mask → PNG nếu runtime thực sự hoạt động | Hiện 503; chưa có ảnh sinh thật |
| Cũ | `POST /analyze-and-recommend` | Contract H&M cũ | Giữ nguyên |
| Cũ | `POST /analyze-body`, `/clip-score` | Stub cũ | Giữ 501; không dùng cho tích hợp mới |
| Hạ tầng | `GET /health`, `/docs`, `/openapi.json` | Liveness, Swagger, schema | Chạy được |

Toàn bộ field JSON dùng snake_case. Code C# gửi bằng `MultipartFormDataContent`/`HttpClient`; để client tự đặt multipart boundary. Upload là bytes, không gửi path/URL thay cho ảnh. Phía AI không tự tải ảnh sản phẩm từ URL.

## Quy định upload chung

Mỗi file ≤10 MiB, ảnh tĩnh JPEG/PNG/WEBP, MIME phải trùng định dạng bytes cho các API vision/VTO mới, ≤20 triệu pixel. EXIF được áp dụng trước inference, ảnh alpha được ghép nền trắng. Không chấp nhận GIF, animation, file hỏng, file rỗng. Riêng `/v1/segment` giới hạn thêm ≤4 triệu pixel để hạn chế bộ nhớ mask; yêu cầu trả mask của quá 10 người bị từ chối 422, vẫn có thể yêu cầu metadata.

Model lazy-load theo process; lần đầu chậm hơn. Một worker trên laptop; nhiều worker nhân bản model trong RAM. Vision và inference tổng hợp dùng lock riêng; không có SLA tải production được xác minh. Không coi HTTP 200 là dấu hiệu model đã nhận diện đúng.

## 3.1 FashionNet

`POST /v1/fashionnet/analyze`, multipart:

| Field | Kiểu | Mặc định |
|---|---|---|
| `image` | File ảnh sản phẩm | Bắt buộc |
| `include_embedding` | bool, `true`/`false` | false |

JSON response:

| Field | Kiểu / ý nghĩa |
|---|---|
| `model`, `status` | `fashionnet_local_v1`, `ok` |
| `attributes` | object có `type`, `colour`, `pattern`; mỗi field là Top 3 prediction[] |
| Mỗi prediction | `{class_id:int, label:string, confidence:number[0,1]}` |
| `embedding` | number[256] đã L2-normalize khi yêu cầu; mặc định null |
| `embedding_dimension` | int 256 |
| `confidence_is_accuracy` | luôn false |
| `warnings` | string[] |

Label mapping: 54 loại, 40 màu, 24 họa tiết từ checkpoint/catalog hiện có. Đây là thuộc tính ảnh sản phẩm, không nhận diện dáng người. Embedding không tự được đăng ký vào SQL/catalog; Backend lưu product_key và model/version phù hợp nếu muốn xây registry mới. Không gán vector mới vào một hàng embedding H&M cũ.

[Response thật](examples/full_api/fashionnet_response.json) chứa toàn bộ Top 3 và vector thật. Nếu dùng top label làm gợi ý preferences, vẫn cần cho người dùng chỉnh lại; không dùng prediction này làm nhãn train Recommendation.

## 3.2 Pose

`POST /v1/pose`, multipart field `image` bắt buộc. JSON:

| Field | Kiểu / ý nghĩa |
|---|---|
| `schema_version` | int |
| `stage`, `model` | `pose_detection`, `yolov8n-pose` |
| `status` | `pose_ready`, `no_person`, `multiple_people`, `insufficient_keypoints` |
| `message`, `limitations` | string, string[] |
| `person_count` | int |
| `image` | `{width:int,height:int,coordinates:"exif_corrected_pixels"}` |
| `thresholds` | `{detection:number,keypoint:number}` |
| `required_keypoints` | string[] |
| `persons` | array mô tả bên dưới |
| `body_shape`, `body_measurements` | luôn null |
| `inference` | object device/image_size, không trả path weights |

Mỗi person: `person_id` int, `bbox_xyxy` number[4] theo x1,y1,x2,y2, `confidence` number [0,1], `missing_required_keypoints` string[], `keypoints` đúng 17 phần tử. Mỗi keypoint gồm `index` int, `name` string, `x`/`y` number|null, `confidence` number|null, `reliable` bool. Điểm không hữu hạn được biểu diễn null và không reliable; không suy tọa độ còn thiếu.

Không tự chọn người lớn nhất khi có nhiều người. `pose_ready` chỉ xác nhận đủ mốc theo cổng hiện tại; không chứng minh góc chính diện, silhouette thật hoặc số đo cơ thể. [Response thật](examples/full_api/pose_response.json).

## 3.3 Segmentation

`POST /v1/segment`, multipart `image` bắt buộc, `include_masks` bool mặc định false.

Response có `model="yolov8n-seg"`, `status="ok"|"no_person"`, `person_count` int, `image` giống Pose, `warnings` string[], `mask_encoding` string và `instances`:

| Field instance | Kiểu |
|---|---|
| `person_id` | int |
| `bbox_xyxy` | number[4] |
| `confidence` | number [0,1] |
| `mask_available` | bool |
| `mask_coverage` | number [0,1] hoặc null |
| `mask_png_base64` | string base64 PNG khi yêu cầu và có mask; còn lại null |

PNG một kênh, đúng kích thước ảnh sau EXIF, pixel 255=người nhìn thấy gồm quần áo, 0=nền. Base64 không có tiền tố `data:image/...`. Không phải mask thay áo, parsing từng quần/áo hay hình thể dưới quần áo. [Response metadata thật](examples/full_api/segmentation_response.json).

Trong C#: `Convert.FromBase64String(mask_png_base64)` để lấy bytes PNG. Không gửi trực tiếp mask toàn người này sang VTO như garment replacement mask.

## 3.4–3.5 Body Shape và Recommendation

Dùng nguyên [contract đa nguồn chi tiết](API_RECOMMENDATION_35_CSHARP_VI.md). Các field multipart: `image` bytes bắt buộc, `products` JSON text bắt buộc, `preferences`, `filters`, `catalog_status` JSON text tùy chọn. Trả Top 10 với `product_id`, `source`, `name`, `price`, `image_url`, `product_url`, `score`, `reason`, marketplace và khóa truy vết.

`analysis.predicted_shape`: apple/pear/hourglass/rectangle/inverted_triangle/unknown. `shape_verified=false`, `confidence_is_accuracy=false`; reliability chưa hiệu chỉnh. Không có ảnh thì dùng `/v1/recommendations`; không gửi ảnh giả để vượt validation. Thiếu thông tin hình thể nhưng bytes hợp lệ có thể trả 200 + unknown và recommendations theo preferences. [Response tích hợp thật](examples/full_api/integrated_response.json).

Model Recommendation supervised hiện chỉ có pipeline offline, chưa có model đã train để bật qua API. [Quy trình train/evaluate](training/recommendation_v1/README_VI.md). Endpoint ảnh vẫn tái sử dụng session legacy và cần catalog/embedding H&M local; không xóa các artifacts đó.

## 3.6 Virtual Try-On

`GET /v1/virtual-try-on/readiness` trả 200 với `status="blocked"|"configured_unverified"`, `available` bool, `model_id="catvton_sd15"`, `blockers` string[], `missing_dependencies` string[], `cuda_available` bool, `gpu_vram_gib` number|null, `usage_scope="noncommercial_research"`, `garment_mask_required=true`, `real_inference_verified=false`, `warnings` string[]. [Readiness thực tế](examples/full_api/vto_readiness.json).

`available` là kiểm tra cấu hình, không cam kết inference thành công. Không có API tự tải model hoặc tự chấp thuận license. [Prerequisites và giới hạn](experiments/virtual_tryon_v1/README_VI.md).

`POST /v1/virtual-try-on`, multipart:

| Field | Kiểu / ràng buộc |
|---|---|
| `person_image` | File ảnh người, bắt buộc |
| `garment_image` | File ảnh sản phẩm, bắt buộc |
| `mask_image` | File ảnh mask, bắt buộc; nên PNG đen/trắng không alpha |
| `seed` | int 0..4294967295, mặc định 42 |
| `steps` | int 10..50, mặc định 30 |

Mask phải cùng kích thước với ảnh người sau EXIF; chỉ chứa 0/255, có cả đen và trắng. Trắng là vùng trang phục cần thay, đen là vùng giữ nguyên. Validation mới kiểm tra cấu trúc, chưa chứng minh mask đúng ngữ nghĩa. Không suy mask bằng hình chữ nhật để coi là mask chất lượng thật; hình chữ nhật trong test HTTP chỉ kiểm tra phần mềm.

Nếu model thực sự chạy và trả ảnh hợp lệ: 200 `Content-Type: image/png`, output 768×1024, `Cache-Control: no-store`, `X-FashionAI-Model: catvton_sd15`, `X-FashionAI-Usage: noncommercial_research`. **Response thành công này chưa được chạy thật trên máy hiện tại**; không có file ảnh thành công mẫu. Backend dùng `ReadAsByteArrayAsync()` để đọc bytes, không parse JSON cho 200.

Hiện request đúng cấu trúc nhận JSON 503:

```json
{"detail":{"code":"try_on_unavailable","message":"Virtual Try-On is blocked by runtime/model prerequisites","readiness":{"status":"blocked","available":false}}}
```

Ví dụ lỗi trên rút gọn readiness; xem file readiness thật cho toàn bộ field. Backend đọc status/content-type trước khi chọn parse PNG hay JSON và giữ tùy chọn thử đồ ở trạng thái chưa sẵn sàng khi blocked.

## Lỗi và lifecycle

Lỗi v1 chủ động có `{"detail":{"code":string,"message":string}}`; validation có thêm `errors[]` gồm loc/type/msg. Parser multipart có thể trả `detail` string và 400. Không đổi định dạng lỗi của endpoint cũ.

| HTTP | Code thường gặp | Ý nghĩa |
|---|---|---|
| 400 | Parser detail | Multipart/boundary/giới hạn field sai |
| 413 | `image_too_large`, `catalog_payload_too_large`, `field_too_large` | Vượt giới hạn ảnh/JSON text |
| 415 | `unsupported_image_type` | MIME không hỗ trợ |
| 422 | `invalid_contract`, `invalid_json`, `empty_image`, `invalid_image` | Thiếu/sai field hoặc dữ liệu |
| 422 | `segmentation_image_too_large`, `too_many_masks` | Giới hạn bộ nhớ/response Seg |
| 422 | `mask_size_mismatch`, `invalid_garment_mask` | Mask VTO không hợp lệ |
| 429 | `try_on_busy` | Một VTO job khác đang chạy trong process |
| 503 | `model_unavailable`, `try_on_unavailable` | Thiếu model/runtime; không có kết quả giả |
| 504 | `try_on_timeout` | VTO quá 240 giây |
| 500 | `vision_inference_failed`, `analysis_failed`, `try_on_failed` | Chi tiết ở log server, response không lộ path |

Ảnh mới decode trong bộ nhớ; FashionNet/session tích hợp/VTO có thư mục request tạm và dọn khi hoàn tất/lỗi/timeout. Không trả link/path server cho client. Crash/kill cứng chưa có janitor; chưa có job queue, lưu ảnh dài hạn hoặc URL download. VTO timeout được kiểm tra ở code adapter, chưa benchmark với GPU thật.

## C# gọi các API ảnh

```csharp
using var form = new MultipartFormDataContent();
var content = new StreamContent(File.OpenRead(imagePath));
content.Headers.ContentType = new System.Net.Http.Headers.MediaTypeHeaderValue("image/jpeg");
form.Add(content, "image", Path.GetFileName(imagePath));
form.Add(new StringContent("true"), "include_embedding");
using var response = await httpClient.PostAsync("v1/fashionnet/analyze", form);
var body = await response.Content.ReadAsStringAsync();
// Check HTTP status before deserializing FashionNetResponse or error detail.
```

Đổi endpoint thành `v1/pose` và bỏ field tùy chọn, hoặc `v1/segment` cùng `include_masks=true`. Với VTO, dùng ba StreamContent tên person_image/garment_image/mask_image; đọc bytes PNG chỉ khi 200. Ví dụ full Recommendation: [IntegrationClient.cs](examples/recommendation_35/IntegrationClient.cs). Các đoạn C# là mẫu bàn giao, chưa compile/chạy trong Backend của nhóm.

## Backend C# còn cần triển khai

1. Endpoint cho app nhận ảnh/preferences và kiểm tra quyền truy cập. Backend giữ auth/rate limiting/gateway; AI local chưa có service authentication.
2. EF Core/SQL Server → contract product; bổ sung connector Shopee/Lazada có quyền truy cập, stock/freshness, ID marketplace/variant và lỗi từng nguồn. Push catalog sang AI, không cần AI truy cập DB.
3. Giữ product_key/source khi hiển thị/mua; đọc lại giá/tồn kho trước mua. Trả warnings/unknown cho client.
4. Nếu gọi vision riêng, phân biệt ảnh sản phẩm cho FashionNet với ảnh người cho Pose/Body Shape. Không tự dùng nhãn AI làm supervision.
5. Ghi snapshot/impressions và thu relevance labels có consent nếu muốn train Recommendation riêng. Chờ model/provider GPU và giấy phép phù hợp để bật VTO.

Trên môi trường nội bộ có thể bắt đầu tích hợp 3.1–3.5 ngay. Không mở AI prototype trực tiếp ra Internet; chưa có xác nhận tải production hay tích hợp C# thật.

## Chạy kiểm thử

```powershell
.\.venv\Scripts\python.exe -X utf8 -B validate_ai_service.py
.\.venv\Scripts\python.exe -X utf8 -B test_full_ai_http.py
.\.venv\Scripts\python.exe -X utf8 -B test_unified_recommendation_http.py
```

Hai HTTP runner tự mở Uvicorn local trên cổng trống, dùng models hiện có, rồi dừng process của mình. Bằng chứng được ghi vào validation bằng thư mục mới. OpenAPI toàn bộ endpoint: [examples/full_api/openapi.json](examples/full_api/openapi.json).
