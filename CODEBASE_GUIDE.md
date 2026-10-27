# CODEBASE_GUIDE.md

Hướng dẫn này mô tả trạng thái code hiện có của FashionAI. Các phần còn là scaffold, mock hoặc TODO được ghi rõ; không xem cấu hình dự kiến là tính năng đã triển khai.

## 1. Tổng quan kiến trúc

FashionAI hiện là ứng dụng gồm ba thành phần chạy tách tiến trình: frontend React SPA, backend ASP.NET Core API và AI service FastAPI độc lập. Đây là kiến trúc nhiều dịch vụ ở mức triển khai, nhưng chưa phải hệ thống microservice hoàn chỉnh: API .NET chưa có nghiệp vụ CRUD, AI service chưa được nối vào Compose/backend. Backend chia lớp API–Core–Infrastructure; Core hiện có các entity, Infrastructure có `AppDbContext` cho SQL Server, nhưng chưa có repository hoặc truy vấn nghiệp vụ.

```text
FashionAI/
├── frontend/
│   ├── public/                 Tài nguyên tĩnh phục vụ trình duyệt
│   └── src/
│       ├── assets/             Ảnh và tài nguyên giao diện
│       ├── components/         UI dùng lại; common, admin, recommendation
│       ├── contexts/           React Context (hạn mức AI phía client)
│       ├── layouts/            Khung giao diện user/admin
│       ├── mocks/              Dữ liệu mẫu cho màn hình/đề xuất
│       ├── pages/              Màn hình theo khu vực user/admin
│       ├── services/           HTTP client và hàm gọi/tạm giả lập nghiệp vụ
│       └── utils/              Hàm định dạng dùng lại
├── backend/
│   ├── FashionAI.API/          ASP.NET Core entry point, middleware và endpoint
│   ├── FashionAI.Core/         Entities dùng chung
│   └── FashionAI.Infrastructure/ AppDbContext và cấu hình EF Core
└── ai-service/
    ├── app/api/routes/         Router FastAPI (health và endpoint placeholder)
    ├── app/core/               Cấu hình/logger dự kiến
    ├── app/models/             Load model dự kiến
    ├── app/schemas/            Schema request/response dự kiến
    ├── app/services/           Xử lý AI dự kiến
    ├── app/utils/              Tiện ích/validate ảnh
    ├── tests/                  Khung test
    └── training/               Script/notebook huấn luyện, tách khỏi API runtime
```

`docker-compose.yml` khởi chạy SQL Server 2022, Redis, backend và frontend. Backend đọc `ConnectionStrings__DefaultConnection` và đăng ký `AppDbContext`; database được khởi tạo bằng EF Core migration. Chưa có migration trong repository hiện tại. Volume MySQL cũ `db_data` được giữ lại nhưng không còn gắn vào SQL Server. AI service có Dockerfile riêng và chưa nằm trong Compose.

## 2. Công nghệ & thư viện nòng cốt

Phiên bản dưới đây lấy từ manifest/project file (một số là khoảng phiên bản semver, không phải phiên bản đã khóa chính xác):

- **Frontend:** JavaScript ES modules, React/React DOM `^19.2.8`, Vite `^8.3.0`, React Router DOM `^7.18.4`, Tailwind CSS `^4.3.3`, Axios `^1.20.0`, lucide-react `^1.56.0`. State dùng React `useState`/Context; chưa có thư viện state management riêng. Validation hiện chủ yếu là kiểm tra thủ công trong component; chưa thấy thư viện validation.
- **Backend:** C# / ASP.NET Core Web SDK, target `net10.0`; OpenAPI package `10.0.12`. Dependency injection tích hợp sẵn ASP.NET Core. Chưa có ORM, logger ngoài, HTTP client chuyên biệt hay thư viện validation được khai báo; chưa có truy cập DB thực tế.
- **AI service:** Python, FastAPI `>=0.115,<1.0`, Uvicorn `>=0.30,<1.0`, Pydantic Settings `>=2,<3`, python-multipart `>=0.0.18,<1.0`, Pillow `>=11,<13`. Chưa có thư viện/model YOLO hoặc CLIP trong requirements runtime; endpoint phân tích hiện trả 501.
- **Dữ liệu/hạ tầng được cấu hình:** SQL Server 2022 và Redis Alpine trong Compose. Backend có EF Core SQL Server provider và `AppDbContext`; chưa có migration hay truy vấn database nghiệp vụ.

## 3. Coding Conventions & Patterns

### Naming

- **React/JS:** component, page, layout và context provider dùng `PascalCase` trong file `.jsx` (ví dụ `AIStylist.jsx`, `UserLayout.jsx`); hook dùng `useCamelCase` (ví dụ `useGenerateRecommendations.js`); biến/hàm dùng `camelCase`; hằng cấu hình dùng `UPPER_SNAKE_CASE` khi có (ví dụ `API_BASE_URL`). Tên thư mục theo nhóm chức năng, thường chữ thường.
- **Python:** module/package và hàm dùng `snake_case`; class theo `PascalCase` (theo chuẩn Python; hiện ít class).
- **C#:** dùng chuẩn .NET: namespace/type/public member `PascalCase`, local/parameter thường `camelCase`. Chưa có model/table/column hoặc API nghiệp vụ để xác lập chuẩn DB/API chi tiết.
- URL hiện có prefix `/api/v1` trên .NET health endpoint; AI route dùng đường dẫn ngắn `/health`, `/analyze-body`, `/clip-score`. Chưa có quy ước endpoint nghiệp vụ đã chứng minh.

### Pattern đang thấy

- Frontend dùng component composition, layouts lồng route, custom hook cho sinh đề xuất và Context cho quota.
- Axios client tập trung tại `src/services/api.js`, gắn bearer token từ `localStorage`; các service nghiệp vụ hiện vẫn mock.
- FastAPI dùng `APIRouter` tách route theo chức năng và ghép router ở `app/main.py`.
- Backend có composition root/DI container mặc định của ASP.NET Core và project boundaries API/Core/Infrastructure; chưa có Repository/Factory/ORM implementation để xem là pattern thực tế.

### Error handling và response

- **Frontend:** bắt lỗi Promise bằng `try/catch`, lưu thông báo vào state và hiển thị cạnh form; lỗi gọi service hiện chưa có interceptor chuẩn hóa response lỗi.
- **ASP.NET Core:** health endpoint được map trực tiếp bằng `MapHealthChecks`; chưa có exception middleware/ProblemDetails hoặc response envelope nghiệp vụ.
- **FastAPI:** dùng `HTTPException`; endpoint chưa triển khai trả HTTP 501 cùng `detail`. Health trả JSON `{ "status": "ok" }`.
- Vì API nghiệp vụ chưa tồn tại, chưa có định dạng response thành công/lỗi chung. Khi thêm API, cần thống nhất DTO và lỗi theo framework hiện dùng, thay vì giả định có envelope hiện thời.

### Data access

Backend đã cấu hình EF Core `AppDbContext` và entity mapping cho SQL Server, nhưng chưa có migration, truy vấn database, repository, raw SQL hay DTO mapping. Redis chỉ khai báo hạ tầng. Frontend service đề xuất hiện trả mock data. AI schemas và validation còn TODO. Không trình bày cấu hình hoặc mock như tích hợp nghiệp vụ đã triển khai.

## 4. Luồng xử lý một tính năng

Luồng UI đã có: React Router khớp route trong `App.jsx` → page `AIStylist` đọc/cập nhật form → custom hook `useGenerateRecommendations` gọi service → service trả dữ liệu mock bất đồng bộ → hook tiêu thụ quota trong Context rồi điều hướng sang trang kết quả. Luồng API backend tương lai chưa thể trích vì chưa có controller/service/repository nghiệp vụ.

Ví dụ thực tế rút gọn từ `frontend/src/components/recommendation/useGenerateRecommendations.js`:

```js
async function generate(criteria) {
  if (inFlight.current || quota <= 0) return;
  inFlight.current = true;
  try {
    const result = await getRecommendations(criteria); // hiện trả mock
    if (!result.outfits?.length) throw new Error("Chưa tìm thấy outfit phù hợp.");
    const quotaAfter = consumeQuota();
    navigate("/ai-stylist/result", { state: { result, quotaAfter } });
  } catch (failure) {
    if (active.current) setError(failure.message || "Không thể tạo đề xuất.");
  } finally {
    inFlight.current = false;
    if (active.current) setLoading(false);
  }
}
```

## 5. Quy tắc làm việc cho AI Agent

1. Trước khi sửa, xác định đúng thành phần (frontend, .NET API hay AI service) và đọc các file lân cận; không suy diễn tính năng từ tên thư mục hoặc cấu hình Compose.
2. Giữ phân chia hiện có: UI ở page/component, điều phối trạng thái dùng hook/context phù hợp, gọi backend qua `services`; trong .NET giữ nghiệp vụ ngoài endpoint khi các lớp nghiệp vụ được triển khai.
3. Dùng `async/await` cho I/O bất đồng bộ; luôn xử lý lỗi và trạng thái loading ở ranh giới gọi service. Không nuốt lỗi im lặng.
4. Tôn trọng naming và cấu trúc hiện hành: component React `PascalCase`, hook `useCamelCase`, JS/Python hàm và biến `camelCase`/`snake_case` tương ứng; C# theo quy ước .NET.
5. Không thêm thư viện ORM, state management, validation hoặc model AI chỉ vì chúng được nhắc trong tài liệu/cấu hình; kiểm tra dependency và nhu cầu thực tế trước khi dùng.
6. Không trình bày mock, TODO hay placeholder như tích hợp thật. Khi thay mock bằng API, cập nhật service boundary và định nghĩa rõ payload/response/lỗi trước khi UI phụ thuộc.
7. Bảo vệ cấu hình và dữ liệu nhạy cảm: không commit `.env`, token, ảnh upload, dataset hoặc model weights; cấu hình môi trường phải có giá trị mẫu an toàn trong `.env.example` khi cần.
