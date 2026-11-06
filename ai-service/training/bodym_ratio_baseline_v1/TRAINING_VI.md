# Baseline hồi quy MobileNetV3-Small từ silhouette BodyM

Lần train này sử dụng nguyên cohort preflight v2, không chạy lại bộ lọc hoặc sửa dataset. Kết quả được lưu riêng tại `ai-service/models/bodym_ratio_baseline/mobilenetv3_small_v1/`; xem `REPORT_VI.md` trong thư mục đó sau khi chạy xong.

## Cấu hình đã khóa trước train

`train_config_v1.json` định nghĩa seed, CPU 4 threads, batch 32, tối đa 30 epoch, head 5 epoch rồi mở `features[8:]`. BatchNorm running statistics giữ cố định. Dataloader, letterbox 256, lật ngang chỉ trên fit và pretrained ImageNet được dùng lại từ preflight.

Loss là Huber trên hai log ratio đã chuẩn hóa bằng fit. Checkpoint chọn theo trung bình **MAE eo/hông và ngực/hông trên validation, ở thang tỷ lệ gốc**. Early stopping ở giai đoạn backbone dùng patience 7, min_delta 0,0001. Mọi cải thiện nghiêm ngặt đều có thể được lưu làm best, dù nhỏ hơn min_delta. Không chạy vòng tìm siêu tham số.

Đầu vào mạng chỉ là ảnh. Số đo là đích, không phải đặc trưng. Không dùng chiều cao, cân nặng hay giới tính làm đầu vào. Không tạo nhãn 5 dáng người.

## Calibration

Role calibration 175 subject giữ nguyên, chia thêm bằng seed cố định trước train: 87 hiệu chỉnh khoảng, 88 kiểm tra độ phủ độc lập với bước hiệu chỉnh. Chỉ sau khi best model đã khóa mới nạp ảnh calibration. Không dùng calibration để đổi model, ngưỡng hoặc alpha. Các khoảng hướng tới độ phủ 90% riêng từng tỷ lệ, không đồng nghĩa 90% đồng thời hai tỷ lệ hoặc cho mọi nhóm người. Mẫu audit 88 nhỏ và có bất định.

## Lệnh PowerShell

Từ thư mục FashionAI:

```powershell
Set-Location "C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service"
.\.venv\Scripts\python.exe -X utf8 -B .\training\bodym_ratio_baseline_v1\test_training.py
```

Lệnh đã dùng để train lần này:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\training\bodym_ratio_baseline_v1\train.py
```

Lệnh từ chối ghi đè thư mục run đã tồn tại. Nếu sau này chủ động chạy lại để kiểm tra khả năng tái lập, cần chỉ định thư mục output **mới** bằng `--output`; thao tác này sẽ train lại và không cần thực hiện để xem kết quả hiện tại.

```powershell
Start-Process ".\models\bodym_ratio_baseline\mobilenetv3_small_v1\REPORT_VI.md"
Start-Process ".\models\bodym_ratio_baseline\mobilenetv3_small_v1\loss_mae.png"
```

`config.json`, `environment.json`, `split_lock.json`, `manifest_locked.jsonl` và `target_scaler.json` trong run là bản khóa cho lần chạy. `best.pt` chứa đầy đủ state_dict, scaler, cấu hình, epoch và validation metrics. Dự đoán trong CSV đã đảo chuẩn hóa và exp về thang tỷ lệ gốc. Bias là dự đoán trừ số đo nguồn; P90 là phân vị 90 của sai số tuyệt đối.

Không dùng testA/testB trong lần chạy này. Không chứng minh sử dụng được trên ảnh RGB mặc quần áo; cần đánh giá ngoài miền silhouette trước khi áp dụng vào FashionAI website. BodyM tiếp tục chỉ dùng trong phạm vi nghiên cứu phi thương mại theo hồ sơ giấy phép hiện có.
