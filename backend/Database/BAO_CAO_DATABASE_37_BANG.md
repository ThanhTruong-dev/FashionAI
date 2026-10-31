# Báo cáo xây dựng lại Database FashionAI

Ngày thực hiện: 31/10/2026 (Asia/Saigon).

## 1. Phạm vi và xác minh môi trường

- Chỉ thay đổi mã nguồn trong `backend/` và Database development FashionAI. Không commit/push.
- Cấu hình được đối chiếu: `docker-compose.yml`, `README.md`, launch profiles, factory EF và migration cũ.
- Đích development: `localhost,1433`, database `fashionai_db`, container `fashionai_sqlserver`, dịch vụ Compose `sqlserver`, SQL Server 2022 **Developer**.
- Khi bắt đầu, Docker Desktop chưa hoạt động, container SQL Server FashionAI chưa tồn tại. Instance Windows `DESKTOP-67URN5P\SQLEXPRESS` không có database `fashionai_db` khi truy vấn chỉ đọc; không chỉnh sửa instance này.
- Sau khi khởi động riêng dịch vụ Compose `sqlserver`, xác minh trực tiếp server `8d88fdf3df2f`, edition `Developer Edition (64-bit)` và database chưa tồn tại. Đã tạo mới `fashionai_db` trên đúng container này bằng EF migration; không có bảng legacy thực tế để xóa ở đích đã xác minh.
- Các bảng trong mã nguồn/migration cũ: `Users`, `FashionProfiles`, `Products`, `Posts`, `PostTags`, `ClickLogs`, `Campaigns`. Đây là danh sách từ migration, không phải khẳng định các bảng này đã tồn tại trên server.
- Công cụ `FashionAI.DatabaseTools` chỉ cho phép môi trường Development, tên database và endpoint local đã chỉ định, đồng thời kiểm tra edition Developer trực tiếp từ server. Không có lệnh DROP DATABASE.
- Nếu gặp schema/history khác dự kiến hoặc bất kỳ dữ liệu nghiệp vụ nào trong 7 bảng cũ, công cụ dừng trước khi xóa. Kiểm tra dữ liệu và xóa bảng cũ nằm trong cùng transaction với khóa độc quyền.

## 2. Danh sách đúng 37 bảng

| STT | Bảng | Nội dung và ràng buộc chính |
|---|---|---|
| 1 | `users` | PK id; email unique; password_hash, status, created_at |
| 2 | `roles` | PK id; code unique; name |
| 3 | `user_roles` | PK ghép user_id + role_id; 2 FK |
| 4 | `password_reset_tokens` | FK user; token_hash unique; expires_at, used_at |
| 5 | `user_profiles` | user_id unique/FK tạo quan hệ 1–1; display_name, avatar_url, bio |
| 6 | `fashion_profiles` | user_id unique/FK 1–1; body_shape, budget_min/max, occasion; kiểm tra khoảng ngân sách |
| 7 | `fashion_profile_styles` | PK ghép fashion_profile_id + style_id; 2 FK |
| 8 | `follows` | PK ghép follower_id + following_id; không cho tự follow |
| 9 | `posts` | FK user; caption, visibility, status, created_at |
| 10 | `post_products` | PK ghép post_id + product_id; 2 FK |
| 11 | `post_saves` | PK ghép post_id + user_id; created_at |
| 12 | `post_likes` | PK ghép post_id + user_id; created_at |
| 13 | `comments` | FK post, user, parent comment tùy chọn; không tự tham chiếu chính mình |
| 14 | `post_images` | FK post; image_url; unique post_id + sort_order |
| 15 | `hashtags` | PK id; name unique |
| 16 | `post_hashtags` | PK ghép post_id + hashtag_id; 2 FK |
| 17 | `reports` | FK reporter; chọn đúng 1 đối tượng post hoặc comment; reason, status |
| 18 | `vip_plans` | name, credits_per_period, duration_days, demo_price; kiểm tra giá trị không âm và số ngày dương |
| 19 | `vip_subscriptions` | FK user, plan; starts_at, ends_at, status; kiểm tra thời hạn |
| 20 | `ai_credit_transactions` | FK user, subscription/request tùy chọn; credit_change khác 0; reason |
| 21 | `merchants` | FK owner_user; shop_name, description, status |
| 22 | `product_categories` | name unique; parent_id self-FK tùy chọn; không tự làm cha chính mình |
| 23 | `products` | FK merchant, category; name, price, external_url, status; bổ sung thuộc tính AI ở mục 3 |
| 24 | `product_images` | FK product; image_url; unique product_id + sort_order |
| 25 | `campaigns` | FK merchant; name, start_at, end_at, status; kiểm tra thời hạn |
| 26 | `campaign_products` | PK ghép campaign_id + product_id; 2 FK |
| 27 | `campaign_impressions` | FK campaign; product/user tùy chọn; occurred_at |
| 28 | `campaign_clicks` | FK campaign; product/user/impression tùy chọn; occurred_at |
| 29 | `ai_analysis_requests` | FK user; image_path, status, created_at |
| 30 | `ai_recommendation_runs` | FK request; model_version, preferences_json hợp lệ, created_at |
| 31 | `ai_recommendation_items` | FK run; đúng 1 sản phẩm nội bộ/bên ngoài; unique rank theo run; score, reason |
| 32 | `ai_feedback` | FK user/run; item tùy chọn phải thuộc đúng run; rating 1–5, comment |
| 33 | `saved_outfits` | FK user; run tùy chọn; items_snapshot_json hợp lệ, created_at |
| 34 | `styles` | PK id; name unique; description, is_active |
| 35 | `admin_moderation_actions` | FK admin user; report/target user/merchant tùy chọn; action, created_at |
| 36 | `external_products` | Bảng bổ sung: nguồn, mã nguồn, sản phẩm, liên kết, ảnh, thuộc tính AI; unique source + source_product_code |
| 37 | `ai_recommendation_events` | Bảng bổ sung: FK run/user/item; event_type, session_id, metadata_json, occurred_at |

Tổng theo nhóm ERD: Account & Profile 7, Community 10, VIP & Credits 3, Merchant & Products 8, AI Recommendation 5, Admin & Master Data 2 = 35. Hai bảng bổ sung nâng tổng lên 37.

`__EFMigrationsHistory` là bảng kỹ thuật do EF quản lý, không tính vào 37 bảng nghiệp vụ.

## 3. Sản phẩm và AI Recommendation

### Products

Giữ các cột gốc `id`, `merchant_id`, `category_id`, `name`, `price`, `external_url`, `status`.

Các cột bổ sung:

- `description`, `brand`, `gender`, `garment_type`, `color`, `material`, `pattern`, `fit`.
- `style_id` là FK tùy chọn đến `styles`.
- `sizes_json`, `style_tags_json`, `suitable_body_shapes_json`, `occasions_json`, `seasons_json`, `tags_json`: danh sách đặc trưng, khởi tạo `[]` ở entity.
- `embedding_json`, `embedding_model`: vector đặc trưng dạng JSON và tên/phiên bản model tạo vector.
- `currency` mặc định VND, `is_available`, `created_at`, `updated_at`. DbContext cập nhật `updated_at` khi sửa entity Product/ExternalProduct bằng SaveChanges.

Giá dùng `decimal(18,2)` và CHECK không âm. Score dùng `decimal(18,8)`. JSON dùng `nvarchar(max)` kèm CHECK ISJSON. Index lọc sản phẩm theo status/is_available/category/price; thêm index gender/garment_type, merchant, style và brand.

`external_products` lưu `source`, `source_product_code`, category tùy chọn, name, price, product_url, image_url, currency, status, last_synced_at và cùng bộ thuộc tính AI. Mã sản phẩm chỉ unique **trong từng nguồn**, tránh xung đột giữa các nhà cung cấp.

### Recommendation items, feedback và event

- `product_id` và `external_product_id` đều nullable; CHECK bắt buộc đúng một trong hai có giá trị.
- Giữ `external_product_code` theo ERD như thông tin snapshot; liên kết thực tế được bảo đảm bằng FK `external_product_id`, không dựa vào một chuỗi mã chưa kiểm chứng. Item nội bộ không được có external_product_code.
- Unique `(run_id, rank)`; rank phải dương. Filtered unique index chống lặp cùng product hoặc external_product trong một run; vẫn cho phép nhiều item thuộc loại sản phẩm còn lại có FK NULL.
- Alternate key `(id, run_id)` của item cho phép FK ghép từ feedback/event, chặn việc gắn một item của run khác.
- Event gồm `impression`, `click`, `save`, `dismiss`, `purchase`. Impression có thể ở cấp run; các event còn lại phải có item. Metadata phải là JSON hợp lệ.

## 4. Entity, DbContext, migration và API

- Thay 7 entity cũ bằng đúng 37 entity. Loại bỏ `ClickLog` và `PostTag` cũ; quan hệ bài viết–sản phẩm dùng `PostProduct` với PK ghép theo ERD.
- `User.Role` được thay bằng `roles`/`user_roles`; thông tin hồ sơ tách sang `user_profiles`; style của hồ sơ tách qua `fashion_profile_styles`.
- `Product.MerchantId` và `Campaign.MerchantId` giờ tham chiếu bảng `merchants`, đúng ERD; không còn trỏ trực tiếp đến `users`.
- `AppDbContext` có đúng 37 DbSet, mapping bảng/cột snake_case, cấu hình theo 4 nhóm rõ ràng, không có shadow property hoặc bảng nối tự phát sinh.
- Dùng SQL Server `int IDENTITY` cho PK đơn, PK ghép cho các bảng nối, `datetime2`/UTC cho thời gian, `nvarchar` cho tiếng Việt. ERD không chỉ định kiểu SQL/độ dài và tính bắt buộc của các cột thường; các lựa chọn này được cụ thể hóa trong migration và file SQL.
- Các FK dùng NO ACTION để tránh multiple cascade paths trên SQL Server và bảo vệ dữ liệu có tham chiếu. Việc xóa nội dung có quan hệ cần do nghiệp vụ xử lý rõ ràng.
- Loại bỏ migration khởi tạo 7 bảng cũ và snapshot cũ; thay bằng `20261031150350_InitialFashionAi37Tables`, designer và snapshot đồng bộ.
- Factory EF đọc connection string từ môi trường, bỏ credential hard-code và chặn design-time ngoài Development hoặc ngoài endpoint/database cho phép.
- Có script SQL khởi tạo trong `InitialFashionAi37Tables.sql` để kiểm tra schema; thao tác áp dụng/reset nên dùng công cụ có bước xác minh ở mục 6.
- Từ điển toàn bộ cột và kiểu thuộc tính C# của 37 bảng nằm trong `TU_DIEN_37_BANG.md`.
- Backend trước thay đổi chỉ có health endpoint và OpenAPI, chưa có API nghiệp vụ. Không có controller/service nghiệp vụ cũ đang sử dụng các thuộc tính entity đã loại bỏ.

## 5. Kết quả kiểm tra

Kết quả đã xác nhận trên mã nguồn và Database development thực tế:

- Build solution Backend: thành công, 0 lỗi.
- EF model: đúng 37 bảng; 65 FK; 77 index, trong đó 14 unique index. Có thêm alternate key `(id, run_id)` của recommendation item.
- `migrations has-pending-model-changes`: không có thay đổi model chưa được ghi nhận.
- `GET /api/v1/health`: HTTP 200, `Healthy`.
- `GET /openapi/v1.json` trong Development: HTTP 200, OpenAPI 3.1.1.
- Kiểm thử bảo vệ: chặn Production, mâu thuẫn DOTNET/ASPNETCORE environment, thiếu environment tường minh, sai database và sai server trước khi mở kết nối SQL.
- Áp dụng thành công migration `20261031150350_InitialFashionAi37Tables`; bảng lịch sử có đúng 1 dòng, không còn migration pending.
- Metadata SQL Server khớp model: **37 bảng nghiệp vụ, 220 cột, 37 PK, 65 FK, 77 index (14 unique index), 1 alternate key và 35 CHECK constraint**. Cột, kiểu dữ liệu, nullability, thứ tự PK/FK/index, tính unique và bộ lọc index đều được đối chiếu. Các FK/CHECK đều bật và trusted.
- Ghi graph dữ liệu bằng EF qua cả 37 bảng, truy vấn recommendation nội bộ/bên ngoài, kiểm tra cập nhật Product/ExternalProduct cùng updated_at bằng SaveChanges sync/async, và tạo/xóa event: thành công.
- **17 ca ghi sai bị chặn đúng lỗi SQL**: không có sản phẩm; có cả hai loại sản phẩm; product FK không tồn tại; rank không dương; trùng rank; lặp external product; lặp internal product; thiếu mã nguồn sản phẩm ngoài; JSON sản phẩm không hợp lệ; feedback thuộc sai run; rating sai khoảng; event thuộc sai run; event_type không hỗ trợ; click thiếu item; tự follow; report không có đối tượng; xóa product còn được tham chiếu.
- Toàn bộ dữ liệu kiểm thử đã rollback. Truy vấn kiểm tra cuối cùng: **0 dòng trong từng bảng của cả 37 bảng nghiệp vụ**; chỉ `__EFMigrationsHistory` có 1 dòng kỹ thuật. Giá trị IDENTITY có thể có khoảng trống do kiểm thử rollback, đúng hành vi của SQL Server.
- `git diff --check -- backend`: đạt. Tệp image tải tạm đã được dọn; SQL Server development vẫn đang chạy để sử dụng tiếp.

Build hiện có cảnh báo NuGet từ dependency gián tiếp `System.Security.Cryptography.Pkcs` 9.0.11 (NU1902/NU1903). Đây là dependency đã có trong bộ package hiện tại; không phải lỗi compile hoặc lỗi migration. Chưa thay đổi phiên bản package ngoài phạm vi rebuild schema.

## 6. Chạy lại kiểm tra

Từ thư mục gốc repository, khởi động riêng SQL Server development khi cần:

```powershell
docker compose up -d --no-deps sqlserver
dotnet restore backend/FashionAI.slnx
dotnet tool restore --tool-manifest backend/.config/dotnet-tools.json
dotnet build backend/FashionAI.slnx --no-restore
```

Script dưới đây đọc cấu hình development từ Compose nếu chưa có `ConnectionStrings__DefaultConnection`, không in password, và khôi phục biến môi trường sau khi chạy:

```powershell
./backend/Database/Invoke-DevelopmentDatabase.ps1 -Command inspect
./backend/Database/Invoke-DevelopmentDatabase.ps1 -Command migrate
./backend/Database/Invoke-DevelopmentDatabase.ps1 -Command verify
```

- `inspect`: chỉ đọc server, bảng, số dòng và lịch sử migration.
- `migrate`: kiểm tra đích, chỉ reset bộ 7 bảng cũ nếu đúng tên/schema/history và tất cả đều rỗng; sau đó áp dụng migration mới. Database đã có đủ schema/history hiện tại sẽ không bị reset.
- `verify`: đối chiếu SQL Server với model về bảng/cột/kiểu/nullability/PK/FK/index/unique/filter/CHECK; kiểm thử ghi dữ liệu ở cả 37 bảng và các tình huống sai, rồi rollback toàn bộ dữ liệu kiểm thử.
- `model`: kiểm tra model mà không mở kết nối SQL.

## 7. Phân tích thiếu/thừa và giới hạn nghiệp vụ

- So với ERD: không thiếu bảng nào trong 35 bảng gốc; chỉ thêm đúng 2 bảng được yêu cầu. Không giữ các bảng legacy ngoài danh sách 37.
- Thuộc tính AI đa trị lưu JSON trong các bảng hiện có để giữ đúng giới hạn 37 bảng, không thêm product_styles, product_colors hoặc bảng vector riêng.
- SQL Server 2022 lưu embedding ở JSON; schema chưa tự thực hiện tìm kiếm vector hay gọi AI Service. Nạp sản phẩm và kết nối luồng recommendation cần API nghiệp vụ tương ứng, vốn chưa có trong Backend ban đầu.
- Các FK bảo đảm đối tượng tồn tại. Quyền truy cập theo user, kiểm tra campaign/product cùng merchant, comment cha cùng bài viết, chống chu trình category nhiều cấp, tính số dư credit và giao dịch trừ credit đồng thời cần được kiểm tra ở lớp nghiệp vụ khi xây dựng API. Không thêm bảng để xử lý các quy tắc này trong lần rebuild.
- Không chỉnh sửa Frontend hoặc AI Service; các thay đổi có sẵn ở hai thư mục đó được giữ nguyên.
