# Thanh toán lượt AI qua SePay

## Phần đã tích hợp

- `POST /api/v1/payments`: đăng nhập, gửi `{ "requestId": "UUID", "packageCode": "starter" }`. Backend xác định giá/số lượt, lưu snapshot và trả QR; không nhận giá hay UserId từ trình duyệt.
- `GET /api/v1/payments/{id}`: chỉ chủ đơn được xem, trả `Pending`, `Paid` hoặc `Expired`.
- `POST /api/v1/webhooks/sepay`: nhận JSON, xác thực `Authorization: Apikey <key>` trước khi xử lý thanh toán.
- Trang checkout tự kiểm tra mỗi 3 giây, dừng sau khi thanh toán/hết hạn và tải lại số lượt.
- Đơn có hạn 30 phút. Chỉ chuyển khoản vào đúng tài khoản, đúng số tiền và một mã đơn mới được tự động cộng lượt. Không cộng gộp nhiều giao dịch thiếu tiền.
- Đơn, lịch sử nhận webhook, subscription và giao dịch cộng lượt được cập nhật trong một SQL transaction. Khóa giao dịch ở SQL Server bảo vệ cả khi chạy nhiều API instance; khóa chính `(mode, id)` chống nhận lại cùng giao dịch.
- Các giao dịch không khớp vẫn được lưu ở `dbo.sepay_transactions`: `UnknownOrder`, `WrongAccount`, `AmountMismatch`, `NotIncoming`, `ExpiredOrder`, `AlreadyPaid`. Cần đối soát/hoàn tiền thủ công khi không khớp; retry cùng ID không tự đổi kết quả.
- API demo bị tắt mặc định, kể cả Development. Không bật `Payments:EnableDemo` khi nhận tiền thật.

## 1. Database local

### Chạy bằng SQL Server trên Windows, không dùng Docker

Sau khi database `fashionai_db` trên SQL Server Windows đã được chuẩn bị, chạy tại thư mục gốc:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-sepay-windows.ps1
```

Script dùng Windows Authentication trên `localhost`, không mở Docker/WSL. Lần đầu hỏi thông tin ngân hàng thử nghiệm. Database mới trên Windows không chứa dữ liệu cũ trong Docker; dữ liệu Docker vẫn giữ nguyên.

Database Windows đã được tạo và áp dụng migration SePay trong lần thiết lập ngày 18/11/2026. Bạn cần đăng ký tài khoản FashionAI mới nếu trước đây tài khoản chỉ nằm trong database Docker. Script tận dụng bản build `SePayChecks` đã có để tránh build lại mỗi lần; nếu chưa có, chỉ build tuần tự với một worker. Sau khi sửa mã nguồn backend, build lại cấu hình này trước khi khởi động.

Để chạy migration trên SQL Server Windows:

```powershell
$env:DOTNET_ENVIRONMENT = 'Development'
$env:ConnectionStrings__DefaultConnection = 'Server=localhost;Database=fashionai_db;Integrated Security=True;Encrypt=True;TrustServerCertificate=True;'
.\artifacts\tools\dotnet-ef.exe database update --project backend/FashionAI.Infrastructure --startup-project backend/FashionAI.API --context AppDbContext
```

### Nếu chủ động dùng Docker trên máy khác

Migration `20261117163400_AddSePayPayments` thêm `payment_orders`, `sepay_transactions` và các index/FK. Không xóa bảng hiện có.

Trong PowerShell tại thư mục gốc, dùng connection string của database local đang dùng. Ví dụ nếu dùng SQL Server trong Docker theo README:

```powershell
docker compose up -d sqlserver redis
$env:DOTNET_ENVIRONMENT = 'Development'
$env:ConnectionStrings__DefaultConnection = 'Server=localhost,1433;Database=fashionai_db;User Id=sa;Password=<MAT_KHAU_SQL_LOCAL>;Encrypt=True;TrustServerCertificate=True;'
```

Không nhập nguyên `<MAT_KHAU_SQL_LOCAL>`. Dùng mật khẩu thực của SQL Server local. Đảm bảo đúng database phát triển trước khi chạy:

```powershell
.\artifacts\tools\dotnet-ef.exe database update --project backend/FashionAI.Infrastructure --startup-project backend/FashionAI.API --context AppDbContext
```

Nếu không có executable ở trên, dùng `dotnet ef` sau khi cài tool `dotnet-ef` 10.0.12. Các migration cũ của dự án có liên quan schema legacy; nếu database mới hoàn toàn hoặc không đồng bộ lịch sử migration, dừng và kiểm tra schema, không tự xóa/baseline database để bỏ lỗi.

## 2. Cấu hình ngân hàng và chạy backend

Giữ connection string trong cùng terminal. Dừng backend cũ bằng Ctrl+C trước khi chạy:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-sepay-local.ps1
```

Lần đầu script hỏi mã ngân hàng, số tài khoản và tên người nhận. Script tạo khóa ngẫu nhiên và lưu vào `.local/sepay.json`, đã được loại khỏi Git. Mở file này trong VS Code để lấy `WebhookApiKey` điền trên SePay; không gửi khóa qua chat hoặc đưa vào frontend.

Script mặc định dùng `test`. Trong SePay Test mode, dùng đúng tài khoản ngân hàng thử nghiệm và tạo webhook trong cùng môi trường. Không chuyển tiền thật vào QR khi giao diện đang ghi chế độ thử nghiệm. Test/live dùng khóa khác nhau và nên dùng database tách biệt; dữ liệu test không được mang sang production.

Nếu JWT key thay đổi sau lần chạy đầu, đăng nhập lại website.

Các biến cấu hình tương đương khi chạy hosting:

```text
SePay__BankCode=<ma ngan hang dung cho VietQR>
SePay__AccountNumber=<so tai khoan/VA nhan tien>
SePay__AccountName=<ten chu tai khoan>
SePay__WebhookApiKey=<khoa ngau nhien toi thieu 32 ky tu>
SePay__Mode=test hoac live
Payments__EnableDemo=false
```

Nếu ngân hàng có quy tắc tiền tố thanh toán riêng (ví dụ VietinBank), cần điều chỉnh mã đơn theo quy tắc đó trước khi bật live. Không cấu hình tài khoản không nhận được nội dung mã `FA...`.

## 3. URL webhook

### Chuyển sang nhận tiền thật

Cấu hình Live đã được lưu riêng khóa với cấu hình Test (bản sao Test ở `.local/sepay-test.json`). Dừng terminal backend cũ bằng Ctrl+C, rồi chạy:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\start-sepay-windows.ps1 -Mode live
```

Cập nhật API Key của webhook **Live** bằng `WebhookApiKey` mới trong `.local/sepay.json`. Không dùng khóa trong file `sepay-test.json`. Bản build Live dùng cấu hình `SePayLive`, tách khỏi bản Test đang chạy; không cần mở Docker.

Webhook ngân hàng có `transactionDate` định dạng `yyyy-MM-dd HH:mm:ss` theo UTC+7. Hệ thống đối chiếu hạn đơn theo thời điểm giao dịch này để chấp nhận webhook gửi muộn khi tiền đã chuyển đúng hạn. Giao dịch chuyển sau hạn đơn hoặc có thời gian không hợp lệ vẫn được lưu để đối soát, không tự cộng lượt. Không chuyển các đơn Test khác sang Live tự động.

Backend chạy `http://localhost:5000`. Dùng hosting HTTPS hoặc một tunnel HTTPS trỏ vào cổng 5000; ví dụ với ngrok đã cài và đăng nhập:

```powershell
ngrok http 5000
```

Giữ cả backend và tunnel chạy. Lấy URL HTTPS mà tunnel cấp, ví dụ `https://abc.ngrok-free.app`, rồi cấu hình SePay:

```text
Tên: FashionAI thanh toán lượt AI
URL: https://<ten-mien-thuc-te>/api/v1/webhooks/sepay
Sự kiện: Tiền vào
Định dạng: JSON (application/json)
Tài khoản: đúng tài khoản cấu hình ở backend
Xác thực: API Key
API Key: giá trị WebhookApiKey trong .local/sepay.json
Tự gửi lại khi server trả lỗi: bật
```

Không nhập localhost, URL frontend, hoặc URL ví dụ vào SePay. Khi URL tunnel thay đổi, cập nhật lại webhook. Không dùng khóa test cho webhook live.

## 4. Kiểm tra trên SePay

1. Đăng nhập FashionAI, chọn gói, mở trang thanh toán. Kiểm tra tên người nhận và số tài khoản.
2. Trong SePay Test mode → Mô phỏng giao dịch: tài khoản đúng, tiền vào, số tiền đúng giá gói, nội dung đúng mã `FA...` trên trang.
3. Trang tự báo thành công, số lượt tăng đúng gói.
4. Gửi lại cùng giao dịch: không cộng lần hai.
5. Thử giao dịch mới sai số tiền: không cộng lượt; xem outcome trong bảng lịch sử.
6. Kiểm tra nhật ký SePay: endpoint trả HTTP 201 và JSON có `success: true`. Những giao dịch đã lưu để đối soát cũng trả thành công để tránh retry vô ích.

Nút **Gửi thử** trên Dashboard dùng payload mẫu (thường `id = 0`). Endpoint vẫn kiểm tra API Key rồi trả HTTP 201 cho probe này, không truy cập database, không lưu giao dịch và không cộng lượt. Gửi thử thành công chỉ xác nhận kết nối/xác thực, không xác nhận khoản tiền thật trước đó.

QR điền sẵn số tiền, giao diện không có ô sửa. Ứng dụng ngân hàng vẫn có thể cho sửa tiền; backend chỉ chấp nhận số tiền khớp chính xác.

## Đối soát khoản đã chuyển trước khi tạo webhook Live

1. Trong SePay **Live** → Cấu hình công ty → API Access → Thêm API → trạng thái Hoạt động, lấy API Token. Token này khác `WebhookApiKey`.
2. Dán **chỉ token** vào `.local/sepay-api-token.txt`, lưu file. File này nằm trong thư mục bị loại khỏi Git. Không gửi token trong chat và không đưa vào frontend.
3. Chạy tại thư mục gốc:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\reconcile-sepay-payment.ps1
```

Script mặc định đối soát đơn `FA2189A6461F064C138EBD9757AFD9F19E` với giao dịch `100394851`. Có thể truyền `-OrderCode` và `-TransactionId` cho lần đối soát khác. Script không mở Docker, chỉ dùng database Windows local `fashionai_db`, chỉ GET chi tiết giao dịch từ `https://my.sepay.vn/userapi/transactions/details/{id}` với Bearer API Token. Không gửi webhook giả hoặc cộng lượt theo ảnh chụp.

Đối soát chỉ thành công nếu API trả đúng ID giao dịch, tiền vào, số tiền/tài khoản/nội dung/thời điểm khớp đơn Live. Cùng một giao dịch chỉ cộng một lần kể cả khi webhook và đối soát chạy đồng thời. Không thay đổi dữ liệu hoặc hạn đơn để ép xác nhận.

API ứng dụng tương đương: `POST /api/v1/payments/{orderId}/reconcile`, body `{ "transactionId": 100394851 }`, yêu cầu đăng nhập và quyền sở hữu đơn. Khóa API lấy từ cấu hình backend, không nhận từ trình duyệt. Endpoint giới hạn 3 lần/phút; cần khởi động lại bản backend mới và tải `SePay__ApiToken` để sử dụng.

Tài liệu chính thức: https://docs.sepay.vn/tao-api-token.html và https://docs.sepay.vn/api-giao-dich.html.

## Kiểm thử đối soát

```powershell
dotnet run --project backend/FashionAI.PaymentChecks
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run lint -- src/pages/user/VipCheckoutPage.jsx src/services/vipService.js
```

Kiểm tra SQL đầy đủ cần đặt `PAYMENT_TEST_CONNECTION` tới database **mới** trên SQL local có tên `fashionai_test_payments_*`. Runner tạo schema hiện hành trong database thử, kiểm tra thanh toán đồng thời, sai tiền/tài khoản/nội dung, quyền xem đơn, snapshot và hết hạn. Không dùng dữ liệu người dùng; giữ lại database để kiểm tra.

Tài liệu đối chiếu:
- https://docs.sepay.vn/tich-hop-webhooks.html
- https://docs.sepay.vn/tao-qr-code-vietqr-dong.html
