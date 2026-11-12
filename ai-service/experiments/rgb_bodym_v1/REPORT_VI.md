# Kết quả thử nghiệm pipeline RGB → BodyM v1

Pipeline đã được triển khai và kiểm tra về mặt phần mềm. **Chưa có bằng chứng suy luận trọn vẹn trên một ảnh RGB người thật đủ điều kiện**: các ảnh cục bộ được thử đều bị từ chối. Không trả tỷ lệ cho các ảnh này và không ép điều kiện để tạo kết quả.

## Kết quả thực tế

| Đầu vào cục bộ | YOLO Pose / Seg: số người | Silhouette ứng viên | Kết quả |
|---|---:|---|---|
| `uploads/body.jpg` | 1 / 1 | Có | `cannot_estimate`; chưa khai báo view/clothing và `arms_touch_analysis_band`. |
| `uploads/pose_test_inputs/no_person.png` | 0 / 0 | Không | Từ chối vì không có người. Đây là ảnh trống kiểm tra âm tính, không phải ảnh người thật. |
| `uploads/pose_test_inputs/bus.jpg` | 4 / 3 | Không chọn người | Từ chối nhiều người; không tự chọn người lớn nhất. |
| `uploads/pose_test_inputs/upper_body.jpg` | 1 / 1 | Có | Từ chối vì thiếu keypoint/toàn thân và `frame_clipped`. |

Với `body.jpg`, đầu/chân gần khung tạo **cảnh báo `frame_near_edge`**, không bị kết luận là cắt khung. Kiểm tra đối chứng dùng lại pose/mask thực tế và giả định khai báo front/fitted vẫn cho `arms_touch_analysis_band`; vậy việc từ chối không chỉ do thiếu khai báo. Đây là khai báo giả định để kiểm tra logic, không phải xác nhận ảnh thật đáp ứng front/fitted.

Đã xem trực tiếp lớp phủ segmentation: tay buông sát thân, một phần tay/trang phục nằm cùng silhouette thân. Mask người bao gồm áo, quần, giày và tóc; không phải đường viền giải phẫu.

Bằng chứng: [trang xem RGB/Pose/Seg/silhouette](smoke_20261021T140412_3336c96d/inspection.html), [thống kê smoke](smoke_20261021T140412_3336c96d/summary.json), [kiểm tra giả định front/fitted](smoke_20261021T140412_3336c96d/counterfactual_capture_check.json).

## MobileNetV3 và calibration

- Nạp nguyên `models/bodym_ratio_baseline/mobilenetv3_small_v1/best.pt`, kiểm tra SHA256 với bản khóa model. Chỉ eval/inference, không cập nhật trọng số hoặc BatchNorm.
- Forward bằng **một silhouette có sẵn thuộc BodyM source train/fit** đã trả hai giá trị hữu hạn và khoảng nguồn. Đây chỉ là kiểm tra module trong miền nguồn, không phải suy luận thành công hoặc đánh giá sai số trên RGB. Xem [kiểm tra regressor miền nguồn](smoke_20261021T140412_3336c96d/source_domain_regressor_smoke.json).
- Nhánh nối đầy đủ cũng đã chạy với checkpoint thật trên hình học giả lập **chỉ trong unit test**. Không dùng hình đó làm dataset, ảnh người thật hoặc bằng chứng model chính xác.
- Với ảnh RGB qua mọi điều kiện trong tương lai, đầu ra sẽ là dự đoán W/H và C/H sau đảo chuẩn hóa + exp. Không chuyển thành số cm hay 5 nhãn.
- Đã hỗ trợ calibration cùng model: nửa độ rộng W/H 0,071852, C/H 0,066027. Khoảng là tham chiếu từ BodyM; JSON luôn ghi rõ chưa có độ phủ được xác minh trên RGB. Với những ảnh RGB hiện bị từ chối, cả tỷ lệ lẫn khoảng đều null.

## So sánh định dạng silhouette

Đã xem [bảng so sánh RGB với 8 ảnh fit BodyM](../../uploads/rgb_bodym_results/body_20261021T135955_2efc5ae8/silhouette_comparison.jpg); không xem testA/testB. Tám ảnh fit được lấy theo thứ tự cố định để mô tả định dạng, không đại diện cho toàn bộ phân bố hoặc dùng đặt ngưỡng mới.

| Thuộc tính | BodyM được đối chiếu | Mask YOLO từ body.jpg |
|---|---|---|
| Pixel native | L, nền 0, người 255; xác minh trực tiếp trên 8 mẫu | L, nền 0, người 255 |
| Khung native | 720×960, aspect 0,75 | 618×986, aspect ≈0,627 |
| Resize trước padding | 192×256 | 160×256 |
| Padding trái/phải khi về 256 | 32 / 32 pixel | 48 / 48 pixel |
| Người chiếm chiều cao khung | Nhỏ hơn body.jpg trong 8 mẫu xem | Khoảng 99,1% |
| Tư thế tay | Có khoảng nền tay–thân tương đối rõ | Tay nhập vào đường viền thân |
| Đường viền | Silhouette nguồn BodyM; hướng camera chính thức còn chưa xác minh | YOLO nhận vùng người nhìn thấy, gồm quần áo/tóc và sai số phân đoạn |

Phần xử lý tensor **giống chính xác hàm lúc train**: giữ tỷ lệ, nearest resize, padding đen, L lặp 3 kênh, chia 255 và mean/std ImageNet. Unit test xác nhận tensor khớp từng phần tử và khớp mảng `.npy` lưu ra. Không crop hoặc stretch để ép RGB thành khung BodyM; như vậy sẽ thay quy ước đã train và cần được kiểm chứng riêng.

Hai đầu vào cùng định dạng không làm chúng cùng phân bố: quần áo rộng, tóc, giày, tay che eo/hông, chân khép, camera nghiêng, méo phối cảnh và mask thiếu/lẫn nền có thể làm sai dự đoán. Các ngưỡng chất lượng hiện được tái sử dụng nguyên từ Model 2.2, vốn là heuristic của bài toán đường viền; có thể từ chối cả ảnh hữu ích cho hồi quy. Chưa chứng minh độ nhạy/đặc hiệu của bộ lọc trên RGB.

## File mới và giới hạn trước website

Chỉ thêm:

- `test_rgb_bodym.py`: CLI nhận đường dẫn ảnh và khai báo quan sát tùy chọn.
- `experiments/rgb_bodym_v1/pipeline.py`: nối các module hiện có, xử lý silhouette, nạp checkpoint/calibration, lưu kết quả.
- `experiments/rgb_bodym_v1/smoke.py`: kiểm tra ảnh cục bộ, tái sử dụng kết quả body.jpg, kiểm tra regressor miền nguồn và checksum.
- `tests/test_rgb_bodym_pipeline.py`: 12 unit test; tất cả đạt sau bổ sung trường hợp mask sai kích thước.
- `experiments/rgb_bodym_v1/README_VI.md`, báo cáo và thư mục smoke; kết quả ảnh/JSON trong `uploads/rgb_bodym_results/`.

122 file đầu vào/code/model được theo dõi trước/sau smoke không đổi, xem [integrity](smoke_20261021T140412_3336c96d/integrity.json). [Kiểm tra cuối](smoke_20261021T140412_3336c96d/final_validation.json) ghi nhận 12 unit test đạt sau bổ sung mask sai kích thước, tensor lưu ra khớp hàm training và link báo cáo/HTML hợp lệ. Thống kê smoke ban đầu giữ mốc 11 test trước bổ sung, không ghi đè lịch sử. Không sửa/training lại model, dataset, Backend, Frontend, CSDL hoặc API; không dùng testA/testB chọn model/ngưỡng.

Trước website còn cần: ảnh RGB người thật được phép sử dụng với số đo ghép đúng; đủ ảnh phù hợp để xác minh thành công end-to-end; đánh giá sai số và từ chối theo tư thế/trang phục/camera; calibration trên đúng miền RGB; kiểm chứng hoặc thiết kế lại cơ chế xác nhận view/clothing hiện đang là khai báo của người thử. Chưa tạo tiêu chí 5 dáng từ hai tỷ lệ này.

Lệnh chạy và vị trí file kết quả: [README](README_VI.md). Tài liệu chính thức về mask nguyên kích thước với `retina_masks=True`: [Ultralytics Predict](https://docs.ultralytics.com/modes/predict/). Kết quả hiện tại được kiểm tra từ code và ảnh cục bộ, không suy ra từ tên thư mục.
