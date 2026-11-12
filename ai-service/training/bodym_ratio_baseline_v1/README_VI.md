# BodyM — chuẩn bị hồi quy tỷ lệ từ một silhouette

Kết quả mới: [báo cáo preflight v2](preflight_v2/REPORT_VI.md). Giữ nguyên `preflight_v1/` làm lịch sử. Chưa chạy full training.

## Xem và đánh dấu ảnh

PowerShell từ thư mục dự án FashionAI:

```powershell
Set-Location "C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service"
Start-Process ".\training\bodym_ratio_baseline_v1\preflight_v2\review_focused.html"
```

Trang chỉ có R31 và B01–B12 cần xem nếu muốn đưa lại vào cohort; không cần duyệt gần 2.000 ảnh. Bấm ảnh để phóng PNG gốc, chọn trạng thái và hướng quan sát, ghi chú, rồi **Xuất JSON**. File tải về theo cài đặt trình duyệt; localStorage có thể không lưu trên mọi trình duyệt nên nên xuất JSON. Kết quả không tự thay đổi manifest hay nhãn dáng.

Trang [review đầy đủ](preflight_v2/review.html) có 48 cặp, 60 mẫu ngẫu nhiên và 12 ca sát ngưỡng, kèm contact sheets. `mask` chỉ được gọi là hình chiếu giống chính diện theo mẫu và hình học, chưa có mapping camera chính thức.

## Dữ liệu và mô hình đã chuẩn bị

- `image_filter.py`, `prepare_v2.py`: tái sử dụng audit và split cũ, bổ sung hình học chỉ trên ảnh source train; manifest ứng viên, ảnh qua lọc, sample và contact sheets.
- `review_v2.py`, `finalize_v2.py`: tạo trang review, lưu quan sát mẫu thực tế, tách cohort thận trọng và ca tạm giữ. Ghi nhận quan sát trong `finalize_v2.py` dành riêng lần rà này, không dùng như bộ kiểm chứng tự động cho dataset mới.
- `preflight_v2/baseline_manifest.jsonl`: 1.758 ảnh/subject; fit 1.404, validation 179, calibration 175. Trạng thái QC mẫu không đồng nghĩa từng ảnh được người duyệt.
- `data.py`: ảnh là đầu vào duy nhất; số đo chỉ dùng tạo hai đích log ratio. Letterbox 256, không stretch, lật ngang chỉ ở fit. Target scaler chỉ lấy từ fit.
- `model.py`: MobileNetV3-Small ImageNet với head hồi quy 2 đầu ra. File trong `assets/` là pretrained chính thức, chưa phải checkpoint FashionAI đã train.
- `smoke.py`: đúng một bước optimizer trên CPU, không lưu model. Kết quả cuối có tiền tố `core_` trong `preflight_v2/`; không coi loss smoke là MAE hoặc chất lượng baseline.
- `test_preflight_v2.py`: kiểm tra source linkage, checksum ảnh đã chọn, subject split, sample tái lập, loader và link/JavaScript của HTML. Chỉ ghi báo cáo kiểm tra trong preflight v2.

Các chương trình chuẩn bị dùng chế độ ghi file mới (`x`) để giữ kết quả cũ; không chạy lại toàn bộ `prepare_v2.py` hoặc `finalize_v2.py` vào output đã tồn tại. Chúng không tạo dữ liệu train hay sửa ảnh nguồn.

## Kiểm tra lại

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\training\bodym_ratio_baseline_v1\test_preflight_v2.py
```

Kiểm thử không gọi model cũ, không train, không mở ảnh testA/testB. Báo cáo mới có tên không ghi đè lần trước.

Nếu cần tự chạy lại đúng smoke, dùng tiền tố kết quả mới để không ghi đè:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\training\bodym_ratio_baseline_v1\smoke.py --manifest .\training\bodym_ratio_baseline_v1\preflight_v2\baseline_manifest.jsonl --tag manual_01_
```

Đây là một bước kiểm tra gradient, không phải lệnh full training.

Ví dụ sử dụng loader trong code huấn luyện tương lai (chưa có vòng full training ở bước này):

```python
from pathlib import Path
import json
from data import BodyMRatioDataset
from model import build_regressor

root = Path(__file__).resolve().parent / "preflight_v2"
release = json.loads((root / "baseline_release.json").read_text(encoding="utf-8"))
scaler = json.loads((root / "core_target_scaler_fit_only.json").read_text(encoding="utf-8"))
fit = BodyMRatioDataset(root / "baseline_manifest.jsonl", "fit",
                       scaler=scaler, augment=True, release=release)
validation = BodyMRatioDataset(root / "baseline_manifest.jsonl", "validation",
                              scaler=scaler, release=release)
model = build_regressor()  # forward chỉ nhận batch["image"]
```

Sau forward, `log_ratios = output * std_fit + mean_fit`, rồi `ratios = exp(log_ratios)` để trở về W/H và C/H. Không dùng metadata của người làm đầu vào. Chưa có đánh giá sai số, khoảng bất định hoặc nhãn 5 dáng đã duyệt; chưa chứng minh áp dụng cho ảnh website.
