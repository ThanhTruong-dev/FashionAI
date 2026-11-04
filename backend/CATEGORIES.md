# API danh mục sản phẩm

Base URL: `http://localhost:5000/api/v1/categories`

| Method | Đường dẫn | Chức năng |
| --- | --- | --- |
| GET | `/` | Danh sách, tìm kiếm và phân trang |
| GET | `/{id}` | Chi tiết danh mục |
| POST | `/` | Tạo danh mục |
| PUT | `/{id}` | Thay thế thông tin danh mục |
| DELETE | `/{id}` | Xóa danh mục không có sản phẩm và danh mục con |

Query danh sách: `search`, `isActive`, `parentCategoryId`, `page` (mặc định 1), `pageSize` (mặc định 20, tối đa 100).
Phản hồi: `{ items, total, page, pageSize }`. Mỗi danh mục có `productCount` là số sản phẩm trực tiếp.

Body POST/PUT:

```json
{
  "name": "Áo sơ mi",
  "slug": "ao-so-mi",
  "description": "Các mẫu áo sơ mi",
  "parentCategoryId": null,
  "isActive": true
}
```

`name` bắt buộc, tối đa 150 ký tự. Bỏ `slug` hoặc đặt null để sinh từ tên tiếng Việt.
Slug được chuẩn hóa và phải duy nhất. Description tối đa 4000 ký tự.
PUT thay thế toàn bộ các trường trên; không gửi parentCategoryId sẽ chuyển thành danh mục gốc.
Không cho phép tự làm cha hoặc chuyển vào một danh mục con của chính nó.
HTTP: 201 khi tạo, 204 khi xóa, 400 khi dữ liệu không hợp lệ, 404 khi không tồn tại, 409 khi trùng slug hoặc vi phạm liên kết.

## Cập nhật database

Chạy từ thư mục `backend` với SQL Server đang hoạt động:

```powershell
dotnet tool restore
dotnet tool run dotnet-ef database update --project FashionAI.Infrastructure --startup-project FashionAI.API
```

Migration `AddProductCategories` tạo bảng, index và khóa ngoại. Sản phẩm đã có được gán vào danh mục “Chưa phân loại”.
Migration chưa tự chạy khi khởi động API. `AppDbContextFactory` hiện sử dụng connection string development có sẵn của dự án.

## Phạm vi

API chưa có authentication/authorization vì backend hiện chưa triển khai hệ thống xác thực. Cần bổ sung phân quyền admin trước khi mở endpoint ghi ra môi trường public.
Frontend hiện vẫn dùng dữ liệu mock; thay đổi này chỉ triển khai backend.
