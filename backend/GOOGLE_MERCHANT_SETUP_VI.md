# Luồng tài khoản Google và đăng ký Studio

## Hành vi

- Đăng ký công khai không còn lựa chọn Shopper/Merchant. Google tạo tài khoản Shopper rồi mở trang chủ. Đăng ký email vẫn dùng được cho các tài khoản chưa kết nối Google.
- Người dùng mở Trang cá nhân → Đăng ký nhà bán hàng, đọc hợp đồng, nhập thông tin đại diện và chấp thuận phiên bản hiện tại.
- Backend lưu bản hợp đồng, SHA-256, phiên bản, thời gian và IP chấp thuận trong `MerchantAgreements`; thêm vai trò Merchant và giữ Shopper. Phiên đăng nhập mới được trả về ngay, không cần tài khoản thứ hai.
- Có thể mở Studio hoặc tiếp tục dùng cộng đồng/AI/hồ sơ. Đăng ký Studio không tự cấp dấu xác minh cửa hàng.
- Tài khoản email cũ liên kết Google tại trang cá nhân sau khi đăng nhập bằng mật khẩu. Email trùng không tự động liên kết. Định danh Google được lưu bằng `sub`, không dùng email làm khóa đăng nhập bên ngoài.
- Admin vẫn cần quyền Admin; không thể tự đăng ký Admin qua luồng này.

## 1. Tạo Google OAuth Client ID

Trong Google Cloud Console, tạo project hoặc dùng project của bạn, cấu hình Google Auth Platform (Branding, Audience, Clients). Tạo OAuth client loại **Web application**.

Authorized JavaScript origins khi chạy local:

```text
http://localhost
http://localhost:3000
```

Nếu dùng `127.0.0.1`, thêm origin tương ứng riêng. Khi ứng dụng đang ở chế độ thử nghiệm, thêm email cần thử vào Test users theo cấu hình Audience của Google.

Copy Client ID dạng `….apps.googleusercontent.com`. Luồng Google Identity Services ở đây không sử dụng Client Secret. Không gửi Client Secret vào frontend.

Tài liệu Google:

- [Thiết lập client và origin](https://developers.google.com/identity/gsi/web/guides/get-google-api-clientid)
- [Xác minh ID token ở backend](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)

## 2. Cấu hình khi chạy local

Thêm vào `frontend/.env.local` (giữ nguyên các biến khác đang có):

```dotenv
VITE_GOOGLE_CLIENT_ID=YOUR_CLIENT_ID.apps.googleusercontent.com
```

Trong terminal backend, trước lệnh `dotnet run` đang dùng:

```powershell
$env:Google__ClientId="YOUR_CLIENT_ID.apps.googleusercontent.com"
```

Client ID frontend và backend phải giống nhau. Khởi động lại cả BE và FE sau khi cấu hình. Khi chưa có Client ID, nút Google không hoạt động và thông báo chưa sẵn sàng; không có đăng nhập giả.

Docker Compose dùng biến `GOOGLE_CLIENT_ID` cho cả backend và build frontend. Build lại frontend sau khi thay Client ID.

## 3. Database hợp đồng và phản hồi

Migration `20261112124030_AddMerchantOnboardingAndSupport` bổ sung **ExternalLogins**, **MerchantAgreements**, **MerchantSupportTickets**, **MerchantSupportMessages**, **MerchantSupportReads** và tạo vai trò Admin nếu chưa có. Migration đã được áp dụng vào database local `fashionai_db` khi triển khai chức năng phản hồi. Các bảng và dữ liệu hiện có được giữ nguyên.

Khi kéo code về máy khác, áp dụng migration có sẵn vào database local `fashionai_db`. Không chạy trên database catalog `EcommerceSellerStudio`.

Các lệnh dành cho người phụ trách, chạy từ thư mục gốc dự án, sau khi cấu hình connection string local và `DOTNET_ENVIRONMENT=Development`:

```powershell
dotnet ef database update --project backend/FashionAI.Infrastructure --startup-project backend/FashionAI.API --context AppDbContext
```

Kiểm tra `dotnet ef --version` trước; công cụ EF 10.0.12 cũng đã được cài local trong `artifacts/tools` trên máy triển khai. Nếu dùng công cụ này, thay `dotnet ef` bằng `.\artifacts\tools\dotnet-ef.exe` trong lệnh trên. Đăng ký hợp đồng dùng tài khoản email hiện có hoạt động độc lập với việc cấu hình Google Client ID.

## 4. Phản hồi nhà bán hàng và Admin

- Nhà bán hàng mở `/merchant/feedback` để gửi vấn đề về sản phẩm, chiến dịch, thanh toán, tài khoản hoặc vấn đề khác, rồi tiếp tục trao đổi trong cùng phản hồi.
- Admin mở `/admin/merchant-feedback` để nhận, trả lời, đóng hoặc mở lại trao đổi.
- Chuông thông báo trong Studio, trang người dùng của nhà bán hàng và trang Admin đếm tin mới, cập nhật mỗi 30 giây hoặc khi quay lại cửa sổ. Mỗi Admin có trạng thái đã đọc riêng.
- Backend kiểm tra vai trò trong database và chủ sở hữu từng phản hồi; nhà bán hàng không thể đọc hoặc trả lời phản hồi của cửa hàng khác.
- Tài khoản demo `admin@fashionai.example` đã được tạo trong database local theo yêu cầu; mật khẩu mẫu khớp tài khoản demo frontend. Công cụ `dotnet run --project backend/FashionAI.DatabaseTools -- create-demo-admin` chỉ chạy với cấu hình Development trên SQL Server Developer local. Không tự chạy công cụ này khi khởi động ứng dụng.

## Kiểm tra

```powershell
dotnet run --project backend/FashionAI.OnboardingChecks --no-launch-profile
dotnet run --project backend/FashionAI.OnboardingChecks --no-launch-profile -- --integration
npm.cmd run build --prefix frontend
npm.cmd run lint --prefix frontend
```

Kiểm tra SQL integration cần `DOTNET_ENVIRONMENT=Development` và connection string local `fashionai_db` được đặt rõ ràng. Bộ kiểm tra tạo các tài khoản/trao đổi riêng rồi dọn chính các fixture đó; kiểm tra hợp đồng, giữ vai trò Shopper + Merchant, phản hồi hai chiều, thông báo độc lập và chống đọc chéo cửa hàng.

Kiểm tra thủ công: đăng nhập → trang cá nhân → đọc hợp đồng → đăng ký Studio → thấy Studio và vẫn vào cộng đồng/AI. Gửi phản hồi từ Studio, mở tài khoản Admin để nhận thông báo và trả lời; nhà bán hàng mở chuông để xem trả lời. Đăng nhập Google cần Client ID ở bước 1–2; tài khoản email cũ phải đăng nhập trước khi liên kết Google.
