# FashionAI

Ứng dụng gồm React, ASP.NET Core .NET 10, Python FastAPI, SQL Server và Redis.

Thành viên mới xem **[Hướng dẫn cài đặt PowerShell](docs/CAI_DAT_VI.md)** và
[báo cáo kiểm chứng ngày 08/11/2026](docs/BAO_CAO_CAI_DAT_20261108.md).
Không cần tạo bảng SQL thủ công hoặc tạo migration mới.

Sau khi clone và nhận hai gói AI đã giải nén từ nhóm, chạy tại repository root:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Restore-FashionAIAssets.ps1 -ModelsPath ..\FashionAI_AI_Models_For_Drive -RuntimePath ..\FashionAI_Runtime_Supplement
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-FashionAI.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Test-FashionAI.ps1
```

Docker Desktop phải chạy Linux containers. Stack onboarding dùng frontend
http://localhost:13000, backend cổng 15000, AI cổng 18000 và SQL cổng 11433,
với volume/network riêng. Không ảnh hưởng stack cũ trong `docker-compose.yml`.
Secret development được tạo local trong `.env.onboarding`, không đưa lên Git.

Xem **[báo cáo Recommendation mới nhất](docs/BAO_CAO_RECOMMENDATION_CUOI_20261108.md)**:
contract `index_group_name` đã được sửa; regression đạt 123/123. Quy trình kiểm thử
Merchant/H&M/SQL lỗi dùng database riêng, không tác động database chính.
Gói metadata và 100 ảnh H&M bổ sung vẫn cần được chia sẻ cùng 13 file model.
Health 200 chỉ xác nhận liveness; dùng các script integration trong báo cáo để kiểm tra nghiệp vụ.

Không chạy `dotnet ef migrations add` khi onboarding. Migration do người phụ trách
nhóm quản lý. Không reset database/volume hiện có để khắc phục lỗi cài đặt.
