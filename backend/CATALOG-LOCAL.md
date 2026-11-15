# Catalog với EcommerceSellerStudio

Database được kiểm tra tại SQL Server `localhost`, database `EcommerceSellerStudio`.
CatalogDbContext ánh xạ `Products.ProductId/ProductName` và `Categories.CategoryId/CategoryName`.
AppDbContext và model 37 bảng được giữ riêng để không trộn hai cấu trúc database.
Không chạy migration của AppDbContext lên EcommerceSellerStudio.

Chạy từ thư mục gốc (dừng API cũ đang giữ cổng 5000 trước):

```powershell
powershell -ExecutionPolicy Bypass -File backend/Start-LocalCatalog.ps1
```

Nhập mật khẩu tự chọn, ít nhất 12 ký tự. Script dùng Windows Authentication với SQL Server.
Đăng nhập frontend bằng `merchant@fashionai.local` và mật khẩu vừa nhập.
Mật khẩu chỉ được truyền qua môi trường tiến trình và được BCrypt hash trong bộ nhớ backend.
JWT hết hạn sau 8 giờ; khởi động lại API cần đăng nhập lại nếu chưa cấu hình Jwt__SigningKey cố định.
Đây là tài khoản vận hành catalog local trong Development, không phải hệ thống tài khoản production.
Database hiện không có chủ sở hữu sản phẩm nên catalog là danh sách chung của tài khoản này.

Terminal khác:

```powershell
cd frontend
npm.cmd run dev
```

Mở trực tiếp http://localhost:3000/merchant/products để xem bảng và form thời trang ban đầu.
Bạn có thể đăng nhập ngay trên trang bằng mục "Đăng nhập để lưu thay đổi sản phẩm".
Thêm hoặc sửa, bấm Lưu thay đổi rồi F5 để kiểm tra dữ liệu đã lưu.

Form đã khôi phục: tên, SKU duy nhất, giá, danh mục thời trang, phong cách,
nền tảng cửa hàng, URL sản phẩm, mô tả, ảnh chọn từ máy và xác nhận quyền sử dụng ảnh.
Các thông tin bổ sung lưu trong `FashionProductDetails`, liên kết 1-1 với `Products`.
Ảnh PNG/JPEG/GIF/WebP tối đa 2 MB được lưu ở cột `ImageDataUrl` riêng (`nvarchar(max)`),
không đưa base64 vào cột `Products.ImageUrl` giới hạn 500 ký tự.
Slug được backend tạo tự động. Tồn kho cũ không bị đặt lại khi sửa bằng form thời trang.

Migration của CatalogDbContext nằm trong `CatalogMigrations`, dùng bảng lịch sử riêng
`__CatalogMigrationsHistory`. Baseline nhận diện hai bảng cũ đã có, không tạo lại chúng.
Migration tiếp theo chỉ thêm bảng thông tin thời trang, bảy danh mục và sáu sản phẩm mẫu
ban đầu. Các bản ghi cũ được giữ nguyên, không xuất hiện trong danh sách thời trang nếu
không có FashionProductDetails. Rollback bảng bổ sung sẽ mất các trường mở rộng/ảnh tải lên;
không rollback khi chưa sao lưu. Migration đã được áp dụng vào database local trong phiên này.

Mở trực tiếp http://localhost:3000/merchant/products để xem danh sách mà không cần đăng nhập.
GET `/api/v1/products` và `/api/v1/categories` (bao gồm chi tiết) cho phép xem công khai.
Các thao tác thêm, sửa, xóa vẫn yêu cầu JWT Merchant hoặc Admin.
Vite cố định cổng 3000; nếu cổng bị chiếm, dừng phiên frontend cũ trước khi chạy lại.
Các tài khoản demo khác vẫn chỉ phục vụ giao diện demo, không được cấp quyền ghi catalog.
