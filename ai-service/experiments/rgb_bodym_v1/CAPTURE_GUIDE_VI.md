# Hướng dẫn chụp ảnh RGB thử nghiệm FashionAI

Mục đích là tạo ảnh dễ kiểm tra bằng Pose/Segmentation và gần điều kiện silhouette BodyM. Làm đúng hướng dẫn không bảo đảm model dự đoán đúng số đo; hiện chưa có bộ RGB ghép số đo thật để xác minh.

1. **Chỉ một người, nhìn thẳng.** Vai và hông cùng hướng về camera, đứng thẳng tự nhiên; không xoay người, nghiêng thân, chống hông hoặc chụp gương có người phản chiếu.
2. **Đủ từ đỉnh đầu đến bàn chân.** Chừa nền quanh đầu, hai tay và dưới chân. Không cắt ngọn tóc, bàn tay, gót/mũi chân hoặc thêm padding vào ảnh đã cắt để giả như đủ người.
3. **Tay hơi cách thân, khuỷu tương đối thẳng.** Thấy một dải nền rõ ràng giữa mỗi cẳng tay với eo/hông. Không ép tay sát sườn, đặt tay trước bụng, đút túi hoặc chống nạnh. Không cần giơ tay ngang vai; tư thế A nhẹ gần các silhouette nguồn hơn.
4. **Hai chân đứng tự nhiên, hơi tách.** Không bắt chéo chân, bước đi, ngồi, co chân hoặc đứng lệch trọng tâm quá nhiều.
5. **Trang phục tương đối ôm vừa.** Tránh áo khoác phồng, áo dáng hộp/rất rộng, váy rộng và các phần vải che đường viền thân; không túi đeo hoặc đồ vật che người. Áo trắng trong `body.jpg` vẫn che đường viền thật: mask chỉ nhìn thấy áo, không thể tự bỏ phần vải để lấy cơ thể bên trong.
6. **Nền đơn giản, tương phản với quần áo; ánh sáng đều.** Tránh bóng đổ đậm, đồ đạc sát người, tóc phủ vai/eo và vùng cơ thể bị che. Giữ ảnh nét, không dùng filter chỉnh dáng/xóa nền bằng tay.
7. **Giữ camera thẳng, đủ xa để lấy trọn người.** Tránh camera nhìn dốc từ trên xuống/dưới lên, góc siêu rộng hoặc phối cảnh mạnh. Giữ cùng bố cục giữa các lần chụp.

Trước khi chạy, xem ảnh gốc và segmentation: nếu khoảng nền giữa tay và thân biến mất trong mask, ảnh chưa phù hợp với bộ lọc hiện tại dù RGB có vẻ có khe hẹp. Chụp lại với tay cách thân hơn; không xóa tay, lấp mask hay chuyển dải eo/hông sang nơi khác để ép vượt kiểm tra.

Xem [debug eo](../../uploads/rgb_bodym_debug/20261021T143539_1909f02b/debug_waist.png) và [debug hông](../../uploads/rgb_bodym_debug/20261021T143539_1909f02b/debug_hip.png): chấm đỏ là nơi đường cẳng tay rơi trong cùng đoạn foreground với thân. Các dải là **vị trí proxy**, chưa được xác minh là vai/eo/hông giải phẫu.

Nếu chụp được nhiều ảnh, lưu ảnh gốc trong một thư mục riêng như `ai-service/uploads/rgb_trial/`. Hiện công cụ vẫn cần người thử ghi nhận góc chụp/trang phục; không nhập chiều cao, cân nặng, giới tính hoặc số đo làm đầu vào model. [Cách chạy batch](BATCH_GUIDE_VI.md).
