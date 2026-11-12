# Hạn chế sản phẩm quá giống trong Top 10

V2 tiếp tục dùng nguyên catalog, embedding FashionNet và thuật toán lấy ứng viên của Recommendation Engine v1. Không sửa CSV, trọng số, embedding hoặc quy tắc phối đồ cũ.

## Cách chọn

1. Lấy tối đa 100 ứng viên từ ranker cũ, vẫn giữ bộ lọc và một sản phẩm cho mỗi `product_code`.
2. Xét nhóm có **cùng điểm sở thích rõ ràng** trước. Không chọn sản phẩm ít khớp sở thích hơn chỉ để đa dạng.
3. Trong nhóm đó, dùng điểm thô sở thích + embedding sản phẩm yêu thích + dáng tham khảo, trừ phạt mềm độ giống các sản phẩm đã chọn.
4. Cosine lớn hơn 0.8 có mức phạt tăng tuyến tính, tối đa 0.02 điểm thô; tên chuẩn hóa trùng có phạt 0.03. Tên/embedding giống **không chứng minh sản phẩm trùng hoặc ảnh trùng**. Đây là mặc định kỹ thuật chưa được người dùng/nhà tạo mẫu kiểm chứng, không phải ngưỡng khoa học.
5. Không xóa ứng viên chỉ vì nghi giống. Nếu không có lựa chọn khác trong nhóm sở thích, sản phẩm vẫn được chọn. Không nới bộ lọc để điền đủ 10.

Các tham số nằm trong `diversity.json`. Trong một lần chạy, cấu hình được đọc một lần khi tạo engine. Nếu pool đã đủ 100 ứng viên nhưng catalog còn lớn hơn, báo giới hạn pool; không khẳng định đã tối ưu đa dạng trên toàn bộ 105.100 sản phẩm.

## Ý nghĩa JSON

- `rank`: thứ tự chọn cuối cùng.
- `ranking_score`, `score_breakdown`: giữ nguyên điểm liên quan của ranker cũ. **Không yêu cầu ranking_score giảm dần sau đa dạng hóa** và không coi điểm 100 là xác suất.
- `selection_score`: điểm thô liên quan trừ phạt đa dạng; khác thang với ranking_score.
- `diversity`: mức phạt embedding/tên, độ giống lớn nhất với phần đã chọn, hạng ứng viên trước và sau.
- `diversity_summary.before/after`: max/mean cosine cặp, số cặp trên ngưỡng, tên chuẩn hóa lặp và số loại sản phẩm. Đây chỉ là thống kê mô tả, không phải đánh giá chất lượng/Accuracy.

Đối chứng bật/tắt dáng dùng **cùng pool limit, cách loại trùng nhóm và chính sách đa dạng**. Chỉ ngân sách dáng thay đổi, tránh quy hết thay đổi do đa dạng cho dáng người. Không ép hai danh sách phải khác khi mô tả không hỗ trợ quy tắc dáng.

Phạt mềm không đảm bảo mọi bộ ảnh/sở thích đều giảm max/mean cosine hoặc tăng số loại. Không thay đổi điểm model hoặc tự kết luận độ phù hợp trang phục đã được cải thiện. Muốn đánh giá chất lượng thực tế cần người kiểm tra mức phù hợp, tính đa dạng và sở thích; chưa có ground truth đó.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_recommendation_diversity.py -v
```

Vector nhỏ trong unit test chỉ kiểm tra phép chọn và ưu tiên sở thích, không đưa vào dataset. Test tích hợp dùng sản phẩm H&M thật: nguồn không đổi, low/unknown/không sở thích, bộ lọc không có kết quả, đối chứng cùng chính sách và trường hợp quy tắc dáng không khớp sản phẩm.
