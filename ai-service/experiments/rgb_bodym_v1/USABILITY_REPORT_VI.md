# Chẩn đoán tay và batch RGB — FashionAI

Kết luận: chưa có bằng chứng lỗi logic ở `arms_touch_analysis_band` của `body.jpg`; giữ nguyên bộ lọc. Đã bổ sung debug chính xác theo hàng ảnh, hướng dẫn chụp và batch wrapper có HTML. Bộ thử cục bộ có **0/8 ảnh đạt**, chưa có RGB người thật được chấp nhận để trả hai tỷ lệ.

## Bằng chứng chính xác trên body.jpg

Dùng lại pose và mask đã lưu, không chạy lại các bước đã đạt. Tất cả số giao dưới đây được replay bằng nguyên `_central_run`, `_segment_row_interval`, `_arm_run_relationship` trong `app/services/body_measurement.py` và khớp bộ đếm cũ.

| Dải proxy | Tọa độ y trên ảnh 618×986 | Giao cẳng tay / đoạn thân |
|---|---|---|
| Vai | 194–208 | 0 |
| Eo | 351–365 | 30: tay trái 15 hàng, tay phải 15 hàng |
| Hông | 461–475 | 14: tay trái 11 hàng, tay phải 3 hàng |

Đây là **44 giao hàng ảnh–chi**, không phải 44 ảnh độc lập. L/R là nhãn giải phẫu do YOLO xuất, không phải trái/phải của người xem.

Ví dụ y=351: đoạn foreground chứa tâm thân chạy từ x=227 đến x=459; cẳng tay trái đi qua x≈442,44, tay phải x≈241,67. Cả hai nằm sâu trong cùng đoạn mask trắng, `distance_to_run_px=0`; không phải chỉ gần thân 2 pixel. Ở y=461, đoạn mask x=223–462 cũng chứa hai đường cẳng tay x≈447,78 và 237,80.

Quy tắc hiện tại đã phân biệt: có khe nền và tay ở foreground riêng thì chỉ cảnh báo gần dải; cùng đoạn foreground qua tâm thân thì chặn. Test cũ và mới đều xác nhận điều này. Không thấy bằng chứng off-by-one hoặc nhầm bên tay trên body.jpg.

Điều được xác nhận là **mask gộp tay với vùng áo/thân**, không chứng minh tay thật sự chạm cơ thể giải phẫu. Một khe rất hẹp trong RGB có thể không được YOLO giữ lại. Bộ lọc không có mask giải phẫu để trừ tay/áo một cách đáng tin cậy; bỏ lỗi sẽ cho qua đường viền bị nhiễu. Các keypoint tay có confidence cao và box Pose/Seg khớp tốt cũng không tự làm đường viền này đúng.

Eo proxy vẫn ở 60% khoảng vai–hông, y≈357,91; chưa được chứng minh là eo giải phẫu. Không dịch dải để tránh tay. Vai/hông là joint proxy, không phải vòng vai/hông thật. Mask chính không chạm khung: đầu cách 5 pixel, chân cách 4 pixel; `frame_near_edge` chỉ là cảnh báo.

Xem [debug toàn ảnh](../../uploads/rgb_bodym_debug/20261021T143539_1909f02b/debug_full.png), [phóng eo](../../uploads/rgb_bodym_debug/20261021T143539_1909f02b/debug_waist.png), [phóng hông](../../uploads/rgb_bodym_debug/20261021T143539_1909f02b/debug_hip.png), [44 giao và số liệu](../../uploads/rgb_bodym_debug/20261021T143539_1909f02b/arm_diagnosis.json). Các ảnh debug chỉ để xem, không đưa vào model.

## Bộ thử batch đã chạy

Lệnh: `batch_test_rgb_bodym.py uploads uploads/pose_test_inputs --reuse-previous`, quét không đệ quy. Tái sử dụng 4 từ chối cũ sau kiểm tra core/weights, SHA256 ảnh và khai báo; chạy mới 4 ảnh còn lại. Không chọn model hoặc thay ngưỡng theo kết quả.

| Ảnh | Kết quả / lý do kỹ thuật ngoài khai báo unknown |
|---|---|
| ao.jpg | Thiếu pose/keypoint; ảnh sản phẩm có thể vẫn bị YOLO phát hiện giống người. |
| ao1.png | Thiếu pose/keypoint, mask phân mảnh. |
| body.jpg | Tay nhập vào đoạn mask thân. |
| bus.jpg | Nhiều người (Pose 4, Seg 3). |
| no_person.png | Không có người; ảnh trống kiểm tra âm tính. |
| single_person.jpg | Dấu hiệu nghiêng/xoay, tay che thân hoặc nhập vào mask. |
| upper_body.jpg | Thiếu toàn thân/keypoint, chạm/cắt khung. |
| test.jpg | Tay che thân/nhập vào mask. |

**0 đạt, 8 từ chối, 0 lỗi đọc = 0% qua lọc trên 8 file.** Tất cả cũng chưa có khai báo front/fitted; thống kê tách riêng cho thấy cả 8 vẫn có lỗi nội dung khác, không có ca chỉ thiếu khai báo. Các lý do có thể chồng nhau.

Bộ thử có sản phẩm, ảnh trống, cảnh nhiều người và crop từ cùng ảnh nguồn; 8 byte-checksum khác nhau không đồng nghĩa 8 người độc lập. Đây chưa phải bộ ảnh được chụp đúng protocol hoặc mẫu đại diện. Không suy tỷ lệ 0% thành bộ lọc sai, model không học hoặc xác suất người dùng website được chấp nhận.

[HTML từng ảnh](../../uploads/rgb_bodym_batch_results/20261021T143816_d3f7c9a0/inspection.html) có RGB, segmentation, silhouette, debug, lý do và JSON. [Thống kê](../../uploads/rgb_bodym_batch_results/20261021T143816_d3f7c9a0/summary.json), [bảng CSV](../../uploads/rgb_bodym_batch_results/20261021T143816_d3f7c9a0/results.csv).

## Trọn pipeline và kiểm thử

Ảnh đủ điều kiện trong batch được chuyển nguyên qua `run_pipeline` đến MobileNetV3, xuất hai tỷ lệ cùng cảnh báo nghiên cứu và khoảng BodyM nếu có. Model được nạp một lần dùng chung, giữ eval/inference. Nhánh này đã được kiểm thử bằng fixture giả lập và checkpoint thật; **không tính fixture vào bộ 8 ảnh, không coi đó là thành công trên RGB người thật**.

Đã đạt 10 test debug/batch mới, 12 test pipeline hiện có và 45 test logic đường viền hồi quy: **67 test ở ba file đã chạy**. Kiểm tra tay tách bởi khe nền vẫn được phân biệt với tay bị nối mask. Không thay điều kiện, ngưỡng, thuật toán phân đoạn, trọng số, preprocessing hoặc protocol chọn model. Không train hoặc tính MAE/Accuracy RGB.

40 file core/model/ảnh đầu vào được batch theo dõi trước/sau không đổi, xem [integrity](../../uploads/rgb_bodym_batch_results/20261021T143816_d3f7c9a0/integrity.json). Không sửa FashionNet, YOLO, ResNet18, MobileNetV3, dataset, API, Backend, Frontend hoặc CSDL. Không dùng BodyM testA/testB.

## Việc còn thiếu

- Chụp một bộ RGB được phép dùng theo [hướng dẫn](CAPTURE_GUIDE_VI.md): đủ toàn thân, khoảng nền giữa cẳng tay và eo/hông, trang phục ôm vừa, nền đơn giản, camera thẳng. Không xóa tay/chỉnh cơ thể để vượt lọc.
- Rà view/clothing riêng từng ảnh bằng template/checksum; không khai báo đồng loạt front/fitted. [Lệnh batch và cách ghi nhận](BATCH_GUIDE_VI.md).
- Để kết luận bộ lọc quá nghiêm, cần nhiều ảnh người thật có đánh giá độc lập về pose, khe tay, chất lượng mask và lý do từ chối; giữ cả ca tốt/lỗi. Nếu chứng minh lỗi hệ thống, phiên bản thay đổi phải có bằng chứng nhiều ảnh, ghi ngưỡng/lý do trước–sau và kiểm thử hồi quy. Ảnh hiện tại chưa đủ căn cứ điều chỉnh.
- Để đánh giá dự đoán tỷ lệ, cần RGB ghép đúng số đo thật, tách theo người và calibration đúng miền RGB. Đường viền áo không tự trở thành cơ thể thật. Chưa phân loại 5 dáng hoặc triển khai website.

File mới: `batch_test_rgb_bodym.py`, `experiments/rgb_bodym_v1/{batch.py,debug.py,CAPTURE_GUIDE_VI.md,BATCH_GUIDE_VI.md,USABILITY_REPORT_VI.md}`, `tests/test_rgb_bodym_usability.py`; thư mục debug/batch mới trong uploads. Pipeline một ảnh và bộ lọc cũ giữ nguyên.
