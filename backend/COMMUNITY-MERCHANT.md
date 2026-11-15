# Cộng đồng và Merchant Portal dùng catalog thật

Các tính năng này dùng `CatalogDbContext` trên database local `EcommerceSellerStudio`.
Model 37 bảng trong `AppDbContext` và bài viết demo/like/comment cũ được giữ riêng.
Ảnh phối đồ và ghim của luồng mới lưu vào SQL Server, không lưu trong localStorage.

Ô gắn thẻ trên `/community/create` cũng đọc sản phẩm đang hiển thị từ catalog thật,
không ghép sản phẩm của các bài đăng mẫu. Tìm kiếm hỗ trợ tên, SKU, tag, danh mục,
phong cách, tên cửa hàng, liên kết và tiếng Việt không dấu; có bộ lọc danh mục/Shopee.
Tên cửa hàng được lấy từ cấu hình catalog. Bộ lọc Shopee xét tên miền liên kết thực tế
(`shopee.vn`, các subdomain, `shope.ee`), không tin riêng nhãn marketplace người nhập chọn.
Không thu thập toàn bộ Shopee, không tự xác minh sự tồn tại hay chủ sở hữu của sản phẩm
trên nền tảng bên ngoài. Muốn có thêm loại sản phẩm, nhập sản phẩm và liên kết thật
qua `/merchant/products`.

Các sản phẩm còn giữ đúng liên kết fixture ban đầu được đánh dấu `isSample` trong API,
loại khỏi catalog công khai và gợi ý, không được ghim mới. Không xóa chúng khỏi database;
người vận hành có thể thay thông tin và liên kết tại form quản lý. Đây là nhận diện các
fixture đã biết, không phải chứng nhận nguồn gốc sản phẩm hoặc xác minh liên kết Shopee.
Bản nháp cộng đồng cũ giữ nguyên ID lựa chọn nhưng báo các lựa chọn không còn trong
catalog để người dùng bỏ/chọn lại trước khi đăng. Khi API lỗi, không dùng lại danh sách mẫu.

## Chạy và mở giao diện

Giữ frontend tại cổng 3000. Dừng API cũ trước khi chạy lại:

```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\Admin\FashionAI\backend\Start-LocalCatalog.ps1"
```

Đăng nhập bằng `merchant@fashionai.local` và mật khẩu nhập khi chạy script.
Có thể đăng nhập ngay trong từng trang quản lý. Người xem không cần đăng nhập.

| Đường dẫn frontend | Chức năng |
| --- | --- |
| `/community/catalog` | Sản phẩm đang hiển thị, tìm theo tên/tag/phong cách, lọc tag, chọn ảnh để gợi ý theo màu, chi tiết và liên kết mua hàng |
| `/community/looks` | Xem ảnh phối đồ, bấm ghim hoặc tên sản phẩm để xem chi tiết; người bán đăng/sửa/xóa ảnh và ghim |
| `/merchant/products` | Form sản phẩm hiện tại, bổ sung tồn kho, trạng thái hiển thị, màu chủ đạo, tag và gợi ý tag |
| `/merchant/inventory` | Tổng lượng tồn, cảnh báo hết/sắp hết, cập nhật số lượng với kiểm tra giá trị cũ |
| `/merchant/data` | Tên cửa hàng, ngưỡng cảnh báo kho, số lượng gợi ý, CRUD danh mục thời trang, thử gợi ý tag/sản phẩm |

Đăng ảnh phối đồ: chọn ảnh tối đa 2 MB, chọn sản phẩm, bấm trên ảnh để đặt ghim.
Có thể nhập tọa độ ngang/dọc bằng bàn phím, di chuyển ghim bằng cách chọn lại sản phẩm
và bấm vị trí mới, hoặc bỏ ghim. Mỗi ảnh tối đa 20 sản phẩm khác nhau. Tọa độ chuẩn hóa
trong [0,1] giúp giữ vị trí khi ảnh co giãn. Đổi ảnh sẽ bỏ các ghim cũ để tránh sai vị trí.

Sản phẩm đã ẩn không xuất hiện trong catalog công khai và không được ghim mới.
Ghim của sản phẩm bị ẩn cũng không trả ra feed công khai. Sản phẩm đang được ghim không
thể xóa cho đến khi bỏ ghim; API trả 409 để không làm hỏng các liên kết hiện có.
Tồn kho bằng 0 vẫn có thể xem chi tiết và mở nền tảng mua hàng, nơi xác nhận giá/tình trạng cuối cùng.

## API cho nghiệp vụ và tích hợp gợi ý

Mọi response có envelope `{ success, message, data, errors }`.

| Method và endpoint | Quyền / dữ liệu |
| --- | --- |
| `GET /api/v1/catalog/products?query=...&tag=...` | Công khai, chỉ sản phẩm đang hiển thị |
| `GET /api/v1/catalog/suggestions?query=...&color=%23rrggbb&productId=...` | Công khai, sản phẩm/tag gợi ý, nguồn `metadata-and-color`, điểm phù hợp và lý do |
| `GET /api/v1/catalog/looks` | Công khai, tối đa 100 ảnh mới nhất và ghim kèm sản phẩm hiện tại |
| `POST /api/v1/catalog/looks` | JWT Merchant/Admin; `{title,caption,imageUrl,pins:[{productId,x,y}]}` |
| `PUT /api/v1/catalog/looks/{id}` | JWT Merchant/Admin, đúng người đăng; thay ảnh/nội dung/ghim |
| `DELETE /api/v1/catalog/looks/{id}` | JWT Merchant/Admin, đúng người đăng |
| `PATCH /api/v1/products/{id}/stock` | JWT Merchant/Admin; `{stock,expectedStock}`, trả 409 nếu tồn kho đã đổi |
| `GET /api/v1/catalog/settings` | Cấu hình cửa hàng |
| `PUT /api/v1/catalog/settings` | JWT Merchant/Admin; `{storeName,lowStockThreshold,recommendationLimit,revision}`, trả 409 khi revision cũ |
| `POST/PUT/DELETE /api/v1/categories[/{id}]` | JWT Merchant/Admin, quản lý danh mục; `fashionCatalog:true` tạo đường dẫn thuộc catalog thời trang |

API sản phẩm hiện tại tiếp tục hỗ trợ thêm/sửa/xóa. Các trường bổ sung trong request:
`stock`, `status` (`Đang bán` hoặc `Tạm ẩn`), `color` (`#rrggbb`), `tags` (tối đa 20 tag,
mỗi tag 1–50 ký tự). Tags được lưu trong `FashionProductDetails.TagsJson`.

## Phạm vi gợi ý và xác thực

Gợi ý hiện sử dụng tên, mô tả, danh mục, phong cách và tag do cửa hàng cấu hình.
Ảnh tìm kiếm được xử lý trong trình duyệt để lấy màu chủ đạo; chỉ mã màu được gửi tới API
gợi ý. Điểm màu là khoảng cách RGB, không phải độ tin cậy của một mô hình nhận diện.
Ảnh đăng phối đồ được gửi và lưu vào database, khác với ảnh chỉ dùng tìm theo màu.

Route CLIP trong ai-service hiện trả 501; hệ thống này không giả lập CLIP/YOLO hay tuyên bố
đã nhận diện vật thể. Frontend không gọi FastAPI trực tiếp. Khi có mô hình thực,
cần bổ sung adapter qua .NET API có xác thực thay cho thuật toán metadata/màu.

Database local vẫn là một catalog chung với tài khoản vận hành cấu hình qua môi trường.
Luồng mới cho phép khách xem và người bán xuất bản ảnh; không bổ sung đăng ký tài khoản
Shopper production hay phân tách dữ liệu nhiều merchant. Các bài viết/like/comment demo
trước đó không được di chuyển hoặc tuyên bố đã lưu server trong thay đổi này.

## Migration và kiểm tra

`AddCommunityCatalogAndStoreSettings` thêm `TagsJson`, `CatalogLooks`, `CatalogLookPins`,
`CatalogStoreSettings`. Migration đã được áp dụng vào local theo quyền migration được giao;
database được kiểm tra và các bản ghi cũ được so sánh trước/sau để xác nhận không đổi.
Không chạy migration của `AppDbContext` lên database này.

Đã kiểm tra API/SQL: lọc sản phẩm ẩn, tìm theo tag, gợi ý màu/tag, xác thực thao tác ghi,
xung đột kho/cấu hình, thêm/di chuyển/bỏ ghim, FK bảo vệ sản phẩm đang được ghim,
tọa độ lưu qua lần khởi động lại API. Kiểm tra Edge headless đi qua xem chi tiết,
liên kết mua hàng, đăng nhập ngay trên trang, tải ảnh sai nhãn MIME, tạo ảnh/ghim thực,
trang kho/cấu hình và bố cục mobile. Dữ liệu thử được xóa, giá trị cấu hình được khôi phục.

Script kiểm tra trong workspace: `node artifacts/check-community-store.mjs`.
