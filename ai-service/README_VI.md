# FashionAI — Bộ chuyển dữ liệu số đo người thật (BodyM)

Bộ công cụ này **không chứa số đo bịa đặt**. Nó tải hai loại CSV công khai của BodyM rồi ghép thành bảng FashionAI.

**Nguồn:** https://registry.opendata.aws/bodym/ — dữ liệu 2.505 người theo công bố, 14 số đo (3D scan), ảnh silhouette trước/nghiêng. **CC BY-NC 4.0:** chỉ phi thương mại, phải ghi nguồn và tuân thủ điều khoản.

## Cách dùng trong FashionAI (Windows PowerShell)

1. Chép `bodym_dataset.py` vào `FashionAI/ai-service/`.
2. Mở VS Code Terminal tại `ai-service`.
3. Chạy lệnh:

```powershell
.\.venv\Scripts\python.exe .\bodym_dataset.py download --dry-run
.\.venv\Scripts\python.exe .\bodym_dataset.py download
.\.venv\Scripts\python.exe .\bodym_dataset.py prepare
```

Đầu ra dự kiến: `datasets/body_shape_measurements/bodym_measurements_real.csv` và `.report.json`.

Nếu mạng của bạn không cho liệt kê S3 qua API, có thể dùng AWS CLI chính thức (không cần AWS account):

```powershell
aws s3 sync s3://amazon-bodym/ .\datasets\body_shape_measurements\bodym_raw --no-sign-request --exclude "*" --include "hwg_metadata.csv" --include "measurements.csv"
.\.venv\Scripts\python.exe .\bodym_dataset.py prepare
```

## Những gì bảng này có

- `subject_id`, phân tập nguồn, chiều cao và cân nặng nếu có
- Rộng vai (cm), vòng ngực, vòng eo, vòng hông từ số đo nguồn, tỷ lệ eo/hông
- **Nhãn dáng người mặc định `unknown`: không có nhãn 5 dáng từ nguồn**
- `image_front_path`, `image_side_path` để trống vì bộ tải trên chưa tải/ghép ảnh

## Những gì chưa làm được

1. Chưa có ảnh RGB hay ảnh silhouette được ghép với số đo trong CSV này. Muốn huấn luyện trực tiếp **từ ảnh** phải tải ảnh silhouette và dùng `subject_to_photo_map.csv` để ghép cặp chính xác; không tự ghép theo số thứ tự.
2. Chưa có quy tắc được thẩm định để biến số đo thành 5 nhãn pear/apple/hourglass/rectangle/inverted_triangle. Rộng vai là **bề ngang**, ngực/eo/hông là **chu vi**, không nên lấy tỷ lệ vai/hông như thể cùng một loại số đo.
3. Model dùng hai ảnh silhouette trước/nghiêng và số đo không tự động hoạt động chính xác với **một ảnh RGB chính diện** mà người dùng tải lên. Cần đánh giá domain shift và thiết kế phù hợp yêu cầu một ảnh.
4. Không ghép số đo BodyM với ảnh Roboflow hoặc ảnh người khác khi không có xác nhận đó là cùng một người.

**Tiến độ thực tế:** công cụ chuyển đổi đã viết và test bằng CSV mô phỏng cấu trúc; bộ BodyM thực chỉ được tạo khi tải được nguồn trên máy của bạn.
