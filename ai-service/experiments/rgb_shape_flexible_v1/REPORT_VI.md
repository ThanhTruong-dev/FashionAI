# Kết quả thử nghiệm RGB độc lập — 22/10/2026

Đã chạy YOLO Pose, YOLO Segmentation và ResNet18 thật trên ảnh có sẵn. Không train, sửa checkpoint hoặc thay pipeline cũ.

Kết quả cuối: [HTML](../../uploads/rgb_shape_flexible_v1/20261022T075051_3655c5e4/index.html), [CSV](../../uploads/rgb_shape_flexible_v1/20261022T075051_3655c5e4/predictions.csv), [JSON](../../uploads/rgb_shape_flexible_v1/20261022T075051_3655c5e4/results.json).

## Kết quả thực tế

- 10 tệp: ảnh trong `uploads/` và `uploads/pose_test_inputs/`. Có ảnh cắt từ cùng nguồn, ảnh sản phẩm và một negative control tổng hợp; **không phải 10 người độc lập**.
- Pipeline tỷ lệ cũ: 0/10 đủ điều kiện chạy MobileNetV3.
- Bản mới: **5/10 đã chạy RGB**, tăng thêm 5 tệp xử lý được so với nhánh cũ từ chối. Trong đó 2 nhãn ứng viên nghiên cứu, 3 unknown. Đây không phải mức tăng độ chính xác.
- 5 tệp bị từ chối toàn bộ do thiếu thông tin đầu vào. Không có ảnh RGB thực tế nào đủ điều kiện chạy MobileNetV3 trong bộ thử này.

| Ảnh đã chạy RGB | Top class / softmax chưa hiệu chỉnh | Trạng thái cuối | Vì sao bỏ qua tỷ lệ |
| --- | --- | --- | --- |
| `uploads/body.jpg` | rectangle / 90,78% | Ứng viên rectangle, chưa xác nhận | Tay làm nhiễu dải đo; độ ôm trang phục chưa xác nhận |
| `uploads/body_test_01.jpg` | rectangle / 54,81% | unknown | Tay làm nhiễu dải đo |
| `uploads/pose_test_inputs/single_person.jpg` | rectangle / 50,65% | unknown | Áo khoác rộng, góc xoay chưa rõ, tay che/chạm vùng đo |
| `uploads/test.jpg` | inverted_triangle / 49,38% | unknown | Áo dài che hình thể, tay trước eo |
| `uploads/test02.jpg` | inverted_triangle / 83,91% | Ứng viên inverted_triangle, chưa xác nhận | Thiếu cẳng chân/chân; pose và frame không đạt điều kiện đo toàn thân |

`test02.jpg` vẫn có vùng thân, hông và gối đủ bằng chứng để thử RGB. Thiếu chân không tự động chặn bộ phân loại; không dùng ảnh này để ước lượng tỷ lệ.

Các tệp từ chối:

- `ao.jpg`: thiếu bằng chứng phần dưới cơ thể; ảnh còn nhìn từ lưng.
- `ao1.png`: không đủ mốc vai/hông đáng tin, dù detector có thể trả một detection.
- `bus.jpg`: nhiều người, chưa xác định người chính.
- `no_person.png`: không có người.
- `upper_body.jpg`: bản cắt thân trên, thiếu bằng chứng phần dưới cơ thể.

## Phạm vi đã kiểm tra

Ảnh thật có tay xuôi/tay sát thân (`body`, `body_test_01`), bắt chéo chân và xoay thân (`single_person`), trang phục rộng/che thân (`test`, `single_person`), và thiếu chân (`test02`). Chưa có ảnh thật chống hông phù hợp trong bộ thử. Góc nghiêng nhẹ chưa có bộ kiểm chứng đủ lớn hoặc góc chụp chuẩn.

22 test mới đạt; 12 test pipeline RGB→BodyM cũ và 45 test phân tích đường viền cũ cũng đạt: **79/79 trong ba nhóm đã chạy**, không phải toàn bộ test của dự án. Test tư thế bằng keypoint tổng hợp chỉ chứng minh bộ lọc RGB không áp quy định dang tay/đứng thẳng; không chứng minh ResNet18 nhận diện đúng những tư thế đó. Một test dùng cả checkpoint thật trên fixture tổng hợp kiểm tra luồng hai nhánh; không tính như ảnh RGB thực tế vượt điều kiện.

## Giới hạn

- ResNet18 học trên 144 ảnh train có nhãn tham khảo; kết quả test lịch sử 64,52%, Macro-F1 0,6677 không phải độ chính xác trên bộ RGB này và không xác nhận số đo/dáng thật. Chỉ đọc kết quả đã lưu, không chạy lại test hoặc dùng test để chọn ngưỡng.
- Ngưỡng unknown 0,60 / gap 0,15 là mặc định kỹ thuật, chưa được hiệu chỉnh. Không dùng điểm cao như bằng chứng đúng. Các ngưỡng được lưu trước khi infer và không đổi theo kết quả batch.
- Bộ lọc vẫn phụ thuộc độ tin cậy YOLO. Thiếu mốc có thể gây từ chối nhầm; che khuất/áo rộng chưa khai báo có thể bị bỏ sót. Cần quan sát hoặc đánh giá độc lập để biết tỷ lệ nhận sai/từ chối nhầm.
- MobileNetV3 và calibration chỉ được kiểm chứng trên silhouette BodyM; tư thế, quần áo, tóc, nền và khuôn hình RGB khác phân bố. Không bảo đảm độ phủ khoảng dự đoán trên RGB.
- Không có nhãn/số đo thật cho các ảnh này, nên không tính Accuracy/MAE và không điều chỉnh model hay ngưỡng theo chúng.
- Hai tỷ lệ không đủ căn cứ phân biệt năm dáng; kết quả ratio không tác động nhãn RGB. Chưa có API hoặc tích hợp website.

Bước tiếp theo phù hợp: thu bộ ảnh RGB có quyền sử dụng và nhãn/số đo kiểm chứng, chụp mỗi người ở nhiều tư thế, chia tập theo người; đánh giá riêng khả năng chạy, nhãn RGB, unknown và sai số tỷ lệ. Giữ tập đánh giá độc lập, chưa tự train trong bước này.
