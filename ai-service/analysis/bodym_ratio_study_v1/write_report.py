"""Write a Vietnamese research report from completed train-only descriptive EDA."""
from html import escape
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE/'results'


def read(name):
    return json.loads((OUT/name).read_text(encoding='utf-8'))


def main():
    stats, summary = read('ratio_statistics.json'), read('summary.json')
    table = []
    names = {'waist_hip':'W/H — vòng eo/vòng hông', 'chest_hip':'C/H — vòng ngực/vòng hông',
             'waist_chest':'W/C — vòng eo/vòng ngực', 'hip_chest':'H/C — vòng hông/vòng ngực',
             'chest_hip_relative_difference':'d = abs(C−H)/max(C,H)',
             'waist_min_chest_hip':'t = W/min(C,H)', 'waist_max_chest_hip':'W/max(C,H)',
             'shoulder_breadth_mesh_height':'S/height_mesh — vai/chiều cao mesh (phụ)'}
    for metric, label in names.items():
        cells = [f"{stats[cohort]['metrics'][metric]['median']:.4f} ({stats[cohort]['metrics'][metric]['p05']:.4f}–{stats[cohort]['metrics'][metric]['p95']:.4f})"
                 for cohort in ('all','female','male')]
        table.append('| '+label+' | '+' | '.join(cells)+' |')
    ratio_table = '\n'.join(table)
    selected = [json.loads(line) for line in (OUT/'one_image_proposals.jsonl').open(encoding='utf-8')]
    eligible_keys = {r['subject_key'] for r in selected if r['candidate']}
    split = read('subject_split_proposal.json')
    after = {name:len(set(keys)&eligible_keys) for name, keys in split['roles'].items()}
    tmin = stats['all']['metrics']['waist_min_chest_hip']['min']
    report = f'''# FashionAI — phân tích BodyM trước thử nghiệm dự đoán tỷ lệ

Kết luận: **đề xuất học tỷ lệ liên tục trước, chưa huấn luyện hoặc công bố phân loại 5 dáng**.
Nhãn số liên tục từ BodyM đã có; nhãn 5 dáng được duyệt chưa có. Cần giải quyết ảnh/view
và định nghĩa đích trước một lần train thử hồi quy; quy trình 5 nhãn còn cần thẩm định riêng.

## 1. Phạm vi và bằng chứng

- Nguồn đọc: [subject manifest](../../../datasets/bodym_full_v1/subject_manifest.jsonl),
  [image manifest](../../../datasets/bodym_full_v1/image_manifest.jsonl),
  [40 kết quả luật đã có](../../../datasets/bodym_full_v1/rule_trial_40.json),
  [luật hiện tại](../../../data_prep/bodym_full_v1/rules.py).
- Phân tích 2.005/2.018 hồ sơ **source train**, mỗi người một trọng số: 793 female,
  1.212 male theo metadata. 13 hồ sơ có cờ chênh chiều cao tạm giữ để rà soát,
  không sửa/xóa và không kết luận số đo chắc chắn sai.
- 118 hồ sơ có cờ thống kê vẫn được giữ trong phân tích. Không loại phần đuôi phân bố bằng IQR.
- Không phân tích tỷ lệ hoặc mở ảnh testA/testB; không chọn ngưỡng bằng hai tập đó.
  Không áp dụng luật để gán nhãn toàn bộ train, không tải weights, không chạy model hoặc train.
- Chỉ ghi thêm thư mục báo cáo `analysis/bodym_ratio_study_v1/`; kiểm tra 51 file đầu
  vào/code/trọng số đã có không thay đổi, xem integrity.json. PNG dataset chỉ mở đọc.

## 2. Vì sao 28/40 là unknown?

Đây là trạng thái của **bộ luật lấy số đo nguồn**, chưa phải sai số dự đoán của model ảnh.
Đọc lại kết quả đã có, không chạy lại hoặc thay ngưỡng:

| Nguyên nhân trong JSON | Số hồ sơ | Diễn giải |
|---|---:|---|
| population_protocol_not_validated | 10 | 10 male trong mẫu; luật hiện chỉ có giả thuyết cho female. Không phải thiếu ảnh. |
| near_hypothesis_boundary | 11 | Khớp luật ban đầu nhưng cách một ranh điều kiện <=0,02. |
| no_rule_match | 7 | Các vùng điều kiện không phủ hết quan hệ số đo. |
| Tổng unknown | 28 | Trong 30 female có 18 unknown; mẫu không đại diện toàn BodyM. |

12 hồ sơ còn lại là 8 pear, 4 rectangle, đều chỉ là ứng viên chưa duyệt.
Một hồ sơ có thể sát nhiều ranh; số ô sát ranh không được cộng thành số người.

Biên 0,02 có tác động lớn. Sau khi áp dụng margin, vùng nhận thực tế là:

| Luật hiện có | Vùng nhận sau margin (bỏ qua sai số số thực rất nhỏ) |
|---|---|
| hourglass | d < 0,03 và t < 0,73 |
| rectangle | d < 0,03 và 0,82 < t < 0,88 |
| pear | H/C > 1,10 và W/H < 0,83 |
| inverted_triangle | C/H > 1,10 và W/C < 0,83 |
| apple | W/max(C,H) > 0,97 |

Các khoảng trống và vùng sát ranh là có chủ đích trong giả thuyết v0.1, chưa phải
ngưỡng có cơ sở định lượng về sai số đo. **Min t trong 2.005 hồ sơ là {tmin:.6f},
lớn hơn cả điều kiện ban đầu 0,75**. Vì vậy điều kiện hourglass hiện không thể thỏa
trong phần train đang phân tích. Không suy ra người thật không có dáng đồng hồ cát;
cần xem lại phạm vi quần thể, định nghĩa chest/waist/hip và sự phù hợp của protocol.
Không tự nới ngưỡng, sửa số đo hoặc điều chỉnh để đủ số lượng 5 lớp.

Trong female train, C/H ở P95 là {stats['female']['metrics']['chest_hip']['p95']:.4f};
W/max(C,H) ở P95 là {stats['female']['metrics']['waist_max_chest_hip']['p95']:.4f}.
Hai ngưỡng nhận >1,10 và >0,97 nằm xa phần lớn phân bố này; mẫu nhỏ không có
inverted_triangle/apple không đáng ngạc nhiên. Đây là mô tả tỷ lệ, không phải gán
nhãn hàng loạt hoặc đếm các dáng thật.

## 3. Các trường số đo: đã xác nhận và chưa xác nhận

[AWS BodyM](https://registry.opendata.aws/bodym/) khai báo 14 số đo dùng cm.
CSV gốc giữ đủ độ chính xác; bảng xuất cũ có làm tròn, phân tích này dùng số gốc từ manifest.

| Nhóm | Trường gốc | Đơn vị và cách hiểu |
|---|---|---|
| Chu vi | ankle, bicep, calf, chest, forearm, hip, thigh, waist, wrist | cm; độ dài vòng quanh vùng tương ứng |
| Độ dài | arm-length, height, leg-length, shoulder-to-crotch | cm; height trong measurements là head-to-heel từ mesh |
| Bề ngang | shoulder-breadth | cm; được nguồn gọi breadth, không phải vòng vai |
| Metadata | height_cm, weight_kg, gender | cm, kg, phân loại metadata; height_cm tách riêng height của mesh |
| Tỷ lệ dẫn xuất | W/H, C/H, W/C, d, t… | Không đơn vị; 0,80 tương ứng tỷ lệ 80%, không phải 0,80 cm |

Theo [bài báo gốc, mục 3.2 và 4](https://adversarialbodysim.github.io/files/paper.pdf),
các số đo được tính qua các đường trên mesh đăng ký từ bản quét người thật. Không
đồng nhất với phép đo thước dây chính xác tuyệt đối. Mốc đo chest/bust, đường waist,
hip và hai đầu shoulder-breadth chưa được xác nhận đủ chi tiết cho protocol thời trang
của dự án; không tự gọi shoulder-breadth là độ rộng xương vai thẳng đo từ pixel.

**Không lấy S/chu vi hông để kết luận vai rộng hơn hông.** Dù phép chia cm/cm cho ra
số không đơn vị, nó so hai loại kích thước khác nhau. BodyM thiếu bề ngang hông
tương thích để tạo nhãn vai/hông như một phép đo bề ngang. S/height_mesh chỉ là một
đặc trưng phụ về tỷ lệ độ dài, không thay thế S/hip_width hoặc dùng trong luật 5 dáng.
Không đổi vòng hông thành bề ngang bằng H/pi hay H/2 vì tiết diện không được biết là hình tròn.

## 4. Phân bố train — mỗi subject một dòng

Ô dữ liệu: **trung vị (P5–P95)**. Chưa lọc theo một nhãn dáng nào; không suy P5/P95
thành ranh phân loại. P5–P95 là mô tả quần thể, không phải khoảng tin cậy dự đoán cho một người.

| Tỷ lệ | Toàn bộ n=2.005 | Female n=793 | Male n=1.212 |
|---|---|---|---|
{ratio_table}

Xem [toàn bộ min/max, các phân vị, mean/std](ratio_statistics.csv) và
[dữ liệu thống kê JSON](ratio_statistics.json). Phân bố nhóm khác nhau, nên đánh giá
sai số riêng từng nhóm; không dùng gender metadata làm đầu vào bắt buộc cho website.

![Phân bố tỷ lệ train](ratio_distributions.png)

![Hai đích tỷ lệ liên tục](two_ratio_targets.png)

## 5. Từ một ảnh chính diện có thể học gì?

| Thông tin | Khả năng quan sát / hướng dùng |
|---|---|
| Bề rộng đường viền eo/hông, ngực/hông hoặc vai/hông trong ảnh | Có thể đo tương đối nếu xác định đúng dải giải phẫu, đủ toàn thân, chính diện, tay tách thân và trang phục phù hợp. Đây là đường viền nhìn thấy. BodyM chưa có nhãn landmark/hip_width cho các đích này. |
| W/H và C/H từ số đo chu vi | Có nhãn liên tục nguồn thật, phù hợp làm hai đích hồi quy nghiên cứu; ảnh chỉ hỗ trợ ước lượng thống kê kèm bất định. Không phải chu vi được nhìn thấy trực tiếp. |
| W/C, H/C, d, t, W/max(C,H) | Suy ra nhất quán từ hai đích trên; không cần train 7 head độc lập. |
| S/height_mesh, arm-length/height, leg-length/height | Có thể là đích phụ sau xác nhận mốc và tư thế; chịu co ngắn phối cảnh. Chưa cần đưa vào baseline đầu. |
| Chu vi thật, độ sâu ngực/bụng/mông, cân nặng hoặc cm tuyệt đối | Không xác định duy nhất từ một silhouette chính diện không có chuẩn kích thước/ảnh nghiêng. Không hứa đo thật cho người dùng. |
| Inverted triangle theo vai rộng; apple theo bụng nhô | Thiếu bề ngang hông/định nghĩa bụng tương thích; không được khẳng định chỉ từ C/H hay W/H. |

Hai tiết diện có cùng bề ngang nhìn chính diện nhưng độ sâu khác nhau có thể có
chu vi khác nhau. Chuẩn hóa tỷ lệ bỏ mơ hồ về scale, nhưng không loại bỏ mơ hồ chiều
sâu. CNN có thể học tương quan trong dữ liệu; điều đó không tạo ra thông tin không
có trong ảnh. Chính bài báo BodyM so sánh một/hai view và metadata; kết quả công bố
không phải kết quả model FashionAI. Không dùng một tỷ lệ pixel làm nhãn chu vi thật.

## 6. Chất lượng ảnh và chọn một ảnh mỗi subject

Tái sử dụng flags/hash của full catalog; phân tích cấu trúc mới chỉ mở **6.098 object
train/mask** của 2.005 subject. `mask_left` chỉ được đọc metadata cờ đã có, không suy
đó là camera trái hay ảnh nghiêng được xác nhận. Trong các ảnh train đủ điều kiện có
109 object mask và 1.573 mask_left mang cờ pixel chạm khung (đếm object, không phải subject).

Kiểm tra hình học mới trên mask: thành phần trắng lớn nhất, phần trắng rời và khoảng
cách thành phần chính đến khung. Các mốc 1% mép/2% vùng rời chỉ là bộ lọc kỹ thuật
tạm thời để xếp hàng rà soát, chưa phải tiêu chuẩn khoa học hoặc quy tắc xác định ảnh sai.

- 162 object có thành phần chính cách khung <1%; 16 object có >2% foreground rời
  thành phần chính. Có giao nhau; tổng 175 object mang ít nhất một cờ mới.
- 5.923 object vượt bộ lọc cấu trúc; 1.981 subject có ít nhất một ảnh ứng viên,
  gồm 773 female và 1.208 male. 24 subject chưa có ảnh vượt bộ lọc.
- **0 ảnh được xác nhận chính diện chính thức / 0 ảnh được phê duyệt train** trong
  phân tích này. Không lấy con số 1.981 làm số ảnh đã được chuyên gia duyệt.
- Chọn một ứng viên bằng chất lượng ảnh, không dùng số đo, nhãn thử hoặc độ hợp dự đoán:
  vùng chính liền, đủ lề, ít mảng rời; tie-break theo key. Không sửa/crop ảnh nguồn.
  [one_image_proposals.jsonl](one_image_proposals.jsonl) chỉ chứa đề xuất chưa duyệt.
- Đã xem 24 ảnh ở ba sheet dưới: 16 ứng viên có hình giống chính diện; 8 cờ minh họa
  cho đầu/chân/tay sát hoặc bị cắt khung. Chưa xác minh toàn bộ quần thể bằng mắt.
- Xem thêm hai ảnh nguồn có [đoạn chân bị mất trong mask](../../../datasets/bodym_full_v1/images/train/mask/13582870f6250dfe26802ed4200c8d49.png)
  và [vùng tay bị đứt](../../../datasets/bodym_full_v1/images/train/mask/2bdf0d2809368c3baa494c98f1fec717.png),
  cho thấy đọc PNG thành công không đủ đảm bảo segmentation đúng.

![8 ứng viên female](visual_audit_1.jpg)
![8 ứng viên male](visual_audit_2.jpg)
![8 ảnh mang cờ](visual_audit_3.jpg)

Trước duyệt cần hai người rà view/độ xoay, đủ đầu–chân, nghiêng thân, tay che eo,
mất đoạn cơ thể, quần áo rộng và vùng thân bị gộp. Từ silhouette không thể chắc loại
quần áo; mask nhìn chính diện cũng có thể không phân biệt được trước/sau. Có thể
ghi `view_observed=front_like` kèm bằng chứng/người rà, tách với `official_view=unknown`;
không tự nâng một quan sát thành thông tin camera chính thức hoặc nhãn dáng chuẩn.

## 7. Model nhỏ đề xuất — chưa khởi tạo hoặc tải weights

Đề xuất **MobileNetV3-Small pretrained ImageNet-1K**. Bản classification công bố khoảng
2,54 triệu tham số, weights 9,8 MB; số tham số sau thay head sẽ khác. Xem
[Torchvision chính thức](https://docs.pytorch.org/vision/stable/models/generated/torchvision.models.mobilenet_v3_small.html).
Pretrained ImageNet hỗ trợ khởi tạo, chưa chứng minh tốt với silhouette hoặc BodyM.

```text
Silhouette đã duyệt (chỉ ảnh)
→ resize giữ tỷ lệ + padding, đề xuất 256×256, không crop mất toàn thân
→ lặp grayscale thành 3 kênh, chuẩn hóa theo weights
→ MobileNetV3-Small features → global pooling
→ Linear 128 → activation → dropout nhẹ → Linear 2
→ z1 = log(W/H), z2 = log(C/H)
```

Không dùng transform center-crop mặc định của weights cho ảnh toàn thân: cần pipeline
giữ toàn bộ ảnh. Padding cùng nền đen; không stretch, xoay/warp hoặc co giãn ngang
làm đổi dáng. Augmentation chỉ ở fit, nhẹ và không đổi đích; view/ảnh không đạt trả
không đủ điều kiện. Không dùng số đo, height, weight, gender hay nhãn làm input.

Hai target log-ratio dùng loss Huber sau chuẩn hóa target bằng **fit subset**;
giải chuẩn và exp để nhận tỷ lệ dương. Đây là thiết kế đề xuất, chưa có tham số được
fit, chưa có dự đoán hoặc điểm số. Với `a=W/H`, `b=C/H`, suy ra:

```text
W/C = a/b; H/C = 1/b; d = abs(b−1)/max(b,1)
t = a/min(b,1); W/max(C,H) = a/max(b,1)
```

Cách này tránh mâu thuẫn giữa nhiều head cùng dự đoán các tỷ lệ phụ thuộc nhau.
Đích ưu tiên là tỷ lệ chu vi theo protocol mesh BodyM, chưa gọi là số đo chuẩn thời trang.
Hồi quy có thể học từ cả hai nhóm metadata; protocol 5 nhãn hiện chưa được xác nhận
cho male. Không giải quyết phạm vi áp dụng bằng cách tự đoán gender từ ảnh.

## 8. Chia theo người và đánh giá

Đã tạo [kế hoạch chia subject](subject_split_proposal.json) chỉ trên 2.005 subject train:
**fit 1.604 / validation 200 / calibration 201**, tỷ lệ khoảng 80/10/10,
phân tầng bằng metadata gender, không dùng nhãn dáng hoặc kết quả model.
Kiểm tra không trùng subject_id giữa ba nhóm. Mọi photo_id/variant/augmentation của
một người đi theo cùng nhóm. Đây là kế hoạch, chưa phải dataset train đã duyệt.

Nếu giữ những vai trò đó và chỉ xét bộ lọc ảnh tạm: fit {after['fit']} / validation {after['validation']} /
calibration {after['calibration']}. Không chuyển người giữa nhóm để cải thiện điểm.
Sau rà soát ảnh phải đóng băng manifest được duyệt; không cho metadata target lọt
vào đầu vào. Thống kê khám phá báo cáo này dùng toàn source train theo yêu cầu;
normalization, scalers và chọn model của lần train thật chỉ được fit trên fit subset.

| Đánh giá đề xuất | Cách dùng |
|---|---|
| MAE từng tỷ lệ ở đơn vị tỷ lệ gốc | Sai lệch tuyệt đối, không gọi là Accuracy. |
| RMSE, bias có dấu, median/P90/P95 absolute error | Kiểm tra lỗi lớn, xu hướng lệch và đuôi sai số. |
| Relative error % | Báo riêng nếu dùng; không nhầm lỗi 0,03 với 3% tương đối. |
| Group metrics | Theo female/male, khoảng tỷ lệ, chất lượng ảnh; metadata chỉ để audit. |
| Subject bootstrap interval | Mỗi người một trọng số, tránh người nhiều ảnh chi phối. |
| Mốc so sánh | Dự đoán trung vị target fit; có thể đề xuất baseline hình học đơn giản. Chưa fit baseline nào ở bước này. |
| Repeatability | Sau này thử ảnh khác đã duyệt của cùng người, báo độ dao động; vẫn không cho người đó qua fold khác. |

Chọn checkpoint/early stopping theo validation regression error, không theo số lớp
được tạo. Chốt model rồi mới dùng calibration tách riêng để ước lượng khoảng dự đoán
đồng thời cho hai tỷ lệ, ví dụ split-conformal trên residual lớn nhất đã scale.
Không dùng calibration để chọn kiến trúc, loss, ngưỡng dáng hoặc giảm unknown.
Kiểm tra coverage và độ rộng khoảng; không hứa coverage giữ nguyên trên RGB ngoài miền.
Mục tiêu thăm dò như MAE <0,02 chỉ được xem là giả thuyết liên quan margin cũ,
không phải tiêu chuẩn đạt chuẩn khoa học hoặc một kết quả đã đo.

Giữ testA/testB nguyên trạng: sau khi model, biến đổi ảnh, quy tắc và cách báo cáo đã
khóa, mới đánh giá độc lập; không dùng chúng để chọn ngưỡng, early-stop hoặc tối ưu.
Áp dụng cách ly ID mơ hồ theo manifest hiện có. Chưa chạy đánh giá test trong nhiệm vụ này.

## 9. Từ tỷ lệ dự đoán đến 5 dáng + unknown

1. Kiểm tra ảnh và phạm vi áp dụng; không đạt trả cannot_estimate/unknown kèm lý do.
2. Dự đoán hai tỷ lệ và khoảng bất định; không đổi sang cm khi thiếu scale.
3. Suy ra các tỷ lệ phụ theo công thức, giữ sự phụ thuộc giữa chúng.
4. Áp dụng **ngưỡng giả thuyết v0.1 hiện có** để minh họa: hourglass (d<=0,05,t<=0,75),
   pear (H/C>=1,08,W/H<=0,85), apple (W/max>=0,95), rectangle (d<=0,05,0,80<=t<=0,90),
   inverted_triangle (C/H>=1,08,W/C<=0,85); margin 0,02 và nhiều/không khớp trả unknown.
   Chưa triển khai hoặc áp dụng lại các quy tắc này lên toàn train.
5. Chỉ cân nhắc xuất một nhãn nếu **toàn vùng tỷ lệ còn có thể xảy ra** trong khoảng
   bất định dẫn đến cùng nhãn và qua các cổng ảnh/phạm vi/protocol; khoảng chạm ranh
   hoặc bao gồm unknown trả unknown. Không chỉ kiểm tra điểm trung bình dự đoán.
6. Trước sử dụng chính thức cần protocol nhãn được thẩm định trên người có số đo
   và hình tham chiếu hợp lệ; ghi độ đồng thuận/bất đồng và sensitivity với sai số đo.

Inverted_triangle theo vai cần thêm bề ngang hông và mốc vai tương thích; C/H chỉ
là proxy ngực trội. Apple theo bụng cần định nghĩa/đo vùng bụng phù hợp. Có thể xây
taxonomy vận hành theo chu vi, nhưng phải nêu rõ khác với hình dạng bề ngang quan sát.
Không gọi sự phù hợp với luật do dự án tự đặt là độ chính xác nhãn dáng thật.
Unknown là cơ chế từ chối khi không đủ bằng chứng; không phải dáng thứ sáu có gold label.

## 10. Điều kiện còn thiếu trước train thử và trước phân loại tin cậy

**Trước một lần train hồi quy thử:** khóa định nghĩa hai target theo BodyM; rà một
ảnh frontal-like toàn thân mỗi người, ghi giới hạn view/đường viền quần áo; xác nhận
mapping/identity holds đã được áp dụng; chốt split theo người, metric và baseline.
Không bắt buộc có nhãn 5 dáng đã duyệt mới học hồi quy tỷ lệ, nhưng cần thẩm định
chất lượng số đo/ảnh và nêu rõ mục tiêu chỉ là ước lượng theo nguồn.

**Trước phân loại 5 dáng đáng tin:** thống nhất taxonomy/phạm vi quần thể, xác nhận
mốc đo chest/bust/waist/hip/vai và bổ sung đại lượng còn thiếu; thẩm định ngưỡng bằng
đo thật và người rà độc lập; có khoảng bất định được kiểm chứng, đủ dữ liệu vùng
ratio cần phục vụ và đánh giá RGB người thật có quyền sử dụng sau segmentation.
Không cần ép cân bằng 5 nhãn bằng cách sửa ngưỡng hoặc tự đoán nhãn từ ảnh.

Mục tiêu website vẫn chỉ nhận ảnh. Model 2.1/2.2 hiện có có thể tiếp tục làm phát
hiện người, mask và cổng chất lượng ở bước sau; [code hiện tại](../../../app/services/body_outline_analyzer.py)
ghi rõ mask bao gồm trang phục. Không lấy đường viền trang phục làm nhãn cơ thể thật,
không bỏ cổng an toàn để ép trả kết quả.

BodyM đang dùng cho nghiên cứu phi thương mại; khai báo CC BY-NC 4.0 và URL BY trên
nguồn còn mâu thuẫn, cần xác nhận trước sử dụng rộng hơn. Không train hoặc thay đổi
FashionNet, YOLO, ResNet18 v1, dataset nguồn, frontend, backend, API hay CSDL.

## File bổ sung

- [analyze.py](../analyze.py): script EDA chỉ đọc nguồn, không import model hoặc luật gán nhãn.
- ratio_statistics.json/CSV: phân bố toàn train đủ điều kiện và các nhóm metadata.
- image_structural_audit.jsonl / one_image_proposals.jsonl: cờ kỹ thuật và ứng viên ảnh chưa duyệt.
- subject_split_proposal.json: chia theo người, train còn tắt.
- Ba visual_audit JPG, hai biểu đồ PNG, visual_sample.json: bằng chứng hình ảnh để rà soát.
- summary.json / integrity.json: phạm vi và toàn vẹn đầu vào.

Lần phân tích này đã dừng; không có checkpoint hoặc kết quả train mới.
'''
    with (OUT/'REPORT_VI.md').open('x', encoding='utf-8') as stream:
        stream.write(report)
    notes = {'basis':'Assistant visual inspection; not anatomical or official camera annotations',
             'images_inspected':26, 'contact_sheet_images':24, 'additional_source_images':[
                 'train/mask/13582870f6250dfe26802ed4200c8d49.png', 'train/mask/2bdf0d2809368c3baa494c98f1fec717.png'],
             'observations':['16 structural candidates looked like frontal projections in this subset',
                             '8 flagged examples illustrated frame proximity/clipping risk',
                             '2 additional source masks contained missing leg/arm regions'],
             'official_camera_views_verified':False, 'body_shape_labels_assigned':0, 'training_images_approved':0}
    with (OUT/'visual_review_notes.json').open('x',encoding='utf-8') as stream:
        json.dump(notes,stream,ensure_ascii=False,indent=2)
    print(OUT/'REPORT_VI.md')


if __name__=='__main__':
    main()
