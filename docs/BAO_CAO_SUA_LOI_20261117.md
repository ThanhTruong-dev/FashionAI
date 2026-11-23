# Kết quả sửa lỗi ngày 17/11/2026

Đã sửa các lỗi xác nhận trong lần kiểm thử dự án. Phần 2D tiếp tục được bỏ theo yêu cầu; không thêm dịch vụ trả phí, không gửi ảnh cá nhân ra ngoài, không huấn luyện lại model.

## Các thay đổi đã hoàn thành

- **Quota AI:** giữ trước một lượt bằng transaction và khóa SQL theo user, kết thúc transaction trước khi chạy AI. Các yêu cầu đồng thời không thể dùng cùng một lượt; lỗi, kết quả trống hoặc hủy yêu cầu sẽ hoàn reservation. Thưởng chào mừng được cấp một lần. Lỗi database khi giữ lượt, hoàn lượt hoặc đọc quota trả thông báo 503 an toàn.
- **Phiên đăng nhập:** thêm `POST /api/v1/auth/refresh`, kiểm tra chữ ký, thời hạn, tài khoản và phiên đang hoạt động; xoay phiên bằng cập nhật có điều kiện trong transaction. `POST /api/v1/auth/logout` thu hồi đúng phiên theo refresh token. Frontend xóa local ngay, thu hồi phiên nền, tuần tự hóa refresh giữa các tab và thu hồi token mới nếu logout đua với request refresh.
- **Quyền gọi AI:** các endpoint 3D trên backend yêu cầu đăng nhập. Backend chặn đường 2D; controller job 2D không còn được đăng ký. FastAPI không mount router 2D trong app sản phẩm.
- **Ảnh riêng tư:** chỉ các thư mục upload công khai được phục vụ static. Ảnh phân tích được đọc qua endpoint history có xác thực, truy vấn theo cả request ID và user sở hữu. Nguồn trang phục local cũng chỉ đọc thư mục công khai, chặn đường dẫn vòng qua ảnh phân tích.
- **SSRF:** dịch vụ Python chỉ đọc ảnh H&M có đường dẫn catalog chính xác từ đĩa, không fetch URL người gọi cung cấp. Backend kiểm tra địa chỉ public, chặn IP nội bộ/reserved/transition, kết nối đúng IP đã kiểm tra, tắt proxy và tự chuyển hướng.
- **Ảnh catalog:** thêm proxy ảnh H&M qua backend với mã ảnh 6–12 chữ số, đường dẫn upstream cố định, JPEG tối đa 10 MiB và timeout gồm cả body. Compose không còn publish cổng inference FastAPI; URL ảnh catalog dùng backend cổng 5000 hoặc 15000.
- **Số đo:** JSON không phải object, boolean, NaN, Infinity và số overflow trả 422 trước khi gọi model; classifier không sinh tỷ lệ không hữu hạn.
- **Sản phẩm có lịch sử:** thao tác xóa chuyển sang ngừng bán (`inactive`, không khả dụng), giữ bản ghi và ảnh cho khóa ngoại lịch sử, feedback và chiến dịch. Không cần đổi schema. Sản phẩm vẫn có thể xuất hiện ở trạng thái tạm ẩn trong trang quản lý merchant.
- **Lịch sử sản phẩm ngoài:** liên kết theo cặp marketplace/source và mã sản phẩm, tránh nhầm khi hai nguồn dùng cùng mã.
- **Cài mới:** manifest kiểm SHA-256 cho 18 file model/weight và 113 file runtime, gồm V3, ONNX và avatar 3D. Chuẩn bị đủ hai gói ZIP local, kiểm tra restore vào thư mục sạch. Hướng dẫn và smoke script đã đổi sang ảnh catalog qua backend và kiểm AI từ trong Docker.
- **PKCS:** pin `System.Security.Cryptography.Pkcs` 10.0.13, thay dependency gián tiếp 9.0.11 đang bị cảnh báo. Bản vá được đối chiếu với [advisory của Microsoft trên GitHub](https://github.com/advisories/GHSA-846f-f764-76mx).

## Kết quả kiểm thử sau merge

- `dotnet build backend/FashionAI.slnx --no-restore`: **0 lỗi, 0 cảnh báo** sau khi restore bằng cache local và cập nhật PKCS. Đây không phải tuyên bố đã quét toàn bộ dependency mới nhất.
- Backend auth regression: **24/24**; gồm thu hồi token và đảm bảo logout không thu hồi phiên của thiết bị khác.
- Migration database local: backup SQL `COPY_ONLY` được verify trước khi nâng; thử đủ 6 migration trên clone phục hồi từ backup. Kiểm tra **52 bảng, 344 cột, 86 FK, 107 index, 41 CHECK** đạt; 17 thao tác sai bị từ chối. Fixture kiểm thử được rollback.
- Bảo toàn dữ liệu: snapshot đếm dòng và SHA-256 trên tất cả cột của **45 bảng cũ**, gồm `sysdiagrams`; hash trước/sau nâng cấp khớp. Không xóa/reset database hay bảng cũ.
- Quota SQL Server: **36 kiểm tra** đạt trên database riêng `fashionai_fix_test_*`, gồm cạnh tranh quota, cấp thưởng, hoàn lượt, lịch sử, quyền ảnh và xoay phiên. Database ứng dụng không được dùng làm fixture.
- Backend URL: **57 kiểm tra đạt**; gồm IP literal, dạng IP thay thế, IPv6 reserved, cổng/credential không hợp lệ và đường catalog vẫn dùng đúng origin nội bộ.
- HTTP thực với API build: **39/39**; ảnh công khai tải được, 26 biến thể đường dẫn ảnh riêng tư bị chặn, route 2D trả 404, 3D và ảnh history trả 401 khi chưa đăng nhập. SQL/AI trap ghi nhận **0** kết nối. Chỉ dùng ảnh tổng hợp trong content root tạm.
- Proxy ảnh catalog: **49 kiểm tra đạt**, gồm giới hạn ảnh, MIME, chuyển hướng, hủy và lỗi upstream.
- AI: **261 bài, 260 đạt, 1 bỏ qua có chủ đích**, không lỗi. Bài bỏ qua có gọi fit feature pipeline; không train hoặc chạy inference 2D thực. Có guard chặn kết nối ngoài và ghi vào model/dataset.
- Frontend: build đạt; **28/28** bài auth/logout đa tab, hình học tay 3D và proxy service đạt. Lint không lỗi; còn 15 cảnh báo React/hooks và cảnh báo bundle lớn.
- Assets: **131/131** file khớp hash; restore thư mục sạch và đối chiếu ZIP đạt. Hai cấu hình Compose hợp lệ; PowerShell smoke script parse không lỗi.

Bằng chứng nằm trong `artifacts/local-test/audit-fixes-20261117/`:

- `auth/`, `ai/regression-summary.json`, `ai/regression.log`.
- `quota-sql-regressions.log`, `public-garment-url-regressions-postmerge.log`.
- `live-static-auth/summary.json`, `live-static-auth/check_private_http.py`.
- `catalog-proxy/regression-summary.json` và harness cùng thư mục.
- `onboarding-assets/`: hai gói ZIP local và thư mục đã giải nén; chưa tải lên dịch vụ bên ngoài.
- Hai backup SQL và snapshots: `fashionai_pre_upgrade_20261117.bak`, `fashionai_pre_apply_final_20261117.bak`, `old-data-sha256.json`, `application-before-apply-sha256.json`, `migration-rehearsal-verify.log`, `application-verification.log`.
- `backend-uploads-before-recreate/`: backup local 4 ảnh phân tích; SHA-256 khớp container cũ. Volume `fashionai_backend_uploads` được seed và kiểm lại hash trước khi recreate.

## Trạng thái runtime và bàn giao merge

Đã áp dụng 12 migration hiện có lên database local `fashionai_db` sau khi thử thành công trên bản clone và tạo backup mới nhất ngay trước nâng cấp. Không sinh migration mới. Các container backend, frontend, AI được build và khởi động lại; Redis, SQL Server và volume dữ liệu SQL vẫn giữ nguyên. Cổng FastAPI không publish ra host.

Smoke sau khởi động: frontend 200; `/api/v1/health` 200; ảnh H&M qua backend trả JPEG; route 2D trả 404; route 3D trả 401 khi chưa đăng nhập. FastAPI health nội bộ `ok`, catalog có 105.100 sản phẩm và 100 ảnh local. Migration/schema verify đạt; CRUD fixture rollback và snapshot xác nhận dữ liệu cũ giữ nguyên.
