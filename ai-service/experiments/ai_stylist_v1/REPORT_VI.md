# Kết quả nối pipeline AI — 22/10/2026

Đã chạy local: ảnh RGB → pipeline flexible v1 (YOLO Pose/Segmentation + ResNet18) → kiểm tra khả năng quan sát → chính sách công bố → Recommendation Engine v1 → JSON/HTML. Giữ nguyên cổng chạy MobileNetV3, toàn bộ trọng số và code cũ.

## Kết quả thực tế

| Lượt thử | Trạng thái ảnh | Ứng viên nghiên cứu | Quan sát | Dáng dùng gợi ý | Sản phẩm |
|---|---|---|---|---|---:|
| body.jpg + sở thích | research_rgb_candidate | rectangle | uncertain | unknown | 10 |
| body_test_01.jpg | processed_unknown | Không có; top class chỉ debug | uncertain | unknown | 10 |
| no_person.png | input_rejected | Không chạy | unsuitable | unknown | 10 |
| bus.jpg | input_rejected | Không chạy | unsuitable | unknown | 10 |
| body.jpg, không sở thích | research_rgb_candidate | rectangle | uncertain | unknown | 10 |
| 02_tay_hoi_dang.jpg, ảnh AI | research_rgb_candidate | inverted_triangle | suitable | unknown | 10 |

6 lượt thử gồm 5 file ảnh riêng biệt; `body.jpg` được thử hai cấu hình. 4 lượt chạy ResNet18; 2 lượt từ chối ảnh nhưng vẫn trả gợi ý. Tổng 60 sản phẩm trả về theo từng yêu cầu, không khẳng định là 60 sản phẩm khác nhau giữa các lượt. Không sở thích + unknown trả danh mục trung tính, điểm 0, chưa cá nhân hóa. Chạy thêm lệnh một ảnh `body.jpg` với file sở thích mẫu cũng trả 10.

**Tại sao tất cả dùng unknown?** Hàm `publication()` hiện có luôn giữ `trusted=false`; suitable chỉ là điều kiện kỹ thuật, chưa xác minh nhãn thật. Pipeline mới không nâng nhãn ứng viên/debug thành nhãn đã được tin cậy. Adapter đã có nhánh chuyển nhãn hợp lệ cho cả 5 lớp nếu sau này có cơ chế publication được kiểm chứng. Hiện chưa có đường tự xác nhận nhãn như vậy; tất cả điểm quy tắc dáng trong các lượt trên bằng 0. Không thay ngưỡng model hoặc cộng điểm hai model để tạo kết quả có vẻ chắc chắn.

MobileNetV3 chạy 0/6: pipeline cũ vẫn yêu cầu điều kiện ảnh và khai báo đáng tin; bản mới không tự coi hướng là front hoặc trang phục là fitted. Silhouette được tạo khi có một mask hợp lệ; tạo silhouette không đồng nghĩa chạy hồi quy. Các lý do bỏ qua giữ nguyên trong `ratio_analysis.skip_reasons`.

## Báo cáo để xem

- [Tổng hợp 6 lượt, ảnh và Top 10](../../uploads/ai_stylist_v1/20261022T134841_fdc61f88/index.html).
- [JSON đầy đủ](../../uploads/ai_stylist_v1/20261022T134841_fdc61f88/results.json).
- [Một ảnh body.jpg + sở thích](../../uploads/ai_stylist_v1/20261022T135023_2a904b3a/01_image/index.html).
- [Hướng dẫn lệnh chạy và chọn ảnh](README_VI.md).

Sản phẩm lấy trực tiếp từ H&M CSV; lock hiện tại xác minh checksum và thứ tự 105.100 dòng với embedding. Giữ nguyên giới hạn bằng chứng của Recommendation Engine v1 về ánh xạ lịch sử. Không tự tạo giá, URL ảnh hoặc tồn kho. HTML chỉ hiển thị text sản phẩm thật và ảnh đầu vào/trace AI.

## Kiểm thử

- 19/19 unit/integration mới đạt, dùng catalog thật và quan sát hình học giả lập chỉ để kiểm tra nhánh code.
- 63/63 hồi quy đạt: RGB flexible 22, observability 20, recommendation 21.
- 6/6 lượt smoke thật trả 10 sản phẩm; không dùng tập testA/testB.
- 7 HTML của bộ smoke được phân tích cấu trúc, kiểm tra 37 liên kết/ảnh local tồn tại; chuỗi debug được escape.
- Lệnh một ảnh với đường dẫn và file sở thích đã chạy thành công. Môi trường có `tkinter`; hộp thoại không được mở tự động trong kiểm thử.
- Kiểm tra không đưa nhãn debug vào ranking, ngân sách dáng bằng 0 khi chưa tin cậy, sản phẩm không lặp trong một Top 10, dòng CSV khớp dòng embedding và không sinh trường giá/ảnh.
- Kiểm tra ảnh lỗi, không người, nhiều người, mơ hồ, không sở thích, bộ lọc không còn sản phẩm, chống ghi đè, chống truyền nhãn/trust qua file sở thích; lỗi model được báo dừng.

Không tính Accuracy hay MAE. Các ảnh này không có nhãn hình thể/số đo chuẩn; ảnh AI chỉ để thử kỹ thuật.

## File mới

- `test_ai_stylist.py`: CLI, chọn ảnh native tùy chọn, smoke, cấu hình/checksum và mở báo cáo khi yêu cầu.
- `experiments/ai_stylist_v1/pipeline.py`: điều phối, dùng lại model, phân tách debug/trust và truyền yêu cầu sang engine.
- `experiments/ai_stylist_v1/report.py`: HTML từng ảnh và tổng hợp.
- `experiments/ai_stylist_v1/preferences.example.json`: sở thích mẫu, không có nhãn/trust do người chạy ép vào.
- `tests/test_ai_stylist.py`: 19 kiểm thử mới.
- `README_VI.md`, `REPORT_VI.md`, `VALIDATION.json`, `protected_inputs_before.json`, `integrity_after.json` trong thư mục thí nghiệm: tài liệu và bằng chứng kiểm tra.
- Các thư mục output mới trong `uploads/ai_stylist_v1/` và trace mới `uploads/rgb_shape_flexible_v1/stylist_.../`.

Chưa tích hợp API/React/C#/SQL Server hoặc Virtual Try-On. Trước khi dùng gợi ý theo dáng tự động cần kiểm chứng nhãn RGB và cơ chế tin cậy bằng dữ liệu thật có quyền sử dụng. Trước khi hiển thị sản phẩm thương mại cần nguồn ảnh/giá/tồn kho hợp lệ. Dừng tại bản thử nghiệm local này.
