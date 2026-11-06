# Contract tích hợp FashionAI 3.5 — API v1.0

Ngày bàn giao: 01/11/2026. Backend C# **đẩy catalog vào AI** trong mỗi request. AI không kết nối SQL Server, không tự gọi Shopee/Lazada, không scrape, không nhận đường dẫn file server. Đã chạy HTTP thật với catalog mô phỏng và model hiện có; kết nối marketplace/Backend thật chưa được kiểm thử.

## Endpoint và khởi động

Tại thư mục `ai-service`, dùng môi trường ML và weights hiện có:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

| Endpoint AI | Content-Type | Công dụng |
|---|---|---|
| `POST /v1/analyze-and-recommend` | `multipart/form-data` | Ảnh + sở thích + catalog → phân tích tham khảo và Top 10 |
| `POST /v1/recommendations` | `application/json` | Không ảnh; sở thích + catalog + dáng tự chọn tùy chọn → Top 10 |
| `POST /analyze-and-recommend` | `multipart/form-data` | **Giữ nguyên contract cũ**, catalog H&M, `ranking_score`/`reasons`; không tự đổi sang catalog mới |
| `GET /health` | — | Liveness `{"status":"ok"}`; không bảo đảm model đã nạp |
| `GET /openapi.json`, `/docs` | — | Schema máy đọc được và Swagger |

`/analyze-body`, `/clip-score` vẫn trả 501 như trước. Không dùng chúng để tích hợp mới. Định dạng sở thích API mới là object phẳng; API cũ vẫn dùng object lồng trong [tài liệu cũ](API_ANALYZE_RECOMMEND_VI.md).

## Request có ảnh

Để `HttpClient` tự đặt boundary của multipart. Field JSON là **text UTF-8**, không phải file upload.

| Field | Kiểu | Bắt buộc / mặc định | Quy định |
|---|---|---|---|
| `image` | bytes file | Có | JPEG/PNG/WEBP tĩnh, MIME tương ứng, ≤10 MiB, ≤20 triệu pixel |
| `products` | text chứa JSON array | Có | ≤2.000 sản phẩm; field JSON ≤512 KiB |
| `preferences` | text chứa JSON object | Không / `{}` | ≤16 KiB; schema bên dưới |
| `filters` | text chứa JSON object | Không / `{}` | ≤16 KiB |
| `catalog_status` | text chứa JSON object | Không / `{}` | ≤1 KiB |

Không gửi `body_shape`, confidence hoặc reliability trong endpoint ảnh. Nhãn và độ tin cậy được lấy từ pipeline hiện có. Thiếu ảnh → 422; muốn gợi ý không ảnh thì gọi `/v1/recommendations`. Ảnh hợp lệ nhưng không đủ thông tin → 200, `analysis.predicted_shape="unknown"`, vẫn xếp hạng theo sở thích.

Field multipart lớn hơn giới hạn parser của framework (hiện 1 MiB/field text) có thể bị từ chối 400 trước khi route xử lý. Giới hạn 512 KiB của `products` nằm dưới giới hạn đó. Backend nên giới hạn tổng request ở gateway và chia catalog thành tập ứng viên hợp lý trước khi gửi; AI chỉ xếp hạng danh sách được gửi.

## Request JSON không ảnh

Các field `products`, `preferences`, `filters`, `catalog_status` là JSON thực, cùng schema như multipart. `products` bắt buộc, ≤2.000 phần tử. Các field JSON lạ bị từ chối. `null` không thay thế được object/array.

Có thêm `body_shape` tùy chọn, mặc định `unknown`: `apple`, `pear`, `hourglass`, `rectangle`, `inverted_triangle`, `unknown`. Nếu khác unknown, response ghi `body_shape_source="user_selected"`; đây là lựa chọn phong cách do người dùng cung cấp, không phải nhãn model hay ground truth.

```json
{
  "products": [
    {
      "product_id": "000123",
      "source": "sql_server",
      "marketplace": null,
      "name": "Váy cổ V mẫu nội bộ",
      "category": "clothing",
      "attributes": {
        "product_type_name": "Dress",
        "colour_group_name": "Black",
        "graphical_appearance_name": "Solid",
        "detail_desc": "v-neck wrap dress",
        "styles": ["casual"],
        "occasions": ["daily"]
      },
      "price": 350000,
      "currency": "VND",
      "image_url": "https://catalog.example/sql/000123.jpg",
      "product_url": "https://catalog.example/sql/000123",
      "availability": "available",
      "merchant_id": null,
      "updated_at": "2026-11-01T09:00:00Z"
    }
  ],
  "preferences": {"product_types": ["Dress"], "colours": ["Black"]},
  "filters": {"max_price": 500000},
  "catalog_status": {"sql_server": "ok", "external": "not_requested"},
  "body_shape": "unknown"
}
```

URL `.example` chỉ là dữ liệu minh họa, không phải link mua đã xác minh. [Bộ request mock đủ 15 sản phẩm](examples/recommendation_35/request.json) gồm SQL Server, Shopee và Lazada; [products.json](examples/recommendation_35/products.json) dùng trực tiếp cho multipart.

## Contract sản phẩm chuẩn hóa

Tên field dùng **snake_case**, phân biệt kiểu số/chuỗi; không tự chuyển PascalCase hay camelCase trong API mới. ID luôn là string, giữ số 0 đầu.

| Field | Kiểu C# gợi ý / JSON | Bắt buộc / mặc định |
|---|---|---|
| `product_id` | `string` | Có, không trắng, ≤200 ký tự; duy nhất trong source/marketplace |
| `source` | `string` enum | Có: `sql_server` hoặc `external` |
| `marketplace` | `string?` enum | External bắt buộc `shopee`/`lazada`; SQL phải null hoặc bỏ |
| `name` | `string` | Có, không trắng, ≤200 ký tự |
| `availability` | `string` enum | Có: `available`, `unavailable`, `unknown` |
| `category` | `string?` | Không / null, ≤200 ký tự |
| `attributes` | object | Không / `{}`; chỉ các field trong bảng dưới |
| `price` | `decimal?` / number | Không / null; hữu hạn, ≥0; không nhận string, bool, NaN/Infinity |
| `currency` | `string` | Không / `VND`; bản này chỉ hỗ trợ VND, không tự đổi ngoại tệ |
| `image_url`, `product_url` | `string?` URL | Không / null; URL tuyệt đối HTTP(S); AI không tải/kiểm tra link |
| `merchant_id` | `string?` | Không / null; ≤200 ký tự |
| `updated_at` | `string?` | Không / null; ≤100 ký tự, Backend nên gửi ISO-8601 UTC; hiện AI chỉ chuyển tiếp, chưa kiểm tra độ mới |

`availability=available` phải được Backend xác định từ **được phép hiển thị và còn hàng**, không chỉ `IsPublished=true`. AI loại `unavailable` và `unknown`. Giá/URL chưa có giữ null, không bịa dữ liệu. Thiếu giá bị loại nếu có lọc khoảng giá. Backend phải quyết định cách hiển thị/mua khi `product_url=null`.

Khóa truy vết response: `sql_server:<product_id>` hoặc `external:<marketplace>:<product_id>`. `product_id` response vẫn là ID gốc. ID marketplace phải gồm shop/variant nếu API nguồn chỉ đảm bảo ID duy nhất trong shop. Trùng `product_key` trong cùng request: giữ bản **đầu tiên**, cảnh báo `duplicate_product_keys_first_wins`; Backend nên gộp snapshot trước khi gửi. Không tự nhận diện cùng một sản phẩm được bán ở hai nguồn khác nhau.

| Thuộc tính | Kiểu / mặc định | Ý nghĩa |
|---|---|---|
| `product_type_name` | string? / null | Loại, ví dụ `Dress`, `Blouse`, `Skirt`, `Trousers`, `Top`, `T-shirt` |
| `colour_group_name` | string? / null | Màu, ví dụ `Black`, `White` |
| `graphical_appearance_name` | string? / null | Họa tiết, ví dụ `Solid` |
| `detail_desc` | string / `""`, ≤4.000 ký tự | Mô tả có căn cứ từ nguồn |
| `styles`, `occasions` | string[] / `[]` | Phong cách/dịp dùng, ví dụ `casual`, `daily` |

String thuộc tính đơn ≤200 ký tự. Mỗi danh sách ≤50 string không trắng, mỗi string ≤200 ký tự. Bản này so khớp Unicode NFKC, không phân biệt hoa/thường; **không tự dịch hay nhận diện đồng nghĩa**. Quy tắc dáng hiện dùng tên loại/từ khóa tiếng Anh có sẵn; Backend cần ánh xạ thuộc tính tương ứng bằng thông tin có thật, không suy nhãn phù hợp dáng cho sản phẩm.

## Sở thích, bộ lọc và lỗi nguồn

`preferences`: `product_types`, `colours`, `patterns`, `keywords`, `styles`, `occasions`; tất cả string[], mặc định `[]`, giới hạn như trên. Nhiều giá trị trong cùng chiều là OR; mỗi chiều chỉ cộng điểm một lần. `keywords` khớp cụm từ nguyên trong mô tả sau chuẩn hóa dấu câu. Sở thích là ưu tiên mềm; thiếu thuộc tính → không có điểm khớp, không tự loại sản phẩm.

`filters`: `min_price`/`max_price` number|null (hữu hạn ≥0, min≤max); `categories` string[]; `sources` array `sql_server`/`external` (≤2); `exclude_product_keys` string[]. Các bộ lọc kết hợp AND, không nới bộ lọc để đủ 10.

`catalog_status`: `sql_server` mặc định `ok`, `external` mặc định `not_requested`; mỗi giá trị thuộc `ok`, `error`, `not_requested`. Backend nên gửi rõ cả hai. `error` loại toàn bộ sản phẩm nguồn tương ứng, kể cả danh sách cũ đi kèm, và thêm `<source>_catalog_error`. Lỗi Shopee/Lazada một phần: Backend gộp phần còn dùng được, đặt external=`ok`; cảnh báo lỗi từng connector thuộc trách nhiệm Backend, bản v1 chưa có trạng thái từng marketplace. `not_requested` nhưng vẫn có sản phẩm: vẫn xếp hạng và thêm cảnh báo không nhất quán.

Cả hai nguồn lỗi hoặc catalog rỗng hợp lệ → 200, `status="insufficient_matches"`, `returned_count=0`, `items=[]`, kèm cảnh báo. HTTP 200 không có nghĩa là catalog đầy đủ.

## Response và điểm số

[Response Top 10 mẫu](examples/recommendation_35/response.json) và [schema OpenAPI](examples/recommendation_35/openapi.json) được xuất từ service. Response ví dụ rút còn một sản phẩm của request phía trên:

```json
{
  "api_version": "1.0",
  "engine_version": "recommendation_3.5_unified_v1",
  "status": "insufficient_matches",
  "requested_count": 10,
  "returned_count": 1,
  "eligible_count": 1,
  "warnings": ["heuristic_score_not_probability", "styling_rules_not_verified", "no_external_embeddings_used"],
  "catalog_status": {"sql_server":"ok", "external":"not_requested"},
  "body_shape": "unknown",
  "body_shape_source": "unknown",
  "shape_verified": false,
  "score_is_probability": false,
  "analysis": null,
  "items": [{
    "rank": 1, "product_key": "sql_server:000123", "product_id": "000123",
    "source": "sql_server", "marketplace": null, "name": "Váy cổ V mẫu nội bộ",
    "category": "clothing",
    "attributes": {"product_type_name":"Dress", "colour_group_name":"Black", "graphical_appearance_name":"Solid", "detail_desc":"v-neck wrap dress", "styles":["casual"], "occasions":["daily"]},
    "price": 350000, "currency":"VND",
    "image_url":"https://catalog.example/sql/000123.jpg",
    "product_url":"https://catalog.example/sql/000123",
    "availability":"available", "merchant_id":null, "updated_at":"2026-11-01T09:00:00Z",
    "score":45.045045,
    "reason":"Khớp sở thích product_types. Khớp sở thích colours.",
    "score_breakdown":{"preference_points":5.0,"shape_points":0.0}
  }]
}
```

`status`: `ok` khi đủ 10, còn lại `insufficient_matches`. Counts/rank là integer; `score` là number [0,100], `reason` là string tiếng Việt, không phải HTML. Item bao gồm contract sản phẩm và các field xếp hạng trên. Trả tối đa 10, không lặp để bù số lượng.

Trọng số: loại=3, màu=2, họa tiết=1, từ khóa=1, phong cách=2, dịp=2. Điểm dáng tự chọn tối đa 0,1; dự đoán tối đa `0,05 × softmax × reliability_multiplier` (low=0,25; medium=0,6; high=1). Chỉ cộng theo tỷ trọng các rule có mô tả/loại khớp. `score = round(100 × (preference_points + shape_points) / 11,1, 6)`. Thứ tự giảm theo score, hòa điểm theo ID gốc rồi product_key. Không có điểm thưởng nguồn, giá, quảng cáo hay độ phổ biến. Không dùng embedding H&M cho ID SQL/Shopee/Lazada chưa có ánh xạ. Ranker đa nguồn là baseline heuristic, chưa phải model Recommendation đã train hay bản diversity H&M.

`analysis=null` khi không ảnh. Với ảnh, object có:

| Field | Kiểu / ý nghĩa |
|---|---|
| `predicted_shape` | enum 5 dáng hoặc `unknown` |
| `confidence` | number [0,1] hoặc null; softmax, **không phải Accuracy** |
| `reliability_level` | `low`, `medium`, `high`, heuristic chưa hiệu chỉnh |
| `prediction_kind` | `reference_prediction` hoặc `unknown` |
| `shape_verified`, `confidence_is_accuracy` | luôn false |
| `image_processing` | `{status:string, rgb_invoked:bool, reasons:string[]}` |
| `warnings`, `warning_codes`, `unknown_reasons` | string[]; chuyển cảnh báo cần thiết tới người dùng |

## Mã lỗi

Lỗi v1: `{"detail":{"code":"...","message":"...","errors":[...]}}`; `errors` tùy chọn gồm `loc`, `type`, `msg`. Không phụ thuộc vào nội dung message để xử lý. Parser multipart có thể trả `{"detail":"..."}` với 400. Không thay đổi định dạng lỗi legacy.

| HTTP | code | Trường hợp / xử lý |
|---|---|---|
| 400 | parser detail string | Multipart/boundary sai hoặc giới hạn parser; sửa request |
| 413 | `image_too_large`, `catalog_payload_too_large`, `field_too_large` | Giảm ảnh/catalog/JSON field |
| 415 | `unsupported_image_type` | MIME không hỗ trợ |
| 422 | `invalid_contract` | Thiếu ảnh/products, sai kiểu, ID số, nguồn/marketplace sai, âm/NaN, field JSON lạ |
| 422 | `invalid_json` | JSON text multipart sai |
| 422 | `empty_image`, `invalid_image` | Ảnh rỗng/hỏng/động/quá nhiều pixel |
| 503 | `model_unavailable` | Nạp session model/catalog thất bại; kiểm tra weights, có thể retry có giới hạn |
| 500 | `analysis_failed` | Lỗi inference; chi tiết chỉ ở log server |

JSON không ảnh không nạp model/catalog H&M. API có ảnh hiện tái sử dụng toàn bộ session 3.4/v2 để giữ preprocessing/chính sách cũ; vì vậy **vẫn cần catalog/embedding H&M có sẵn**, dù kết quả H&M trung gian không được dùng cho xếp hạng đa nguồn. Đây là phụ thuộc triển khai còn cần tách sau, không được xóa artifacts.

## C# gọi thử

[IntegrationClient.cs](examples/recommendation_35/IntegrationClient.cs) là mẫu Console nhận URL AI, đường dẫn ảnh và file request JSON. Serialize JSON bằng `System.Text.Json`; nếu DTO PascalCase, dùng `[JsonPropertyName]` hoặc naming policy snake_case của phiên bản .NET phù hợp. Với `decimal?`, gửi JSON number. Không truyền null cho object mặc định.

```powershell
curl.exe http://127.0.0.1:8000/health
curl.exe -X POST http://127.0.0.1:8000/v1/recommendations -H "Content-Type: application/json" --data-binary "@examples/recommendation_35/request.json"
curl.exe -X POST http://127.0.0.1:8000/v1/analyze-and-recommend --form "image=@uploads/body_test_01.jpg;type=image/jpeg" --form "products=<examples/recommendation_35/products.json" --form "preferences=<examples/recommendation_35/preferences.json" --form "catalog_status=<examples/recommendation_35/catalog_status.json"
```

## Backend cần triển khai gì để nối ngay?

1. Một endpoint ứng dụng, đề xuất `POST /api/v1/fashion/recommendations`, nhận ảnh/sở thích của người dùng; kiểm tra quyền truy cập và giới hạn upload.
2. Service C# đọc EF Core/SQL Server, lọc xuất bản/tồn kho, ánh xạ contract trên; lấy ứng viên từ connector marketplace được cấp phép nếu có. Nếu lỗi nguồn ngoài, gửi SQL cùng `catalog_status.external="error"`.
3. Dùng HttpClient gọi endpoint AI tương ứng, chuyển trả Top 10 cùng cảnh báo/nguồn/ID. Đặt timeout thử nghiệm 180–240 giây vì lần đầu nạp model chậm; timeout này chưa phải SLA production. Không tự nâng confidence thành độ chính xác.
4. Không bắt buộc thêm endpoint catalog cho AI trong mô hình push này. `GET /api/v1/recommendation-products?availableOnly=true` chỉ là lựa chọn nếu nhóm muốn tái sử dụng catalog; AI hiện **chưa có pull connector** cho endpoint đó.
5. Trước mua hàng phải đọc lại giá/tồn kho từ Backend/nguồn. Endpoint xác nhận giá/tồn kho tùy thiết kế C#, không do AI thực hiện.

AI prototype chưa có service authentication/rate limiting. Giữ trên mạng nội bộ, đặt auth/gateway ở Backend khi triển khai; không mở trực tiếp cho Internet. Một worker cache model và serialize inference bằng lock, health vẫn đáp ứng. Ảnh/trace tạm được dọn sau request bình thường/lỗi; crash cứng chưa có janitor. Không có benchmark tải dài hạn hay xác nhận triển khai C# thật trong lần bàn giao này.

## Chạy lại kiểm thử

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_unified_recommendation.py -v
.\.venv\Scripts\python.exe -X utf8 -B test_unified_recommendation_http.py
```

HTTP runner tự chạy/dừng Uvicorn trên cổng local trống, lưu bằng chứng vào `validation/recommendation_35/<timestamp_uuid>/`. Mock chỉ là JSON catalog, không phải SQL Server hoặc marketplace thật, không tạo nhãn train. Xem [báo cáo bàn giao](RECOMMENDATION_35_HANDOFF_VI.md) cho test và phần chưa xác minh.
