# FashionAI

Ứng dụng gồm React, ASP.NET Core .NET 10, Python FastAPI, SQL Server và Redis.

Thành viên mới xem **[Hướng dẫn cài đặt PowerShell](docs/CAI_DAT_VI.md)** và
[báo cáo kiểm chứng ngày 08/11/2026](docs/BAO_CAO_CAI_DAT_20261108.md).
Không cần tạo bảng SQL thủ công hoặc tạo migration mới.

Sau khi clone và nhận hai gói AI đã giải nén từ nhóm, chạy tại repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Restore-FashionAIAssets.ps1 -ModelsPath ..\FashionAI_AI_Models_For_Drive_V3 -RuntimePath ..\FashionAI_Runtime_Supplement_V3
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-FashionAI.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test-FashionAI.ps1
```

Docker Desktop phải chạy Linux containers. Stack onboarding dùng frontend
http://localhost:13000, backend cổng 15000 và SQL cổng 11433; AI chỉ trong mạng Docker,
với volume/network riêng. Không ảnh hưởng stack cũ trong `docker-compose.yml`.
Secret development được tạo local trong `.env.onboarding`, không đưa lên Git.

Hai gói onboarding V3 gồm 18 file model/weight và 113 file runtime (12 metadata,
100 ảnh H&M, avatar 3D). Bản ZIP local nằm trong
`artifacts/local-test/audit-fixes-20261117/onboarding-assets/`; chưa tải lên Drive.
Manifest pin SHA-256, script báo số file theo manifest. Các gói cũ 13/110 file
không đủ cho Docker image V3 hiện tại.

Xem **[báo cáo Recommendation mới nhất](docs/BAO_CAO_RECOMMENDATION_CUOI_20261108.md)**:
contract `index_group_name` đã được sửa; regression đạt 123/123. Quy trình kiểm thử
Merchant/H&M/SQL lỗi dùng database riêng, không tác động database chính.
Health 200 chỉ xác nhận liveness; dùng các script integration trong báo cáo để kiểm tra nghiệp vụ.

Không chạy `dotnet ef migrations add` khi onboarding. Migration do người phụ trách
nhóm quản lý. Không reset database/volume hiện có để khắc phục lỗi cài đặt.
