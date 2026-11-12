# Kiểm tra khả năng quan sát hình thể — thử nghiệm v1

Bộ kiểm tra chạy tự động từ RGB + YOLO Pose + YOLO Segmentation, không yêu cầu người dùng khai báo trang phục. Đây là công cụ thăm dò bằng chứng ảnh, **chưa phải bộ phát hiện đồ rộng chính xác**.

## Ba trạng thái

| Trạng thái | Ý nghĩa hiện tại |
| --- | --- |
| `suitable` | Có hỗ trợ kỹ thuật cho ba dải đường viền nhìn thấy trên người mặc đồ; chưa xác nhận trang phục ôm hoặc đường viền cơ thể thật. |
| `unsuitable` | Không đủ thông tin tối thiểu theo bộ kiểm tra RGB đã có: không có người, nhiều người chưa rõ chủ thể, thiếu vùng thân/phần dưới cơ thể hoặc ảnh quá kém. |
| `uncertain` | Còn nhập nhằng giữa tay, thân, trang phục, góc chụp hoặc lỗi keypoint/mask; chưa đủ căn cứ công bố dáng. |

`unsuitable` và `uncertain` giữ `shape_result.label=unknown`, không có nhãn ứng viên ở trường công bố. Dự đoán ResNet18 cũ vẫn có thể xem trong **debug**. Kể cả `suitable`, kết quả đáng tin cậy vẫn là unknown: chỉ có thể giữ ứng viên nghiên cứu riêng, `trusted=false` cho mọi trường hợp.

## Bằng chứng và giới hạn

- Dùng lại `assess_rgb`, `OutlineRules`, `estimate_visible_outline`, `_central_run`, `arm_evidence` và các hàm vẽ hiện có. Không thay giá trị ngưỡng cũ; `rules.json` và checksum code được lưu trước khi chạy batch.
- Vai/hông là mốc khớp YOLO; eo là dải tại 60% khoảng vai–hông, **không phải eo giải phẫu đã xác minh**. Kiểm tra từng dải: có đoạn mask liên tục qua tâm, độ ổn định, độ rộng chiếu, mối liên hệ với đường tay. Không tính số đo thật hoặc nhãn 5 dáng từ các độ rộng này.
- Tay gần hoặc xuôi nhưng thuộc đoạn mask khác, có khoảng nền theo mask: không tự chặn hoặc gán đồ rộng. Khoảng nền trong mask vẫn có thể sai; chưa là bằng chứng pixel/giải phẫu tuyệt đối.
- Tay và thân chung đường viền: `uncertain`, không tự xóa tay hoặc điền eo/hông bị che. Đường tay chiếu qua bên trong vùng thân là dấu hiệu nguy cơ che khuất, không xác nhận vị trí đường viền thật.
- Dùng cả cờ che thân hiện có giữa các dải để tránh bỏ sót tay khoanh trước ngực/bụng. Đây là bổ sung phạm vi kiểm tra có unit test; không đổi ngưỡng hoặc chọn quy tắc để ép phân bố của 15 ảnh.
- Đường viền rộng bất thường so với khoảng chiếu khớp: `uncertain`; có thể là hình thể, trang phục, tay, phối cảnh hoặc lỗi segmentation. Không coi đường viền ít thắt eo là đồ rộng, vì có thể là hình thể thật.
- Độ tương phản RGB tại mép chỉ lưu để xem xét, không dùng làm nhãn đồ ôm. Không dùng tên file, loại áo/váy, manifest kịch bản, nhãn ResNet18 hay confidence của ResNet18 làm đầu vào bộ kiểm tra.
- `clothing_fit=not_inferred` ở mọi trạng thái. Bộ kiểm tra có thể bỏ sót áo rộng có đường viền ổn định và tay tách rõ, hoặc giữ uncertain cho ảnh thật vẫn quan sát đủ. Chưa biết mức sai sót.

## Chạy PowerShell

```powershell
Set-Location 'C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service'
.\.venv\Scripts\python.exe -X utf8 -B .\test_body_observability.py --folder .\uploads\FashionAI_15_anh_test\images
```

Một ảnh bất kỳ:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_body_observability.py .\uploads\body_test_01.jpg
```

Nếu ảnh mới chưa có dự đoán RGB đã lưu và muốn chạy ResNet18 chỉ để debug:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_body_observability.py .\uploads\body_test_01.jpg --run-rgb-debug
```

Mặc định chạy mới YOLO trên ảnh, lấy lại dự đoán RGB debug đã lưu khi SHA-256 ảnh và định danh checkpoint khớp. Không có cache thì vẫn kiểm tra được ảnh, không bắt buộc phải chạy ResNet18. Không có tham số yêu cầu người dùng nhập `clothing` hoặc `view`.

## Kết quả

Mỗi lần tạo thư mục mới `uploads/body_observability_v1/<UTC>_<id>/`:

- `index.html`: RGB, segmentation, mask, keypoint/dải quan sát, ba trạng thái, lý do từng vùng và RGB debug thu gọn.
- `results.json`, `summary.json`, `run_config.json`, `integrity.json`: dữ liệu, chính sách, checksum và kiểm tra bảo toàn.
- Mỗi ảnh có `result.json`, `rgb.png`, `pose.png`, `segmentation.png`, `person_mask.png`, `mask_debug.png`, `observability_debug.png` nếu có mask duy nhất.

Các ảnh debug không được đưa vào model. Không thay mask đầu vào, không đổi pipeline cũ, không gọi hoặc mở khóa điều kiện MobileNetV3. `suitable` không tự chuyển thành khai báo `front/fitted`.

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_body_observability.py -v
```

Xem [REPORT_VI.md](REPORT_VI.md) và [đề xuất kiểm chứng RGB thật](REAL_RGB_EVALUATION_VI.md). Chưa tích hợp vào pipeline chính.
