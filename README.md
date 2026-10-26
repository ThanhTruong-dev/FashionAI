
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

Chạy ở terminal khác, tại thư mục gốc:

```powershell
dotnet restore backend/FashionAI.slnx
dotnet run --project backend/FashionAI.API --launch-profile http
```

API chạy tại http://localhost:5000.

- `GET /api/v1/health`: trả về `Healthy` khi ứng dụng hoạt động; chưa kiểm tra MySQL/Redis.
- `/openapi/v1.json`: mô tả API trong môi trường Development.
- `Frontend__Origin`: origin được phép gọi API qua CORS, mặc định `http://localhost:3000`.

Backend hiện chưa có API nghiệp vụ hay kết nối MySQL/Redis. Khi triển khai, đọc `ConnectionStrings__DefaultConnection` và `Redis__ConnectionString` từ cấu hình môi trường. HTTP phục vụ phát triển local; khi triển khai thật cần HTTPS tại reverse proxy.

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
- MySQL: localhost:3306
- Redis: localhost:6379

Tài khoản MySQL trong Compose chỉ dành cho phát triển local. Cổng 3000, 5000, 3306 và 6379 cần còn trống. Frontend được build rồi phục vụ bằng Nginx; sau khi sửa code cần build lại image. Biến Vite được đọc lúc build; với cấu hình hiện tại, hãy sửa giá trị mặc định trong `services/api.js` hoặc cấu hình Docker build nếu đổi địa chỉ API.

```powershell
docker compose down
```

Lệnh trên giữ lại volume dữ liệu MySQL.
>>>>>>> a465474399083ad77082e4ff1276857f6f1e3780
