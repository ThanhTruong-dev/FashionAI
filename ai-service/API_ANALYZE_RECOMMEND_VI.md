# FastAPI bước 3.4–3.5

API dùng nguyên pipeline `ai_stylist_v2`, không train hoặc sửa checkpoint/dataset/website/CSDL. Endpoint nhận **bytes ảnh upload**, không nhận đường dẫn file của server.

## Khởi động trên laptop

Các dependency web đã được bổ sung vào `.venv` hiện tại; phiên bản thư viện ML cũ được giữ nguyên. Dùng môi trường đã chạy được CLI v2, không tạo lại `.venv`.

```powershell
Set-Location 'C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service'
.\.venv\Scripts\python.exe -X utf8 -B -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

- Endpoint: `POST http://127.0.0.1:8000/analyze-and-recommend`.
- Liveness: `GET http://127.0.0.1:8000/health` → `{"status":"ok"}`. Health không xác nhận model đã nạp.
- Swagger/OpenAPI: `http://127.0.0.1:8000/docs`, `http://127.0.0.1:8000/openapi.json`.
- Giữ nguyên `POST /analyze-body` và `/clip-score`: hiện vẫn trả 501 như trước.

Model/catalog nạp lười khi request hợp lệ đầu tiên cần dùng, rồi tái sử dụng trong process. YOLO/ResNet/MobileNet tiếp tục dùng cache có sẵn trong session v2. Request đầu có thể lâu hơn. Dùng một worker trên laptop; nhiều worker sẽ nhân bản bộ model/catalog trong RAM. Các lượt inference được tuần tự hóa trong worker để không đua cache hoặc YOLO, trong khi `/health` vẫn chạy qua event loop.

## Backend ASP.NET Core cần gửi gì?

Gửi `multipart/form-data`, để HTTP client tự tạo multipart boundary:

| Trường | Kiểu | Bắt buộc | Nội dung |
|---|---|---|---|
| `image` | File nhị phân | Có | JPEG/PNG/WEBP tĩnh, MIME `image/jpeg`, `image/png`, `image/webp`; tối đa 10 MiB, 20 triệu pixel |
| `preferences` | Chuỗi UTF-8 JSON | Không | Object theo mẫu bên dưới; bỏ trống, `{}` hoặc `null` đều được |

Ví dụ **giá trị chuỗi** của form field `preferences`:

```json
{
  "preferences": {
    "product_types": ["Dress", "Blouse"],
    "colours": ["Black", "White"],
    "patterns": ["Solid"]
  },
  "filters": {"audiences": ["Ladieswear", "Divided"]},
  "liked_product_ids": [],
  "exclude_product_ids": []
}
```

`preferences` ở ngoài là tên **form field**, còn `preferences` bên trong JSON là nhóm sở thích của Recommendation Engine. Có thể dùng nguyên file `experiments/ai_stylist_v2/preferences.example.json`. Không gửi thêm `body_shape`, confidence, reliability, `image_path` hay URL ảnh server; AI tự lấy nhãn từ ảnh. Mã sản phẩm là chuỗi, giữ số 0 đầu. Các giá trị loại/màu/họa tiết phải tồn tại trong catalog. JSON sở thích tối đa 16 KiB.

Trong C#, dùng `MultipartFormDataContent`: một `StreamContent` tên `image` có Content-Type ảnh tương ứng, và một `StringContent` tên `preferences` chứa JSON. API không yêu cầu gửi trường HTML/report hoặc đường dẫn nguồn.

## Ví dụ gọi bằng PowerShell

Dùng `curl.exe` để tương thích cả Windows PowerShell 5.1 và PowerShell 7. Mở terminal thứ hai tại `ai-service`:

```powershell
curl.exe http://127.0.0.1:8000/health
curl.exe --request POST http://127.0.0.1:8000/analyze-and-recommend --form "image=@uploads/body_test_01.jpg;type=image/jpeg" --form "preferences=<experiments/ai_stylist_v2/preferences.example.json"
```

`preferences=<...json` đọc nội dung file vào field văn bản, không gửi nó thành file ảnh thứ hai. Bỏ toàn bộ `--form "preferences=..."` nếu không có sở thích. Không tự đặt `Content-Type: multipart/form-data` vì curl cần thêm boundary.

## Ví dụ Python

`httpx` đã cài để kiểm thử; runtime API không phụ thuộc vào HTTP client này.

```python
from pathlib import Path
import httpx

tastes = Path("experiments/ai_stylist_v2/preferences.example.json").read_text(encoding="utf-8")
with Path("uploads/body_test_01.jpg").open("rb") as image:
    response = httpx.post(
        "http://127.0.0.1:8000/analyze-and-recommend",
        files={"image": ("body.jpg", image, "image/jpeg")},
        data={"preferences": tastes},
        timeout=180,
        trust_env=False,
    )
response.raise_for_status()
result = response.json()
print(result["predicted_shape"], result["reliability_level"])
print(result["recommendations"]["items"][0])
```

## Backend nhận gì?

- `status`: hoàn tất hoặc thiếu sản phẩm sau bộ lọc.
- `image_processing`: trạng thái ảnh, có chạy RGB không, lý do quyết định cuối của v2.
- `predicted_shape`: `apple`, `pear`, `hourglass`, `rectangle`, `inverted_triangle`, hoặc `unknown`.
- `confidence`: softmax gốc hoặc null; **không phải Accuracy**.
- `reliability_level`: high/medium/low theo heuristic chưa hiệu chỉnh, không phải mức chắc chắn đã kiểm chứng.
- `prediction_kind`, `shape_verified=false`, `confidence_is_accuracy=false`, cảnh báo tiếng Việt, mã cảnh báo và lý do unknown.
- `recommendation_mode`: dùng nhãn tham khảo + sở thích hoặc chỉ sở thích.
- `recommendations`: số yêu cầu/số thực trả, chính sách trọng số dáng, đối chứng tắt dáng, cảnh báo và `items`.
- Mỗi item: `product_id`, `name`, `attributes`, `ranking_score`, `score_breakdown`, `reasons`, `shape_influence`. Giữ dữ liệu H&M gốc, không có giá hoặc URL ảnh tự tạo. Điểm ranking 100 không phải 100% phù hợp.

- Bổ sung tương thích: `selection_score`, `diversity` trên mỗi item và `recommendations.diversity_summary`. Hạng cuối xét phạt mềm độ giống trong cùng mức khớp sở thích; `ranking_score` gốc không nhất thiết giảm dần theo hạng chọn. Điểm chọn không phải xác suất, và cosine không xác nhận sản phẩm trùng. Cùng chính sách đa dạng được dùng trong đối chứng có/không có dáng.

Ảnh có nội dung hợp lệ nhưng không đủ thông tin phân loại (không người/nhiều người/thiếu thân) có thể trả **HTTP 200**, `predicted_shape=unknown` cùng gợi ý theo sở thích. Backend phải đọc `image_processing`, không dùng riêng HTTP 200 để kết luận ảnh đã phân loại được. Low-confidence vẫn dùng trọng số phong cách nhỏ theo v2. Không suy 5 dáng từ hai tỷ lệ MobileNetV3.

Nếu bộ lọc còn ít hơn 10 sản phẩm, API trả số thực với trạng thái thiếu kết quả; không bịa sản phẩm hay nới bộ lọc. Nhãn tham khảo không xác nhận hình thể thật, đặc biệt khi đồ rộng, che khuất hoặc tạo dáng.

## Lỗi và dữ liệu tạm

| HTTP | Trường hợp |
|---|---|
| 413 | File ảnh vượt 10 MiB |
| 415 | MIME không thuộc JPEG/PNG/WEBP |
| 422 | Thiếu file, ảnh rỗng/hỏng/động/quá nhiều pixel, JSON hoặc giá trị sở thích sai |
| 503 | Không khởi tạo được session model/catalog |
| 500 | Lỗi inference/hệ thống; thông tin chi tiết chỉ nằm trong log server |

Lỗi xử lý chủ động trả `{"detail":{"code":"...","message":"..."}}`. Lỗi thiếu/sai kiểu field do FastAPI trả 422 theo định dạng validation mặc định.

Ảnh upload, RGB, pose, mask, silhouette, tensor và HTML/JSON trung gian của **cả ba tầng pipeline** chỉ tồn tại trong thư mục request `_api_...` dưới các thư mục uploads tương ứng và được dọn khi request hoàn tất hoặc phát sinh lỗi. Upload spool của framework cũng được đóng. Tên file do client gửi không được dùng làm đường dẫn. JSON công khai không trả đường dẫn server, hash ảnh hoặc link trace. Không có chế độ lưu ảnh lâu dài mặc định. Việc tiến trình bị kill/crash giữa request không bảo đảm chạy cleanup; hiện chưa có cơ chế lưu/khôi phục request hoặc quét dữ liệu tồn dư sau crash.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_analyze_recommend_api.py -v
.\.venv\Scripts\python.exe -X utf8 -B .\test_analyze_recommend_http.py
```

Lệnh thứ hai tự mở Uvicorn local cổng 8011, chạy HTTP bằng model thật, kiểm tra cleanup rồi dừng process do nó tạo. Không chạy trên cổng đang có service khác. Chỉ lưu JSON kết quả và log kiểm thử trong `validation/api_analyze_and_recommend_v1/<timestamp_uuid>/`, không lưu ảnh upload. Không tính Accuracy/MAE.

File triển khai: `app/main.py`, route/schema body_shape có sẵn, `app/models/model_loader.py`, adapter `app/services/analyze_recommend_service.py`. Không sao chép thuật toán v2. `requirements.txt` giữ khai báo dependency web đã có; `requirements-api-test.txt` bổ sung HTTP client dành cho test. Môi trường inference vẫn cần các thư viện và trọng số của pipeline đã chạy trước đó.
