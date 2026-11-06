# Thử nghiệm RGB và tỷ lệ độc lập — v1

Đây là bản thử nghiệm riêng. Không thay trọng số, pipeline cũ, dataset, API hoặc website.

## Cách hoạt động

1. Đọc RGB với hàm xử lý EXIF hiện có. YOLO Pose và YOLO Segmentation mỗi model chạy một lần.
2. Kiểm tra bằng chứng tối thiểu về một người, vùng thân và phần dưới cơ thể, độ phân giải và chi tiết ảnh. Không dùng góc tay, độ dang tay, độ tách chân hoặc góc nghiêng nhỏ để chặn RGB. Không bắt buộc trạng thái `pose_ready` của pipeline cũ.
3. Nếu còn đủ thông tin, chạy checkpoint **ResNet18 v1** trên toàn ảnh RGB, giữ đúng letterbox 224px, padding, chuẩn hóa lúc train. Không crop hoặc kéo giãn ảnh.
4. Chạy nguyên bộ kiểm tra đường viền cũ cho nhánh tỷ lệ. Khi đạt mới đưa silhouette vào **MobileNetV3 v1**. `arms_touch_analysis_band` và các lý do khác chỉ làm bỏ qua tỷ lệ, không chặn ResNet18.
5. Giữ hai kết quả độc lập. Không cộng điểm, không dùng eo/hông và ngực/hông để tự đặt nhãn 5 dáng.

Màu, resize 256px, padding và chuẩn hóa silhouette dùng lại chính `prepare_silhouette()` và hàm preprocessing BodyM. Không xóa tay, điền vùng bị che hoặc vẽ đường viền cơ thể. Khác biệt về quần áo, tư thế, khuôn hình và nguồn silhouette BodyM/RGB vẫn tồn tại dù định dạng pixel giống nhau.

## Trạng thái cuối và unknown

| Trạng thái | Ý nghĩa |
| --- | --- |
| `input_rejected` | Chưa đủ bằng chứng đầu vào: không có người, nhiều người chưa chọn được người chính, thiếu vùng thân/phần dưới cơ thể, ảnh quá nhỏ hoặc quá ít chi tiết, che khuất nặng được khai báo. Không gọi bộ phân loại. |
| `processed_unknown` | Đã chạy RGB nhưng còn mơ hồ, quần áo rộng che hình thể, góc nghiêng hẳn/lưng được khai báo, hoặc bằng chứng vùng thân chưa đủ. Xem top class như gợi ý để nghiên cứu. |
| `research_rgb_candidate` | Có nhãn ứng viên từ RGB. **Không xác nhận đó là dáng người thật**, dù softmax cao. |
| `input_error` | Không đọc được tệp ảnh. |

`rules.json` lưu các giả thuyết kỹ thuật được đặt trước khi chạy bộ ảnh này. Ngưỡng softmax 0,60 và chênh lệch hai lớp đầu 0,15 **chưa hiệu chỉnh/kiểm chứng**, không phải ngưỡng bảo đảm đúng. Không tối ưu chúng theo tập test ResNet18, BodyM testA/testB hoặc các ảnh RGB hiện có. Chưa thể dùng các ngưỡng này như cam kết chất lượng trên website.

RGB không cần đầy đủ cổ tay/cổ chân. Hiện vẫn cần tối thiểu ba mốc vai/hông tin cậy, có vai và hông, và ít nhất một gối nằm dưới vùng hông hợp lý. Bộ lọc có thể từ chối nhầm khi YOLO mất các mốc này dù người thật vẫn hiện rõ; lý do từ chối thể hiện thiếu bằng chứng từ detector, không chứng minh người bị cắt. Chưa có bộ phát hiện hoàn chỉnh cho che khuất, áo quá rộng hoặc góc chụp. Có thể bổ sung đánh giá khi có nhiều ảnh được duyệt.

## Chạy một ảnh bằng PowerShell

```powershell
Set-Location 'C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service'
.\.venv\Scripts\python.exe -X utf8 -B .\test_rgb_shape_flexible.py .\uploads\body_test_01.jpg
```

Không bắt buộc khai báo tư thế hoặc loại áo để chạy RGB. Nếu đã quan sát và xác nhận ảnh gần chính diện, trang phục tương đối ôm, có thể chạy:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_rgb_shape_flexible.py .\uploads\body_test_01.jpg --view front --clothing fitted --occlusion none_or_minor
```

Đây chỉ là khai báo của người kiểm tra. Không khai báo `fitted` cho mọi ảnh để ép nhánh tỷ lệ chạy. Tay sát thân vẫn có thể làm nhánh tỷ lệ từ chối, trong khi RGB tiếp tục chạy.

## Chạy một thư mục

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_rgb_shape_flexible.py --folder .\uploads
```

Chỉ đọc các ảnh ngay trong thư mục, không tự quét thư mục con. Có thể lặp `--folder`. Không đọc ảnh từ `datasets/`, không sử dụng tập test để chọn ngưỡng. Với batch, dùng metadata riêng cho từng ảnh nếu cần khai báo góc chụp/trang phục; không có lựa chọn áp dụng `front/fitted` lên toàn batch.

Lặp lại phép thử 10 tệp sẵn có cùng các ghi chú quan sát đã lưu:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_rgb_shape_flexible.py --folder .\uploads --folder .\uploads\pose_test_inputs --review .\experiments\rgb_shape_flexible_v1\local_capture_review.json
```

Metadata gắn với SHA-256 ảnh, ghi rõ người quan sát và ghi chú. File này **không chứa nhãn dáng thật hoặc số đo**. Nếu ảnh thay đổi, công cụ từ chối áp dụng nhận xét cũ. Chỉ ghi nhận che khuất nặng khi có căn cứ; `--occlusion severe` từ chối toàn ảnh. Tình trạng chưa khai báo không được tự coi là đã xác minh không có che khuất.

## Kết quả và kiểm thử

Mỗi lần chạy tạo một thư mục mới `uploads/rgb_shape_flexible_v1/<thời điểm>_<id>/`, không ghi đè kết quả cũ:

- `index.html`: RGB gốc, RGB 224px, pose, segmentation, silhouette, bảng softmax, tỷ lệ nếu có, lý do bỏ qua và trạng thái cuối.
- `predictions.csv`, `results.json`, `summary.json`: bảng và thống kê. Đếm ảnh đã xử lý tách biệt với nhãn ứng viên và unknown; không tính độ chính xác.
- `run_config.json`, `integrity.json`: cấu hình, checksum code/trọng số, kiểm tra không thay đổi trong lần chạy.
- Thư mục từng ảnh: `result.json`, bản sao ảnh gốc, ảnh debug; silhouette được ghi rõ là chỉ xem hay thực sự đã đưa vào MobileNetV3.

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_rgb_shape_flexible.py -v
```

22 test mới gồm kiểm tra luồng cho các tư thế, unknown khi điểm cao nhưng áo rộng, tách hai nhánh, checkpoint và preprocessing thật, và chạy cả hai model trên **fixture tổng hợp chỉ để kiểm tra phần mềm**. Fixture không phải ảnh người thật và không được dùng như dữ liệu huấn luyện hay chứng cứ chính xác.

Xem [REPORT_VI.md](REPORT_VI.md) để biết kết quả thực tế và giới hạn. Bước tiếp theo là bộ RGB có quyền sử dụng, nhiều tư thế và nhãn/số đo thật để đánh giá độc lập; chưa tự train hoặc thay ngưỡng.
