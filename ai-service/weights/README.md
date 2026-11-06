# Weights

## Model 2 — YOLOv8n-Pose

- File: `yolov8n-pose.pt`, 6.832.633 byte.
- Nguồn chính thức: https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n-pose.pt
- Model pretrained COCO human pose: 1 lớp `person`, 17 keypoint (x, y, confidence).
- SHA256: `c6fa93dd1ee4a2c18c900a45c1d864a1c6f7aba75d84f91648a30b7fb641d212`.
- Đã tải ngày 18/10/2026; dùng với `ultralytics==8.3.235`.
- Giấy phép: AGPL-3.0 hoặc Enterprise theo Ultralytics: https://docs.ultralytics.com/models/yolov8/

Kiểm tra file trên PowerShell:

```powershell
Get-FileHash .\weights\yolov8n-pose.pt -Algorithm SHA256
```

Weights bị Git bỏ qua. CLI chỉ load file local có sẵn, không tự tải weights.
Không có weights CLIP. FashionNet hiện nằm riêng ở `models/fashionnet.pt`.

## Model 2.2 — YOLOv8n-Seg

- File: `yolov8n-seg.pt`, 7.071.756 byte.
- Nguồn chính thức: https://github.com/ultralytics/assets/releases/download/v8.3.0/yolov8n-seg.pt
- SHA256: `a7cd8f929e1903d78a12a48efecab430209f18dc46cb96c3599a5980c63c423c`.
- Pretrained COCO instance segmentation; chỉ dùng lớp 0 (`person`).
- Đã tải ngày 18/10/2026; dùng runtime Ultralytics 8.3.235 hiện có.
- Giấy phép AGPL-3.0 hoặc Enterprise theo nguồn Ultralytics ở trên.
- Mask chứa cả trang phục; không phải body parsing hoặc mask cơ thể dưới quần áo.
- CLI Model 2.2 không tự tải weights và không sửa weights Pose/FashionNet.
