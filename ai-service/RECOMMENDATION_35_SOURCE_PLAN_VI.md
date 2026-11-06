# Recommendation 3.5 — nguồn sản phẩm và dữ liệu train

**Cập nhật 01/11/2026:** đã bổ sung API push-catalog và xếp hạng đa nguồn.
Xem [contract tích hợp C#](API_RECOMMENDATION_35_CSHARP_VI.md) và
[báo cáo chạy thật/test/giới hạn](RECOMMENDATION_35_HANDOFF_VI.md).
Các mục kế hoạch bên dưới là trạng thái trước cập nhật này; connector ngoài và training vẫn chưa triển khai.

## Đã chuẩn bị

Module product_sources.py định nghĩa contract chung:

product_id, source, name, category, attributes, price, image_url, product_url, availability

Có thêm merchant_id, currency, updated_at và namespaced_id để truy vết.
SqlServerBackendAdapter chỉ nhận JSON do Backend C# trả về; không có SQL driver,
connection string hoặc truy cập database. ExternalCatalogAdapter chỉ chuẩn hóa
payload đã được connector hợp lệ lấy về; không gọi Shopee/Lazada.
fetch_external_catalog() fail-closed khi chưa cấu hình connector.

attach_source_metadata() enrich Top-N baseline mà không đổi thứ tự ranking. Item
thiếu registry nhận source=unknown, product_url=null và purchaseable=false; không
tự bịa link mua.

Chạy test:

    Set-Location C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service
    .\.venv\Scripts\python.exe -X utf8 -B -m unittest tests.test_product_sources -v

## Baseline giữ nguyên

Không sửa catalog.py, engine.py, rules.json, products.csv hoặc product_emb.npy.
Baseline hiện là preference-first heuristic, shape rules và cosine similarity.
Catalog H&M hiện không có price/image URL/product URL/stock thực, nên không thể
gắn link mua hợp lệ nếu không có source registry bổ sung.

## Contract Backend C# đề xuất

Backend có thể cung cấp endpoint read-only, ví dụ:

    GET /api/v1/recommendation-products?availableOnly=true

Backend chịu trách nhiệm EF Core/SQL Server, authorization, IsPublished,
canonical image/product URL, availability và updated_at. AI service chỉ gọi HTTP
tới Backend sau khi endpoint và authentication contract được triển khai.
Hiện source Backend chưa có endpoint recommendation-products tương ứng.

## External API conditions

Không scrape website hoặc tự tạo URL tìm kiếm để coi là link mua. Cần API/
affiliate/catalog access hợp lệ, credentials ngoài git, quyền sử dụng dữ liệu,
mapping ID/name/category/attributes/price/image/product URL/availability,
rate-limit/timeout/cache/provenance và xử lý hết hàng/URL hết hạn.
Chưa gọi API ngoài vì chưa có credentials/quyền truy cập.

## Model recommendation riêng sau này

Kiến trúc đề xuất: image/body representation + fashion profile/preferences +
product attributes/image -> user/context encoder -> pairwise hoặc listwise
relevance score -> hard filters -> diversity/dedup -> Top-N.

Baseline phải giữ để so sánh: heuristic-only, embedding-only, heuristic plus
embedding, và model train riêng. Body shape chỉ được dùng khi có ground truth
hoặc reliability đã được xác minh.

## Dữ liệu cần bổ sung trước khi train

- Product snapshots có ID ổn định, category/style/occasion, giá, ảnh, URL,
  availability và timestamp.
- User context có consent; impression/click/save/like/open/purchase nếu hợp lệ.
- Negative sampling rõ ràng; impression không click không mặc định là dislike.
- Split theo user và thời gian để tránh leakage.
- Relevance/pairwise labels được review; body-shape ground truth độc lập nếu dùng.
- Xử lý bias vị trí, sponsored, nguồn và cold-start.

Không dùng tên file, source, giá hoặc heuristic output làm nhãn đúng giả.

## Trạng thái

- SQL adapter: đã chuẩn bị, chưa kết nối Backend.
- External adapter: đã chuẩn bị contract, chưa gọi API.
- Heuristic/embedding baseline: giữ nguyên.
- Source-aware enrichment: đã có helper và test độc lập, chưa thay API pipeline.
- Model train riêng: chưa train, dữ liệu nhãn chưa đủ.
- FE/BE/DB: không sửa.
