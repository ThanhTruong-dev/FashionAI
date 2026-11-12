# ResNet18 baseline — nhãn tham khảo 5 dáng người

Chạy độc lập trong ai-service, không tích hợp API/website. Nhãn cleaned_v1 chưa
có số đo xác minh, các nhóm nguồn chưa được xác nhận là người độc lập. Kết quả
phân loại chỉ đối chiếu nhãn tham khảo, không xác nhận dáng cơ thể thật.

## File và kết quả

Code: `train_body_shape_baseline.py`, `training/body_shape_baseline/pipeline.py`,
`config.json`; kiểm thử: `tests/test_body_shape_baseline.py`.

```text
models/body_shape_baseline/
  benchmark_v1/                       # bước đầu, giữ lại; không dùng để train
  benchmark_v2/benchmark.json         # benchmark tương ứng code đã dùng
  benchmark_v2/preflight.json         # snapshot dataset/môi trường/file bảo vệ
  smoke_v1/smoke.json                 # train/valid subset, không dùng test
  smoke_v1/preprocessing_preview.jpg
  resnet18_v1/
    best.pt                          # chọn theo validation Macro-F1
    best_head.pt
    label_mapping.json
    config.json
    provenance.json                  # dataset, pretrained, code, môi trường
    history.json
    validation_majority_baseline.json
    stage2_validation_gate.json
    model_selection.json             # khóa checkpoint trước test
    test_evaluation_once.json         # khóa không cho tự đánh giá test lại
    test_metrics.json
    test_predictions.json
    training_curves.png
    confusion_matrix.png
    summary.json
    REPORT.md
    run_status.json
```

Xem kết quả đã chạy từ thư mục gốc FashionAI, không suy luận test lại:

```powershell
Set-Location .\ai-service
Get-Content .\models\body_shape_baseline\resnet18_v1\REPORT.md -Encoding UTF8
Invoke-Item .\models\body_shape_baseline\resnet18_v1\training_curves.png
Invoke-Item .\models\body_shape_baseline\resnet18_v1\confusion_matrix.png
```

Artifact local bị Git bỏ qua bằng `.gitignore` riêng trong thư mục model mới.
Không sửa `.gitignore` gốc, không ghi đè hoặc xóa lần chạy cũ.

## Môi trường và thiết bị

Tận dụng `.venv` có sẵn, không cài/hạ/nâng package. Trọng số bổ sung duy nhất là
ResNet18 ImageNet chính thức, lưu `weights/resnet18-f37072fd.pth` và `.source.json`.
Hash SHA256 đầy đủ được ghi vào provenance và checkpoint; kiểm tra prefix
`f37072fd` trước khi load. Train không tự tải trọng số.
Nguồn: [Torchvision ResNet18](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.resnet18.html).

CPU benchmark dùng cùng batch train thật và ImageNet ResNet18, cập nhật layer4
và head bằng AdamW, một warmup và trung vị ba bước. Thử batch 4/8, luồng 2/4/8;
chọn cấu hình hữu hạn, ổn định có throughput cao nhất. Không dùng test.
Đây là microbenchmark, không phải tốc độ toàn bộ pipeline.

DirectML chưa có. Metadata PyPI kiểm tra trong lần này: torch-directml
0.2.5.dev240914 yêu cầu torch==2.4.1 và torchvision==0.19.1, không khớp môi trường
torch 2.14.1+cpu / torchvision 0.29.1+cpu. Không hạ phiên bản môi trường FashionNet/
YOLO; GPU chưa được benchmark và chưa thử môi trường DirectML riêng. Không có
căn cứ kết luận CPU nhanh hơn GPU.
Nguồn: [metadata chính thức](https://pypi.org/pypi/torch-directml/0.2.5.dev240914/json),
[hướng dẫn Microsoft](https://learn.microsoft.com/en-us/windows/ai/directml/pytorch-windows).

## Protocol đã định trước khi test

- Kiểm tra verifier cleaned_v1, hash raw/bản sao và số ảnh 144/32/31. Chỉ đọc
  `included_reference_label` để train; không lấy ảnh trong hàng chờ. Hash ảnh test
  để kiểm tra toàn vẹn không phải suy luận hay đánh giá model trên test.
- Ánh xạ cố định: apple=0, pear=1, hourglass=2, rectangle=3, inverted_triangle=4.
- Resize theo cạnh dài, padding 224x224, không crop mất thân hoặc stretch thêm.
  Không khôi phục được stretch đã có trong dữ liệu cũ. Normalize theo ImageNet.
- Chỉ train có horizontal flip 0.5, jitter brightness/contrast 0.1, saturation
  0.05. Valid/test hoàn toàn xác định, không augmentation.
- Head: đóng băng backbone, train FC bằng AdamW LR 0.001, tối đa 15 epoch;
  early stopping patience 5, min_delta 0.001, tối thiểu 3 epoch.
- Từ best head, chỉ mở layer4/FC khi validation Macro-F1 vượt baseline dự đoán
  lớp phổ biến ít nhất 0.05 và loss hữu hạn. LR backbone 0.0001, FC 0.0003,
  tối đa 12 epoch; early stopping tương tự, tối thiểu 2 epoch.
- BatchNorm running statistics giữ nguyên cả hai giai đoạn. Layer4 affine
  parameters vẫn có thể học ở giai đoạn 2; các layer trước tiếp tục đóng băng.
- Chọn best.pt bằng validation Macro-F1 cao nhất qua cả hai giai đoạn. Mọi cải
  thiện dù nhỏ hơn min_delta vẫn được lưu; hòa điểm giữ lần đầu. min_delta chỉ
  quyết định patience. Stage2 không cải thiện thì giữ checkpoint head.
- Ghi hash checkpoint và khóa model_selection.json trước khi mở test. Tạo khóa
  độc quyền trước khi load ảnh test; không tự xóa khóa hoặc retry cả khi lỗi.
- Test đúng một lượt, xuất Accuracy, Macro-F1, precision/recall/F1/support từng
  lớp, xác suất từng ảnh và confusion matrix (hàng nhãn dataset, cột dự đoán).
- Sau train/test kiểm tra lại hash dataset, file bảo vệ và phiên bản package.

Smoke dùng train/valid subset đủ lớp để kiểm tra loss hữu hạn, head thay đổi,
conv đầu và BN buffers giữ nguyên. Model smoke không được dùng làm model cuối.
Unit test dùng fixture tạm, không phải bằng chứng độ chính xác trên người thật.

## Mở một thử nghiệm mới khi có yêu cầu

Không chạy lại để chỉ xem báo cáo. Không lặp thí nghiệm rồi chọn kết quả test đẹp.
Mỗi output phải là thư mục mới; code từ chối ghi đè và kiểm tra benchmark/smoke
còn khớp dataset, config, code, môi trường và pretrained.

```powershell
.\.venv\Scripts\python.exe -B .\train_body_shape_baseline.py preflight
.\.venv\Scripts\python.exe -B .\train_body_shape_baseline.py benchmark --output .\models\body_shape_baseline\benchmark_v3
.\.venv\Scripts\python.exe -B .\train_body_shape_baseline.py smoke --benchmark .\models\body_shape_baseline\benchmark_v3\benchmark.json --output .\models\body_shape_baseline\smoke_v2
.\.venv\Scripts\python.exe -B .\train_body_shape_baseline.py train --benchmark .\models\body_shape_baseline\benchmark_v3\benchmark.json --smoke .\models\body_shape_baseline\smoke_v2\smoke.json --output .\models\body_shape_baseline\resnet18_v2
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_body_shape_baseline.py -v
```

Chưa train unknown hoặc hiệu chuẩn ngưỡng từ chối. Softmax không bảo đảm xác suất
dáng cơ thể thật đúng. Baseline này chưa được đưa vào API đang trả 501 và không
thay thế Model 2.1/2.2, FashionNet hoặc logic gợi ý trang phục.
