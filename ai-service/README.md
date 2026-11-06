# FashionAI AI Service

AI service tách riêng thử nghiệm model, code API và training.

Bàn giao toàn bộ 3.1–3.6 (01/11/2026): [DONE/PARTIAL/BLOCKED](AI_31_36_STATUS_VI.md),
[API tích hợp C#](API_AI_31_36_CSHARP_VI.md), [chất lượng model và quy trình nhãn](MODEL_QUALITY_31_34_VI.md).
FashionNet/Pose/Seg có API v1; Recommendation có pipeline train offline với cổng nhãn;
Virtual Try-On hiện bị chặn sinh ảnh do thiếu runtime/weights, API trả rõ 503.

Tích hợp C# mới (01/11/2026): [contract Recommendation 3.5 đa nguồn](API_RECOMMENDATION_35_CSHARP_VI.md),
[báo cáo kiểm thử/bàn giao](RECOMMENDATION_35_HANDOFF_VI.md). Hai endpoint `/v1/recommendations`
và `/v1/analyze-and-recommend` nhận catalog Backend gửi vào; API H&M cũ giữ nguyên.
Các phần baseline bên dưới ghi lại lịch sử từng thử nghiệm; trạng thái API hiện tại xem tài liệu bàn giao.

## Baseline ResNet18 — phân loại nhãn tham khảo 5 dáng người

Đã fine-tune ResNet18 ImageNet trên `cleaned_v1` (144 train / 32 valid / 31 test),
chạy CPU trong môi trường hiện có, không thay đổi FashionNet hoặc YOLO.
Hai giai đoạn head và layer4 dùng early stopping, chọn checkpoint theo validation
Macro-F1; test được đánh giá một lần sau khi chốt model.

Kết quả baseline: test Accuracy 64,52%, Macro-F1 0,6677. Nhãn chưa được xác thực
bằng số đo; kết quả không chứng minh khả năng xác định dáng cơ thể thật.
Xem [code, cấu hình và hướng dẫn](training/body_shape_baseline/README.md).
Artifact local nằm trong `models/body_shape_baseline/resnet18_v1/`, gồm `best.pt`,
`REPORT.md`, ánh xạ nhãn, metrics, dự đoán và biểu đồ. Chưa tích hợp vào API.

Đã có [trang rà soát dự đoán và 313 ảnh chờ](training/body_shape_baseline/REVIEW.md),
đọc dự đoán đã lưu, không chạy lại model. Mở
`models/body_shape_baseline/review_v1/index.html` để xem 11 ảnh sai, 20 ảnh khớp
nhãn tham khảo, bằng chứng cặp nguồn và xuất nhận xét riêng. Không đổi nhãn hoặc
áp dụng quyết định lên dataset. Test v1 chỉ dùng làm hồ sơ chẩn đoán đã tiếp xúc;
phiên bản sau cần một bộ đánh giá ngoài độc lập mới.

## Chuẩn bị dataset fine-tuning 5 dáng người — Bước 1

Đã có dataset riêng và công cụ `manage_body_shape_dataset.py`: đăng ký ảnh,
metadata/chứng cứ nhãn, phát hiện trùng và chia train/validation/test theo người
hoặc họ mesh 3D. Nhãn mặc định `unknown/pending`; protocol định lượng đang nháp,
chưa có ảnh/nhãn được xác nhận bằng số đo cơ thể.
Xem [hướng dẫn bổ sung ảnh, gán nhãn và kiểm tra](data_prep/body_shapes/README.md).
Không dùng tỷ lệ đường viền Model 2.2 làm nhãn cơ thể thật.

Đã có quy trình [rà soát Woman Body Shape v3](data_prep/body_shapes/CLEANED_V1.md)
với `prepare_roboflow_cleaned.py`: giữ raw, gom nguồn, loại bản sao xác nhận,
hàng chờ chất lượng/nhãn và bản copy train/valid/test riêng. Nhãn vẫn chỉ tham
khảo, chưa được xác thực bằng số đo; baseline thử nghiệm được mô tả ở trên.

## Model 2.2 — Đường viền nhìn thấy trong ảnh

Đã bổ sung segmentation pretrained và ước lượng tỷ lệ đường viền có điều kiện,
chạy độc lập bằng `test_body_outline.py`. Xem [hướng dẫn Model 2.2](MODEL_2_2.md)
để biết điều kiện chụp, cách chạy, các lý do từ chối và giới hạn phương pháp.
Không có phân loại 5 dáng người hoặc số đo cơ thể thật.

### Chuẩn bị kiểm chứng trên 20–30 ảnh thật

Đã có công cụ `manage_body_outline_dataset.py` và
[hướng dẫn dataset kiểm chứng](validation/model_2_2/README.md): metadata nguồn ảnh,
kiểm tra trùng, đánh dấu đường viền thủ công, chạy và đối chiếu kết quả.
Dataset local hiện rỗng. Không dùng test tổng hợp như bằng chứng trên người thật
cho phương pháp ước lượng đường viền Model 2.2.

## Model 2 — Bước 1: YOLOv8n-Pose pretrained

Đã có chương trình độc lập phát hiện người và 17 COCO keypoint. Không train,
không phân loại dáng người, không kết nối website/CSDL và không sử dụng FashionNet.
Chạy mặc định bằng CPU. Mọi đường dẫn output/cache của chương trình nằm trong
`ai-service/uploads`; ảnh nguồn không bị ghi đè.

### Chuẩn bị (PowerShell)

Từ thư mục gốc dự án:

```powershell
Set-Location .\ai-service
.\.venv\Scripts\python.exe -m pip install -r .\requirements-pose.txt
curl.exe --fail --location --output .\weights\yolov8n-pose.pt https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n-pose.pt
```

Chỉ tải weights nếu máy chưa có file đầy đủ. Chương trình kiểm tra file local
trước khi load, không tự tải weights hoặc tự cài dependency khi chạy inference.
Chỉ load checkpoint lấy từ nguồn chính thức đáng tin cậy.
`requirements-pose.txt` cố định Ultralytics/OpenCV; không yêu cầu nâng cấp PyTorch.

### Chạy ảnh của bạn

```powershell
.\.venv\Scripts\python.exe -B .\test_pose.py "C:\DuongDan\anh_toan_than.jpg" --device cpu
```

Ảnh JPG/PNG/WEBP tĩnh, tối đa 10 MB và 20 triệu pixel. Chương trình xử lý xoay
EXIF trước khi suy luận. Nên dùng ảnh một người đứng thẳng, chụp chính diện,
thấy rõ vai, hông, gối và cổ chân. Tay tránh che thân người.

Mỗi lần chạy tạo thư mục riêng:

```text
uploads/pose_results/<ten_anh>_<UTC timestamp>_<id>/
  annotated.jpg
  result.json
```

Terminal in đường dẫn tuyệt đối của hai file. Chấm xanh và đường nối thể hiện
keypoint đạt ngưỡng; chấm cam là điểm dự đoán có độ tin cậy thấp. Số cạnh điểm
là index COCO 0–16; JSON chứa tên, tọa độ pixel và confidence đầy đủ cho từng điểm.
Điểm không có hoặc không hợp lệ không được vẽ thành điểm đáng tin cậy.

| Status | Ý nghĩa |
|---|---|
| `no_person` | Không phát hiện người đạt ngưỡng hiện tại. |
| `multiple_people` | Có từ hai người; giữ kết quả từng người, không tự chọn một người. |
| `insufficient_keypoints` | Một người nhưng thiếu/độ tin cậy thấp ở vai, hông, gối hoặc cổ chân. |
| `pose_ready` | Một người có đủ 8 mốc yêu cầu; chưa xác nhận số đo hay dáng người. |

Mã thoát: `0` khi `pose_ready`; `2` cho ba trạng thái chất lượng còn lại (vẫn lưu
ảnh/JSON); `1` cho lỗi file, weights hoặc suy luận. CLI sai tham số cũng có mã `2`
theo argparse nhưng không tạo kết quả. Xem thông báo terminal để phân biệt.

Ngưỡng độc lập: `--conf 0.25` cho người và `--keypoint-conf 0.5` cho keypoint.
Có thể dùng `--imgsz 640`, `--weights <file.pt>` và `--output-dir <thu_muc>`;
output phải nằm trong `ai-service`. CLI dùng các mặc định/đối số này, chưa đọc `.env`.

```powershell
.\.venv\Scripts\python.exe -B .\test_pose.py ".\uploads\anh_toan_than.jpg" --conf 0.25 --keypoint-conf 0.5
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_pose_detector.py -v
```

Unit test dùng dữ liệu pose giả lập để kiểm tra logic độc lập với độ chính xác
YOLO: số người, thiếu keypoint, tọa độ lỗi, ảnh hỏng, EXIF và lưu output.

Đã kiểm tra trên Python 3.12.10, PyTorch 2.14.1+cpu, torchvision 0.29.1+cpu,
NumPy 2.5.2, Ultralytics 8.3.235 và OpenCV 4.11.0.86. `pip check` không có lỗi.
18 unit test và 4 integration test đã chạy thành công. Integration test dùng
ảnh mẫu chính thức https://raw.githubusercontent.com/ultralytics/assets/main/im/bus.jpg
ở `uploads/pose_test_inputs/bus.jpg`; chỉ crop trong bộ nhớ, không train.
Ảnh mẫu và kết quả thử bị Git bỏ qua. Nếu thiếu weights/ảnh mẫu, integration
test được đánh dấu skip, không tự tải tài nguyên.

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_pose*.py" -v
.\.venv\Scripts\python.exe -B .\test_pose.py .\uploads\pose_test_inputs\single_person.jpg
```

### Giới hạn của bước này

- Đây là model pretrained, chưa fine-tune trên dữ liệu FashionAI.
- Số người phản ánh những detection vượt ngưỡng; vẫn có thể bỏ sót hoặc nhận sai.
- Vai/hông là tâm khớp dự đoán, không phải mép đường viền cơ thể.
- Không có keypoint eo. Không suy ra vòng vai/eo/hông hoặc số đo cm từ 17 điểm này.
- `pose_ready` chỉ là kiểm tra keypoint, chưa chứng minh ảnh chính diện hoặc toàn thân chính xác.
- JSON luôn để `body_shape` và `body_measurements` là `null`.
- `body_measurement.py` và `body_classifier.py` vẫn chưa triển khai.
- Ảnh/JSON lưu local cho người chạy kiểm tra, chưa có chính sách tự xóa.

## Chạy API bước 3.4–3.5

```powershell
cd ai-service
.\.venv\Scripts\python.exe -X utf8 -B -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

- `GET /health`: kiểm tra service sống, chưa kiểm tra model.
- `POST /analyze-and-recommend`: multipart `image` + JSON `preferences` tùy chọn; gọi nguyên ai_stylist_v2, trả nhãn tham khảo và Top 10 H&M.
- `POST /analyze-body`: placeholder, trả HTTP 501.
- `POST /clip-score`: placeholder Sprint 3, trả HTTP 501.
- Swagger: http://localhost:8000/docs

Lifespan tạo service dùng chung; model/catalog nạp lười và tái sử dụng giữa request.
Chạy trong `.venv` inference hiện có, không tạo lại môi trường ML. API không train,
không sửa checkpoint và không tự coi softmax là độ chính xác. Các CLI cũ giữ nguyên.
Xem [hướng dẫn API, định dạng JSON, lỗi và lệnh gọi](API_ANALYZE_RECOMMEND_VI.md).

17 keypoints của YOLO-pose không có điểm eo; không thể đo trực tiếp độ rộng eo chỉ bằng bộ keypoints này. Cần chọn thêm phương pháp phân đoạn/các mốc cơ thể và kiểm chứng cách phân loại trước khi triển khai.

## Docker độc lập

Chạy từ thư mục gốc repo:

```powershell
docker build -t fashionai-ai ./ai-service
docker run --rm -p 8000:8000 --env-file ai-service/.env fashionai-ai
```

Docker Compose hiện tại chưa tích hợp AI service. Khi triển khai model, cần cấu hình mount weights, tài nguyên CPU/GPU và kết nối backend riêng.

Không commit `.env`, ảnh huấn luyện, weights hoặc ảnh upload. Endpoint mới chỉ dùng ảnh và trace tạm, dọn khi hoàn tất hoặc có lỗi; không trả đường dẫn server. Chưa triển khai Virtual Try-On.
