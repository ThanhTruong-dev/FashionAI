# Báo cáo kiểm thử Recommendation FashionAI — 08/11/2026

## Phạm vi và môi trường

Tiếp tục kiểm thử từ bản sửa contract `index_group_name`; không triển khai lại các
chức năng đã có. Kiểm thử bằng HTTP, Docker và module API frontend thật, không dùng
Computer Use và không thực hiện thao tác Chrome.

Stack test là `fashionai-onboarding`, server SQL riêng `onboarding-sql,1433`, volume
`fashionai-onboarding_onboarding_sql`. Mỗi lượt integration tạo database mới có tên
`fashionai_contract_test_<hex>`. Backend kiểm thử chạy tạm trên cổng 15001; backend
gây lỗi đọc SQL chạy tạm trên 15002. FastAPI dùng cổng 18000 của stack test.

Script kiểm tra nhãn project Docker, tên volume, địa chỉ SQL và cổng trước khi tạo
dữ liệu. Helper .NET chỉ chấp nhận `127.0.0.1,11433` và tên database test đúng mẫu;
nếu database đã tồn tại thì từ chối, không reset. Chỉ áp dụng 6 migration sẵn có.
Không mở connection hoặc chạy request vào database chính của stack `fashionai`.

## Nguyên nhân và thay đổi

### Contract đã sửa ở lượt trước, được giữ nguyên

H&M thực sự có cột CSV `index_group_name`. `catalog_hybrid.csv_candidates` đưa trường
này vào attributes; bộ lọc dùng nó để nhận biết Baby/Children. Schema FastAPI trước
đây không khai báo trường đó trong khi `extra='forbid'`, nên serialize response thất
bại với `ResponseValidationError/extra_forbidden` và trả HTTP 500.

Đã bổ sung `index_group_name: Text | None` trong schema `Attributes` và
`IndexGroupName = null` trong DTO .NET `ProductAttributes`. Merchant không có dữ liệu
audience thì giữ null, không gán Ladieswear hoặc một giá trị giả. Các trường lạ khác
vẫn bị từ chối. Không cần thay schema SQL hoặc tạo migration mới.

### Regression metadata: nguyên nhân và bản sửa cuối

Test `test_missing_metadata_safety` có sản phẩm thiếu mô tả; tên sản phẩm được dùng
làm fallback. Bộ chuẩn hóa mô tả tiếng Việt sang tiếng Anh làm chuỗi mô tả sau chuẩn
hóa khác tên ban đầu và dài hơn. Kiểm tra thiếu metadata trên chuỗi đã chuẩn hóa vì
vậy trả false, khiến lý do không có cảnh báo “Thông tin chi tiết phom dáng còn hạn chế.”

Sửa tại `ai-service/app/services/recommendation_scorer.py`: xét thêm mô tả từ dữ liệu
nguồn trước khi dịch/chuẩn hóa; nếu không có mô tả hoặc chỉ lặp lại tên sản phẩm thì
đánh dấu hạn chế. Chỉ cờ `is_metadata_limited` và lời giải thích thay đổi. Input model,
vector đặc trưng, xác suất, điểm, bonus, chọn Top 3 và thứ tự không thay đổi.

Đã dựng lại mã scorer trước sửa trong bộ nhớ và kiểm SHA-256 khớp snapshot ban đầu.
So sánh sáu trường hợp apple/pear/hourglass/rectangle/inverted_triangle/unknown: toàn
bộ response sau khi bỏ trường `reason` giống hệt trước sửa, gồm điểm, thứ tự,
attributes và URL ảnh. Không train hoặc ghi checkpoint.

### Công cụ kiểm thử được hoàn thiện

| File | Nội dung |
|---|---|
| `ai-service/app/services/recommendation_scorer.py` | Sửa cờ metadata dùng trong giải thích. |
| `ai-service/tests/test_recommendation_attribute_contract.py` | Thêm hai test: title fallback vẫn hạn chế sau dịch; mô tả thật không bị gắn nhãn nhầm. |
| `scripts/verify_recommendation_regression.py` | Chạy 14 module regression về inference/API; không chạy test training. |
| `scripts/RecommendationTestDatabase/` | Helper tạo database test mới, guard cổng/tên và từ chối reset. |
| `scripts/verify_recommendation_docker.py` | Test Merchant, H&M, trộn nguồn, SQL lỗi, ảnh/hash, history, sáu dáng và multipart. Lưu bằng chứng từng bước. |
| `scripts/verify_recommendation_frontend.mjs` | Bundle và thực thi chính `recommendService.js`, account service, feature flag và Axios interceptors với HTTP thật. |
| README/hướng dẫn cài đặt | Cập nhật trạng thái kiểm thử và liên kết báo cáo này. |

Lỗi gửi số đo ở script trước là dùng form-urlencoded với endpoint chỉ nhận multipart.
Script đã chuyển sang multipart đúng như frontend; không sửa endpoint để nới contract.
Fixture Merchant lấy đúng tên hiển thị category/style từ master-data API.

## Kiểm thử tích hợp và bằng chứng

Merchant fixture là **sản phẩm QA được tạo bằng Merchant API**, lưu vào SQL test thật.
Ảnh là byte JPEG thật từ bộ H&M local và metadata tương ứng, không phải placeholder
hoặc ảnh AI tạo. Tên có `[QA fixture]`; đây không phải sản phẩm bán thật hay dữ liệu
huấn luyện. Ảnh upload được phục vụ qua `/uploads/products/` của backend test.

| Trường hợp | Điều kiện được kiểm tra |
|---|---|
| SQL trống → H&M | Database mới có `Products=0`, `ExternalProducts=0`; API catalog xác nhận 0; request `source=all` trả đúng 3 H&M. |
| Merchant → SQL → Backend → AI | Tạo 3 sản phẩm qua API HTTP 201; đọc lại qua catalog SQL; `filters.sources=[sql_server]` trả đúng 3 ID Merchant vừa tạo. |
| Xếp hạng chung tự động | Client chỉ gửi preferences/filters/source, không gửi catalog H&M. Backend tự bật hợp nhất H&M; kết quả có cả `sql_server` và `csv`. |
| SQL lỗi → H&M | Tạo principal chỉ trong SQL test, DENY SELECT trên `dbo.products`; bảng session/auth vẫn dùng được. Request đi qua auth thật, SQL thực sự báo lỗi quyền đọc, sau đó trả Top 3 H&M HTTP 200. |
| Cảnh báo SQL | Response có `catalog_status.sql_server=error`, `sql_server_catalog_error`; log backend có `Continuing with H&M Catalog fallback`. Không thay lỗi SQL bằng catalog giả. |
| Sáu trạng thái dáng | Gọi FastAPI thật với 5 dáng và unknown; mỗi lần đúng 3 sản phẩm có ảnh. |
| Số đo multipart | Backend → FastAPI nhận số đo 90/70/100 qua multipart và trả Top 3 có ảnh. |
| Lịch sử | Request trộn có `X-Analysis-Request-Id`; đọc history trả đủ 3 item. |
| Frontend JSON và multipart | Chạy module client thực của React bằng Node, dùng session test; Axios gọi .NET rồi FastAPI thật, nhận 3 outfit, `isMock=false`, engine Random Forest đúng. |
| HTML/CORS | Frontend Docker trả HTTP 200; preflight cho origin `http://localhost:13000` hợp lệ. |

Ca trộn dùng keyword QA để chứng minh Merchant có thể đứng trong Top 3 và filter loại
hai Merchant fixture còn lại để quan sát cả hai nguồn trong một kết quả. Không ép
quota theo nguồn hoặc sửa điểm/ranking của hệ thống. Fixture sử dụng ảnh khác các
H&M item đang nằm trong Top 3 của ca catalog trống, tránh tự tạo bản sao ảnh trong ca đó.

Mọi Top 3 được kiểm tra rank 1/2/3, đúng 3 product key khác nhau, URL ảnh khác nhau;
ảnh HTTP 200, giải mã được và hash khớp file gốc hoặc byte đã upload. Trong cùng một
response, ba SHA-256 phải khác nhau. H&M đối chiếu ID/ảnh và audience từ CSV; regression
có ca `Baby/Children` bị loại. Không tạo giá hoặc link mua hàng giả cho H&M.

Client frontend được chạy trong Node với storage shim và cấu hình cổng test 15001;
các API không được mock. Đây là kiểm thử HTTP/module client thực, không phải kiểm thử
render, layout hoặc thao tác UI trong trình duyệt. Các account test sử dụng quota
nghiệp vụ thật; không nới xác thực hoặc quota để test.

## Kết quả và cách chạy lại

Bộ regression: **123 PASS, 0 FAIL, 0 ERROR, 0 SKIP** — gồm 121 test trước đó và hai
test metadata mới. Test từng lỗi trước đây đã PASS. Các test cố ý mô phỏng model lỗi
vẫn xác nhận API báo lỗi đúng; không bật fallback heuristic để che lỗi model.

Integration đã xác nhận **13/13 ca Top 3**: 11 response Backend/FastAPI và hai response
qua module frontend thật. Tổng cộng 39 lượt tải ảnh trong các ca này trả HTTP 200;
mỗi response có ba product key, URL và SHA-256 ảnh khác nhau. HTTP 500 do contract
không còn xuất hiện trong các luồng đã kiểm thử.

Lượt cuối dùng database `fashionai_contract_test_7da8a4f67199`, ban đầu có 0 product
và 0 external product. Kết quả trộn quan sát được: `sql_server:1`, `csv:0704690001`,
`csv:0934727001`, lần lượt là một Merchant và hai H&M. Script xác nhận `body_shape`
trong JSON .NET là `rectangle`, không dùng nhầm tên camelCase khiến server nhận unknown.

Phạm vi SQL lỗi là lỗi đọc catalog thực sự (permission denied), không phải tắt toàn
bộ server SQL. Xác thực/session vẫn cần SQL; báo cáo không tuyên bố rằng đăng nhập
hoặc session validation hoạt động khi cả server SQL ngừng chạy.

Bằng chứng nằm tại `artifacts/local-test/recommendation-final/`:

- `regression-summary.json`, `regression.log`: kết quả 123 test.
- `ranking-comparison.json`: nguồn baseline khớp hash và ranking sáu dáng không đổi.
- `docker-results.json`: database test, từng Top 3, nguồn sản phẩm, URL/hash ảnh,
  cảnh báo SQL, history và kết quả module frontend. Chỉ coi lượt chạy thành công khi
  trường `pass` là true; file lưu từng bước cũng tồn tại khi một lượt test dừng sớm.
- `before.json`: snapshot để kiểm tra source/model/dataset/review không bị sửa ngoài phạm vi.
- `final-summary.json`: tổng hợp 123/123 regression, 13/13 integration và 39 ảnh HTTP 200.
- `safety-guard.json`: helper từ chối tên `fashionai_db` trước khi mở connection.

Đối chiếu cuối: 1.296 file có sẵn ngoài phạm vi sửa giữ nguyên SHA-256, bao gồm toàn bộ
27 file snapshot trong artifact Review V3; bộ 13 model + 10 JSON runtime + 100 ảnh
tiếp tục khớp manifest. Chỉ sáu file có sẵn thay đổi trong lượt này: scorer, test contract,
script integration, README và hai tài liệu cài đặt; các helper/test/report mới được bổ sung
riêng. Không sửa catalog/ranking, dataset gốc, training code hoặc checkpoint.

Từ repository root, với Docker Desktop Linux đang chạy, Node 24, .NET SDK 10 và venv
AI hiện có (có httpx/Pillow):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-FashionAI.ps1
dotnet build .\scripts\RecommendationTestDatabase\RecommendationTestDatabase.csproj
.\ai-service\.venv\Scripts\python.exe -B .\scripts\verify_recommendation_regression.py
.\ai-service\.venv\Scripts\python.exe -B .\scripts\verify_recommendation_docker.py
```

Module frontend dùng `frontend/node_modules/rolldown` đã cài theo lockfile. Nếu chưa
có, chạy `npm.cmd ci` tại `frontend` trước. Cổng test 15001/15002 cần trống. Script
tự dừng các backend tạm trong finally; database test, principal test và volume ảnh
được giữ để đối chiếu, không tự xóa dữ liệu. Không đưa `.env.onboarding` hoặc token
vào báo cáo. Không commit/push trong phiên này.

Các container chính không được rebuild/restart để chạy test. Muốn dùng mã mới trên
một môi trường khác cần build/deploy image phù hợp; kết quả báo cáo này áp dụng cho
source hiện tại và các môi trường test đã nêu, không tuyên bố image chính đã được cập nhật.
