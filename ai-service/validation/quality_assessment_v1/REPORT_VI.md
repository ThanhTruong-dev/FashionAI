# Đánh giá chất lượng thực tế 3.4–3.5 — 27/10/2026

Đã kiểm tra và bổ sung vào công cụ đánh giá hiện có, không tạo thêm pipeline AI, không đổi model/ranking/dataset. **Chưa có dữ liệu con người đủ để kết luận độ chính xác RGB thật hoặc mức phù hợp Recommendation đã tăng.**

## 3.4 đo được đến đâu?

| Nguồn đánh giá hiện tại | Số mẫu hợp lệ | Kết luận |
|---|---:|---|
| Registry RGB thật, nhãn đã kiểm chứng | 0 | Trusted Accuracy/F1: null |
| Nhãn tham chiếu thủ công độc lập trong phiếu mới | 0 | Mức khớp nhãn tham chiếu: null |
| Test ResNet18 lịch sử | 31 nhãn nguồn chưa xác minh | Chỉ đọc số liệu cũ, không coi là Accuracy cơ thể thật |

Đã thêm phiếu nhập ảnh có kiểm tra hash và nhãn tham chiếu **trước khi xem prediction**. Không điền sẵn nhãn, domain real, subject, quyền sử dụng hoặc reviewer. Nhãn thủ công chỉ dùng tính mức khớp với người đánh giá, không tự được nâng thành nhãn đo đạc đã xác minh. Nhãn lấy từ AI, ảnh không khai báo real, thiếu quyền sử dụng, thiếu danh tính giả danh/reviewer/cơ sở bị loại và ghi lý do.

Khi có nhãn hợp lệ, công cụ báo riêng 5 dáng: số khớp/khác nhãn/unknown, confusion 5×6, coverage và F1 theo nhãn tham chiếu; unknown không bị bỏ khỏi mẫu số. Lớp thiếu mẫu là not_evaluated/null. Chế độ registry nghiêm ngặt đã có vẫn dùng cho chứng cứ độc lập/nhãn đã kiểm chứng.

Xem [phiếu nhãn trống](reference_pilot/review.html), [kết quả hiện tại](reference_assessment.json), [audit registry mới](registry_audit.json).

## 3.5 đo được đến đâu?

Đã ghép chính xác **25 ảnh** ở run trước `20261022T144036_bd8ae273` và sau `20261027T041331_2b47445b`. Ảnh/hash, sở thích/bộ lọc/liked IDs/Top K, catalog và đầu vào capture/review đều được kiểm tra giống nhau; không âm thầm chọn phần giao. Các ảnh này gồm ảnh tổng hợp và ảnh chưa có hồ sơ nhãn/nguồn đầy đủ, không phải benchmark RGB thật.

| Tiêu chí con người cần chấm | Cặp chấm hợp lệ | Trung bình trước/sau, delta |
|---|---:|---|
| Phù hợp sở thích | 0 | null |
| Phù hợp dáng tham chiếu độc lập | 0 | null |
| Đa dạng | 0 | null |
| Lý do gợi ý rõ/có căn cứ | 0 | null |

Đã tạo [phiếu A/B cho 25 ảnh](paired_pilot/review.html), giữ tên phiên bản ẩn trong giao diện, không cho dùng chính nhãn AI để tự chấm phù hợp dáng. Thiếu nhãn độc lập thì tiêu chí dáng bị khóa; thiếu sở thích thì không chấm sở thích. Mỗi tiêu chí có thang 1–5 và lựa chọn chưa thể chấm. JSON import/export có hash; mỗi delta chỉ dùng trước/sau cùng ảnh, cùng reviewer và cùng tiêu chí đều có điểm. Ô trống không biến thành 0; không đếm lặp bản xuất của cùng người/ảnh.

Proxy embedding đã đo trên cùng 25 danh sách: max cosine trung bình 0.7830 → 0.7170; 11 trường hợp giảm, 14 giữ nguyên. Đây chỉ là thống kê độ tương tự embedding. **Không chứng minh người dùng thấy đa dạng/phù hợp hơn**, không thay thế điểm chấm thật. Nguồn không có ảnh sản phẩm nên phiếu hiển thị thuộc tính và lý do dạng text; người chấm có thể chọn chưa thể chấm nếu thiếu thông tin.

Xem [JSON A/B](paired_pilot/comparison.json), [điểm mẫu vẫn trống](paired_pilot/ratings.template.json), [kết quả không có người chấm](recommendation_assessment.json), [so sánh nhãn chưa có dữ liệu](reference_before_after.json). Tất cả các điểm trong file mẫu vẫn null, không có điểm do assistant tự chấm.

## Dữ liệu còn cần thu

1. Ảnh RGB người thật có quyền sử dụng, nhiều người độc lập cho đủ 5 lớp, các tư thế thông thường và trường hợp khó. Lưu subject/nguồn, không để cùng người lọt giữa tập phát triển và tập đánh giá.
2. Nhãn tham chiếu được người đánh giá nhập độc lập, reviewer/cơ sở/ghi chú. Muốn kết luận hình thể thật cần protocol có căn cứ, chứng cứ phù hợp và xác minh độc lập; checkbox hoặc softmax không chứng minh nhãn đúng.
3. Nhãn mức nhìn thấy hình thể/che khuất/trang phục để đánh giá bộ lọc ảnh riêng, không dùng nhãn đó làm nhãn 5 dáng.
4. Điểm A/B thực của người dùng/người có chuyên môn, cùng sở thích và cùng ảnh; giữ N/A khi thiếu căn cứ. Cần nguồn ảnh sản phẩm hợp lệ nếu muốn đánh giá trực quan hoặc dùng cho 3.6.

## Vấn đề cần xử lý trước khi kết luận sẵn sàng cho 3.6

- Chưa phát hiện lỗi hồi quy kỹ thuật qua bộ test. Đã bổ sung guard từ chối so sánh khác ảnh/đầu vào, ảnh/nhận xét bị đổi hash, sản phẩm không khớp catalog, nhãn lấy từ AI và điểm dáng không có tham chiếu độc lập.
- Còn giới hạn rõ ở chức năng tự động: hai ảnh đồ rộng đã review ở bước trước vẫn có thể ra nhãn tham khảo khi chạy không review. Chưa có bộ kiểm tra đồ rộng/che khuất được xác thực; không được biến nhãn đó thành kết luận chắc chắn.
- ResNet18 có nhãn train tham khảo và dấu hiệu overfitting; reliability/softmax chưa hiệu chỉnh trên RGB thật. Thiếu ảnh có nhãn không thể sửa bằng cách tăng confidence hay train tiếp để vượt demo.
- Recommendation chưa được chấm bởi con người; điểm ranking/cosine không phải chất lượng cảm nhận. Thiếu ảnh sản phẩm làm việc đánh giá kiểu dáng/mặc thử bị giới hạn.

Chưa train hoặc điều chỉnh ngưỡng từ bộ test. Không triển khai 3.6, không sửa BE/FE/CSDL, không làm Git hoặc Drive.

## Kiểm chứng và sử dụng

- **191/191 test Python đạt** (18 mới + 173 trước đó).
- **12/12 kiểm tra HTTP thật đạt**, `/health` và route cũ giữ hành vi; server kiểm thử đã dừng. [JSON API mới](../api_analyze_and_recommend_v1/20261027T070522_6b3f28ac/actual_response.json).
- **10 kiểm tra logic DOM của biểu mẫu đạt**; 26 liên kết ảnh nguồn trong hai phiếu tồn tại. Không tuyên bố đã kiểm tra render trực tiếp trong trình duyệt: công cụ điều khiển Chrome hết thời gian chờ quyền truy cập. Test DOM dùng fixture trong bộ nhớ, không lưu thành điểm chấm thật.
- [Checksum 19.953 file hiện có](integrity_after.json): model, dataset, catalog, runtime pipeline không đổi. Trong tập file nguồn được đối chiếu chỉ mở rộng CLI đánh giá hiện có; các helper/template/test/tài liệu mới nằm trong ai-service.

Xem [hướng dẫn nhập ảnh, xuất nhãn, chấm A/B và chạy lệnh](README_VI.md). File triển khai chính: `app/validation/quality_assessment.py`; mở rộng `evaluate_body_shape_rgb.py`; template `review_form.html`; test `tests/test_quality_assessment.py` và `tests/test_quality_assessment_form.js`. Các bộ kiểm tra registry, ảnh, confusion matrix và catalog cũ được tái sử dụng.
