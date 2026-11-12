# BodyM đầy đủ: catalog ảnh + số đo, chưa train

Chỉ tạo mới `data_prep/bodym_full_v1/` và `datasets/bodym_full_v1/`. Không sửa raw,
pilot, model, backend/frontend/API/CSDL; không cài thêm thư viện. Dùng Python standard
library và Pillow sẵn có. Các hàm đọc CSV/checksum và kết quả mapping/audit pilot được tái sử dụng.
Không chạy lại inference/test FashionNet, YOLO, ResNet18 hoặc audit pilot đã đạt.

## Xem kết quả đã tạo

Từ PowerShell:

```powershell
Set-Location C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service
Invoke-Item .\datasets\bodym_full_v1\index.html
Get-Content .\datasets\bodym_full_v1\REPORT_VI.md -Encoding UTF8
Get-Content .\datasets\bodym_full_v1\summary.json -Encoding UTF8
```

Kiểm tra lại phần MỚI nếu cần, không tải lại:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_full_v1\test_rules.py
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_full_v1\verify.py
```

Test rule dùng các bộ số toán học để kiểm tra nhánh code, **không coi là dữ liệu thật
hoặc bằng chứng độ chính xác**. Thử nghiệm trên người thật chỉ là 40 hồ sơ nguồn trong
`rule_trial_40.json`, chưa có nhãn chuẩn để tính Accuracy/F1.

## Cấu trúc kết quả

```text
datasets/bodym_full_v1/
  images/{train,testA,testB}/{mask,mask_left}/<photo_id>.png
  download_plan.json             # inventory đã có, số byte, phần dùng lại pilot
  access_check.json              # HEAD 6 thư mục, không tải lại CSV/mapping
  downloads.jsonl                # biên nhận từng object, URL/ETag/SHA256/hash pixel
  download_complete.json
  subject_manifest.jsonl         # 2.505 hồ sơ, 14 số đo nguyên gốc, flags, trạng thái
  image_manifest.jsonl           # 17.956 object, nối subject/photo/số đo, nguồn, nhãn thử
  image_manifest.csv             # bảng phẳng dễ đọc; JSONL là bản đầy đủ
  source_splits/{train,testA,testB}.json
  quarantined_subjects.jsonl     # cách ly logic, không chuyển/xóa file nguồn
  identity_review_groups.json   # ID nguồn mơ hồ và trùng nội dung xuyên subject
  duplicate_content_groups.jsonl
  review_queue.jsonl             # cờ số đo/ID/biên ảnh, không phải danh sách lỗi chắc chắn
  review_queue.csv
  rule_hypotheses.json           # ngưỡng GIẢ THUYẾT, cấm bulk/auto-approve
  rule_trial_40.json             # chỉ 40 subject train
  index.html
  REPORT_VI.md
  summary.json
  provenance.json
  before_snapshot.json          # checksum file dự án sẵn có
  validation.json               # kiểm tra mới, không lặp audit pilot
  artifact_checksums.json       # checksum các manifest/báo cáo, không thay checksum ảnh
```

Mọi `local_path` ảnh tương đối với `datasets/bodym_full_v1/`. Các `source_files`
tương đối cùng thư mục, trỏ sang CSV gốc trong `body_shape_measurements/bodym_raw/`.
`source_split` luôn giữ chữ hoa/thường train/testA/testB đúng nguồn.
`subject_key = BodyM:<source_split>:<subject_id>` tránh ghi đè ID trùng giữa các tập.

## Phân biệt trạng thái

- `technical_join_status`: ghép được bằng khóa nguồn, không phải xác thực sinh trắc.
- `catalog_partition=quarantine`: ID/nội dung có nguy cơ mơ hồ; source_split vẫn giữ
  nguyên. Không đưa những subject này vào pool xem xét nhãn độc lập theo người.
- `hard_holds`: ID mơ hồ, nội dung trùng xuyên khóa subject, hoặc chênh chiều cao >5 cm;
  chờ xác minh, không tự sửa số đo hoặc xóa dữ liệu.
- `source_review_flags`: dùng lại 194 hồ sơ có cờ từ pilot. 1,5 IQR là đuôi phân bố,
  không phải quy tắc xác định sai số. **Không mặc định loại mọi hồ sơ có cờ thống kê**.
- `label_review_candidate=true`: chưa có cờ giữ ID/chiều cao; chỉ có thể tiếp tục
  duyệt nhãn. Không có nghĩa nhãn/view/ảnh đã đủ chất lượng train.
- `foreground_touches_edges`: pixel mask chạm khung; chỉ gợi ý cần xem ảnh, không
  suy chắc chắn người bị cắt. Cờ này không tự loại subject.
- `canonical_content_key`: đại diện nhóm pixel giống hệt để tránh đếm lặp sau này,
  **không phải** chuyển số đo của subject khác sang ảnh đại diện. Giữ tất cả ảnh gốc.
- `experimental_label`: kết quả giả thuyết ở mẫu 40; hồ sơ khác để unknown và
  `label_status=not_evaluated_not_approved`, không coi unknown đó là nhãn được đo đúng.
- `approved_label=null`, `eligible_for_training=false` ở tất cả dòng.

Không quét gần trùng hoặc xác minh danh tính qua ngoại hình. Không có trùng pixel
xuyên tập không có nghĩa chắc chắn mọi người giữa các tập đều độc lập.
Ảnh silhouette không cho biết chắc trang phục hoặc số đo cơ thể chỉ qua mắt nhìn.

## Quy tắc thử nghiệm v0.1

`C=chest`, `W=waist`, `H=hip` là **chu vi cùng đơn vị cm**, cùng hồ sơ mesh;
`d=abs(C-H)/max(C,H)`, `t=W/min(C,H)`. Vai là bề ngang, không tham gia gán nhãn.
Ngưỡng giữ từ protocol pilot; **không phải chuẩn khoa học hoặc nhãn BodyM**.

| Giả thuyết | Điều kiện ứng viên |
|---|---|
| hourglass | `d <= 0.05` và `t <= 0.75` |
| pear | `H/C >= 1.08` và `W/H <= 0.85` |
| apple | `W/max(C,H) >= 0.95` |
| rectangle | `d <= 0.05` và `0.80 <= t <= 0.90` |
| inverted_triangle | `C/H >= 1.08` và `W/C <= 0.85` |
| unknown | Thiếu/không hợp lệ, quần thể chưa có protocol, cờ giữ chưa giải quyết, không khớp, khớp nhiều luật hoặc sát ranh |

Khoảng cách <=0.02 tới ranh của điều kiện trong **luật đang khớp** trả unknown.
Không để ranh của luật không liên quan chặn mọi ứng viên. Đây là làm rõ cách thực
thi giả thuyết, không phải hiệu chỉnh ngưỡng theo kết quả test. Chỉ thử trên train;
không thay ngưỡng để có đủ 5 lớp. Mẫu gồm 20 người pilot (10 female, 10 male) và 20
female train bổ sung chọn xác định; cờ thống kê không phải điều kiện tự loại.
Male trả unknown vì protocol thời trang nữ chưa được kiểm chứng cho quần thể này.

Các quy tắc tính ứng viên từ **số đo**, tách với cổng kiểm duyệt ảnh. Hướng ảnh vẫn
unknown, không dùng số đo để bịa view; ứng viên không thành nhãn train khi view hay
protocol chưa xác nhận. Chest có tương đương bust không vẫn chưa rõ. Inverted_triangle
ở đây chỉ là proxy ngực trội; không chứng minh vai rộng khi không có bề ngang hông
tương thích. Apple không phải chẩn đoán béo phì/BMI hoặc có số đo bụng đã xác nhận.

Không ngoại suy phân bố 40 hồ sơ ra 2.505; không lặp chọn ngưỡng trên testA/testB.
Quy trình duyệt nhãn nên có chuyên gia về phép đo/trang phục, hai người đánh giá độc
lập, ghi bất đồng và unknown. Chưa có quy trình tự động chấp nhận hàng loạt trong tool.

## Lệnh đã thực hiện (không cần chạy lại)

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_full_v1\download.py prepare
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_full_v1\download.py access
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_full_v1\download.py download --workers 24
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_full_v1\catalog.py
.\.venv\Scripts\python.exe -X utf8 -B .\data_prep\bodym_full_v1\verify.py
```

prepare/catalog từ chối ghi đè output đã có; download chỉ chạy khi chưa có biên bản
hoàn tất, có thể tiếp tục phần thiếu dựa trên receipts, không tải lại phần xong.
Không chạy lại download hoặc catalog khi đã hoàn thành. Verify lần sau chỉ đọc;
không ghi đè validation/checksums. Phần tải mới có retry tối đa 3 lần/object,
24 kết nối, kiểm tra length/PNG/decode/ETag MD5 khi phù hợp/SHA256. 80 ảnh pilot
được sao chép byte và dùng lại kết quả decode/kiểm tra trước, không inference lại.

## Giấy phép, mục tiêu và giới hạn

Nguồn [AWS BodyM](https://registry.opendata.aws/bodym/), [trang tác giả](https://adversarialbodysim.github.io/).
Sử dụng **nghiên cứu phi thương mại** theo khai báo CC BY-NC 4.0, cần xác minh với nhà
phát hành vì URL license trên nguồn trỏ BY 4.0. Không coi là quyền dùng thương mại
cho dữ liệu/model. [CC BY-NC](https://creativecommons.org/licenses/by-nc/4.0/):
ghi công, đường dẫn giấy phép và thay đổi; các quyền riêng tư/hình ảnh vẫn có thể áp dụng.

Ghi công BodyM / Amazon; Nataniel Ruiz, Miriam Bellver, Timo Bolkart, Ambuj Arora,
Ming C. Lin, Javier Romero, Raja Bala; *Human Body Measurement Estimation with
Adversarial Augmentation*, 3DV 2022. Truy cập 21/10/2026. PNG nguồn không sửa byte;
chỉ thêm catalog, cờ kiểm tra và nhãn thử chưa được chấp nhận.

Catalog hoàn chỉnh về **ảnh + số đo nguồn**, chưa là dataset nhãn 5 dáng đáng tin.
Hướng/phiên chụp chưa được tài liệu chính thức xác nhận. Cần rà ảnh, cờ số đo/ID và
protocol nhãn trước fine-tune. RGB gốc không public; cần kiểm chứng riêng trên ảnh
đời thường sau segmentation. Website chỉ nhận ảnh; số đo phục vụ phát triển/đích
huấn luyện, không được đưa vào đầu vào classifier rồi nói chỉ cần ảnh. Chưa train.
