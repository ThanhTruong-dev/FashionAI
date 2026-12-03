# Cộng đồng và Merchant Portal

Danh mục sản phẩm, danh mục thời trang, ảnh sản phẩm, ảnh phối đồ và cấu hình Catalog
dùng chung `AppDbContext` trên database chuẩn `fashionai_db`. Sản phẩm nằm trong bảng
`products`; ảnh nằm trong `product_images`; danh mục nằm trong `product_categories`.
Sản phẩm hiển thị trong AI được lấy từ cùng `products` qua `RecommendationProductService`.

Merchant phải đăng nhập bằng tài khoản FashionAI có hồ sơ Merchant hợp lệ. API không dùng
tài khoản Catalog cục bộ hoặc connection string riêng. Các endpoint quản lý sản phẩm giới
hạn thao tác ghi theo Merchant sở hữu; `MerchantId` được lấy từ tài khoản đã xác thực.

## Các trang giao diện

| Đường dẫn | Chức năng |
| --- | --- |
| `/community/catalog` | Tìm sản phẩm, lọc tag/phong cách và mở liên kết mua hàng |
| `/community/looks` | Xem ảnh phối đồ và các sản phẩm được ghim |
| `/merchant/products` | Quản lý sản phẩm, tồn kho và cấu hình riêng của cửa hàng đã duyệt |
| `/merchant/inventory`, `/merchant/data` | Chuyển đến trang Sản phẩm |

Ảnh tải lên hỗ trợ PNG, JPEG, GIF hoặc WebP, tối đa 2 MB. Ảnh và liên kết của sản phẩm
được lưu trong `product_images`; tag, SKU, nền tảng bán hàng và thông tin Catalog mở rộng
được lưu cùng bản ghi `products`.

## API chính

Mọi API tiếp tục dùng response envelope `{ success, message, data, errors }`.

| Endpoint | Chức năng |
| --- | --- |
| `GET /api/v1/products` | Danh sách sản phẩm Catalog |
| `POST/PUT/DELETE /api/v1/products` | Tạo, cập nhật, xóa sản phẩm; yêu cầu Merchant đã đăng nhập |
| `PATCH /api/v1/products/{id}/stock` | Cập nhật tồn kho có kiểm tra giá trị cũ |
| `GET /api/v1/categories` | Danh sách danh mục từ `product_categories` |
| `GET /api/v1/catalog/products` | Khám phá sản phẩm đang hiển thị |
| `GET /api/v1/catalog/suggestions` | Gợi ý dựa trên metadata và màu |
| `GET/POST/PUT/DELETE /api/v1/catalog/looks` | Xem và quản lý ảnh phối đồ được ghim sản phẩm |
| `GET/PUT /api/v1/catalog/settings` | Merchant đã duyệt đọc và lưu cấu hình của cửa hàng mình. GET công khai đọc mặc định. Admin được sửa mặc định. PUT dùng `revision` để phát hiện lần ghi cũ. |

Khi tạo hoặc chỉnh sửa sản phẩm, Backend lấy Merchant từ JWT, lưu sản phẩm vào `products`
và ảnh vào `product_images`. `RecommendationProductService` đọc các sản phẩm đang hoạt động
từ `AppDbContext`; vì vậy sản phẩm khả dụng trong Catalog có thể được đưa vào dữ liệu ứng
viên gửi tới AI.

## Database và migration

Schema Catalog hợp nhất được quản lý bởi migration `UnifyCatalogWithAppDbContext` trong
`FashionAI.Infrastructure/Migrations`. Migration `ScopeMerchantStoreSettings` bổ sung khóa ngoại `merchant_id` và chỉ mục duy nhất cho cấu hình theo cửa hàng. Xem [hướng dẫn đăng ký Studio](GOOGLE_MERCHANT_SETUP_VI.md) để chạy kiểm tra trên DB cục bộ riêng.
Các bản ghi từng lưu trong database Catalog riêng không tự được sao chép bởi migration này;
cần xuất/nhập dữ liệu riêng nếu còn cần giữ chúng.

FastAPI không được frontend gọi trực tiếp. Luồng AI đi qua Backend đã xác thực và dùng
dữ liệu sản phẩm được truy vấn từ `AppDbContext`.
