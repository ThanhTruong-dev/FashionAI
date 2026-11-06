# BodyM preflight v2 — kết quả trước baseline hồi quy

Có thể bắt đầu **baseline nghiên cứu giới hạn trên 1.758 subject/ảnh** ở bước tiếp theo. Đây là cohort qua bộ lọc và kiểm tra mẫu, chưa phải bộ ảnh được xác nhận riêng từng ảnh. Bước này đã dừng sau smoke test; chưa full training, chưa có kết quả MAE hay checkpoint đã huấn luyện.

## Hướng ảnh và mức độ bằng chứng

Đã tận dụng đúng 48 subject trong preflight v1, đối chiếu thực tế 96 ảnh trên 6 contact sheet. Trong mẫu này, 48/48 ảnh `mask/` có đặc điểm hình chiếu giống chính diện: hai tay, hai chân tách biệt và thân tương đối đối xứng; 48/48 ảnh `mask_left/` giống hình chiếu nghiêng. Kết quả hình học cũng nhất quán với quan sát mẫu.

Chọn **một ảnh `train/mask/` mỗi subject**, ghi `estimated_view=frontal_projection_like`. Không suy tên thư mục thành hướng camera chính thức. Chưa xác minh được mapping camera chính thức hoặc phân biệt chắc chắn trước/lưng từ silhouette nhị phân. Một số ảnh `mask_left/` có cắt sát đầu/chân hoặc lỗi đường viền; không đưa biến thể này vào đầu vào một ảnh.

Bằng chứng: [48 cặp](comparison_48.json), [trang xem đầy đủ](review.html), [ghi nhận quan sát](assistant_visual_audit.json), contact sheet [1](comparison_01.jpg), [2](comparison_02.jpg), [3](comparison_03.jpg), [4](comparison_04.jpg), [5](comparison_05.jpg), [6](comparison_06.jpg).

## Bộ lọc và số lượng

Giữ nguyên kết quả sàng lọc số đo, liên kết nguồn và cách chia subject đã có; chỉ mở ảnh source train. Tái sử dụng audit cấu trúc cũ, bổ sung hình học cho các mask đã qua kiểm tra đó. Không dùng testA/testB phát triển bộ lọc, xem ảnh hoặc chọn model.

| Mức xử lý | Subject / ảnh được chọn |
|---|---:|
| Source train không có hard hold theo phân tích trước | 2.005 |
| Ứng viên ảnh theo kiểm tra cũ | 1.981 |
| Qua bộ lọc hình học mới, tối đa một ảnh/người | 1.889 |
| Tạm giữ ngoài cohort vì sát ngưỡng | 130 |
| Tạm giữ thêm R31 vì tư thế chưa rõ | 1 |
| Cohort baseline thận trọng | **1.758** |
| Fit | **1.404** |
| Validation | **179** |
| Calibration | **175** |

116/2.005 subject không có ảnh qua lọc mới. 131 ca tạm giữ sau lọc không đồng nghĩa số đo hay ảnh chắc chắn sai; có thể rà lại sau. 101 hồ sơ có cờ thống kê vẫn nằm trong cohort, không loại tự động chỉ vì IQR.

[Cấu hình cố định](filter_config.json) kiểm tra mask không rỗng, thành phần chính, khoảng cách khung ảnh, đặc điểm hai chân, khoảng tay–thân, đối xứng, lệch trục thân và lỗ trong mask. Ngưỡng được lưu trước khi lấy mẫu QA. Các kiểm tra là dấu hiệu sàng lọc, không chứng minh chính diện, đủ toàn thân hay đường viền giải phẫu tuyệt đối. Tiêu chí khá bảo thủ có thể bỏ qua ảnh vẫn dùng được; chưa đo recall.

Bằng chứng: [thống kê lọc](filter_summary.json), [2.005 ứng viên và cờ](candidate_manifest.jsonl), [1.889 ảnh qua lọc](filtered_manifest.jsonl), [cohort dùng cho baseline](baseline_manifest.jsonl), [131 ca tạm giữ](deferred_manifest.jsonl), [phạm vi và SHA256 cohort](baseline_release.json).

## Kiểm tra mẫu và đúng ảnh cần xem thêm

Lấy ngẫu nhiên không hoàn lại 60 subject từ 1.889 ứng viên, seed **20261021**, sau khi cố định bộ lọc. Đã xem thực tế cả 5 contact sheet: 60/60 có hình chiếu giống chính diện; 59 không thấy lỗi lớn rõ ràng về mask/khung ở độ phân giải contact sheet, **R31 chưa rõ mức nghiêng đầu/thân**. Đây là quan sát của trợ lý, không phải nhãn chuẩn đã được con người xác nhận hay ước lượng độ chính xác toàn bộ dataset.

Trong mẫu 60 có 5 ca thuộc nhóm sát ngưỡng đã tạm giữ; sau khi giữ thêm R31, còn **54 ảnh đã xem thuộc cohort cuối**. Không thay ngưỡng theo kết quả QA. Toàn bộ 130 ca sát ngưỡng được để ngoài lần baseline đầu nhằm giảm nhu cầu duyệt tay.

Nếu muốn đưa ảnh lại, chỉ cần mở [trang 13 ảnh ưu tiên](review_focused.html): **R31 và B01–B12**. B01–B12 là 12 ví dụ sát ngưỡng ưu tiên trong nhóm 130, không yêu cầu duyệt hết 130 và không tự chấp nhận 118 ca còn lại sau khi duyệt 12 ví dụ. Cohort 1.758 hiện tại không chứa 13 ảnh này, có thể thử baseline mà chưa cần quyết định đưa lại.

Chọn Đạt / Không đạt / Chưa rõ, hướng quan sát và ghi chú; bấm **Xuất JSON** để giữ kết quả. Trang chỉ lưu ghi chú ở trình duyệt và tải file kết quả, không sửa dataset hoặc tự nhập quyết định vào manifest. Người duyệt có thể bấm ảnh để xem PNG gốc. Không suy nhãn 5 dáng từ quan sát này.

Bằng chứng: [mẫu ngẫu nhiên](random_audit_sample.json), contact sheet [R01–R12](random_audit_01.jpg), [R13–R24](random_audit_02.jpg), [R25–R36](random_audit_03.jpg), [R37–R48](random_audit_04.jpg), [R49–R60](random_audit_05.jpg), [12 ca sát ngưỡng](borderline_01.jpg), [danh sách 13 ảnh](human_review_needed.json).

## Dataloader, pretrained và smoke test

- Đầu vào duy nhất là ảnh silhouette, resize giữ tỷ lệ và padding đen 256×256; không stretch. Ảnh xám được lặp thành 3 kênh rồi chuẩn hóa ImageNet. Chỉ fit có lật ngang nhẹ; không đổi tỷ lệ cơ thể.
- MobileNetV3-Small pretrained ImageNet từ URL Torchvision chính thức; thay head bằng 2 đầu ra. Đích là log tự nhiên `log(waist/hip)` và `log(chest/hip)` từ số đo gốc cùng subject, chuẩn hóa đích bằng mean/std **chỉ fit**. Khi suy luận phải đảo chuẩn hóa rồi lấy exp. Không đưa chiều cao, cân nặng, giới tính hay subject ID vào mạng.
- Giữ role subject cũ; mỗi người một ảnh, không có người trùng giữa fit/validation/calibration. Loader bình thường yêu cầu bản xác nhận QC khớp SHA256 manifest, không dùng nhầm danh sách ứng viên chưa chốt.
- Smoke thực tế trên **4 ảnh fit của cohort cuối**, CPU 4 threads: đầu vào `[4,3,256,256]`, đầu ra `[4,2]`; loss và gradient hữu hạn, backbone và head đều cập nhật được. Một bước forward/backward/optimizer mất khoảng **0,1612 giây** (không gồm nạp model/ảnh; không dùng làm dự báo thời gian train).
- Chỉ 1 optimizer step của smoke cuối, model bỏ khỏi bộ nhớ sau chạy; trước đó có một smoke tương tự trên danh sách ứng viên. **0 epoch full training, không đánh giá validation/calibration/test, không lưu checkpoint đã train.** Loss smoke không phải kết quả chất lượng model.

Bằng chứng: [smoke cohort cuối](core_smoke_forward_backward.json), [scaler fit](core_target_scaler_fit_only.json), [nguồn pretrained và SHA256](../assets/imagenet_weights_source.json), [data.py](../data.py), [model.py](../model.py), [smoke.py](../smoke.py).

## Giới hạn và điểm dừng

Đủ điều kiện kỹ thuật và QC mẫu để thử baseline hồi quy nghiên cứu trên cohort thận trọng; chưa đủ chứng minh sẵn sàng phân loại 5 dáng hoặc dùng với ảnh người mặc quần áo trên website. Một hình chiếu không cung cấp đầy đủ chiều sâu để xác định chu vi; cần đo sai số và độ bất định sau khi train. Chest theo BodyM chưa được chứng minh tương đương bust trong protocol thời trang. Không tự gán nhãn 5 dáng hay điều chỉnh ngưỡng.

Ảnh source train dùng cho phát triển bộ lọc; testA/testB tiếp tục giữ độc lập. Calibration chỉ dành cho bất định sau chọn model. Chưa có checkpoint FashionAI mới hoặc full training. BodyM tiếp tục giới hạn nghiên cứu phi thương mại theo thông tin nguồn và các điểm giấy phép chưa được làm rõ trong báo cáo trước.

Chỉ thêm code/báo cáo/assets trong thư mục thử nghiệm này. Dữ liệu nguồn và 77 file cũ được theo dõi không đổi theo [integrity](integrity.json); [kiểm tra cuối](validation.json) bổ sung kiểm tra khóa nguồn, split, checksum ảnh được chọn, loader và HTML. Không sửa môi trường hoặc model cũ.
