# FashionAI

Ứng dụng thời trang gồm React frontend và ASP.NET Core API.

## Cấu trúc

```text
frontend/src/
  assets/images/    Ảnh dùng trong giao diện
  assets/icons/     Icon dùng trong giao diện
  components/       Thành phần dùng chung
  layouts/          Bố cục chung (dành cho các trang sau này)
  pages/auth/       Trang xác thực
  pages/user/       Trang người dùng
  pages/admin/      Trang quản trị
  pages/merchant/   Trang người bán
  routes/           Dành cho cấu hình route khi ứng dụng lớn hơn
  services/         Axios client và các hàm gọi API
backend/
  FashionAI.API/              Endpoint, cấu hình ứng dụng
  FashionAI.Core/             Nghiệp vụ và interface
  FashionAI.Infrastructure/   Triển khai truy cập dữ liệu và dịch vụ ngoài
```

Hiện route được khai báo trong `frontend/src/App.jsx`. Chỉ trang chủ và trang 404 đã được triển khai. Các liên kết đến đăng nhập, cộng đồng, AI Stylist và merchant hiện sẽ tới trang 404.

## Yêu cầu

- Node.js 24 và npm
- .NET SDK 10
- Docker Desktop nếu muốn chạy bằng Docker Compose

## Chạy frontend

```powershell
cd frontend
npm ci
Copy-Item .env.example .env
npm run dev
```

Chỉ sao chép `.env.example` khi chưa có `.env`, tránh ghi đè cấu hình cá nhân.
Frontend chạy tại http://localhost:3000.

- `VITE_API_BASE_URL`: mặc định `http://localhost:5000/api/v1`
- `VITE_API_TIMEOUT`: thời gian chờ API, đơn vị mili giây

Biến `VITE_*` xuất hiện trong bundle trình duyệt, không dùng để lưu bí mật. Tailwind được tích hợp qua plugin Vite và `src/App.css`.

## Chạy backend

Khởi động SQL Server local qua Compose (dùng password development mẫu trong Compose; có thể override bằng biến môi trường `MSSQL_SA_PASSWORD`):

```powershell
docker compose up -d sqlserver redis
```

Nếu chạy API trực tiếp từ máy chủ thay vì container, đặt connection string trong terminal PowerShell hiện tại:

```powershell
$env:ConnectionStrings__DefaultConnection = 'Server=localhost,1433;Database=fashionai_db;User Id=sa;Password=FashionAI_Local_Dev_Only_ChangeMe!2026;Encrypt=True;TrustServerCertificate=True;'
```

Chạy ở terminal khác, tại thư mục gốc:

```powershell
dotnet restore backend/FashionAI.slnx
dotnet run --project backend/FashionAI.API --launch-profile http
```

API chạy tại http://localhost:5000.

- `GET /api/v1/health`: trả về `Healthy` khi ứng dụng hoạt động; chưa kiểm tra SQL Server/Redis.
- `/openapi/v1.json`: mô tả API trong môi trường Development.
- `Frontend__Origin`: origin được phép gọi API qua CORS, mặc định `http://localhost:3000`.

Backend hiện chưa có API nghiệp vụ. `AppDbContext` được cấu hình với SQL Server; database được khởi tạo/cập nhật bằng EF Core migration. Connection string lấy từ `ConnectionStrings__DefaultConnection`. Redis chỉ mới có cấu hình hạ tầng, chưa được dùng trong nghiệp vụ. HTTP phục vụ phát triển local; khi triển khai thật cần HTTPS tại reverse proxy.

Để tạo migration đầu tiên (chỉ chạy một lần) và khởi tạo database local:

```powershell
Push-Location backend
dotnet tool restore
dotnet tool run dotnet-ef migrations add InitialCreate `
  --project FashionAI.Infrastructure/FashionAI.Infrastructure.csproj `
  --startup-project FashionAI.API/FashionAI.API.csproj `
  --output-dir Data/Migrations
dotnet tool run dotnet-ef database update `
  --project FashionAI.Infrastructure/FashionAI.Infrastructure.csproj `
  --startup-project FashionAI.API/FashionAI.API.csproj
Pop-Location
```

## Kiểm tra

```powershell
cd frontend
npm run build
npm run lint
```

Tại thư mục gốc:

```powershell
dotnet build backend/FashionAI.slnx
```

## Chạy Docker

```powershell
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend: http://localhost:5000/api/v1/health
- SQL Server: localhost,1433
- Redis: localhost:6379

Tài khoản SQL Server mặc định trong Compose chỉ dành cho phát triển local; đặt `MSSQL_SA_PASSWORD` để thay password mẫu. Compose dùng volume mới `sqlserver_data`; volume MySQL cũ `db_data` được giữ nguyên, không tự chuyển hoặc xóa dữ liệu. Cổng 3000, 5000, 1433 và 6379 cần còn trống. Frontend được build rồi phục vụ bằng Nginx; sau khi sửa code cần build lại image. Biến Vite được đọc lúc build; với cấu hình hiện tại, hãy sửa giá trị mặc định trong `services/api.js` hoặc cấu hình Docker build nếu đổi địa chỉ API.

```powershell
docker compose down
```

Lệnh trên giữ lại volume SQL Server `sqlserver_data` và volume MySQL cũ `db_data`.
