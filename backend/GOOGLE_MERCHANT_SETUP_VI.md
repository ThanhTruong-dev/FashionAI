# Luồng tài khoản Google và đăng ký Studio

## Hành vi

- Đăng ký công khai không còn lựa chọn Shopper/Merchant. Google tạo tài khoản Shopper rồi mở trang chủ. Đăng ký email vẫn dùng được cho các tài khoản chưa kết nối Google.
- Người dùng mở Trang cá nhân → Đăng ký nhà bán hàng, đọc hợp đồng, nhập thông tin đại diện và chấp thuận phiên bản hiện tại.
- Khi nộp hồ sơ, backend lưu nội dung, mã SHA-256, phiên bản, thời gian và IP chấp thuận trong `MerchantAgreements`. Hồ sơ chuyển sang `pending`, người đăng ký tiếp tục dùng quyền Shopper. Gửi lại cùng phiên bản trả HTTP 200 và giữ một hồ sơ, một lần chấp thuận.
- Admin xét hồ sơ tại `/admin/accounts`. Duyệt chuyển trạng thái sang `verified` và cấp Merchant trong cùng giao dịch. Chủ cửa hàng đăng nhập lại hoặc làm mới phiên để nhận quyền Studio. Yêu cầu bổ sung (`needs_more_info`) và từ chối (`rejected`) cần ghi rõ lý do. Người nộp xem lý do và gửi phản hồi từ trang đăng ký.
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

Khi kéo code về máy khác, áp dụng migration có sẵn vào database local `fashionai_db`.

Các lệnh dành cho người phụ trách, chạy từ thư mục gốc dự án, sau khi cấu hình connection string local và `DOTNET_ENVIRONMENT=Development`:

```powershell
dotnet ef database update --project backend/FashionAI.Infrastructure --startup-project backend/FashionAI.API --context AppDbContext
```

Kiểm tra `dotnet ef --version` trước; công cụ EF 10.0.12 cũng đã được cài local trong `artifacts/tools` trên máy triển khai. Nếu dùng công cụ này, thay `dotnet ef` bằng `.\artifacts\tools\dotnet-ef.exe` trong lệnh trên. Đăng ký hợp đồng dùng tài khoản email hiện có hoạt động độc lập với việc cấu hình Google Client ID.

Migration `20261203152144_ScopeMerchantStoreSettings` gắn cấu hình với `merchants.id` qua khóa ngoại `catalog_store_settings.merchant_id`. Chỉ mục duy nhất áp dụng cho các khóa khác NULL. Dòng `id = 1` chứa giá trị mặc định dùng chung. Khi nâng cấp, mỗi cửa hàng đã duyệt nhận tên của mình và một bản sao các ngưỡng mặc định. Migration gỡ role Merchant của người có hồ sơ nhưng chưa có cửa hàng nào ở trạng thái `verified` hoặc `active`.

Các lần duyệt mới tạo cấu hình riêng trong giao dịch duyệt. Chủ cửa hàng có thể mở **Sản phẩm → Cấu hình cửa hàng** để đổi tên, ngưỡng tồn kho thấp và số sản phẩm gợi ý. API xác định cửa hàng từ tài khoản đăng nhập. Khi hai lần ghi dùng cùng phiên bản `revision`, lần ghi sau nhận HTTP 409 và cần tải lại.

## 4. Phản hồi nhà bán hàng và Admin

- Người đã nộp hồ sơ mở `/profile/merchant-registration/support` để trao đổi với Admin trong lúc chờ xử lý hoặc sau khi bị từ chối.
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

Bộ kiểm tra tích hợp yêu cầu `DOTNET_ENVIRONMENT=Development` và biến `ConnectionStrings__DefaultConnection` trỏ tới SQL Server cục bộ, database riêng có tên bắt đầu bằng `fashionai_test_`. Áp dụng migration vào DB này trước khi chạy. Để chạy cả kiểm tra HTTP, khởi động API Development trên localhost với cùng DB và khóa ký JWT dùng cho bộ kiểm tra, bật `Testing__Enabled=true` và đặt `MERCHANT_TEST_API` thành URL gốc có hậu tố `/api/v1/`. Bộ kiểm tra đối chiếu tên DB của API trước khi gửi hồ sơ.

### Kết quả ngày 03/12/2026

| Phạm vi | Kết quả |
| --- | --- |
| Đăng ký và xác thực | 10 kiểm tra onboarding/auth đạt. Đăng ký công khai cấp Shopper. |
| API localhost | 31 kiểm tra HTTP đạt. Hồ sơ đang chờ hoặc bị từ chối nhận 403 khi tạo sản phẩm. Từ chối thiếu lý do trả 400. Từ chối hợp lệ trả 200 và người nộp đọc lại được lý do. Xét lại hồ sơ đã kết thúc trả 409. |
| SQL Express riêng | 38 kiểm tra tích hợp đạt, gồm cấp quyền sau duyệt, yêu cầu bổ sung, cách ly cấu hình hai cửa hàng, giữ nguyên cấu hình mặc định và xử lý phiên bản cũ. Bộ kiểm tra đã dọn tài khoản giả và dữ liệu liên quan. |
| Frontend | 45 bài kiểm tra Node đạt. Frontend build thành công. |
| Migration | 6/6 kiểm tra dữ liệu đạt trên SQL Express riêng. Bốn tài khoản được tạo ở schema cũ và đều có role Merchant trước migration. Sau nâng cấp, `pending` và `rejected` chỉ giữ Shopper. `verified` và `active` giữ Merchant và nhận cấu hình riêng sao chép các ngưỡng cũ. Dòng mặc định giữ nguyên. Đăng nhập trên Edge xác nhận vai trò của cả bốn tài khoản. |

Kiểm thử trên Edge xác nhận người dùng đọc hợp đồng, nộp và tải lại hồ sơ ở trạng thái chờ duyệt. Admin yêu cầu bổ sung, duyệt hoặc từ chối có lý do. Người nộp đọc lại được ghi chú, vào Studio sau khi được duyệt và đăng nhập mới. Hai cửa hàng lưu và tải lại đúng cấu hình riêng.

`TC_MP_08` đạt phần cấu hình và API Lookbook. API tạo, sửa và trả về Look đã cập nhật, kèm tên cửa hàng mới. Sửa Look của cửa hàng khác trả 403. Ghim nhầm sản phẩm của cửa hàng khác trả 400. Trang hồ sơ Creator hiển thị sản phẩm của shop cho người đã đăng nhập, vẫn lấy tên gốc và chưa hiển thị Lookbook. Khách chưa đăng nhập bị chuyển về trang đăng nhập. Đường dẫn `/community/looks` mở thông báo bài đăng không khả dụng.

Đã dọn tám tài khoản giả cùng dữ liệu phát sinh. Truy vấn sau khi dọn trả về 0 tài khoản kiểm thử.
