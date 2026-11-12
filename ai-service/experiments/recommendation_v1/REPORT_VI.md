# Kết quả FashionAI 3.5 — 22/10/2026

[HTML demo](../../uploads/recommendation_v1/20261022T124634_895fdbe4/index.html) · [JSON sản phẩm và lý do](../../uploads/recommendation_v1/20261022T124634_895fdbe4/results.json) · [Thống kê kiểm tra](../../uploads/recommendation_v1/20261022T124634_895fdbe4/summary.json)

Đã tiếp tục từ `catalog.py`, `engine.py`, `rules.json` có sẵn, không viết lại engine. Hoàn thiện khóa ánh xạ, metadata cấu hình, script chạy demo/yêu cầu JSON, báo cáo và kiểm thử. Không train hoặc sửa model, dataset gốc, Backend, Frontend hay CSDL. Chưa tích hợp API/website.

## Dữ liệu và ánh xạ

- 105.100 dòng, 29 cột, 105.100 mã sản phẩm duy nhất; 404 mô tả thiếu.
- Embedding `(105100, 256)` float32, không NaN/Inf/vector 0; norm xấp xỉ 1.
- Giữ mã dạng chuỗi, cả số 0 đầu; mỗi kết quả nêu `catalog_row=embedding_row`. Lock kiểm tra checksum CSV/NPY, thứ tự mã, shape và dtype. Đã bổ sung kiểm tra ledger và norm không hữu hạn để chặn lỗi nguồn.
- Bằng chứng notebook: CSV theo thứ tự `df`, embedding duyệt chỉ số `X` liên tiếp. Kiểm tra hàng xóm trên 32 mẫu có độ nhất quán thuộc tính cao hơn cặp ngẫu nhiên, nhưng đây **không phải chứng minh định danh từng hàng hoặc độ chính xác model**.
- Chưa có ảnh H&M gốc/`imgs.npy` để tái tính vector, nên không khẳng định đã đối soát nội dung độc lập 105.100 cặp. Lock bảo vệ cặp file đang có từ thời điểm này, không chứng minh ngược quá trình xuất cũ.
- Không có giá/ảnh/tồn kho trong CSV; không tự bổ sung URL hoặc dữ liệu bán hàng. Đọc đủ catalog, mặc định chỉ xếp hạng 50.382 sản phẩm quần áo người lớn.

## Chức năng đã chạy

| Kịch bản | Kết quả |
| --- | --- |
| apple | Top 10 sản phẩm thật, có lý do quy tắc phong cách |
| pear | Top 10 sản phẩm thật, có lý do quy tắc phong cách |
| hourglass | Top 10 sản phẩm thật, có lý do quy tắc phong cách |
| rectangle | Top 10 sản phẩm thật, có lý do quy tắc phong cách |
| inverted_triangle | Top 10 sản phẩm thật, có lý do quy tắc phong cách |
| unknown | Top 10 theo sở thích, không có điểm dáng |
| Dự đoán confidence 0,30 | Top 10 giống unknown khi các sở thích khác giữ nguyên |
| Quan sát uncertain, confidence 0,99 | Top 10 giống unknown; không dùng điểm cao để lấn át thiếu bằng chứng |
| Sản phẩm yêu thích | Top 10 dùng thêm cosine từ embedding thật; không trả lại mã đã thích |

Tổng 9 kịch bản, 90 lượt gợi ý. Kiểm tra đủ 10/kịch bản, mã tồn tại, thuộc tính trùng nguồn, điểm giảm dần, không lặp `product_code` trong cùng Top 10, không tạo giá/ảnh và bỏ điểm dáng đúng ở các fallback. Sở thích rõ ràng ưu tiên hơn tổng điểm phụ. Bộ lọc bắt buộc không bị nới để cố trả đủ 10.

## Kiểm thử và giới hạn

21/21 test mới đạt. Kiểm tra cả 5 dáng/unknown, fallback, bộ lọc, cosine theo đúng dòng, số 0 đầu, từ khóa, mô tả thiếu, từ chối nguồn đảo dòng/ledger sai/vector lỗi, và cấu hình điểm phụ vượt ưu tiên sở thích. Fixture tổng hợp chỉ dùng cho kiểm thử code, không dùng làm sản phẩm demo.

Các đầu vào dáng người trong demo là giả định kiểm thử, không phải nhãn thật về người hoặc sản phẩm. Quy tắc phối đồ là tham khảo có thể chỉnh sửa. Điểm 0–100 không phải xác suất/Accuracy. Chưa đánh giá chất lượng gợi ý qua phản hồi người dùng, chưa ghép outfit đầy đủ, chưa có ảnh/giá và chưa tích hợp hệ thống.

[VALIDATION.json](VALIDATION.json) ghi kiểm tra bảo toàn file nguồn và trọng số, kiểm tra đầu ra HTML/JSON. [README_VI.md](README_VI.md) có lệnh chạy, JSON đầu vào và cách chỉnh quy tắc.
