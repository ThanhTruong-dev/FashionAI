# Model 2.2 — Tỷ lệ đường viền nhìn thấy trong ảnh

## Phạm vi

Dùng lại YOLOv8n-Pose của Model 2.1, bổ sung YOLOv8n-Seg pretrained COCO để lấy
mask người. Chỉ phân tích ảnh local, không gọi API/CSDL, không train model,
không tạo dataset hàng loạt và không phân loại 5 dáng người.

Code Pose, CLI Pose, FashionNet và weights của hai model cũ giữ nguyên.
`body_classifier.py` vẫn là TODO. `body_measurement.py` giờ cung cấp phép tính
đường viền thử nghiệm, không phải phép đo cơ thể thật.

## Môi trường và weights

Model 2.2 dùng đúng runtime Pose hiện có: Python 3.12, Ultralytics 8.3.235,
OpenCV 4.11.0.86, PyTorch CPU. Không cần cài thêm thư viện trên máy đã chạy Model 2.1.
`requirements-body-outline.txt` tham chiếu `requirements-pose.txt`.

Weights và SHA256 được ghi trong `weights/README.md`. Nếu chuẩn bị trên máy khác:

```powershell
Set-Location "C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service"
.\.venv\Scripts\python.exe -m pip install -r .\requirements-body-outline.txt
curl.exe --fail --location --output .\weights\yolov8n-seg.pt https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n-seg.pt
Get-FileHash .\weights\yolov8n-seg.pt -Algorithm SHA256
```

Không cần tải lại nếu file hiện tại đầy đủ. Model 2.2 chỉ load weights local,
không tự tải/cài khi suy luận. Chỉ dùng checkpoint chính thức đáng tin cậy.
YOLOv8n-Seg: https://docs.ultralytics.com/models/yolov8/
Đầu ra instance segmentation: https://docs.ultralytics.com/tasks/segment/

## Chạy thử

Mặc định từ chối trả tỷ lệ nếu chưa biết góc chụp và trang phục. Vẫn lưu bằng chứng:

```powershell
.\.venv\Scripts\python.exe -B .\test_body_outline.py .\uploads\pose_test_inputs\single_person.jpg
```

Với ảnh thật của bạn, chỉ khai báo chính diện/trang phục ôm vừa khi đã kiểm tra ảnh:

```powershell
.\.venv\Scripts\python.exe -B .\test_body_outline.py "C:\DuongDan\anh_toan_than.jpg" --view front --clothing fitted --device cpu
```

`--view`: `unknown` (mặc định), `front`, `side`, `back`.
`--clothing`: `unknown` (mặc định), `fitted`, `loose`.
Đây là thông tin người chạy xác nhận, không phải dự đoán tự động từ model.
Khai báo `front`/`fitted` không bỏ qua các kiểm tra tự động còn lại.
Không đổi khai báo sai sự thật để ép chương trình trả tỷ lệ.

Ảnh cần: một người, chụp thẳng chính diện, toàn thân gồm đầu và chân,
trang phục ôm vừa, hai tay không che/chạm vùng thân. Người đủ lớn trong ảnh,
vai và hông gần ngang, chân và thân không xoay. Không thể xác minh chắc chắn
tất cả điều kiện này chỉ bằng hai model hiện tại.

Các lựa chọn khác: `--pose-weights`, `--seg-weights`, `--device`, `--imgsz 640`,
`--conf 0.25`, `--keypoint-conf 0.5`, `--seg-conf 0.5`, `--output-dir`.
Output phải nằm trong `ai-service`; CLI chưa đọc `.env`.

Mỗi lần chạy tạo:

```text
uploads/body_outline_results/<ten_anh>_<UTC timestamp>_<id>/
  annotated.jpg
  result.json
  person_mask.png   # chỉ có khi segmentation trả đúng một mask người
```

Ảnh nguồn không bị ghi đè. Mask trắng=người nhìn thấy, đen=nền. Mask có cùng
kích thước ảnh sau khi xoay EXIF; dùng `retina_masks=True`, không resize mask
letterbox một cách trực tiếp gây sai tọa độ. Ảnh trực quan có thêm header/footer;
`annotated_layout.source_origin_xy` ghi offset. Tọa độ JSON luôn tham chiếu
ảnh nguồn đã xử lý EXIF, không phải canvas có padding.

Mã thoát: `0` khi có ước lượng; `2` khi `cannot_estimate` (vẫn lưu kết quả);
`1` khi file/model/suy luận lỗi. Tham số CLI sai cũng có mã `2` của argparse
nhưng không tạo kết quả; xem thông báo terminal để phân biệt.

## Cách tính

1. Yêu cầu đúng một người từ cả Pose và Segmentation; đối chiếu bounding box.
2. Kiểm tra confidence/khớp, biên ảnh, độ phân giải, mask, nghiêng/xoay và tay.
3. Dùng trung bình tọa độ hai vai và hai hông để lập trục thân trong ảnh.
4. Đặt dải vai proxy ở mức vai + 3% chiều cao vai-hông; eo proxy ở 60%;
   hông proxy ở mức hai khớp hông. Mỗi dải lấy các dòng lân cận ±2,5% chiều cao
   vai-hông (ít nhất ±2 pixel).
5. Mỗi dòng tìm đoạn mask liên tục chứa tâm thân. Không lấy pixel trái/phải
   ngoài cùng của toàn mask vì có thể bao gồm tay rời khỏi thân.
6. Lấy trung vị độ rộng, kiểm tra biến động trong dải và giao với đường tay.
7. Chỉ khi mọi cổng kiểm tra đều đạt mới trả tỷ lệ vai/hông, eo proxy/hông
   và eo proxy/vai.

Đây là vị trí quy ước thử nghiệm. COCO không có điểm eo; mức 60% không khẳng định
eo giải phẫu và mức khớp hông không khẳng định vị trí hông rộng nhất. Độ rộng
vai proxy có thể gồm chân tay áo. Không dùng các kết quả này như số đo cơ thể.

## Kiểm tra chất lượng và từ chối

Trả `cannot_estimate`, `widths_px=null`, `ratios=null` khi không đạt bất kỳ điều kiện:

- Chưa xác nhận góc/trang phục, khai báo nghiêng/quay lưng hoặc quần áo rộng.
- Không người, nhiều người, thiếu khớp hoặc thiếu bằng chứng toàn thân.
- Mask người chính chạm biên ảnh hoặc box vượt ngoài ảnh; độ phân giải thấp,
  mask thiếu hoặc không đúng tọa độ. Box chỉ ở gần biên chưa đủ để kết luận bị cắt.
- Điểm detection thấp, box không khớp, mask rời rạc hoặc không hỗ trợ các khớp.
- Vai/hông nghiêng quá 10 độ, trục thân nghiêng quá 10 độ.
- Chiều rộng chiếu của vai/hông hoặc mốc mặt có dấu hiệu góc nghiêng/xoay.
- Đường cánh tay/cẳng tay giao thân và cùng đoạn mask liên tục, hoặc nằm trong
  đoạn mask trung tâm đang đo tại một dải phân tích.
- Tâm thân không thuộc mask, dải đo dao động hoặc đường viền quá bất thường.

Các ngưỡng đầy đủ nằm trong `OutlineRules` và được chép vào JSON. Đây là
heuristic chưa được hiệu chuẩn trên dataset, không phải tiêu chuẩn đo nhân trắc.
Điểm detection của YOLO không phải độ tin cậy từng pixel mask. Không xuất
một phần trăm "độ chính xác cơ thể" không có cơ sở.

Nếu đạt, trạng thái là `estimated_visible_outline`. JSON có:

- `widths_px`: trung vị độ rộng và một dòng đại diện từng dải.
- `ratios`: tỷ lệ không đơn vị từ độ rộng pixel.
- `analysis_regions`: vị trí/dải được đề xuất, cờ chấp nhận.
- `quality_diagnostics`, `reasons`, `capture_declarations`, `method`, `limitations`.
- `warnings`: cảnh báo không tự làm mất tỷ lệ, phân biệt với `reasons` từ chối.
- Kết quả pose và metadata segmentation; không nhúng ma trận mask lớn vào JSON.
- `body_shape=null`, `body_measurements=null` trong mọi trường hợp.

### Sửa logic biên ảnh và tay ở phương pháp v2

- `frame_clipped` dựa trên việc mask người chính thật sự chạm pixel biên,
  hoặc box vượt ngoài ảnh. Mask chính là thành phần liên thông lớn nhất.
  Thiếu đầu/chân vẫn được kiểm tra độc lập bằng pose và mask.
- Khoảng cách nhỏ hơn ngưỡng gần biên (0,5% cạnh ngắn, ít nhất 2 px) chỉ tạo
  `frame_near_edge`. Box có khoảng đệm/giá trị thập phân không chứng minh ảnh bị cắt.
  Mask còn khoảng nền không chứng minh chắc chắn đầu/chân thật không bị cắt:
  segmentation có thể bỏ sót, nên vẫn cần kiểm tra ảnh nguồn.
- Một thành phần mask nhỏ, rời khỏi người chính và chạm biên tạo cảnh báo
  `segmentation_border_noise`; điều kiện mask rời rạc đáng kể vẫn giữ nguyên.
- Giao giữa đường tay và từng hàng pixel của dải được tính trực tiếp, không dùng
  bước lấy mẫu cố định có thể bỏ qua dải hẹp trên ảnh lớn. Tay nằm ngang được
  kiểm tra cả đoạn giao, không chỉ một điểm giữa.
- `arms_touch_analysis_band`: đường tay nằm trong cùng đoạn foreground liên tục
  đang dùng để đo. Có thể tay thật dính thân hoặc segmentation đã nối khoảng
  nền giữa tay/thân; cả hai trường hợp đều chưa đủ cơ sở trả tỷ lệ.
- Tay gần dải nhưng ở đoạn foreground riêng, có khoảng nền tách khỏi thân,
  chỉ tạo `arms_near_analysis_band`. Không cộng thêm vùng đệm ±2 px vào thân
  rồi coi mọi điểm tay gần đó là làm nhiễu độ rộng.
- Nếu đường tay gần dải mà mask không hỗ trợ vị trí tay, trả lý do từ chối
  `arm_mask_alignment_uncertain`, không tự coi đó là bằng chứng tay đã tách.
- `analysis_regions.<dải>.arm_checks` ghi số hàng và bằng chứng: bên tay,
  đoạn tay, hàng pixel, khoảng x của tay/đoạn thân và quan hệ với mask.
- Các dải vai +3%, eo proxy 60% và hông 100% khoảng vai–hông giữ nguyên.
  Không chuyển vị trí dải hoặc xóa tay khỏi mask để ép ảnh trả tỷ lệ.

Mask tô xanh, đường viền tím, keypoint xanh nhạt. Dải nét đứt màu cam khi bị từ chối;
chỉ có đường ngang liền biểu diễn độ rộng khi ước lượng được chấp nhận.

## Kiểm thử và giới hạn trước bước dataset

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_body_outline*.py" -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_pose*.py" -v
.\.venv\Scripts\python.exe -B -m pip check
```

Test hình học dùng một hình/mask và keypoint tổng hợp xác định trước, kiểm tra
tính tỷ lệ, tịnh tiến, thay đổi kích thước và các nhánh từ chối. Đây là fixture
kiểm thử đơn lẻ, không phải dataset người hoặc bằng chứng độ chính xác trên người.
Integration test dùng model thật trên ảnh bus của Ultralytics và các crop của ảnh
đó, kiểm tra mask đúng kích thước và từ chối ảnh không phù hợp. Thiếu weights/ảnh
local thì integration test skip rõ ràng, không tự tải.

Chưa có tập ảnh người đạt điều kiện với đường viền được đánh dấu thủ công để
đánh giá sai số tỷ lệ. Chưa chứng minh được các cổng phát hiện mọi trường hợp
nghiêng, quần áo rộng hoặc che khuất. Có thể từ chối nhầm hoặc bỏ sót vấn đề.
Khai báo trang phục/góc chụp phải do người xác nhận; hệ thống không có model
phân loại trang phục rộng hay model ước lượng góc quay 3D được kiểm chứng.

Trước khi xây dataset/train classifier cần chốt định nghĩa nhãn và các vị trí
proxy, quy trình chụp/đánh dấu, kiểm tra giữa người gán nhãn, đánh giá mask và
sai số theo góc/trang phục. Không dùng các tỷ lệ này tự sinh nhãn 5 dáng người.
Không tự động thực hiện các bước đó trong Model 2.2.
