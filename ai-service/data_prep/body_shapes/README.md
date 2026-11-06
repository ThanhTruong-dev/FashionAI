# Bước 1: dataset riêng để chuẩn bị fine-tuning 5 dáng người

Chỉ quản lý dữ liệu. Chưa train, tự gán nhãn, tải ảnh, render người 3D hoặc gọi YOLO.
Không dùng ảnh giả lập của unit test làm dữ liệu người thật. Chưa có bằng chứng
độ chính xác phân loại 5 dáng người.

## Dữ liệu hiện có khi kiểm tra ngày 21/10/2026

| Nguồn | Thực tế | Có dùng làm nhãn 5 dáng ngay được không? |
|---|---|---|
| `datasets/model_2_2_validation/manifest.json` | `items: []`, 0 ảnh trong dataset | Chưa có ảnh; đây là dataset kiểm chứng đường viền, không phải tập phân loại |
| `models/products.csv` | 105.100 mã sản phẩm riêng biệt, có `type`, `colour`, `pattern`, `split` | Không có nhãn dáng người hoặc hồ sơ đo người |
| `uploads/` | 31 file JPG/PNG, gồm ảnh nguồn, crop, ảnh trắng, kết quả vẽ và mask | Không tính 31 file này là 31 người hay 31 ảnh có nhãn |
| `uploads/` cấp ngoài cùng | `ao.jpg`, `ao1.png`, `body.jpg`, `test.jpg` | Chưa đăng ký nguồn/quyền sử dụng/hồ sơ đo/nhãn |
| `datasets/body_shape_classification/` | Được khởi tạo rỗng trong bước này | 0 nhãn được xác nhận, chưa đủ fine-tuning |

Model 2.1 có keypoint nhưng không có mốc eo và không đo vòng cơ thể.
Model 2.2 có tỷ lệ **đường viền nhìn thấy của người mặc quần áo**, dùng các dải
vai/eo/hông proxy; không phải chu vi hay số đo thật. `body.jpg` vẫn bị từ chối
vì tay làm nhiễu đường viền. `app/services/body_classifier.py` vẫn là TODO.
Không tự đưa ảnh thử hiện có sang dataset hoặc chuyển kết quả Model 2.2 thành nhãn.

## Cấu trúc

```text
datasets/body_shape_classification/       # local, bị Git bỏ qua theo .gitignore hiện có
  manifest.json                         # metadata từng ảnh; không chứa split được tự đoán
  protocol.json                         # bản nháp quy tắc gán nhãn, mặc định draft
  images/real/                          # ảnh thật được phép sử dụng
  images/synthetic_3d/                   # ảnh render, luôn tách domain khỏi ảnh thật
  evidence/                             # hồ sơ đo + phương pháp + thẩm định protocol
  permissions/                          # bằng chứng quyền ảnh/asset và phạm vi sử dụng
  assets/                               # mesh, tham số sinh, cấu hình render
  splits/                               # phiên bản danh sách train/validation/test
  reports/                              # báo cáo inventory; không phải báo cáo độ chính xác
```

Code và mẫu có thể chia sẻ trong `app/data_prep/`, `data_prep/body_shapes/` và
`manage_body_shape_dataset.py`. Không đưa ảnh hoặc số đo cá nhân vào Git.
`init` tạo lại cấu trúc trên máy khác, không ghi đè dữ liệu đã có. Không dùng
dataset Model 2.2 làm `--dataset` của công cụ mới.

## Nhãn có căn cứ

Tên nhãn: `pear`, `apple`, `hourglass`, `rectangle`, `inverted_triangle`.
`unknown` là trạng thái chưa kết luận/từ chối, **không phải lớp dáng thứ sáu**.

`protocol.template.json` đưa ra mô tả định tính để nhóm thống nhất thuật ngữ.
Các `decision_rules` cố ý để `null`. Chưa có ngưỡng định lượng được thẩm định cho
quần thể dự án; không đặt một tỷ lệ tùy ý rồi gọi là nhãn chuẩn.

Trước khi xác nhận nhãn:

1. Chốt phạm vi áp dụng (ví dụ người lớn thuộc quần thể nào); không suy giới,
   tuổi hay chỉ số sức khỏe từ ảnh. Hệ 5 dáng này không mặc nhiên bao phủ mọi người.
2. Viết phương pháp đo độc lập bằng thước/scan người có đồng ý, hoặc từ mesh
   3D không mặc trang phục trong tư thế chuẩn. Nêu đơn vị, mốc giải phẫu, tư thế,
   độ căng thước, số lần đo, cách gộp và ước lượng sai số. Không cần ảnh nhạy cảm.
3. Ghi vòng ngực (`bust_circumference`), eo (`waist_circumference`), hông trên
   (`high_hip_circumference`), hông lớn nhất (`hip_circumference`) và bề rộng vai
   (`shoulder_breadth`). Các đại lượng đều tính cm nhưng **bề rộng vai không phải
   chu vi ngực**. Không so trực tiếp đại lượng khác loại như cùng một phép đo.
4. Cùng người có chuyên môn nhân trắc/may mặc chọn và thẩm định quy tắc định
   lượng không chồng lấn cho đủ 5 lớp. Ghi công thức, ngưỡng, nguồn, đơn vị,
   thứ tự xử lý và vùng bất định do sai số đo trong `protocol.json`.
5. Dùng hồ sơ đo độc lập để thử quy tắc, phân tích trường hợp sát biên, khác
   quần thể hoặc không vào lớp nào. Lưu báo cáo thẩm định, hash và ít nhất hai
   người phê duyệt độc lập. Chỉ sau đó chuyển protocol sang `approved`, đổi version.
6. Hai người gán nhãn độc lập từ hồ sơ đo và protocol đã duyệt; cùng thống nhất
   mới ghi `verified`. Bất đồng/sát biên/thiếu hồ sơ/ngoài phạm vi: `unknown`.
   Người đo không được lấy tỷ lệ YOLO hoặc nhãn model để điền hồ sơ.
7. Đánh giá **từng ảnh** xem có quan sát được hình dạng để học không. Một người
   có nhãn đo đúng vẫn có thể có ảnh không dùng cho supervised learning vì áo
   rộng, tay che, ảnh nghiêng hoặc cắt người. Giữ hồ sơ nhãn, đánh dấu ảnh
   `uncertain`/`unusable`; không ép ảnh này thành mẫu dương.

FFIT là nguồn tham khảo về phân loại dựa trên đo/scan. Bài nghiên cứu cũng nêu
các trường hợp phân loại sai/không vào nhóm và việc điều chỉnh cho nhóm plus size.
Hệ lớp của FFIT không tương đương trực tiếp 5 nhãn ở đây; đặc biệt không tự đổi
mọi lớp còn lại thành `apple`. Đây là **đề xuất protocol của dự án**, chưa phải
bản triển khai thuật toán FFIT đã được xác nhận.
Nguồn gốc: [Sokolowski & Bettencourt, 3DBODY.TECH 2020](https://proc.3dbody.tech/papers/2020/2022sokolowski.pdf).

Trình kiểm tra xác nhận cấu trúc/chứng cứ và sự đồng thuận đã khai báo. Nó không
xác minh sự trung thực của hồ sơ, chuyên môn người đánh giá hay tự chứng nhận
giá trị khoa học của công thức. Vì vậy báo cáo luôn ghi
`training_readiness: not_assessed_data_preparation_only`.

## Đề xuất dữ liệu 3D kết hợp ảnh thật

**Giai đoạn nhỏ, làm thủ công trước:** thử một số identity 3D và khoảng 20–30 ảnh
thật có phép để phát hiện lỗi quy trình. Không coi số ảnh này là đủ train.
Lập bảng phân bố theo **người độc lập**, lớp đã xác nhận, domain và điều kiện ảnh.
Chưa có căn cứ đặt một số ảnh cố định bảo đảm chất lượng model.

- Có thể dựng người bằng MakeHuman/MPFB rồi render trong Blender. MakeHuman
  công bố core assets theo CC0; vẫn ghi nguồn/phiên bản và kiểm tra riêng license
  quần áo, tóc, texture, nền hoặc asset ngoài core.
  Nguồn: [MakeHuman — License](https://static.makehumancommunity.org/about/license.html).
- Sinh tham số hình học đa dạng, **đo mesh sau biến dạng** theo cùng protocol;
  thanh trượt tên “pear” hay một giá trị slider không phải nhãn đúng. Không chọn
  nhãn trước rồi mặc định generator đã tạo đúng dáng đó.
- Lưu mesh gốc, hash, tham số/seed, generator + phiên bản, mốc/cách đo. Lưu camera
  (phối cảnh, tiêu cự, khoảng cách), pose, ánh sáng, quần áo, nền và seed render
  trong `render_settings_path`. Mesh đo phải là mesh tạo ảnh tương ứng.
- `subject_id` là một identity/mesh hình học cụ thể. `family_id` gom các morph,
  seed có quan hệ, bản sao gần nhau và mọi render cùng nguồn identity. Không
  dùng mỗi góc chụp, màu áo hoặc background làm một người mới. Cũng không cần gom
  mọi người MakeHuman chỉ vì chung topology chuẩn; ghi rõ lineage thực tế.
- Tạo các biến thể phù hợp và khó để đánh giá từ chối; ảnh che khuất không tự
  đủ điều kiện supervised. Không dùng màu áo/nền riêng cho từng lớp vì dễ tạo
  tín hiệu giả. Lớp nào cũng phải có đa dạng điều kiện tương đương.
- Ảnh thật: tự chụp người lớn đồng ý sử dụng cho nghiên cứu/huấn luyện, hoặc
  nguồn có quyền tương ứng **và có hồ sơ đo/nhãn đáng tin cậy**. Quyền tải/xem ảnh
  hoặc caption mạng không cung cấp nhãn chuẩn. Dùng mã người, giữ giấy phép riêng.
- Digital twin và ảnh người thật gốc: subject ID có thể riêng theo domain nhưng
  phải cùng `leakage_group_id`. Khóa nhóm trước khi tạo biến thể.
- Đánh giá real và synthetic riêng. Giữ người thật chưa từng dùng để điều chỉnh
  ở validation/test. Tỷ lệ đúng trên render không chứng minh đúng trên ảnh thật.

Chưa cài MakeHuman/Blender, không tự tạo hoặc tải ảnh/mesh trong bước này.

## Bổ sung ảnh và metadata (PowerShell)

Các lệnh từ **thư mục gốc FashionAI**, dùng `.venv` đã có, không cài thêm thư viện:

```powershell
Set-Location .\ai-service
.\.venv\Scripts\python.exe -B .\manage_body_shape_dataset.py init
```

Tự đặt ảnh đã được phép vào `datasets/body_shape_classification/images/real/`.
Chấp nhận JPG/PNG/WEBP tĩnh, tối đa 10 MB/20 triệu pixel; dùng bộ đọc ảnh EXIF sẵn
có của Model 2.1. Không đặt ảnh overlay/mask/kết quả vẽ của YOLO làm ảnh nguồn.

Ví dụ đã đặt `p001_front.jpg`:

```powershell
.\.venv\Scripts\python.exe -B .\manage_body_shape_dataset.py add p001_front --file images/real/p001_front.jpg --domain real --subject r_p001 --group family_p001
```

Ảnh khác của p001 phải dùng cùng `--subject r_p001` (và cùng group).
Giữ ID ổn định; công cụ chỉ đăng ký ảnh, không sao chép/di chuyển file, mặc định
`unknown/pending`. Không tự xác nhận ảnh là người thật chỉ vì khai báo `--domain`.

Mở `datasets/body_shape_classification/manifest.json`, điền:

- `source`: nguồn cụ thể, `rights_status: confirmed`, phạm vi phép dùng;
  `evidence_path` tới hồ sơ trong permissions và `evidence_sha256`.
- `capture`: `view` front/side/back/oblique/unknown; `pose` standing_neutral/other/unknown;
  `full_body` yes/no/unknown; `occlusion` none/partial/severe/unknown;
  `clothing_fit` fitted/loose/unknown.
- `visual_review`: status reviewed, reviewer_id, reviewed_at có múi giờ,
  observability clear/uncertain/unusable và lý do. Điều kiện ảnh supervised ban
  đầu: front + standing_neutral + yes + none + fitted + reviewed/clear.
- `label`: ban đầu để `value: unknown`, `status: pending`. Nếu kết luận không đủ
  căn cứ, dùng status unknown hoặc disputed và viết rationale; value vẫn unknown.
- Sau khi có protocol approved và hồ sơ đo hợp lệ: điền một trong 5 nhãn,
  status verified, protocol_version trùng bản duyệt, evidence_path/hash,
  rationale và ít nhất hai reviewer **khác nhau** thống nhất nhãn.

Mẫu hồ sơ đo: `data_prep/body_shapes/measurement.template.json`. Tạo bản riêng
trong `evidence/`, điền subject_id, kind `measured_person`/`measured_mesh`,
units cm, measured_at, assessor_id, method_document_path/hash và 5 số đo + sai số.
Không bịa số để vượt kiểm tra. Synthetic thêm mesh_sha256 đúng mesh nguồn.
Mỗi reviewer/approval có dạng:

```json
{
  "reviewer_id": "reviewer_a",
  "reviewed_at": "2026-10-21T09:00:00+07:00",
  "decision": "unknown",
  "rationale": "Chưa có hồ sơ đo; đây chỉ là ví dụ cấu trúc"
}
```

Khi verified, decision của từng reviewer phải trùng nhãn có chứng cứ, không để
unknown. Công cụ không có nút “đoán nhãn từ ảnh”. Không sửa fingerprint để che
việc đổi ảnh; nếu cần ảnh nguồn mới, loại record cũ bằng include false và tạo ID mới.

Lấy hash một file đã có để ghi metadata (đường dẫn ví dụ, chưa tạo file này):

```powershell
(Get-FileHash -LiteralPath .\datasets\body_shape_classification\permissions\p001.json -Algorithm SHA256).Hash.ToLowerInvariant()
```

Với ảnh render, dùng `--domain synthetic_3d`, đường dẫn `images/synthetic_3d/...`,
điền thêm generator/version, family_id, mesh_path/hash, parameters_path/hash và
render_settings_path/hash. Các file tham chiếu đều phải nằm trong dataset.

## Kiểm tra và chia tập

```powershell
.\.venv\Scripts\python.exe -B .\manage_body_shape_dataset.py check
.\.venv\Scripts\python.exe -B .\manage_body_shape_dataset.py report --output reports/inventory_v1.json
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_body_shape_dataset.py -v
```

`check` chỉ đọc. Báo ảnh lỗi, metadata/quyền thiếu, hồ sơ sai hash, nhãn chưa đủ
chứng cứ, trùng file/pixel sau xử lý EXIF và nghi trùng dHash <=5. Nghi trùng chỉ
là gợi ý: cần người xem, công cụ không tự nhận diện danh tính hoặc xóa ảnh.
So sánh nghi trùng là từng cặp, phù hợp pilot nhỏ; chưa tối ưu dataset rất lớn.
Các file ảnh chưa đăng ký hoặc include false không được tính như mẫu sử dụng.

Ảnh trùng thật: chọn một record để include false. Nghi trùng cùng người/morph:
sửa ID/group/family cho đúng. Nếu là hai người khác nhau, thêm vào
`near_duplicate_decisions` trong manifest:

```json
{
  "image_ids": ["image_a", "image_b"],
  "decision": "distinct_people",
  "reviewer_id": "reviewer_a",
  "reviewed_at": "2026-10-21T09:00:00+07:00",
  "reason": "Đã đối chiếu hồ sơ nguồn; hai người độc lập",
  "file_sha256": {"image_a": "hash từ fingerprint A", "image_b": "hash từ fingerprint B"}
}
```

Chỉ chia tập khi inventory không có lỗi và có ít nhất **3 nhóm độc lập**:

```powershell
.\.venv\Scripts\python.exe -B .\manage_body_shape_dataset.py split --seed 42 --ratios 0.70 0.15 0.15 --output splits/pilot_v1.json
.\.venv\Scripts\python.exe -B .\manage_body_shape_dataset.py check --splits splits/pilot_v1.json
```

Dataset rỗng hiện tại sẽ bị từ chối chia tập; đó là hành vi đúng. Split là file
danh sách, không tạo ba bản sao ảnh. Tỷ lệ chỉ gần đúng do giữ nguyên nhóm người.
Thuật toán greedy cân bằng số ảnh và domain/lớp đã đủ chứng cứ; không bảo đảm
cân bằng hoàn hảo. Kiểm tra số người và phủ lớp từng tập trong báo cáo.

Union theo subject_id, leakage_group_id, family_id và mesh hash: quan hệ bắc cầu
cũng được gom chung. Group do người dùng khai đúng mới hữu ích; thuật toán không
thể phát hiện chắc chắn hai ID thực ra là cùng một người.

Có thể reserve người ngay khi nhãn pending/unknown, nhưng các ảnh này không vào
`supervised_labels`. Sau mỗi thay đổi metadata/protocol/ảnh, bản split cũ bị báo
stale: hoàn tất review rồi tạo **phiên bản mới**, không ghi đè file cũ. Khi bắt đầu
thử nghiệm sau này phải đóng băng split; không đổi seed để chọn kết quả test đẹp.
Tối thiểu 3 nhóm tổng không có nghĩa đủ dữ liệu cho cả 5 lớp. Mỗi lớp cần người
độc lập ở các tập; thiếu lớp hoặc thiếu real ở val/test sẽ được cảnh báo rõ.

## Trước khi có thể fine-tune

1. Thẩm định và chốt protocol, đặc biệt apple và vùng giao nhau giữa 5 lớp;
   đo lặp để biết biên sai số, ghi unknown cho trường hợp không giải quyết được.
2. Thu pilot có quyền dùng, hồ sơ đo/mesh, hai người review và kiểm tra ảnh;
   thống kê phân bố theo người/domain/lớp, đo mức đồng thuận và điều tra bất đồng.
3. Tiếp tục kiểm chứng Model 2.2 độc lập bằng `manage_body_outline_dataset.py`;
   không đổi nhãn người theo việc Model 2.2 ước lượng thành công/thất bại.
4. Bổ sung đủ identity độc lập cho cả 5 lớp, giữ validation/test người thật và
   mẫu unknown/điều kiện xấu để đánh giá từ chối. Không có con số ảnh bảo đảm sẵn.
5. Đóng băng dữ liệu/quy tắc/split; thống nhất metric theo lớp, confusion matrix,
   lỗi từ chối unknown và kết quả riêng trên real/synthetic. Chỉ sau đánh giá
   chất lượng dữ liệu mới mở nhiệm vụ fine-tuning riêng.

Unit test chỉ chứng minh hành vi công cụ. Không phải bằng chứng nhãn đúng,
đường viền đo chính xác hay model đã đủ tin cậy trên người thật.
