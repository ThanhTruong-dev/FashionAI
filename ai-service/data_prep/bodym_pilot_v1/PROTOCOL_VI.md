# BodyM: thử nghiệm ghép silhouette–số đo, chưa gán nhãn

## Những gì xác minh được từ nguồn

Truy cập tài liệu ngày 21/10/2026:

- [AWS Open Data BodyM](https://registry.opendata.aws/bodym/): bucket `amazon-bodym`,
  vùng `us-west-2`, truy cập công khai không cần tài khoản AWS.
- [Trang tác giả](https://adversarialbodysim.github.io/) và
  [bài báo gốc, mục 4 / bảng 1](https://adversarialbodysim.github.io/files/paper.pdf):
  số đo lấy từ mesh đăng ký với bản quét 3D người thật; silhouette từ phân đoạn ảnh
  thật. RGB gốc không phát hành vì riêng tư. Các ảnh không phải ảnh AI sinh.
- CSV gốc tải từ chính bucket có đúng hai cột `subject_id,photo_id`. Trong mỗi split,
  ID nối được với `hwg_metadata.csv` và `measurements.csv`. Một subject có nhiều photo.
  Manifest trước đó giữ URL/checksum CSV; công cụ này kiểm tra lại checksum khi đọc.
- Đã GET lại cả ba CSV mapping từ AWS trong lần thử này, so khớp toàn bộ byte/SHA256
  với CSV gốc giữ trên máy, tổng 8.978 dòng. Bằng chứng ở
  `datasets/bodym_linkage_pilot_v1/mapping_source_check.json`; không ghi đè CSV gốc.
- Inventory AWS có cùng tên `<photo_id>.png` ở cả `mask/` và `mask_left/`.
  Thông tin này chứng minh object có thể nối bằng ID; **không chứng minh hướng chụp**.

Chưa tìm được trong registry, trang tác giả hoặc paper lời giải thích chính thức
`mask/` và `mask_left/` là gì. Mapping không có view, session hoặc cột cặp ảnh.
Không suy hướng từ tên `left`, tên file, thứ tự dòng hoặc dáng silhouette.
Hai photo_id được chọn cho mỗi subject **không được gọi là cặp trước–nghiêng**.
Mọi `official_view=unknown`, `front_photo_id/side_photo_id=null`.
Có thể quan sát bằng mắt ảnh giống chính diện/nghiêng, nhưng điều đó không thay thế
tài liệu xác nhận hướng hoặc quan hệ giữa hai thư mục của nhà phát hành.

Phép nối được xác minh ở mức khóa nguồn:

```text
split + subject_id -> metadata/số đo gốc
split + subject_id -> subject_to_photo_map.csv -> photo_id
split + variant + photo_id -> object key thật trong inventory -> PNG tải từ AWS
```

Không nối theo số thứ tự, chiều cao, ngoại hình hay nhãn Roboflow. Không xác nhận
độc lập danh tính thật hoặc tính đúng tuyệt đối của số đo chỉ bằng phép nối ID.

## Bộ thử và cách chạy

Chỉ tạo mới trong `datasets/bodym_linkage_pilot_v1/`. Tái sử dụng các hàm kiểm tra
CSV/checksum/IQR của `data_prep/bodym/audit_bodym.py`, không sửa công cụ cũ.
Không cài thư viện, không gọi model, không sửa dataset chuẩn hóa hay API.
Pillow đã có trong `.venv`, chỉ dùng để decode ảnh và tạo contact sheet kiểm tra.

Lấy mẫu xác định với seed 42: 20 subject train, 10 female + 10 male theo metadata;
mỗi người chọn hai photo_id, tải cả hai biến thể thư mục, tối đa 80 PNG.
Chọn người chưa có cờ kiểm tra số/ID/chiều cao và có ít nhất hai photo_id.
Đây là mẫu kỹ thuật thuận tiện, không đại diện phân bố, không phải 20 hồ sơ đã được
chuyên gia xác thực. Không loại vĩnh viễn các cơ thể ở đuôi phân bố khỏi dataset.

Tại PowerShell, từ thư mục dự án:

```powershell
Set-Location C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_pilot_v1\test_pilot.py
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_pilot_v1\pilot.py verify
Invoke-Item .\datasets\bodym_linkage_pilot_v1\inspection.html
```

`verify` chỉ đọc và kiểm tra lại, không tải thêm. Nếu chưa có verification.json mới
tạo biên bản một lần; những lần sau không ghi đè. Không chạy lại download khi đã xong.
`inspection.html` bổ sung ghi chú kiểm tra trực quan và trùng ảnh sau tải;
`index.html` giữ trang ghép ban đầu. `image_quality_review.json` giữ bằng chứng từng
ảnh. `inspect_downloads.py` chỉ dành cho bộ thử v1 đã quan sát, không tự chuyển các
ghi chú bằng mắt sang bộ dữ liệu khác; không chạy lại khi các output đã có.
Muốn một thử nghiệm riêng sau này, phải dùng một output MỚI cho đủ bốn lệnh:

```powershell
$pilotOut = '.\datasets\bodym_linkage_pilot_v2'
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_pilot_v1\pilot.py plan --output $pilotOut
# Đọc plan.json và dung lượng trước khi tải.
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_pilot_v1\pilot.py download --output $pilotOut
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_pilot_v1\pilot.py build --output $pilotOut
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_pilot_v1\pilot.py verify --output $pilotOut
```

Không tự chạy v2 trong nhiệm vụ này. Công cụ từ chối ghi đè kế hoạch/trang HTML,
chỉ cho phép output riêng mang tiền tố `bodym_linkage_pilot_` trong `ai-service/datasets`.
PNG gốc giữ nguyên byte. Contact sheet là bản thu nhỏ để kiểm tra, không tính là ảnh
nguồn mới. ETag được ghi lại như metadata HTTP, không thay thế SHA256.
Nếu tải gián đoạn, lệnh download có thể dùng lại file có receipt/hash hợp lệ, không
ghi đè ảnh cũ. Không có retry tải hàng loạt hoặc tải ngoài danh sách 80 ảnh đã chốt.

## Hàng chờ xác minh

`review_queue.json`, `review_queue.csv` và cuối trang HTML giữ số đo nguyên gốc,
split/subject_id và các cờ. Các cờ được tính lại trực tiếp từ CSV hiện có:

- ID trùng nhiều tập: giữ hai hồ sơ riêng; chưa kết luận cùng người hay đụng ID.
  Cách ly toàn bộ ID mơ hồ trước khi chia/đánh giá độc lập theo người.
- `abs(height_metadata - height_mesh) > 5 cm`: cần kiểm tra phương pháp/nguồn;
  ngưỡng rà soát này chưa phải độ sai số được chấp nhận. Không tự chọn giá trị đúng.
- 1,5 IQR ở 7 cột chuẩn hóa và 14 số đo gốc: tìm phần đuôi phân bố, không tự coi
  người có cơ thể ít gặp là dữ liệu sai. Hợp các cờ loại bỏ đếm trùng hồ sơ.

## Đề xuất nhãn: chỉ là giả thuyết để thẩm định, KHÔNG áp dụng

BodyM không cung cấp nhãn 5 dáng. Các tỷ lệ sau chỉ so sánh **chu vi với chu vi**:
`C = chest`, `W = waist`, `H = hip`; cùng đơn vị cm, cùng hồ sơ mesh.
Không dùng `shoulder-breadth/hip-girth`, không quy bề ngang vai thành chu vi,
không lấy độ rộng pixel quần áo làm cm thật. Cần xác nhận vị trí đo `chest` có
tương thích với định nghĩa bust trong protocol thời trang hay không trước khi dùng.

Cơ sở lựa chọn biến: các nghiên cứu phân loại vóc dáng thời trang dùng quan hệ giữa
các chu vi thân, nhưng hệ nhãn và cách đo có thể khác nhau. Nghiên cứu
[Sokolowski & Bettencourt (2020)](https://proc.3dbody.tech/papers/2020/2022sokolowski.pdf)
cho thấy các công thức FFIT trước đó có thể không phù hợp với cơ thể plus-size và
cần kiểm tra thêm vùng bụng. Vì BodyM thiếu high-hip/abdomen và định nghĩa chest
chưa được đối chiếu bust, không tuyên bố áp dụng đầy đủ FFIT hay có gold label.

**Toàn bộ ngưỡng dưới đây do dự án đề xuất để kiểm chứng, không phải ngưỡng được
BodyM, paper FFIT hoặc chuyên gia xác nhận. Chưa chạy các quy tắc trên bất kỳ hồ sơ nào.**

Đặt `d = abs(C-H)/max(C,H)` và `t = W/min(C,H)`. Chỉ dùng vùng rõ ràng, chừa vùng
không quyết định giữa ngưỡng. Nếu nhiều quy tắc cùng khớp hoặc ở gần bất kỳ ranh
giới tỷ lệ nào dưới đây trong khoảng 0,02 thì trả `unknown`; không ép đủ 5 lớp.

| Nhãn dự kiến | Giả thuyết tỷ lệ ban đầu | Điều cần xác minh |
|---|---|---|
| hourglass | `d <= 0,05` và `t <= 0,75` | Ngực–hông gần nhau, eo thắt rõ; chest có đúng vị trí bust không? |
| pear | `H/C >= 1,08` và `W/H <= 0,85` | Chỉ là ứng viên hông trội theo chu vi, chưa chứng minh bề ngang hông/vai. |
| inverted_triangle | `C/H >= 1,08` và `W/C <= 0,85` | Chỉ là proxy ngực trội, KHÔNG đủ xác nhận vai rộng; cần protocol bề ngang vai/hông cùng loại để kiểm chứng. |
| rectangle | `d <= 0,05` và `0,80 <= t <= 0,90` | Chu vi ngực–hông gần nhau, eo ít thắt; vùng ranh giới để unknown. |
| apple | `W/max(C,H) >= 0,95` | Chỉ là ứng viên eo gần ngực/hông; thiếu số đo bụng, không đồng nhất BMI/béo phì với nhãn này. |
| unknown | Thiếu/không hợp lệ, cờ chưa xử lý, view không rõ, sát ranh giới, không khớp/khớp nhiều quy tắc hoặc định nghĩa chưa được xác nhận | Trạng thái hợp lệ, không phải dáng thứ sáu có nhãn đo chuẩn. |

Không coi những quy tắc này là tư vấn sức khỏe. Chưa có căn cứ áp dụng cùng một
protocol thời trang nữ cho cả male/female. Bộ thử ghép có cả hai để kiểm tra dữ liệu;
phạm vi người dùng và quần thể huấn luyện phải được quyết định/kiểm chứng riêng.
Nhãn inverted_triangle dựa trên vai không thể được xác nhận chỉ bằng các chu vi trên.

Trước khi tạo nhãn cần: xác nhận mốc đo với nhà phát hành, thống nhất định nghĩa 5
dáng với người hướng dẫn/chuyên gia trang phục, ít nhất hai người đánh giá độc lập
trên một tập người có số đo và hình tham chiếu hợp lệ, giải quyết bất đồng, kiểm tra
độ ổn định nhãn khi số đo thay đổi trong sai số thực tế. Chọn ngưỡng chỉ trên tập phát
triển; giữ tập kiểm chứng theo người chưa dùng để chọn ngưỡng hoặc model. Không điều
chỉnh ngưỡng theo test ResNet18 v1 hay ghép số đo BodyM với ảnh Roboflow.

## Mục tiêu website chỉ nhận ảnh

Số đo BodyM chỉ dùng làm dữ liệu phát triển/kiểm chứng đích, không được đưa vào
đầu vào classifier rồi tuyên bố model chỉ cần ảnh. Không bắt người dùng website
nhập số đo/chiều cao/cân nặng. Dự đoán cm từ một ảnh không có vật chuẩn có vấn đề
mơ hồ tỉ lệ; phân loại theo tỷ lệ vẫn cần xác thực ảnh/view, nhãn và độ bất định.
Không cần sao chép kiến trúc BMnet yêu cầu height/weight. Phải kiểm tra riêng ảnh RGB
mặc quần áo, thiếu toàn thân, che khuất, tư thế và lỗi segmentation ngoài phòng lab.

## Giấy phép và giới hạn sử dụng

Registry và trang tác giả ghi **Creative Commons Attribution-Non Commercial 4.0**,
nhưng đường dẫn legalcode trên chính hai trang lại tới CC BY 4.0. Ghi lại sự mâu thuẫn,
chưa coi là quyền thương mại; dùng giới hạn phi thương mại trong thử nghiệm nghiên cứu.
Tham khảo [điều khoản CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/):
ghi công thích hợp, đường dẫn giấy phép, ghi thay đổi; không ngụ ý tác giả bảo trợ.
Quyền riêng tư/hình ảnh có thể cần xem xét riêng; không tái xác định danh tính từ dữ liệu.
Cần xác nhận giấy phép với nhà phát hành trước dùng dữ liệu/model cho website thương mại.

Ghi công: BodyM Dataset / Amazon, Nataniel Ruiz, Miriam Bellver, Timo Bolkart,
Ambuj Arora, Ming C. Lin, Javier Romero, Raja Bala; *Human Body Measurement
Estimation with Adversarial Augmentation*, 3DV 2022. Truy cập qua AWS Open Data
ngày 21/10/2026. Ảnh gốc không chỉnh sửa; chỉ tạo bảng nối, provenance, trang xem
và bản thu nhỏ kiểm tra. Không chia sẻ lại thành giấy phép ít hạn chế hơn.

## Điều kiện để tiếp tục

Có thể tiếp tục quản lý catalog bằng ID. Chưa đủ điều kiện train 5 dáng cho sản phẩm:
còn ý nghĩa thư mục/view/session, hồ sơ mâu thuẫn, protocol nhãn chưa xác nhận,
khoảng cách silhouette–RGB và giấy phép. Không tải toàn bộ ảnh trong bước thử này.
