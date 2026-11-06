# Đề xuất bộ kiểm chứng RGB thật — chưa thu thập hoặc tạo dataset

Mục tiêu là đánh giá **có quan sát đủ vùng cần phân tích hay không**, không tự tạo nhãn năm dáng hoặc số đo từ YOLO. Đây là kế hoạch kiểm chứng; chưa triển khai thu thập, gán nhãn hoặc huấn luyện trong bước này.

## Quy mô pilot và quyền sử dụng

Khoảng 20–30 người trưởng thành tình nguyện, mỗi người 4–6 ảnh, dự kiến 80–180 ảnh. Có đồng ý sử dụng cho nghiên cứu, ghi phạm vi quyền sử dụng và quyền rút lại. Dùng ID ẩn danh, tách thông tin liên hệ khỏi dữ liệu ảnh. Nếu ảnh có nhiều người thì phải có quyền sử dụng tương ứng.

Phân bổ các trường hợp trên cả bộ, không ép mọi người theo một tư thế cố định:

- Tay xuôi có khoảng nền rõ và tay sát thân cùng mask; giữ cả ảnh khó, không chỉ ảnh dễ.
- Chống hông, tay trong túi, khoanh tay, tay/đồ vật che eo hoặc hông.
- Nghiêng nhẹ, xoay rõ, bắt chéo chân; tóc, túi, nền và ánh sáng khác nhau.
- Trang phục tương đối ôm và rộng trên **cùng người**, gồm áo, quần, váy có kiểu dáng khác nhau. Không lấy tên “áo thun” hay “váy” làm nhãn độ ôm.
- Một phần ảnh cắt vùng thân, nhiều người, mờ hoặc thiếu sáng để kiểm tra nhánh unsuitable.

Ảnh tham chiếu trang phục ôm giúp đối chiếu thay đổi quan sát, **không tự trở thành đường viền cơ thể thật hoặc số đo chuẩn**. Nếu nghiên cứu tiếp độ chính xác dáng/tỷ lệ, phải thu số đo bằng quy trình riêng có kiểm tra, với sự đồng ý; không suy số đo từ ảnh tham chiếu.

## Đánh giá thủ công

Hai người đánh giá độc lập, xem ảnh trước khi xem dự đoán checker/ResNet18. Ghi riêng cho vai, vùng eo proxy và hông:

1. Đường viền người mặc đồ có nhìn thấy rõ không, vị trí/đoạn nào không nhìn thấy.
2. Dấu hiệu che khuất: tay, vải, tóc, đồ vật, ngoài khung hoặc không xác định. Cho phép nhiều nguyên nhân.
3. Tay tách nền, chạm đường viền, có dấu hiệu che vùng thân hoặc không phân biệt được.
4. Độ tin cậy của nhận xét, và `suitable/unsuitable/uncertain` theo protocol đã thống nhất. Bất đồng chưa giải quyết giữ uncertain, không ép nhãn.

Có thể tận dụng cách ghi anchor/section/checksum của [annotation.template.json](../../validation/model_2_2/annotation.template.json), vốn ghi rõ `visible_clothing_outline_not_anatomical_body`. Cần metadata riêng cho mức độ che khuất và trạng thái ba mức; template/công cụ cũ chưa được sửa để thêm trường trong bước này. Không sao chép keypoint, mask hoặc kết quả checker làm nhãn thủ công đúng.

Nhãn đánh giá khả năng quan sát là nhận xét kiểm duyệt, không phải bằng chứng giải phẫu tuyệt đối. Ghi rõ mức đồng thuận và trường hợp không thể biết cơ thể dưới lớp vải.

## Chia tập và cách đánh giá

- Khóa ID người, ảnh nguồn và ảnh cùng phiên; không để một người xuất hiện trong cả tập phát triển và đánh giá độc lập. Ảnh biến thể/cắt cùng nguồn đi chung nhóm. Nếu sau này train một bộ kiểm tra, chia train/validation/test cũng theo người.
- Chỉ dùng tập phát triển/validation có nhãn kiểm duyệt để xem xét quy tắc hoặc ngưỡng; khóa phiên bản trước khi chạy tập đánh giá độc lập. Không dùng BodyM testA/testB hoặc 15 ảnh AI để tối ưu checker.
- Báo cáo số người/số ảnh, nhầm giữa ba trạng thái, mức cho qua ảnh che khuất (false suitable), mức từ chối ảnh có thể dùng, và tỷ lệ uncertain theo từng tư thế/kiểu trang phục/nguyên nhân. Kiểm tra từng vùng, không chỉ một con số gộp.
- Chỉ tính chỉ số phân loại mức quan sát khi có nhãn kiểm duyệt; không coi đó là Accuracy nhận diện dáng người. Pilot nhỏ chỉ giúp tìm lỗi, chưa đủ tuyên bố hoạt động tốt ngoài thực tế.
- Nhóm ảnh đồ rộng nhưng tay tách nền, và nhóm đồ tương đối ôm nhưng tay sát thân, là hai phép thử cần thiết để biết checker có nhầm quần áo với tay hay không.

Chỉ cân nhắc tích hợp khi có kết quả độc lập đủ rõ về cho qua nhầm/từ chối nhầm, đã duyệt các lỗi nghiêm trọng và vẫn giữ cơ chế unknown. Hiện chưa đáp ứng điều kiện này.
