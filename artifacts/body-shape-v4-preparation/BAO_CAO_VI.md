# Chuẩn bị Body Shape V4 — FashionAI

Ngày kiểm toán: **07/11/2026, Asia/Saigon**. Kết luận: **CHƯA ĐỦ ĐIỀU KIỆN TRAIN**.
Đã chuẩn bị mã và hồ sơ duyệt; chưa huấn luyện, chưa đánh giá model để công bố Accuracy/F1,
chưa phê duyệt thêm nhãn nào. Các tên Apple, Pear, Hourglass, Rectangle và Inverted Triangle
là taxonomy sản phẩm cần thống nhất, không phải chẩn đoán sức khỏe.

## 1. Phạm vi và mức bằng chứng

Toàn bộ file của đợt này nằm trong `artifacts/body-shape-v4-preparation/`.
Chỉ đọc dataset Body Shape, BodyM, mã train cũ và nguồn nghiên cứu công khai.
Không sửa nguồn, checkpoint, frontend/backend, `ai-service/app`, Recommendation V2;
không truy cập SQL Server, không thao tác commit/push/merge/reset hay tiến trình Antigravity.

Đã giải mã và hash **21.208 file ảnh**, gồm 17.956 BodyM, 522 tham chiếu V3 và
2.730 file ở các nhánh classification lịch sử. Không có lỗi giải mã.
Đối chiếu byte SHA256 của toàn bộ ảnh BodyM và 522 tham chiếu với catalog: không lệch.
Đối chiếu 9 CSV BodyM với receipt tải xuống: 9/9 khớp. Không tải lại dataset.

Đây là kiểm toán tính toàn vẹn, mapping, trùng ảnh và trạng thái nhãn; **không phải
duyệt hình thể thủ công toàn bộ ảnh**. Hai ảnh đã xem trực quan chỉ phục vụ xác nhận
khác biệt loại dữ liệu: `BS3_0001.jpg` là ảnh người mặc váy, có phối cảnh và biến thể
Roboflow; một mask BodyM là silhouette nhị phân. Không gán nhãn từ hai quan sát này.

Bằng chứng tái lập:

- `audit-20261107/audit_summary.json`, `image_inventory.jsonl`, `directory_counts.json`.
- `audit-20261107/input_checksums.json`, `decode_errors.json`, `reconciliation_errors.json`.
- `evidence-20261107/evidence_summary.json`: CSV nguồn, chuyển đổi số đo và kiểm kê PNG vật lý.
- `preflight-current-data/preflight.json`: `ready=false`, `training_performed=false`.

## 2. Dataset Body Shape hiện tại và 522 ảnh cách ly

| Nhánh | Số ảnh vật lý/nhóm tham chiếu | Kết luận |
|---|---:|---|
| raw_roboflow | 1.250 ảnh | Nhãn thư mục tham chiếu; có augmentation và Stretch |
| cleaned_v1 | 144 train, 32 valid, 31 test | 207 ảnh kế thừa nguồn; tên cleaned không xác minh số đo |
| enriched_v2/train_original | 201 | Tên original ở đây không chứng minh là ảnh trước Stretch |
| enriched_v2/train | 1.000 | 201 nguồn + 799 augmentation theo summary lịch sử; không phải 1.000 người |
| enriched_v2/valid | 32 | Kế thừa nhánh cũ, chưa đạt chuẩn V4 |
| new_unseen_test_set | 40 | Có quyết định duyệt cũ, chưa chứng minh test độc lập theo người |
| V3 reference_images | 522 | 350 train / 95 validation / 77 test chỉ là candidate split; active đều quarantine |

`raw_roboflow/README.roboflow.txt` xác nhận **Resize to 640x640 (Stretch)**,
flip, exposure, blur và noise. Không có ảnh trước biến đổi hoặc kích thước gốc để
khôi phục tỷ lệ cơ thể. Letterbox ở bước mới không đảo ngược được biến dạng đã xảy ra.

Trong 522 tham chiếu: Apple 101, Pear 105, Hourglass 109, Rectangle 104,
Inverted Triangle 103. Đây là **phân bố nhãn tham chiếu, không phải ground truth**.
Cả 522 thiếu subject ID; catalog ghi geometry bị chặn và 0 ảnh đủ điều kiện train.
Có 473 group_id theo bằng chứng nhóm nguồn; **473 nhóm không đồng nghĩa 473 người**.
39 ảnh có lịch sử review: 29 confirm, 9 sửa nhãn, 1 uncertain. Những quyết định này
được giữ làm lịch sử, không tự nâng cấp thành nhãn V4 đã xác minh.

File `test40_human_verified_labels.json` có metadata 40 mục nhưng 39 quyết định;
tên file không chứng minh cả 40 đều đã được xác nhận. Báo cáo V3 lịch sử từng gọi
các family là “unique_subjects” và nêu 38 test đã xác minh; đợt này không kế thừa
các kết luận đó khi thiếu registry danh tính, hình học gốc và quy trình duyệt độc lập.
`user_reviewed_decisions.json` 109 mục cũng không có đủ bằng chứng về hai reviewer
độc lập hoặc provenance số đo để tự coi là ground truth.

**Xử lý 522 ảnh:** giữ cách ly nguyên trạng. Muốn phục hồi một ảnh phải tìm đúng ảnh
trước Stretch kèm provenance/hash/kích thước, xác nhận người, chất lượng, quyền sử dụng
và thực hiện lại review. Không kéo ngược thành một tỷ lệ phỏng đoán; không suy số đo
từ nhãn hoặc tên ảnh. Nếu không lấy lại được nguồn, dùng để khảo sát lỗi lịch sử,
không dùng train/validation/test V4 đáng tin cậy.

## 3. BodyM: có bằng chứng số đo, chưa có nhãn năm dáng

| Tập nguồn | Hồ sơ | Female | Male | photo_id | PNG vật lý |
|---|---:|---:|---:|---:|---:|
| train | 2.018 | 800 | 1.218 | 6.134 | 12.268 |
| testA | 87 | 41 | 46 | 1.684 | 3.368 |
| testB | 400 | 243 | 157 | 1.160 | 2.320 |
| Tổng | 2.505 | 1.084 | 1.421 | 8.978 | 17.956 |

Có 2.504 subject ID khác nhau. Một ID xuất hiện ở testA và testB:
`TlIG_3sXZLuH7T9nQMivDNnzJn4fFYQy1P0KqC3ldUQ`. Giữ cả hai hồ sơ chờ xác minh;
không tạo danh tính mới bằng cách ghép split vào subject ID.

Mapping ảnh → photo_id → subject → metadata/số đo khớp CSV nguồn, 0 lỗi đối chiếu.
Kiểm kê thực tế khớp manifest 17.956 PNG, không thừa/thiếu. Tất cả 14 cột số đo trong
CSV nguồn có số hữu hạn dương; điều này không chứng minh vị trí đo hoặc số đo đều chính xác.
2.505 dòng CSV chuyển đổi có bốn số đo đích khớp nguồn trong sai số làm tròn 0,005001 cm.

**Thiếu gì và không thiếu gì:**

- Có `shoulder-breadth`, `chest`, `waist`, `hip`, các số đo khác, height, weight,
  gender nguồn và subject/photo mapping. Không thể nói BodyM hoàn toàn thiếu số đo vai.
- `shoulder-breadth` là **bề rộng**, không phải chu vi vai; thiếu chu vi vai nếu
  protocol cần đại lượng đó. Không có cột hip breadth tương ứng để lấy tỷ lệ hai bề rộng trực tiếp.
- Cần xác nhận landmark/định nghĩa của `chest` trước khi coi tương đương **bust**,
  và định nghĩa natural waist/hip. Không có cột high-hip để tái hiện mọi taxonomy FFIT.
- Chưa có nhãn ground truth chính thức cho năm dáng yêu cầu; số đo không tự mang nhãn.
- Có silhouette; không có ảnh RGB mặc quần áo tương ứng đã được xác minh cho V4 trong
  nguồn đã kiểm tra. Không tự tạo cặp RGB–mask hoặc phiên chụp từ tên file.
- `mask` và `mask_left` là tên variant. Tài liệu nói có frontal/lateral, nhưng catalog
  chưa xác minh mapping variant → view hoặc session pairing. Không gán front/side hàng loạt.

Nguồn tác giả mô tả ảnh chụp A-pose, trang phục bó và số đo tính từ mesh đăng ký với
scan 3D. Đó là bằng chứng cho phép khảo sát số đo, không phải nhãn năm dáng. Xem
[trang dự án BodyM](https://adversarialbodysim.github.io/) và
[bài báo gốc](https://arxiv.org/abs/2210.05667).

34 hồ sơ lệch chiều cao metadata–mesh >5 cm, được tính lại từ nguồn. Cộng hai hồ sơ
ID xung đột thành **36 hard holds**, còn 2.469 hồ sơ chỉ là ứng viên duyệt.
Các cờ thống kê hoặc mask chạm biên trong catalog cũ cần xem riêng; không tự xem là sai.
Chưa duyệt hình ảnh và label từng người; `approved_label` trong catalog hiện có bằng 0.
Luật từng được thử trên 40 hồ sơ train là thử nghiệm chưa kiểm chứng; không dùng phân bố
đó suy ra phân bố năm lớp của toàn bộ BodyM, không chạy lại luật trên 2.465 hồ sơ còn lại.

## 4. Ảnh trùng và giới hạn phát hiện danh tính

Hash pixel mới chuẩn hóa EXIF, kích thước và RGB; khác định dạng hash cũ nên không
so trực tiếp chuỗi pixel hash giữa hai schema. Byte SHA256 được dùng đối chiếu catalog.

- Toàn bộ các nhánh có 1.879 nhóm trùng pixel; nhiều nhóm là bản sao lưu giữa các version.
- Riêng BodyM: 15.981 nội dung pixel riêng, 1.298 nhóm trùng, 1.975 bản nội dung dư.
  Không xóa hoặc chọn đại diện nguồn tự động trong đợt này.
- Không thấy nhóm trùng pixel xuyên split bên trong từng nhánh classification đã quét.
  Kết quả này **không loại trừ** cùng người, ảnh lật, crop, thay exposure hoặc buổi chụp khác.
- dHash 64 bit, Hamming ≤2 trên nội dung pixel riêng sinh 2.493.089 cặp ứng viên.
  Mask có nền/đường viền giống nhau khiến bộ lọc này quá rộng. File chung lưu 20.000 cặp đầu
  và báo rõ truncated; không phải danh sách đầy đủ hoặc số cặp trùng thật.
- Quét tách nhánh lịch sử: 1.984 nội dung pixel riêng, **1.450 cặp gần trùng**, lưu đầy đủ
  trong `evidence-20261107/historical_near_duplicate_candidates.jsonl`.
  Đây vẫn là ứng viên để xem thủ công, không tự hợp nhất subject.

V4 cần registry subject toàn cục và nhóm nguồn/buổi chụp đã duyệt. Đối chiếu flip/crop,
pHash hoặc embedding chỉ giúp ưu tiên review; không đủ chứng minh hai ảnh là hai người khác nhau.
Không yêu cầu nhận diện khuôn mặt tự động. Chọn một đại diện mỗi nội dung pixel cho
release; giữ lineage bản sao trong audit, không xóa file nguồn.

## 5. Tiêu chí hình thể và tỷ lệ: protocol đề xuất, chưa phải luật nhãn

Gọi C là chest/bust girth **đã xác nhận định nghĩa**, W là natural waist girth,
H là full hip girth, S là shoulder breadth. Theo dõi `C/H`, `W/H`, `W/C`;
chỉ theo dõi `S/hip_breadth` khi thực sự có hip breadth đo cùng hệ landmark.
Không so S/H với ngưỡng chu vi–chu vi hoặc thay chu vi vai bằng shoulder breadth.
Bề rộng từ silhouette chỉ mô tả projection 2D; không coi là chu vi 3D.

| Dáng | Bằng chứng cần so sánh | Giới hạn |
|---|---|---|
| Apple | Eo ít thắt/ưu thế trung tâm so với C và H, kiểm tra cả nhìn trước và bằng chứng bụng khi có | WHR cao một mình không xác nhận Apple; không suy béo bụng từ BMI |
| Pear | H trội so với C, hình học vai–hông tương thích, vị trí eo rõ | H trội ngực chưa đảm bảo vai hẹp; cần xử lý spoon/bottom-hourglass |
| Hourglass | C và H cân bằng, W nhỏ hơn cả hai, hình học vai–hông phù hợp | Chu vi cân bằng có thể có projection khác nhau |
| Rectangle | C/H tương đối cân bằng, W ít thu hơn so với hai vùng còn lại | Cần phân biệt Apple và ảnh bị quần áo che eo |
| Inverted Triangle | Vai/khối thân trên trội hông, kết hợp C/H và bằng chứng vai | C trội H chỉ là proxy; không đủ chứng minh vai rộng |

Các mốc như C/H trong 0,95–1,05 và W/C, W/H quanh 0,75 có thể là **giả thuyết
pilot để chuyên gia thảo luận**, không phải chuẩn phổ quát và chưa được hiệu chuẩn cho
BodyM. Đợt này không áp chúng để gán nhãn hoặc điền đủ năm lớp. Chưa chốt ngưỡng
Apple/Pear/Rectangle/Inverted Triangle khi thiếu quy ước landmark và dữ liệu đối chiếu.
Nếu sau này thử ngưỡng, phải khóa trước trên train/pilot, dùng vùng không quyết định
và kiểm tra khoảng sai số đo. Thử nhiễu ±1 cm hoặc tỷ lệ ±0,02 chỉ là sensitivity
analysis đề xuất; không coi là sai số thiết bị đã được chứng nhận. Nếu thay đổi nhỏ
làm đổi kết luận, giữ `uncertain`, không ép vào lớp gần nhất.

Nghiên cứu của Parker và cộng sự trên 1.679 scan cho thấy thay cách đặt phép đo có
thể đổi phân loại tới 40%; không nên chuyển công thức giữa dataset khi chưa thống
nhất định nghĩa. Tham khảo [nghiên cứu đánh giá FFIT, DOI 10.1080/00140139.2021.1902572](https://pubmed.ncbi.nlm.nih.gov/33719914/).
Taxonomy FFIT nhiều nhóm không tự tương đương năm tên sản phẩm này; mapping cần
được chuyên gia phê duyệt. Không dùng tiêu chuẩn sức khỏe WHR để tự gán nhãn thời trang.

Thiếu bust/hip/waist đã xác minh thì không thể xác nhận tỷ lệ tương ứng; thiếu vai
thì không thể xác nhận lớp dựa trên vai chỉ bằng chest. Thiếu high-hip thì không tái
lập các phân biệt đòi high-hip. Không nội suy số đo còn thiếu từ height/weight/gender.
BodyM gồm cả male; không mặc định protocol nghiên cứu nữ phù hợp cho 1.421 hồ sơ male.
Phải định nghĩa population/scope trước khi duyệt; ngoài scope trả `out_of_scope`.

## 6. Quy trình V4 độc lập và cấu trúc release

1. Khóa protocol, phạm vi population, landmark, định nghĩa năm lớp, trường hợp
   ambiguous và điều kiện chất lượng. Khóa pilot thuộc train; không xem test để chỉnh luật.
2. Kỹ thuật viên QC xác minh provenance ảnh, subject registry, aspect ratio gốc,
   view front, độ che khuất, phép đo, license và các hard hold. Lưu evidence cụ thể
   theo item và SHA256; xóa cờ trong bảng dẫn xuất phải kèm lý do, không sửa nguồn.
3. Hai reviewer khác nhau duyệt độc lập. Mỗi người xem cùng bằng chứng ảnh/số đo
   đã xác minh, không thấy nhãn thư mục, dự đoán model, kết quả luật hoặc quyết định
   người kia. Nhãn chọn: năm lớp hoặc `uncertain`/`exclude`/`out_of_scope`.
   Không cho reviewer xem các report có nhãn cũ trước khi nộp quyết định.
4. Niêm phong hai export kèm reviewer ID, thời điểm, protocol, hash ảnh, lý do.
   Chỉ hai nhãn đồng thuận, evidence đủ và QC đạt mới được đưa vào approved.
   Theo dõi tỷ lệ đồng thuận/Cohen's kappa trên pilot trước khi mở rộng.
5. Bất đồng giữ pending. Chuyên gia thứ ba có thể phân xử bằng hồ sơ riêng; script
   hiện tại **không tự chấp nhận kết quả phân xử**. Cần quy trình được duyệt và hồ sơ
   cuối có đủ bằng chứng trước khi hỗ trợ nhánh này; không sửa hai lá phiếu để tạo đồng thuận.
6. Gom theo subject/identity_group xuyên mọi session, view và domain; review gần trùng;
   chọn đại diện nội dung trùng trong file dẫn xuất. Không chia theo filename/family rồi
   gọi là person-independent. Mọi cross-dataset identity đã biết cần chung identity_group.
7. Giữ BodyM testA/testB làm test. Chỉ tách validation từ BodyM train theo subject;
   dữ liệu khác tách 70/15/15 theo subject và stratify label/domain. Chỉ augmentation
   online ở train sau split. Manifest release bất biến có hash input, seed và policy.
8. Khóa tập ảnh người thật độc lập và protocol đánh giá trước khi train. Không dùng
   ảnh từng xem để chọn checkpoint làm test mới. Test chỉ đánh giá sau khi chọn xong
   checkpoint bằng validation subject Macro-F1.

Đã sinh **18.478 image candidates chưa duyệt**, 3.027 đơn vị review (2.505 hồ sơ
BodyM + 522 tham chiếu) và hai template độc lập trong `review-pack-v4/`.
Không gọi chúng là 3.027 người khác nhau hoặc một dataset đã gán nhãn.

Manifest V4 giữ: item_id, dataset, source_split, subject_id, identity_group nếu cần,
image_path, file/pixel SHA256, domain, view, label/status, reviews, protocol_version,
hard_holds và từng trạng thái QC/evidence. Review gắn đúng SHA256 ảnh; không nhận
nhãn chỉ vì `experimental_label`, tên thư mục hoặc label trước đó.

Hai track cần tách mục tiêu:

- **V4-Silhouette**: baseline trên mask front được duyệt; không công bố năng lực RGB từ điểm này.
- **V4-Real-Clothed**: ảnh người mặc quần áo có nguồn/quyền dùng, subject và nhãn độc lập.
  Đây là dữ liệu cần thêm để quyết định chất lượng sản phẩm. Không gộp hai domain
  vào một chỉ số che lấp thiếu hụt. Script train mặc định chọn một domain qua policy.

## 7. Điều kiện bắt đầu train và khoảng trống cụ thể

| Điều kiện | Hiện trạng | Việc còn thiếu |
|---|---|---|
| Năm lớp được xác minh độc lập | 0 nhãn V4 approved | Hai reviewer, protocol và evidence |
| Geometry 522 ảnh | 522 bị Stretch, thiếu nguồn gốc | Ảnh trước Stretch hoặc loại khỏi release |
| Danh tính 522 ảnh | 522 thiếu subject ID | Registry danh tính có provenance |
| BodyM mapping | Khớp nguồn | Xử lý ID testA/testB; kiểm tra view/session |
| BodyM số đo | Có 14 cột dương hữu hạn | Định nghĩa chest/bust/waist/hip, vai và high-hip tùy protocol |
| Hard holds | 36 hồ sơ | Xác minh 34 lệch chiều cao và 2 hồ sơ ID |
| Duyệt gần trùng | Mới sinh ứng viên | Người xem, registry và quyết định từng nhóm |
| Test RGB người thật | 0 ảnh đạt contract V4 trong phạm vi này | Thu thập có đồng ý, số đo/nhãn và subject độc lập |
| Quyền sử dụng | BodyM ghi noncommercial; nguồn Roboflow cần provenance | Xác nhận quyền phù hợp mục đích FashionAI |
| Cỡ mẫu từng lớp | Chưa biết phân bố nhãn thật | Đếm lại theo người sau review; không tạo đủ lớp bằng luật |
| Môi trường GPU | Chưa kiểm thử | Kaggle CUDA + torch/torchvision tương thích |

`policy.template.json` đề xuất tối thiểu **50 train, 20 validation, 20 test subject
mỗi lớp mỗi domain được chọn** (450 subject nếu đủ năm lớp). Đây là mục tiêu pilot
của dự án, không phải bảo đảm thống kê. 100 subject test cho năm lớp chỉ cho ước lượng
thô; cần learning curve và kế hoạch cỡ mẫu theo sai số chấp nhận. Số ảnh augmentation
không bù số người. Policy ở trạng thái draft, không tự phê duyệt khi đủ số lượng.

Còn cần mục tiêu Accuracy/Macro-F1/recall và tiêu chí chấp nhận domain gap do người
phụ trách chốt **trước test**; đợt này không bịa một SLA. Nếu thiếu lớp sau review,
tiếp tục thu thập hoặc giữ bài toán nghiên cứu chưa đủ dữ liệu, không giảm số lớp ngầm.

AWS registry ghi tên license noncommercial nhưng URL legalcode đi đến đường dẫn `by/4.0`;
cần làm rõ mâu thuẫn này với chủ sở hữu trước sử dụng thương mại hoặc phát hành lại.
Xem [metadata BodyM chính thức](https://raw.githubusercontent.com/awslabs/open-data-registry/main/datasets/bodym.yaml).
Không upload dữ liệu trong đợt này. Quyền truy cập công khai không tự chứng minh quyền
train thương mại hay quyền phát hành ảnh người lên Kaggle công khai.

## 8. ResNet18, đánh giá và chênh lệch domain

`train_kaggle.py` có preflight mặc định; chỉ nhánh `--train` mới nhập torch và chạy.
Yêu cầu CUDA, local ImageNet weights, output mới, hai review hợp lệ và minimum đã
duyệt. Letterbox 224 giữ tỷ lệ, EXIF/RGB thống nhất, normalize ImageNet. Flip và jitter
nhẹ chỉ ở train; không stretch/crop thân người. Loss cân theo số ảnh của subject để
người nhiều capture không lấn át. AdamW, lr 1e-4, weight decay 1e-4, tối đa 30 epoch,
early stopping 7 epoch theo validation **subject Macro-F1** là cấu hình baseline đề xuất.
Không dùng test để chọn checkpoint. Cấu trúc ResNet18 dựa trên
[torchvision chính thức](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.resnet18.html).

Mỗi checkpoint cải thiện có tên epoch mới; output tồn tại bị từ chối. Lưu class order,
seed, versions, policy/manifest/weights hash, danh sách subject và hash development.
Seed/deterministic settings giúp tái lập nhưng không cam kết bitwise giữa GPU/version.

`evaluate.py` tính Accuracy, Macro-F1 cố định đủ năm lớp, precision/recall/F1/support,
confusion matrix CSV/PNG, metric theo ảnh và theo subject (trung bình probability),
95% CI bootstrap theo cụm subject cho metric ảnh. Báo missing classes, subgroup
source split/clothing/capture khi có metadata; không biến lớp thiếu thành bằng chứng
đã đạt chất lượng. Bootstrap trên test nhỏ có thể không ổn định và không khắc phục bias nhãn.
Chặn subject/hash trùng development trong checkpoint. Softmax không phải xác suất đúng đã hiệu chuẩn.

Các rủi ro chuyển từ mask sang RGB là giả thuyết kỹ thuật cần kiểm nghiệm:

- Mask bỏ màu, texture và nền; RGB dễ học trang phục/nền thay vì cấu trúc thân.
- A-pose bó sát khác váy, áo khoác, đồ rộng, tay che eo, crop hoặc tư thế xoay.
- Silhouette có lỗi segmentation/tóc/viền ảnh; shape thật không hoàn toàn quan sát qua quần áo.
- Phối cảnh, lens, khoảng cách chụp, góc máy và preprocessing có thể đổi bề rộng tương đối.
- Thành phần population, giới, kích thước và điều kiện chụp khác người dùng FashionAI.
- Mask testB đa dạng điều kiện chụp vẫn là mask; điểm testB không thay thế benchmark RGB.

Cần test người thật có consent, giữ whole body, xác nhận view, giữ subject độc lập;
chia nhóm đồ bó/đồ thường/đồ rộng và điều kiện chụp. Có thể khảo sát pipeline RGB → mask
hoặc fine-tune RGB trong nghiên cứu sau, nhưng phải dùng đúng preprocessing và đánh giá
toàn pipeline; điểm mask không được báo thành Accuracy trên ảnh người thật.
Không có Accuracy/Macro-F1 thực nghiệm mới trong báo cáo vì chưa train/infer model.

## 9. Kiểm chứng đã làm và giới hạn

Đã chạy audit vật lý, đối chiếu nguồn, sinh review pack, **10 kiểm thử đạt** về hợp đồng dữ liệu/split/metric
và preflight dữ liệu hiện có. Preflight bị chặn như thiết kế: thiếu nhãn/review/QC/split,
policy chưa duyệt và thiếu coverage. Con số lỗi là số vi phạm contract, **không phải
số hồ sơ sai**. Không chạy training để “thử xem được không”.

Máy hiện có Pillow/numpy/sklearn nhưng không có torch/torchvision; mã GPU đã được
kiểm tra cú pháp và contract thuần Python, chưa smoke-test forward/backward trên Kaggle.
Đây là phần kiểm chứng môi trường còn lại sau khi có dữ liệu đạt gate. Không cài torch,
không tải weights và không đụng model hiện hành trong phiên này.

Ưu tiên tiếp theo là chốt protocol/định nghĩa số đo và phân công hai reviewer, giải quyết
BodyM view/ID/hard holds, lấy nguồn ảnh chưa Stretch hoặc loại chúng, rồi thu thập test
RGB độc lập. **Chưa nên bắt đầu huấn luyện lại ResNet18 bằng dữ liệu hiện tại.**
