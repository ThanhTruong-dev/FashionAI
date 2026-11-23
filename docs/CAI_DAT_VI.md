# Cài FashionAI trên máy mới (PowerShell)

Quy trình này dùng **stack onboarding riêng**: SQL Server mới, volume mới, network
mới và cổng khác stack đang dùng. Không cần tạo bảng SQL thủ công hoặc tạo migration.
Đọc [báo cáo kiểm chứng](BAO_CAO_CAI_DAT_20261108.md) trước khi đánh giá hệ thống đã chạy đầy đủ.
Lỗi contract Recommendation đã được sửa; xem [báo cáo kiểm thử mới nhất](BAO_CAO_RECOMMENDATION_CUOI_20261108.md).

## Chuẩn bị

- Git, Windows PowerShell 5.1 trở lên, Docker Desktop chạy Linux containers với Docker Compose V2.
- Docker cần tải được image .NET 10, Python 3.12, Node 24, SQL Server 2022, Redis và Nginx.
- Dành dung lượng cho các image/PyTorch; thời gian build đầu phụ thuộc mạng và máy.
- Lấy **hai gói onboarding V3 đã giải nén** từ người phụ trách nhóm:
  1. `FashionAI_AI_Models_For_Drive_V3`: 18 file model/weight, giữ nguyên cây thư mục.
  2. `FashionAI_Runtime_Supplement_V3`: 113 file runtime, gồm 12 metadata, 100 ảnh H&M và avatar 3D.
- Các gói cũ 13/110 file không có model V3 và hai model ONNX cần cho ảnh 3D.
  Không lấy dataset V2/V3 hoặc nhãn đang duyệt thay cho gói ảnh.
- Hai gói cập nhật hiện có trong workspace tại
  `artifacts/local-test/audit-fixes-20261117/onboarding-assets/` (ZIP và thư mục
  đã giải nén). Đây là file local, chưa tải lên Drive hoặc dịch vụ bên ngoài.
- Clone cần chứa script cài đặt đã cập nhật; phiên làm việc này không commit/push.

Không cần cài Node/.NET/Python trên host khi dùng Docker. Không chạy script restore
cũ trong gói Drive: bản PowerShell không kiểm hash; cả hai bản cũ có thể ghi đè file.

## Các lệnh cài mới

Ví dụ đặt hai thư mục gói đã giải nén cạnh thư mục repository:

```text
thu-muc-lam-viec/
  FashionAI/
  FashionAI_AI_Models_For_Drive_V3/
  FashionAI_Runtime_Supplement_V3/
```

```powershell
git clone https://github.com/ThanhTruong-dev/FashionAI.git
Set-Location FashionAI

powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Restore-FashionAIAssets.ps1 `
  -ModelsPath ..\FashionAI_AI_Models_For_Drive_V3 `
  -RuntimePath ..\FashionAI_Runtime_Supplement_V3

powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-FashionAI.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test-FashionAI.ps1
```

Nếu đã clone, chỉ `Set-Location` đến repo rồi chạy ba script. Đường dẫn có dấu cách
phải được đặt trong dấu nháy. `ExecutionPolicy Bypass` chỉ áp dụng cho process đó.

Restore kiểm tra size/SHA-256 **toàn bộ nguồn và file đích có sẵn trước khi copy**;
file có sẵn giống hash được bỏ qua, khác hash thì dừng. Không dùng `-Force` để thay
checkpoint/dataset. Script không tải model, huấn luyện hoặc sửa nhãn.

Start tự sinh thông tin development ngẫu nhiên vào `.env.onboarding` (được Git ignore),
không in giá trị. Giữ file này cho những lần chạy sau; mất file có thể gây lỗi đăng nhập SQL.
Không sao chép file này vào báo cáo/chat/Git. `.env` hiện có không bị thay đổi.

| Thành phần | Địa chỉ onboarding |
|---|---|
| React | http://localhost:13000 |
| Backend | http://localhost:15000/api/v1/health |
| FastAPI | Chỉ trong mạng Docker, không publish cổng inference |
| Ảnh catalog H&M | http://localhost:15000/v1/hm-images/{article_id}.jpg |
| SQL Server mới | `127.0.0.1,11433`, database `fashionai_db` |
| Redis | Chỉ trong network Docker, `redis:6379` |

Frontend gọi Backend trên cổng 15000; Backend gọi `http://ai-service:8000` và
`onboarding-sql,1433` trong Docker. Backend phục vụ ảnh catalog H&M qua proxy chỉ đọc;
API phân tích và dựng trang phục yêu cầu đăng nhập. Cổng AI không mở trực tiếp trên host.
Mở frontend bằng `localhost:13000` để khớp CORS, không đổi sang IP tùy ý.

## Migration được thực hiện thế nào?

`docker-compose.onboarding.yml` là file **độc lập**, không ghép bằng `-f docker-compose.yml`.
SQL phải healthy rồi container một lần `database-init` mới chạy. Backend chỉ khởi động
khi container đó kết thúc thành công. Sau khi gộp `main`, initializer dùng 12 migration có sẵn
và kiểm tra 52 bảng nghiệp vụ. Migration danh mục cũ nhận diện schema chuẩn để tránh tạo khóa ngoại song song.

Chỉ cho phép môi trường Development, server `onboarding-sql,1433`, database `fashionai_db`
và cờ bootstrap rõ ràng. Database chưa tồn tại được tạo bằng EF. Nếu database đã tồn tại,
chỉ chấp nhận migration history hoàn chỉnh và schema đúng; nếu chưa hoàn chỉnh thì dừng,
không tự upgrade/repair/reset. Việc đổi schema về sau thuộc người quản lý migration.
Không có nhánh DROP bảng/database, không chạy công cụ migrate legacy.

Tên project cố định `fashionai-onboarding`; volume SQL là
`fashionai-onboarding_onboarding_sql`. Đây không phải volume `sqlserver_data` của stack cũ.
Không dùng tên project này cho hệ thống thật. Hệ thống thật không bật auto migration.

## Checklist xác nhận

- [ ] Restore báo đủ **18 model/weight + 12 metadata + 100 ảnh H&M + avatar 3D**, hash đúng.
- [ ] `database-init` exit 0, báo 12 migration, 52 bảng và schema khớp.
- [ ] SQL, Redis, AI healthy; Backend/Frontend running.
- [ ] Script Test báo frontend HTML, backend Healthy, AI ok, 105.100 dòng CSV và 100 ID có ảnh.
- [ ] Ảnh mẫu tải qua HTTP có SHA-256 khớp file gói; Redis trả PONG.
- [ ] Mở frontend, tự đăng ký tài khoản người dùng mới và đăng nhập được.
- [ ] Dropdown StyleTag/Occasion/ProductCategory có 7/5/6 mục mặc định.
- [ ] Recommendation qua Backend thành công, đúng Top 3 và không HTTP 500.
- [ ] Ảnh H&M hiển thị trên trình duyệt; ảnh sản phẩm không có trong bộ 100 có thể thiếu.
- [ ] Chạy lại Start không tạo lại database và dữ liệu vừa nhập còn nguyên.

Sau khi đăng ký trong UI, có thể kiểm tra authenticated API bằng PowerShell:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -Command '& .\scripts\Test-FashionAI.ps1 -Credential (Get-Credential)'
```

Lệnh này đọc master data và gọi Recommendation, có thể ghi lịch sử/trừ quota theo nghiệp vụ
hiện có. Không coi health 200 là chứng cứ mọi model hoặc nghiệp vụ hoạt động.
DB mới chưa có sản phẩm merchant, admin,
giao dịch hoặc nội dung cộng đồng của máy cũ. Bộ H&M chỉ có ảnh cho 100/105.100 sản phẩm.
CLIP còn endpoint 501. Try-on 2D đã bị gỡ khỏi luồng sản phẩm; try-on 3D cần đủ model/weight và avatar trong hai gói V3.

## Chẩn đoán và dừng an toàn

Chạy từ repository root:

```powershell
$dc = @('compose', '--env-file', '.env.onboarding', '-p', 'fashionai-onboarding', '-f', 'docker-compose.onboarding.yml')
docker @dc ps -a
docker @dc logs --tail 100 database-init backend ai-service

# Dừng stack onboarding, giữ toàn bộ volume và dữ liệu:
docker @dc down
```

Không chia sẻ output `docker compose config` đầy đủ vì chứa secret. Có thể kiểm tra
cấu hình bằng `Start-FashionAI.ps1 -ValidateOnly` hoặc `docker @dc config --quiet`.

| Triệu chứng | Kiểm tra / xử lý |
|---|---|
| Không kết nối Docker pipe/daemon | Mở Docker Desktop, chọn Linux containers; chạy lại Start. |
| Cổng 13000/15000/11433 bận | Dừng đúng ứng dụng test chiếm cổng; không dừng/xóa stack đang dùng để thử. |
| Thiếu model/hash sai | Kiểm tra giải nén đúng cây thư mục và đúng phiên bản gói. Không tự train/download để bù. |
| Docker báo bind mount là directory | `products.csv`/`product_emb.npy` phải là file. Restore trước; onboarding dùng `create_host_path: false`. |
| Thiếu bảng / Invalid object name | Xem database-init và connection string target (không in secret). Backend không nên lên khi init thất bại. Không tạo bảng bằng tay. |
| Init dừng với database đã tồn tại | History/schema không khớp. Gửi lỗi đã che secret cho người quản lý migration; không reset volume. |
| SQL login failed | Giữ đúng `.env.onboarding` đã dùng tạo volume. Đổi password trong file không đổi password bên trong SQL. |
| JWT chưa cấu hình | Dùng Start để sinh cấu hình; không dùng Compose chính thiếu JWT. |
| H&M ảnh 404 | Chỉ có 100 ảnh được chia sẻ; kiểm hash và endpoint audit. Không chạy downloader vào V2/V3. |
| Recommendation HTTP 500 / extra_forbidden index_group_name | Kiểm tra image có bản sửa schema/DTO mới; build lại Backend và AI của đúng stack. Không sửa dataset/model để né lỗi. |
| AI health 200 nhưng model lỗi | Health chỉ liveness. Kiểm assets, JSON metadata, log endpoint suy luận. |
| pip/Docker build không tải được dependency | Kiểm mạng/proxy và phiên bản package. Không thay phiên bản checkpoint tùy tiện. |

## Kiểm tra dành cho người bảo trì (không cần cho thành viên chạy Docker)

```powershell
dotnet build .\backend\FashionAI.slnx
dotnet run --project .\backend\FashionAI.DatabaseTools -- migration-audit

# Frontend kiểm tra tại host nếu có Node 24:
Push-Location frontend
npm.cmd ci
npm.cmd run build
npm.cmd run lint
Pop-Location
```

`migration-audit` không mở SQL connection. Thành viên mới **không** chạy
`dotnet ef migrations add`, SQL script tạo bảng hoặc `Invoke-DevelopmentDatabase.ps1 migrate`.
