# Pipeline thử nghiệm ảnh → gợi ý H&M

Chỉ nối code đã có, không train hoặc sửa model/API/website/CSDL. Input là một ảnh RGB và sở thích tùy chọn. Toàn bộ inference chạy local trên CPU, 4 luồng.

## Chạy từ PowerShell

Tại thư mục dự án FashionAI:

```powershell
Set-Location 'C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service'
```

**Chọn ảnh bằng hộp thoại**, chạy AI và mở HTML:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_ai_stylist.py --pick-image --open-report
```

Hoặc truyền đường dẫn ảnh và sở thích mẫu:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_ai_stylist.py .\uploads\body.jpg --preferences .\experiments\ai_stylist_v1\preferences.example.json --open-report
```

Không cần kích hoạt venv, cài dependency, tải trọng số hoặc chạy server. Hộp chọn ảnh dùng `tkinter` sẵn trong Python hiện tại. Nếu không mở được hộp thoại, dùng cách truyền đường dẫn. Ảnh không được gửi ra ngoài máy. HTML là báo cáo đã xử lý, không phải website upload hay API; muốn phân tích ảnh khác, chạy lại lệnh chọn ảnh.

Bỏ `--preferences` vẫn chạy được. Khi không có dáng đáng tin, sở thích hoặc sản phẩm yêu thích, hệ thống trả danh sách danh mục trung tính, không gọi đó là cá nhân hóa.

## Luồng xử lý và chính sách tin cậy

1. Dùng `app/utils/image_utils.py` kiểm tra/đọc ảnh; loại dữ liệu gốc và heldout trong `datasets/` khỏi đầu vào thử nghiệm.
2. Gọi nguyên `experiments/rgb_shape_flexible_v1/pipeline.py`: YOLO Pose/Segmentation, ResNet18 và nhánh tỷ lệ MobileNetV3 nếu đủ điều kiện cũ. Mỗi ảnh chạy mỗi YOLO một lần; dùng lại model đã nạp giữa các lượt thử.
3. Dùng lại `body_observability_v1/checker.py` với cùng quan sát YOLO. Bộ kiểm tra không nhận softmax làm bằng chứng về quần áo/che khuất.
4. Dùng chính hàm `publication()` hiện có để tách nhãn công bố và nhãn nghiên cứu/debug. `suitable` không tự chứng minh hình thể thật hoặc nhãn đúng.
5. Chỉ chuyển nhãn công bố **trusted=true**, khớp ứng viên RGB hợp lệ và quan sát suitable sang nhánh gợi ý theo dáng. Không có tham số cho người chạy ép nhãn, confidence hay trust trong JSON sở thích.
6. **Bản publication hiện tại luôn trusted=false.** Vì vậy các lượt thử hiện tại dùng `body_shape=unknown`, ngân sách quy tắc dáng bằng 0; nhãn ResNet18 vẫn hiện riêng để kiểm tra. Đây là giới hạn bằng chứng hiện tại, không phải lỗi gọi Recommendation Engine. Chưa có cơ chế tự xác nhận nhãn RGB an toàn.
7. Recommendation Engine v1 đọc nguyên catalog/embedding/lock; xếp hạng theo sở thích, từ khóa, bộ lọc và embedding sản phẩm yêu thích. Không ghép điểm ResNet18 với MobileNetV3, không suy ra 5 dáng từ hai tỷ lệ.

Nếu ảnh không có người, nhiều người, thiếu thông tin hoặc không đọc được: báo đúng trạng thái ảnh, vẫn có thể gợi ý theo sở thích. Lỗi model/checkpoint/inference làm lệnh thất bại; không che lỗi hệ thống dưới lý do ảnh không phù hợp.

## File sở thích

Sửa bản `preferences.example.json` của thí nghiệm này hoặc tạo bản của bạn. Các khóa được phép:

- `preferences`: `product_types`, `colours`, `patterns`, `keywords`; mỗi giá trị là danh sách chuỗi.
- `filters`: các bộ lọc sẵn có của Recommendation Engine, gồm `audiences` và các khóa loại trừ `exclude_...`.
- `liked_product_ids`, `exclude_product_ids`: mã sản phẩm thật dạng chuỗi, giữ số 0 đầu.

Giá trị loại/màu/họa tiết phải có trong catalog; xem từ vựng ở báo cáo Recommendation Engine v1. Không thêm `body_shape`, `trusted`, `confidence` hoặc `top_k` vào file này. Pipeline cố định yêu cầu 10 sản phẩm; nếu bộ lọc còn ít hơn 10 mẫu độc lập, trả số thật và `completed_with_insufficient_matches`, không nới bộ lọc.

## Đầu ra

Mỗi lần chạy tạo thư mục mới:

```text
uploads/ai_stylist_v1/<timestamp_uuid>/
  index.html            # bảng tổng hợp, dẫn tới từng báo cáo
  results.json          # kết quả đầy đủ
  run_config.json       # thiết bị, đầu vào, sở thích, checksum
  integrity.json        # kiểm tra nguồn không đổi trong lượt chạy
  01_image/
    index.html          # ảnh RGB, pose, segmentation, silhouette và Top 10
    result.json
```

Trace gốc được pipeline RGB cũ lưu ở **thư mục mới** `uploads/rgb_shape_flexible_v1/stylist_.../`. HTML liên kết tới ảnh trong trace đó. Giữ cả hai thư mục khi lưu/chuyển báo cáo. Không ghi đè báo cáo cũ.

Kết quả JSON tách `image_processing`, `body_shape`, `observability`, `ratio_analysis`, `recommendation_handoff` và `recommendations`. `body_shape.research_candidate` và `debug_prediction` không phải nhãn đã xác nhận. Mỗi sản phẩm có mã, tên, thuộc tính, điểm, thành phần điểm, lý do và dòng CSV/embedding. Không bịa ảnh sản phẩm, URL, giá hoặc tồn kho.

## Kiểm thử

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_ai_stylist.py -v
.\.venv\Scripts\python.exe -X utf8 -B .\test_ai_stylist.py --smoke --open-report
```

Smoke chạy 6 lượt bằng ảnh đã có: toàn thân + sở thích, dự đoán mơ hồ, không người, nhiều người, không sở thích và ảnh AI có quan sát suitable. Các ảnh này kiểm chứng kỹ thuật, không dùng tính Accuracy/MAE. File ảnh AI không phải bằng chứng về hình thể thật.

Unit test dùng hình học tổng hợp chỉ kiểm tra nhánh code và dùng catalog H&M thật để kiểm tra sản phẩm. Kiểm tra đủ 5 nhãn ở adapter dùng hợp đồng trusted giả lập cho tương lai, không chứng minh model hiện tại đã có nhãn tin cậy. Test hồi quy của các module cũ được chạy riêng.

## Trước khi dùng thực tế

Cần ảnh RGB thật có quyền sử dụng, nhãn/số đo được kiểm chứng, đánh giá che khuất/trang phục và cơ chế tin cậy đã hiệu chỉnh để quyết định khi nào cho quy tắc dáng tham gia. Cần nguồn ảnh/giá/tồn kho hợp lệ nếu muốn hiển thị và mua sản phẩm. Chưa tích hợp API, React/C#, CSDL hoặc Virtual Try-On.
