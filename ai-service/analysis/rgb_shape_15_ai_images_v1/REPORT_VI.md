# Tổng hợp 15 ảnh AI — kết quả đã lưu

Đã đối chiếu 15/15 ảnh bằng SHA-256 với 15 file `results.json` tương ứng; mỗi ảnh lấy một kết quả khớp mới nhất. Không chạy inference hoặc huấn luyện. 15 RGB đã xử lý, 14 ứng viên, 1 unknown, 15 silhouette xem trước, 0 MobileNetV3.

[Mở HTML: ảnh và kết quả cạnh nhau](index.html) · [Dữ liệu tổng hợp + đường dẫn nguồn](summary.json) · [Checksum và kiểm tra bảo toàn](provenance.json).

*Confidence là softmax chưa hiệu chỉnh, không phải Accuracy hay xác suất dáng người thật đúng. Top class vẫn được hiển thị cho ảnh unknown; nhãn cuối của ảnh đó vẫn là unknown.*

| Tên ảnh | ResNet18 top class | Confidence* | Trạng thái cuối | Lý do unknown |
| --- | --- | ---: | --- | --- |
| 01_dung_thang_tay_xuoi.jpg | inverted_triangle | 95.92% | Ứng viên | — |
| 02_tay_hoi_dang.jpg | inverted_triangle | 94.63% | Ứng viên | — |
| 03_tay_sat_than.jpg | inverted_triangle | 88.74% | Ứng viên | — |
| 04_chong_hong_mot_tay.jpg | rectangle | 62.31% | Ứng viên | — |
| 05_chong_hong_hai_tay.jpg | inverted_triangle | 69.85% | Ứng viên | — |
| 06_bat_cheo_chan.jpg | inverted_triangle | 91.01% | Ứng viên | — |
| 07_nghieng_nhe.jpg | inverted_triangle | 91.82% | Ứng viên | — |
| 08_nghieng_ro.jpg | rectangle | 72.96% | Ứng viên | — |
| 09_tay_trong_tui.jpg | rectangle | 38.68% | unknown | Softmax lớp đầu thấp hơn ngưỡng kỹ thuật; Chênh lệch hai lớp đầu thấp hơn ngưỡng kỹ thuật |
| 10_khoanh_tay.jpg | rectangle | 84.96% | Ứng viên | — |
| 11_vay_om.jpg | inverted_triangle | 89.20% | Ứng viên | — |
| 12_dam_dai.jpg | rectangle | 65.31% | Ứng viên | — |
| 13_do_the_thao_om.jpg | inverted_triangle | 85.06% | Ứng viên | — |
| 14_ao_rong_oversize.jpg | apple | 69.00% | Ứng viên | — |
| 15_vay_rong.jpg | inverted_triangle | 75.58% | Ứng viên | — |

## Vì sao áo/váy rộng vẫn có nhãn ứng viên?

Cả 15 kết quả đều lưu `clothing=unknown`, không phải `loose`; các `run_config.json` cũng không có metadata review (`review_sha256=null`). Code hiện tại chưa tự nhận biết độ ôm của quần áo: `unknown` chỉ thêm cảnh báo `clothing_fit_unconfirmed`; chỉ khi đã khai báo `loose` mới thêm lý do unknown `loose_clothing_hides_shape`. ResNet18 vẫn xuất softmax trên 5 lớp, và nhãn ứng viên được giữ khi qua ngưỡng kỹ thuật đã có (top ≥ 0,60, gap ≥ 0,15) mà không có lý do unknown khác.

- `14_ao_rong_oversize.jpg`: apple 69,00%, gap 39,59 điểm phần trăm.
- `15_vay_rong.jpg`: inverted_triangle 75,58%, gap 68,08 điểm phần trăm.

Đã xem trực tiếp hai ảnh: áo hoodie và váy xòe che đường viền eo/hông; đây là nhận xét khả năng quan sát, không phải nhãn dáng. Hai ảnh vẫn có ứng viên là khoảng trống của kiểm tra trang phục, không chứng minh model nhìn xuyên quần áo hoặc dự đoán đúng. ResNet18 có thể dùng tín hiệu quần áo/nền; bộ ảnh này không chứng minh chính xác model dựa vào tín hiệu nào. Ngay cả ảnh nghiêng rõ cũng có thể nhận ứng viên vì khai báo góc chụp vẫn là unknown. Không sửa kết quả đã lưu.

Bằng chứng code: [policy.py](../../experiments/rgb_shape_flexible_v1/policy.py) (`assess_rgb`, khối `clothing`, và `decide_shape`), [rules.json](../../experiments/rgb_shape_flexible_v1/rules.json), [CLI](../../test_rgb_shape_flexible.py) (mặc định view/clothing=unknown).

## Vì sao MobileNetV3 không chạy cả 15 ảnh?

15/15 ảnh đã tạo silhouette để xem, nhưng **0 ảnh được đưa vào MobileNetV3**. Cả 15 có `view_unconfirmed` và `clothing_unconfirmed`; nhánh tỷ lệ yêu cầu xác nhận góc chính diện và trang phục phù hợp. Không phải lỗi checkpoint hoặc thiếu silhouette theo kết quả đã lưu; model không được gọi do chưa qua bộ lọc.

Các cờ có thể trùng trên cùng ảnh: `arms_touch_analysis_band` 13/15; `arms_occlude_torso` 3/15; `frame_clipped`, `keypoints_outside_mask`, `possible_side_view_or_twist`, `outline_unstable`, `outline_ambiguous` mỗi loại 1/15. Không cộng các số này như số ảnh độc lập.

Riêng `02_tay_hoi_dang.jpg` chỉ có hai lý do chưa xác nhận view/clothing, không có lỗi tay trong báo cáo. `10_khoanh_tay.jpg` có tay che thân và đường viền không ổn định, không có mã tay chạm dải đo. Chưa thể mặc định ảnh 02 đủ điều kiện đo: thiếu xác nhận thực tế và vẫn có khác biệt giữa ảnh AI/RGB với silhouette BodyM. Không tự gắn front/fitted cho tất cả ảnh để chạy tỷ lệ.

Bằng chứng code: [body_measurement.py](../../app/services/body_measurement.py) (`estimate_visible_outline`, kiểm tra view/clothing), [pipeline.py](../../experiments/rgb_shape_flexible_v1/pipeline.py) (`old_eligible` và điều kiện gọi `ratio_factory`). Từng mã lý do và JSON nguồn nằm cạnh ảnh trong HTML.

## Đề xuất kiểm tra trang phục rộng — chưa triển khai

1. Giữ nguyên ngưỡng hiện tại. Trước mắt người kiểm tra ghi metadata `fitted/loose/unknown` theo phần eo/hông có quan sát được hay bị vải che; ảnh không rõ để unknown. Không suy độ ôm chỉ từ tên áo/váy hoặc chỉ từ mask. Metadata chỉ là đánh giá khả năng quan sát, không phải nhãn 5 dáng hay số đo thật. Code đã có nhánh unknown khi khai báo loose; báo cáo này không áp dụng lại hoặc sửa các kết quả cũ.
2. Chuẩn bị tập RGB có quyền sử dụng: nhiều người, nhiều kiểu trang phục/tư thế, ưu tiên cùng người chụp với đồ ôm và rộng. Người đánh giá ghi vùng eo/hông bị che, mức độ rộng và trường hợp không thể kết luận; giữ riêng ảnh AI như bộ test luồng. Chia theo người để tránh rò rỉ.
3. Nếu xây bộ kiểm tra tự động, dự đoán **khả năng quan sát vùng thân** với trạng thái cần review/unknown. YOLO Pose + mask chỉ hỗ trợ phát hiện dấu hiệu, không cung cấp đường viền cơ thể dưới lớp vải. Đánh giá trên nhãn kiểm duyệt độc lập trước khi cho bộ kiểm tra này chặn/cho qua kết quả RGB.
4. Đo riêng mức bỏ sót ảnh che hình thể và mức từ chối nhầm ảnh phù hợp theo từng kiểu trang phục/tư thế. Chọn chính sách trên validation có nhãn kiểm duyệt, khóa trước khi đánh giá tập người độc lập. Không chỉnh ngưỡng confidence theo 15 ảnh AI hoặc coi confidence là xác suất đúng.

Đây chỉ là đề xuất. Không train, chạy lại model, thay ngưỡng, sửa pipeline, ảnh, manifest hoặc kết quả cũ. Không tính Accuracy/MAE vì không có nhãn thật/số đo thật. 15 ảnh cắt từ bảng ảnh AI và phóng lên 768×768; không thể dùng như 15 người thật độc lập để đánh giá độ chính xác.
