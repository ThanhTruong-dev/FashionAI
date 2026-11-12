# Kết quả thử tách tay có bằng chứng — BodyM/RGB

Đã tạo bản thử nghiệm riêng. **Chưa xử lý an toàn được uploads/body_test_01.jpg**: mask sau giữ nguyên, MobileNet không được gọi, không trả hai tỷ lệ hoặc nhãn dáng người.

## Kết quả thực tế trên ảnh yêu cầu

Đã chạy bằng YOLO hiện có và checkpoint cũ, với `--view front --clothing fitted` để kiểm tra riêng tay trong điều kiện khai báo quan sát thuận lợi. Đây không phải nhãn giải phẫu/camera được xác minh tự động. Không sửa ảnh đầu vào.

- Pose/Segmentation đều phát hiện một người; ảnh đủ toàn thân qua các kiểm tra ban đầu, không bị cắt khung.
- Dải eo y=368–382 có 31 giao hàng ảnh–chi; dải hông y=472–486 có 30. Vai không có giao tay. 61 giao không phải 61 ảnh/subject.
- Cả hai bên không có đường khe nền RGB đạt đủ bằng chứng qua toàn bộ 30 hàng cần kiểm tra. Bên trái: 23 hàng không tìm được dải màu nền đủ rộng, 7 hàng thiếu tương phản/đỡ mask ở biên khe. Bên phải: 8 hàng không có dải màu nền đủ rộng, 22 hàng nền mẫu không đủ đồng nhất.
- Đây là **không đủ bằng chứng theo heuristic bảo thủ**, không chứng minh mọi vị trí hoàn toàn không có khe vật lý. Một khe hẹp, bóng đổ hoặc thay đổi màu nền có thể không đạt kiểm tra.
- Trạng thái `cannot_estimate`; giữ `arms_touch_analysis_band`, bổ sung `arm_body_boundary_unobserved_or_ambiguous`. Sửa **0 pixel**, không thêm foreground, `ratios=null`, `mobilenet_invoked=false`.

Bằng chứng: [HTML so sánh](../../uploads/rgb_arm_separation_v1/body_test_01_20261022T073329_f31fd858/inspection.html), [mask gốc / tay ứng viên / sau](../../uploads/rgb_arm_separation_v1/body_test_01_20261022T073329_f31fd858/arm_comparison.png), [JSON và từng điều kiện](../../uploads/rgb_arm_separation_v1/body_test_01_20261022T073329_f31fd858/experiment.json). Lần thử đầu vẫn được giữ riêng, không ghi đè.

## Điểm mới so với pipeline cũ

| Tình huống | Bản thử xử lý |
|---|---|
| Tay gần hoặc xuôi cạnh thân, có khe nền quan sát được | Giữ mask người, tách các đoạn tay quan sát được để kiểm tra thân; không yêu cầu một góc dang tay cố định. |
| RGB còn khe rõ nhưng YOLO nối sai một cầu mask nhỏ | Thử gỡ pixel nền có bằng chứng, rồi chạy lại toàn bộ kiểm tra cũ. Chỉ commit nếu tất cả kiểm tra đạt. |
| Tay và thân nhập mask, không thấy ranh giới đủ tin cậy | Không cắt theo đường xương, không nội suy eo/hông; từ chối. |
| Chống hông, tay che eo/thân | Giữ điều kiện occlusion, không tái tạo vùng bị che. |

Khoanh tay bằng keypoint không cho biết bề dày thật của tay hoặc phần thân phía sau. Vì vậy bản thử **không xóa capsule tay**. Chỉ mở khe nền RGB có màu/độ tương phản, kết nối và độ phủ đủ điều kiện; không có inpainting, ước lượng eo từ hông hay vẽ đường nối tưởng tượng. Ngưỡng mới là giả thuyết kỹ thuật chưa được thẩm định; chưa có căn cứ chọn chúng như chuẩn an toàn khoa học.

`rules.json` được khóa trước smoke: khoảng cách Lab đến nền ≤2; nền mẫu P90 phân tán ≤2; tương phản hạt giống foreground ≥10; biên khe ≥6; bề rộng khe ≥3 pixel; phải đủ 100% hàng cần kiểm tra và kết nối với nền gốc phía trên/dưới; diện tích xóa tối đa 2% foreground. Không tìm kiếm/nới các giá trị theo body_test_01. Các điều kiện mơ hồ hoặc sửa một bên chưa giải quyết hết sẽ rollback.

## Sự khác biệt với silhouette BodyM

Model hiện tại đã train trên toàn người có tay. Xóa cả tay, chỉ giữ torso hoặc dựng eo bị che sẽ tạo biểu diễn chưa được train. Do đó mask bóc các đoạn tay là **debug only**, không đưa vào MobileNet. Đầu vào model vẫn toàn người, giữ tay, chỉ cho phép sửa lỗi gộp nền có bằng chứng, rồi dùng nguyên `letterbox_tensor` 256×256 và mean/std lúc train.

[So sánh với 8 ảnh BodyM train/fit](../../uploads/rgb_arm_separation_v1/body_test_01_20261022T073329_f31fd858/silhouette_comparison.jpg) cho thấy tư thế tay xuôi/áo/framing khác các ví dụ nguồn, dù cùng màu 0/255 và padding. Không xem testA/testB. Giữ tay giúp tránh sai lệch rõ ràng do torso-only nhưng **không chứng minh cùng phân bố**. Mọi suy luận RGB và khoảng BodyM vẫn phải mang cảnh báo chưa kiểm chứng; không có bảo đảm độ phủ trên RGB đã sửa mask.

## Kiểm thử và phạm vi

- **12 test mới đạt**, bao gồm bốn tư thế yêu cầu, trường hợp phục hồi khe nền thành công trong fixture, không xóa người khi cùng màu nền, không vượt cắt khung, giới hạn diện tích và rollback.
- **12 test pipeline cũ + 45 test đường viền cũ đạt**: tổng 69 test trong ba file đã chạy.
- Nhánh qua lọc mới đã chạy MobileNet thật trên fixture tổng hợp để kiểm tra phần mềm. Không tính fixture là RGB người thật, dataset hoặc bằng chứng chính xác số đo; không tính MAE hay Accuracy.
- Ảnh body_test_01 thực tế chưa qua được nhánh mới, nên không báo giả hai tỷ lệ.
- Giữ nguyên model, dataset, pipeline cũ, ngưỡng cũ, API, Backend, Frontend và CSDL. Không train hoặc tạo nhãn 5 dáng.

File mới: `test_rgb_arm_separation.py`, `experiments/rgb_arm_separation_v1/{evidence.py,pipeline.py,rules.json,README_VI.md,REPORT_VI.md}`, `tests/test_rgb_arm_separation.py` và thư mục kết quả mới trong uploads. [Hướng dẫn chạy](README_VI.md).

## Bước tiếp theo

Chuẩn bị một nhóm nhỏ ảnh RGB được phép sử dụng, gồm tay xuôi có khe thật, sát thân, chống hông và che eo; có người đánh dấu ranh giới tay/thân **nhìn thấy được**, vùng không quan sát được và lỗi YOLO. Kiểm tra sửa mask trên những nhãn đó trước khi thay bộ lọc mặc định. Để đánh giá hai tỷ lệ, bổ sung số đo thật ghép đúng theo người. Có thể đánh giá công cụ phân đoạn riêng tay/thân, nhưng ngay cả phân đoạn tốt cũng không tự khôi phục đường viền bị che; trường hợp ấy vẫn cần unknown/cannot_estimate hoặc ảnh bổ sung.

Tài liệu kỹ thuật sử dụng: [OpenCV — chuyển RGB/Lab với đầu vào float được chuẩn hóa](https://docs.opencv.org/4.12.0/d8/d01/group__imgproc__color__conversions.html). Các ngưỡng và quyết định sửa mask là thử nghiệm riêng của dự án, không phải kết luận từ tài liệu OpenCV.
