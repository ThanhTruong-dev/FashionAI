# Mặc thử 2D local và chỉnh khớp 3D

## Khởi động trên máy hiện tại

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\Start-LocalFashn.ps1
```

Worker chạy tại cổng 18001, giao tiếp nội bộ với AI container bằng khóa local trong `ai-service/uploads/local_fashn_runtime.key`. Không in hoặc đưa khóa lên Git. Docker dùng `host.docker.internal:18001`. Bộ model và packages nằm trong `ai-service/models/fashn_vton_1_5` và `ai-service/runtime/fashn_cpu`; các thư mục này không đưa lên Git hoặc Docker image.

Luồng UI: chọn ảnh → tạo tác vụ → nhận mã tác vụ ngay → hiển thị giai đoạn/số bước/thời gian → lấy ảnh khi hoàn tất. Nút Hủy chỉ dừng worker của tác vụ đó. Request không giữ HTTP mở trong toàn bộ thời gian suy luận. Không gọi FastAPI trực tiếp từ trình duyệt, không gửi ảnh tới Hugging Face khi chạy local.

Cặp ảnh hoàn tất được cache theo pixel, loại đồ và cấu hình model. Không tái sử dụng ảnh ghép cũ hoặc kết quả thất bại. Một model CPU xử lý một tác vụ tại một thời điểm. CPU trên máy hiện tại chạy chậm; thời gian được báo bằng đo thực tế trong báo cáo kiểm chứng, không xem model sẵn sàng là bằng chứng chất lượng.

## Các thay đổi 3D

- Da tay bắt đầu phía trong mép áo, độ rộng được tính bằng giao điểm với mesh áo thật.
- Không cắt tay áo dài tại đường eo khi ghép đầm.
- Thân áo và chân váy dùng cùng tọa độ đai đo từ ảnh, tránh lặp đai.
- Mặt sau được dựng từ vùng chất liệu sạch; đó là mô phỏng vì ảnh đầu vào chỉ có mặt trước, không sao chép hàng nút/nơ ra lưng.
- Làm mượt pháp tuyến qua các điểm trùng nhưng giữ riêng UV mặt trước/sau.

## Các file quan trọng

- `ai-service/experiments/local_fashn_cpu/README.md`: cách cài và chạy runtime offline.
- `ai-service/app/services/local_fashn_runtime.py`: quản lý worker nền và hủy.
- `ai-service/experiments/local_fashn_cpu/server.py`: API local có khóa, cache kết quả.
- `ai-service/app/services/local_fashn_client.py`: AI container kết nối worker local.
- `backend/FashionAI.API/Controllers/User/TryOn2DJobsController.cs`: proxy tạo/đọc/hủy tác vụ.
- `frontend/src/components/recommendation/tryOn3DArmGeometry.js`: hình học tay và mép tay áo.

## Kết quả thực tế trên máy — 15/11/2026

FASHN float32 20 bước, 8 luồng CPU đã sinh ảnh và trả qua backend/giao diện thật: 2.126 giây suy luận (khoảng35,4phút), peakRSS5,38GiB. Cùng cặp ảnh gọi lại qua backend mất0,524giây nhờ cache, không khởi chạy lại model. DynamicINT8 bị loại do nhiễu nặng, cấu hình hiện tại dùng float32. Ảnh sinh tự nhiên hơn compositing nhưng còn thay đổi chiều dài/chi tiết váy; không khẳng định giống sản phẩm100%.
