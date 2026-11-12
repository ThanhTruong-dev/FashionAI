# Kết quả kiểm tra kỹ thuật — 22/10/2026

[HTML kết quả cuối](../../uploads/body_observability_v1/20261022T090000_7540a589/index.html) · [JSON](../../uploads/body_observability_v1/20261022T090000_7540a589/results.json) · [Cấu hình trước batch](../../uploads/body_observability_v1/20261022T090000_7540a589/run_config.json)

## Đã hoạt động

YOLO Pose và Segmentation chạy mới trên 15 ảnh trong `uploads/FashionAI_15_anh_test/images/`. Bộ kiểm tra chỉ nhận RGB, pose và mask; không nhận dự đoán/softmax ResNet18, loại trang phục hoặc nhãn kịch bản. Lấy lại 15 dự đoán RGB đã lưu để debug, dựa trên checksum ảnh và định danh checkpoint. Không train model hoặc tính Accuracy/MAE.

| Trạng thái | Số ảnh | Diễn giải |
| --- | ---: | --- |
| suitable | 1 | `02_tay_hoi_dang.jpg`: ba dải đường viền có hỗ trợ kỹ thuật; tay và thân có đoạn nền tách trong mask. |
| unsuitable | 0 | Bộ 15 ảnh này không có trường hợp rơi vào điều kiện thiếu thông tin tối thiểu. Không có nghĩa 14 ảnh còn lại phù hợp. |
| uncertain | 14 | Còn nhập nhằng về đường viền, tay, góc chụp hoặc mask. Giữ nhãn công bố unknown. |

Tất cả 15 kết quả đều có `trusted=false`; chưa có kết luận dáng người đáng tin cậy. Ảnh suitable chỉ giữ được ứng viên RGB nghiên cứu riêng, không được xác nhận là dáng thật hay trang phục ôm. MobileNetV3 không chạy trong thử nghiệm kiểm tra này; pipeline tỷ lệ và điều kiện cũ giữ nguyên.

## Những dấu hiệu ghi nhận được

- 13 ảnh có ít nhất một dải tay/thân cùng đoạn mask (`arm_shared_contour`). Đây không phải nhãn “đồ rộng”.
- Ảnh 06 và 08 có thêm đường tay chiếu qua phần giữa các mốc thân ở một dải; bộ kiểm tra toàn vùng thân cũ cũng cung cấp cờ che thân cho 06, 08 và 10. Các cờ có thể trùng nhau.
- Ảnh 05 có cờ chạm mép/cắt khung; ảnh 07 có keypoint không được mask hỗ trợ; ảnh 08 có dấu hiệu xoay; ảnh 10 có đường viền dải eo không ổn định.
- Ảnh 14 (hoodie rộng) là uncertain vì chưa tách được đường viền tay/thân; **chưa phát hiện hoặc xác nhận được độ rộng áo một cách độc lập**.
- Ảnh 15 (váy rộng) có thêm đường viền hông lớn so với khoảng chiếu khớp vai. Đây là dấu hiệu nhập nhằng, không đủ để kết luận nguyên nhân là váy rộng.

Không sửa ngưỡng theo 15 ảnh. Trong rà soát có bổ sung một kiểm thử tổng hợp cho tay che vùng thân nằm giữa các dải, và dùng lại cờ `arms_occlude_torso` sẵn có. Phân bố kết quả trước/sau đều 1 suitable, 0 unsuitable, 14 uncertain. Hai lần chạy được giữ riêng, không ghi đè dữ liệu cũ.

## Kiểm thử và bảo toàn

- 20/20 test mới đạt: ba trạng thái, tay gần có khoảng nền, tay chung mask, tay che eo/ngực giữa dải, mask lỗi, thiếu mốc, đường viền rộng chưa rõ nguyên nhân, không thay mask, không nhận điểm ResNet18, và không công bố nhãn khi uncertain/unsuitable.
- 22/22 test RGB flexible và 45/45 test đường viền cũ đạt: tổng **87/87 trong ba nhóm đã chạy**, không phải toàn bộ test dự án.
- Các hình học tổng hợp chỉ là fixture kiểm tra phần mềm, không tạo dataset hoặc coi là kiểm chứng trên người thật.
- [VALIDATION.json](VALIDATION.json) ghi kiểm tra checksum các nguồn cũ, trọng số, ảnh và kết quả; không thay API, Backend, Frontend hoặc CSDL.

## Chưa đủ để tích hợp chính thức

Chưa có nhãn quan sát/che khuất thật để biết tỷ lệ cho qua nhầm hoặc giữ uncertain nhầm. Đường viền quần áo, tay sát thân và cơ thể thật có thể nhập cùng mask; dáng tự nhiên, quần áo rộng có đường viền ổn định, tóc/túi và phối cảnh vẫn khó phân biệt. Một ảnh vẫn có thể được suitable dù đồ rộng nếu không có dấu hiệu kỹ thuật bất thường.

Ảnh AI không có nhãn dáng hay số đo thật, lại được tách và phóng từ bảng ảnh; chỉ dùng thử luồng. Không dùng các kết quả này để tuyên bố độ chính xác, chọn ngưỡng hoặc train model. Cần [bộ RGB thật với đánh giá theo vùng, chia theo người](REAL_RGB_EVALUATION_VI.md) trước khi tích hợp.
