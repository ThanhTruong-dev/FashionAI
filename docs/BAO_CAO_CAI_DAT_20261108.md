# Báo cáo kiểm tra cài mới FashionAI — 08/11/2026

> Đây là báo cáo tại thời điểm kiểm tra cài đặt ban đầu. Lỗi contract, regression metadata
> và kiểm thử Docker được cập nhật trong [báo cáo Recommendation cuối](BAO_CAO_RECOMMENDATION_CUOI_20261108.md).

**Kết luận:** chuỗi migration đủ để tạo database mới; quy trình cài đặt đã được bổ sung.
Chưa thể xác nhận chạy đầy đủ hệ thống: có lỗi Recommendation HTTP 500 và chưa kiểm thử
Docker/Linux/Redis thực tế. Không sửa Recommendation V2/V3 hoặc bộ 395 nhãn đang duyệt.

## Migration và SQL

Đã kiểm tra tất cả 6 migration theo thứ tự:

| Migration | Vai trò |
|---|---|
| `20261031150350_InitialFashionAi37Tables` | Tạo baseline 37 bảng. |
| `20261104162747_AddCampaignAdvertisingFields` | Mở rộng campaign, thêm campaign_style_tags. |
| `20261105085240_AddAdminModerationReason` | Bổ sung reason có kiểm tra cột đã tồn tại. |
| `20261105145149_AddAccountAndCommunityEnhancements` | Account/community, role và 7 style mặc định. |
| `20261105175233_AddMasterDataCatalogsPreservingExistingIds` | Occasion/category/style catalog, giữ ID. |
| `20261106170758_CompleteCommunityAndProductFeedback` | CommentLikes, snapshot và ràng buộc feedback. |

Kiểm thử thực tế trên database **mới hoàn toàn** `fashionai_install_test_20261108_01`
của SQL Express local qua shared memory; không dùng `fashionai_db` hiện tại.
Đã áp dụng đủ 6 migration và đối chiếu database với EF model:

- 44 bảng nghiệp vụ + bảng lịch sử EF, 290 cột, 44 primary key.
- 76 foreign key, 91 index, 1 alternate key, 40 CHECK constraint: đều khớp.
- Không pending migration; `HasPendingModelChanges()` false.
- SQL offline sinh được 53.866 ký tự; không tạo/xóa/sửa migration nào.
- API đọc được 7 StyleTag, 5 Occasion, 6 ProductCategory trên database mới.
- Database test được giữ lại; không DROP database/bảng/volume.

SQL Express dùng để kiểm chứng chuỗi DDL và seed thực tế. Chưa thay thế kiểm thử
SQL Server 2022 Developer trong Linux container. Sandbox ban đầu cản TLS/SSPI;
chạy test được phép bên ngoài sandbox với Windows authentication local đã thành công.

Compose chính và API không tự migrate. Công cụ `DevelopmentDatabase.PrepareForMigrationAsync`
có nhánh DROP bảy bảng legacy nếu rỗng; **không chạy** nhánh này và không dùng cho onboarding.
README cũ hướng dẫn tạo migration mới đã được thay bằng hướng dẫn dùng migration có sẵn.

## AI, ảnh và Docker

- Đọc gói local `../FashionAI_AI_Models_For_Drive`: đúng 13 file, khoảng 329,71 MiB.
  Hash/size của cả bản gói và bản workspace khớp đầy đủ MANIFEST.
- Script restore PowerShell cũ không kiểm SHA-256, dùng copy ghi đè. Python cũ kiểm hash
  sau copy nhưng không exit khác 0 khi thiếu/sai file; cả hai thiếu bước bảo vệ file đích.
- Gói 13 file không có JSON runtime ResNet/BodyM/scorer và không có ảnh H&M.
- 100 JPEG V1 đều giải mã được, article_id khớp CSV. Dataset/models bị Git ignore,
  clone đơn thuần không có chúng. CSV có 105.100 sản phẩm; 105.000 chưa có ảnh local.
- Chuẩn bị gói bổ sung **110 file** (10 JSON + 100 ảnh), ZIP 27.339.437 byte.
  Gói nằm tại `artifacts/local-test/onboarding/FashionAI_Runtime_Supplement.zip`, Git ignore;
  **chưa upload/chia sẻ lên Drive**. Không sửa bất kỳ file nguồn trong bộ dữ liệu.
- Thêm hai manifest SHA-256 trong `scripts/`, tổng cộng 123 asset. Manifest dùng hash
  từ bản gói Drive local và file runtime hiện có; chưa xác minh bản được tải lại từ cloud.
- Sửa đúng một thiếu sót đóng gói: Dockerfile AI chưa copy `test_fashionnet.py`, trong khi
  runtime `vision_models.py` import module này. Đã copy module, không sửa logic mô hình.
- Compose cũ có bind mount dataset V2 và fixed container_name/ports nên `-p` riêng chưa đủ
  để cách ly. File onboarding độc lập không mount V2/V3, dùng cổng/volume/network riêng.

## Thay đổi thực hiện

| File | Thay đổi |
|---|---|
| `README.md`, `docs/CAI_DAT_VI.md` | Lệnh PowerShell, yêu cầu hai gói, checklist và chẩn đoán. |
| `scripts/Restore-FashionAIAssets.ps1` | Preflight toàn bộ size/hash, từ chối ghi đè khác nội dung, không nhận symlink/junction. |
| `scripts/*assets.manifest.json` | Pin 13 file model và 110 file runtime bổ sung. |
| `scripts/Start-FashionAI.ps1` | Kiểm assets, sinh secret development vào file ignored, validate và khởi động stack riêng. |
| `scripts/Test-FashionAI.ps1` | Smoke test HTTP/catalog/ảnh hash/Redis/schema; tùy chọn login và Backend → AI. |
| `docker-compose.onboarding.yml` | SQL healthy → init một lần thành công → Backend; bind file thiếu thì fail, giữ uploads trong volume. |
| `backend/Dockerfile.database-init` | Đóng gói công cụ init riêng với runtime .NET. |
| `backend/FashionAI.DatabaseTools/Program.cs` | Dispatch ba command riêng, giữ nguyên các command legacy. |
| `backend/FashionAI.DatabaseTools/InstallationDatabase.cs` | Audit offline, bootstrap chỉ DB mới trên server onboarding, test chỉ DB tên riêng. |
| `ai-service/Dockerfile` | Copy module FashionNet bị thiếu. |

Initializer không đưa auto migration vào startup API/production. DB tồn tại nhưng history
chưa hoàn chỉnh thì dừng, không tự sửa. Kiểm thử guard đã xác nhận từ chối target
`sqlserver,1433/fashionai_db` trước khi mở connection.

## Kết quả kiểm thử

| Kiểm tra | Kết quả thực tế |
|---|---|
| Backend solution build `--no-restore` | PASS; có cảnh báo dependency bên dưới. |
| Build source backend chỉ từ file Git + thay đổi cài đặt | PASS, không cần appsettings/helper local bị ignore; restore dùng cache, NuGetAudit tắt cho lượt test này. |
| Migration trên database mới | PASS, schema khớp đầy đủ như trên. |
| Restore vào thư mục clean-room mới | PASS, không cần model/dataset có sẵn ở đó. |
| Restore lặp lại / VerifyOnly | PASS. |
| Corrupt metadata trong bản sao | Verify/restore fail khác 0; không ghi đè file hỏng. |
| Source thiếu | Fail trước khi copy, thư mục đích không bị ghi asset. |
| Compose config `--quiet` | PASS; không in secret. |
| FastAPI bản sao với TestClient | Health/audit 200; ảnh HTTP khớp hash. |
| FashionNet / Pose / Segmentation thực tế | Cả ba HTTP 200 trên ảnh gói trong bản sao. |
| Scorer / ResNet / BodyM | Nạp thành công trong clean-room; không huấn luyện. |
| Backend → database test | Register 201, login 200, JWT guard 401 khi chưa login, master data 200. |
| Backend CORS origin onboarding | PASS. |
| Backend → FastAPI thực tế | Kết nối được; Recommendation trả 500 do contract response bên dưới. |
| Frontend build và lint | PASS với warning; bundle cấu hình cổng 15000, HTML/JS phục vụ HTTP 200 trên 13000. |
| Docker daemon / build / Compose up / Redis PONG | Chưa kiểm chứng: Docker Desktop Linux engine không chạy. |
| Trình duyệt thao tác đầy đủ | Chưa kiểm chứng, mới test HTTP và API. |

Clean-room copy các file runtime đúng phạm vi Dockerfile từ working tree, restore từ hai
gói rồi chạy bằng venv hiện có trên Windows; không pip install mới, không phải image Linux.
Script `Test-FashionAI.ps1` đã chạy phần HTTP trên các process local tách biệt: frontend,
backend, AI, catalog và ảnh SHA-256 đều PASS; dừng đúng ở Redis do Docker không khả dụng.
Các kết quả JSON không chứa token/password nằm ở `artifacts/local-test/onboarding/`:
`ai-clean-room-results.json` và `backend-integration-results.json`.

## Lỗi và giới hạn còn lại

1. **Recommendation HTTP 500** khi gọi qua Backend với `bodyShape=rectangle`, `limit=3`,
   `source=all` và `source=sql_server` trên DB mới. FastAPI báo
   `ResponseValidationError`, `extra_forbidden` tại `items[*].attributes.index_group_name`
   (giá trị quan sát: Divided/Ladieswear). Kết nối HTTP đã đúng; response không khớp schema.
   Không sửa vì thuộc phần Recommendation đang được bảo vệ trong nhiệm vụ này.
2. Docker Desktop chưa chạy; chưa build image, thử Compose SQL Server 2022/Redis, lifecycle
   init/restart hoặc kiểm chứng toàn bộ script Test trên stack thật. Cần chạy checklist
   trong hướng dẫn sau khi Docker hoạt động. `config --quiet` chỉ kiểm cú pháp/cấu hình.
3. Gói Runtime Supplement đã tạo local, cần người phụ trách chia sẻ cùng bộ 13 file.
   Chưa có link Drive được xác minh; không thể đảm bảo gói cloud giống bản local.
4. Build .NET báo NU1902/NU1903 cho `System.Security.Cryptography.Pkcs 9.0.11`.
   Không đổi dependency trong nhiệm vụ cài đặt; cần người bảo trì đánh giá riêng.
   Frontend có warning chunk >500 KB, React effect/dependency; không thay chức năng UI.
5. CLIP còn trả 501 theo code hiện có. Virtual try-on cần bộ CatVTON/deployment riêng,
   không nằm trong 13 file. Không báo hai chức năng này đã sẵn sàng.
6. Không clone độc lập từ remote hoặc cài dependency từ mạng trong phiên này. Thay đổi
   vẫn ở working tree, chưa commit/push theo yêu cầu. Venv/cache hiện có được dùng cho test.
7. Database mới không mang theo dữ liệu ứng dụng/admin/merchant của máy cũ. Dữ liệu seed
   trong migration đủ để đăng ký, đăng nhập và đọc catalog master; không phải bản backup dữ liệu.

## Lệnh cho thành viên

Xem [hướng dẫn đầy đủ](CAI_DAT_VI.md). Tại root sau khi nhận hai gói đã giải nén:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Restore-FashionAIAssets.ps1 -ModelsPath ..\FashionAI_AI_Models_For_Drive -RuntimePath ..\FashionAI_Runtime_Supplement
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-FashionAI.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test-FashionAI.ps1
```

Không cần tự tạo bảng; không chạy migrations add. Không xóa/reset `fashionai_db` hiện tại,
không chạy migration vào DB đó, không commit/push/merge/reset Git. Các process test riêng
được dừng sau khi kiểm tra; database test và artifact được giữ để đối chiếu.
Đối chiếu SHA-256 sau kiểm tra: toàn bộ 457 file trong snapshot gồm các file đang sửa sẵn,
model/weights, dataset Recommendation và artifact review được theo dõi giữ nguyên nội dung.
`git diff --check` trên các file đã sửa của nhiệm vụ này sạch; toàn working tree có cảnh báo
dòng trống cuối file `feature_pipeline.py` từ thay đổi có sẵn, được giữ nguyên.
