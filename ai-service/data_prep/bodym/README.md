# BodyM: CSV số đo từ người thật

Đã sao chép nguyên vẹn `bodym_dataset.py` và `README_VI.md` từ bộ công cụ người
dùng cung cấp vào gốc ai-service. Script chỉ dùng Python standard library, không
cài hoặc thay đổi môi trường FashionNet/YOLO. Không có dữ liệu giả hoặc nhãn
dáng người do trợ lý tạo.

Đã chạy thành công, tại ai-service:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\bodym_dataset.py download --dry-run
.\.venv\Scripts\python.exe -X utf8 -B .\bodym_dataset.py download
.\.venv\Scripts\python.exe -X utf8 -B .\bodym_dataset.py prepare
```

Không cần chạy lại prepare để đọc kết quả: script gốc có thể ghi đè output đã
có. Đọc báo cáo hiện tại bằng:

```powershell
Get-Content .\datasets\body_shape_measurements\audit_v1\REPORT_VI.md -Encoding UTF8
Get-Content .\datasets\body_shape_measurements\bodym_measurements_real.report.json -Encoding UTF8
```

## Kết quả thực tế

- 2.505 dòng chuẩn hóa: 2.018 train, 87 testa, 400 testb. Tên phân tập được script
  chuyển thành chữ thường; nguồn giữ các thư mục train/testA/testB.
- 2.504 subject_id khác nhau; một ID xuất hiện ở cả testA/testB với số đo khác.
  Không gộp/xóa; cần rà nguồn và cách ly trước đánh giá độc lập theo người.
- 17 cột chuẩn hóa; 14 số đo đầy đủ và độ chính xác nguồn vẫn giữ trong CSV raw.
  Không thiếu số đo, không có số không hữu hạn hoặc không dương. Đối chiếu toàn
  bộ giá trị đã xuất với nguồn khớp trong mức làm tròn.
- 241 ô trên 111 dòng nằm ngoài 1,5 IQR trong 7 cột số đã xuất: chỉ là sàng lọc
  giá trị đuôi phân bố, không tự kết luận sai hay loại bản ghi.
- 34 dòng chênh >5 cm giữa height_cm metadata và height từ mesh, tối đa khoảng
  30,45 cm. Đây là vấn đề cần rà nguồn/phương pháp; không tự ghi đè số đo.
- Mọi nhãn là unknown/not_labeled. Hai cột đường dẫn ảnh đều trống; chưa có
  classifier hay phép gán nhãn 5 dáng mới.

```text
datasets/body_shape_measurements/
  bodym_raw/{train,testA,testB}/
    hwg_metadata.csv             # 6 CSV do bộ công cụ tải, giữ nguyên byte
    measurements.csv
    subject_to_photo_map.csv     # 3 CSV mapping tải riêng từ cùng bucket
  bodym_measurements_real.csv
  bodym_measurements_real.report.json
  before_snapshot.json           # hash file bảo vệ trước thao tác
  source_listing.json            # object key/dung lượng từ AWS
  source_manifest.json           # URL/HTTP/time/ETag/SHA256 của 9 CSV
  silhouette_inventory.json      # tên 17.956 object, không phải ảnh đã tải
  audit_v1/
    analysis.json
    measurement_flags.json
    REPORT_VI.md
```

6 CSV metadata/measurements đã được đối chiếu từng byte với lượt GET mới từ
bucket công khai, 3 mapping cũng tải trực tiếp từ AWS và giữ SHA256. Theo tài
liệu tác giả, 14 số đo được tính từ mesh khớp bản quét 3D người thật. Chiều cao,
cân nặng và gender trong bảng xuất lấy từ metadata. Nguồn thật không có nghĩa
tất cả số đo đều chính xác tuyệt đối hoặc có nhãn 5 dáng đã xác thực.

## Mapping ảnh: đã xác minh được gì?

Ba file mapping có đúng subject_id/photo_id, tổng 8.978 dòng; mọi ID khớp hồ sơ
trong split, photo_id không trùng, không thiếu object trong inventory. Cả mask
và mask_left đều có object tương ứng cùng photo_id: tổng 17.956 object PNG,
khoảng 89,87 MB thập phân. **Không coi đó là 17.956 ảnh chụp độc lập.**

Mapping không có cột view/session hoặc cặp trước-nghiêng. Chưa có bằng chứng
đủ để khẳng định ý nghĩa mask_left; không được đoán mask=front/mask_left=side
hoặc ghép hai dòng kế nhau. Chưa tải ảnh silhouette/RGB và chưa điền đường dẫn.

Lần sau cần: làm rõ hướng chụp/phiên bản ảnh với nhà phát hành; rà ID mâu thuẫn;
chọn các object key chính xác từ inventory rồi tải thử số ảnh nhỏ; kiểm tra
checksum, decode, hướng chụp và session; chỉ ghép bằng khóa nguồn đã xác minh
(split + subject_id + photo_id) và ghi provenance. Đừng ghép BodyM với Roboflow.
Chỉ khi có protocol gán nhãn được thẩm định và hồ sơ đo đủ mới xem xét nhãn
5 dáng; chưa tự đưa ra ngưỡng. Bề ngang vai khác bản chất với chu vi hông.

## Kiểm tra lại mà không sửa dataset

Audit chỉ đọc CSV/model hiện có và viết một thư mục báo cáo mới:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym\audit_bodym.py --output .\datasets\body_shape_measurements\audit_v2
```

Phải dùng output chưa tồn tại. Không đọc model để inference, không sửa raw,
CSV chuẩn hóa, FashionNet, YOLO, ResNet18 v1, backend/frontend/CSDL.

## Nguồn và giấy phép

- [AWS Open Data BodyM](https://registry.opendata.aws/bodym/)
- [Trang tác giả, cách thu thập và đo từ 3D scan](https://adversarialbodysim.github.io/)

Hai trang ghi Attribution-Non Commercial 4.0 nhưng liên kết legalcode lại trỏ
CC BY 4.0. Bảng giữ CC BY-NC 4.0 theo khai báo, dùng trong phạm vi nghiên cứu
phi thương mại và cần nhà phát hành làm rõ trước khi dùng rộng hơn. Chưa có
bằng chứng cho phép bỏ hạn chế NC. Ghi nguồn và ngày truy cập 21/10/2026.
