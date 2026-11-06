# BodyM MobileNetV3: dừng ở cổng dữ liệu trước train

Đã dùng lại ứng viên, audit và thống kê hiện có; không chạy lại phân tích quần thể.
Đã tạo review.html cho 48 subject train (24 female, 24 male), trải các nhóm tỷ lệ
nguồn, kèm 96 object mask/mask_left để đối chiếu và 8 ảnh đối chứng có cờ kỹ thuật.
Không dùng nhãn 5 dáng hoặc testA/testB để chọn mẫu. Trang cho xuất ghi chú quan sát
ra JSON mới; không tự ghi đè dataset hoặc chấp nhận ảnh train.

## Kết quả kiểm tra trước huấn luyện

- 1.981 subject có ảnh ứng viên cấu trúc; 0 subject có bản ghi xác minh hướng và
  phê duyệt chất lượng để train. Không biến các cờ false thành true bằng tên thư mục.
- Tài liệu AWS/trang tác giả/paper xác nhận BodyM có ảnh frontal và lateral nhưng
  chưa giải thích view theo thư mục hoặc photo_id; hình minh họa paper không đủ xác
  nhận toàn bộ 1.981 ảnh. Quan sát front-like không được ghi thành camera front chắc chắn.
- Cấu trúc mask liền và đủ lề không xác nhận tay không che eo, không mất vùng thân
  hoặc quần áo phù hợp; cần bản ghi rà soát có căn cứ cho tập thực sự dùng.
- Môi trường có torch 2.14.1+cpu, torchvision 0.29.1+cpu; DirectML chưa cài.
  Không thay môi trường FashionNet/YOLO, không cài DirectML.
- Smoke tiền xử lý CPU: 48 ảnh thật → [48,3,256,256], giữ tỷ lệ 192×256 + padding,
  target [48,2] là log(W/H),log(C/H), tất cả hữu hạn. Không dùng model ngẫu nhiên
  hoặc báo sai số giả; chưa có smoke fine-tuning, forward/backward hay optimizer.

## Vì sao chưa train?

Theo điều kiện 2–3 của yêu cầu hiện tại: nếu chưa đủ căn cứ xác định ảnh phù hợp thì
dừng trước train. Thiếu nằm ở bằng chứng view/chất lượng, chưa có lỗi CPU được xác nhận.
Chưa tải weights pretrained, tạo split train được duyệt, train hoặc đánh giá calibration.

| Hạng mục yêu cầu báo cáo | Kết quả thực tế |
|---|---|
| Subject / ảnh thực sự train | 0 / 0 |
| Epoch / thời gian train | 0 / 0 giây |
| Thiết bị train | Chưa train; CPU dành cho smoke tiền xử lý |
| Validation MAE/RMSE/bias/P90 | Chưa có |
| Calibration | Chưa thực hiện |
| Checkpoint | Chưa tạo |

## Cần bổ sung để có thể tiếp tục

1. Căn cứ hướng của loại ảnh chọn: tài liệu nguồn nối folder/photo_id với view,
   hoặc protocol view được kiểm chứng và ghi rõ phạm vi quan sát. Không tự đồng nhất
   mask=front hoặc dùng suy đoán trước/sau từ silhouette làm xác minh nguồn.
2. Bản ghi rà chất lượng của ảnh thực sự chọn (mỗi subject một ảnh nhất quán): đủ
   thân, không mất vùng mask, tư thế/trang phục/che khuất phù hợp; giữ trường hợp không rõ.
3. Sau khi có tập thực sự đủ điều kiện, mới khóa split theo subject và chạy smoke
   fine-tuning rồi baseline. Không lấy lại kế hoạch 2.005 subject trước lọc làm split được duyệt.

Những giới hạn sau này vẫn gồm mơ hồ chiều sâu từ một silhouette, khác biệt giữa
silhouette và ảnh RGB mặc đồ thông thường, protocol đo BodyM và giấy phép phi thương
mại còn cần làm rõ. Không có nhãn 5 dáng được gán hoặc ngưỡng nào được sửa.

Nguồn: https://registry.opendata.aws/bodym/ ; https://adversarialbodysim.github.io/ ;
https://adversarialbodysim.github.io/files/paper.pdf

Mở trang từ thư mục FashionAI:

```powershell
Invoke-Item .\ai-service\training\bodym_ratio_baseline_v1\preflight_v1\review.html
```

Không sửa dataset gốc, FashionNet, YOLO, ResNet18 v1, frontend/backend/API/CSDL.
Đã dừng trước train theo cổng dữ liệu mà người dùng yêu cầu.
