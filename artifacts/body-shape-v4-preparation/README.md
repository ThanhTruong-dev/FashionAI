# Body Shape V4 preparation

**Chưa sẵn sàng train.** Đọc [báo cáo tiếng Việt](BAO_CAO_VI.md) trước khi sử dụng.
Mọi lệnh dưới đây chạy từ repo root, dùng `python -B` để không tạo cache ngoài phạm vi.
Output phải là thư mục mới trong `artifacts/body-shape-v4-preparation/`.
Script không chỉnh sửa nguồn và từ chối ghi đè output/checkpoint.

## File và kết quả

| File/thư mục | Mục đích |
|---|---|
| `audit_data.py` | Decode/hash ảnh, exact duplicate, dHash, đối chiếu mapping/số đo, staging chưa nhãn |
| `summarize_evidence.py` | Receipt CSV, số đo chuyển đổi, kiểm kê PNG, near duplicate ảnh lịch sử |
| `prepare_review_pack.py` | Hai sheet reviewer không có nhãn cũ và sheet QC riêng |
| `assemble_reviews.py` | Chỉ nhận đồng thuận hai người + QC/evidence đầy đủ, không tự phân xử |
| `prepare_splits.py` | Validate hash/review/identity, split theo người và giữ official test |
| `package_kaggle.py` | Copy release đã duyệt vào package dẫn xuất, không upload |
| `train_kaggle.py` | Preflight mặc định; nhánh train CUDA chỉ khi yêu cầu rõ |
| `evaluate.py`, `metrics.py` | Accuracy/Macro-F1, CM, subject metrics, bootstrap và test RGB |
| `model_data.py` | EXIF/RGB, letterbox giữ tỷ lệ, normalization dùng chung |
| `policy.template.json` | Draft, không phê duyệt; mức cỡ mẫu chỉ là đề xuất |
| `test_preparation.py` | Unit contract, không train hoặc tạo ảnh giả |
| `audit-20261107/` | Kiểm toán đã chạy: 21.208 ảnh, 0 lỗi decode, staging chưa duyệt |
| `evidence-20261107/` | Kiểm tra bổ sung và 1.450 cặp gần trùng lịch sử để xem thủ công |
| `review-pack-v4/` | Bộ template chính thức cho vòng duyệt mới, có protocol và hash ảnh |
| `preflight-current-data/` | Kết quả chặn train trên staging hiện tại |

`review-pack-20261107/` và template trong audit là bản sinh trung gian; dùng
`review-pack-v4/` cho vòng review mới. Không đưa report có nhãn thư mục/nhãn cũ cho
reviewer trước khi họ nộp kết quả. Reviewer được xem ảnh và số đo đã xác minh trong
`measurement_evidence.csv`; bảng số đo chỉ là evidence, không phải label sheet.

## Chạy lại kiểm toán hoặc kiểm tra contract

```powershell
python -B artifacts/body-shape-v4-preparation/audit_data.py --output artifacts/body-shape-v4-preparation/audit-new
python -B artifacts/body-shape-v4-preparation/summarize_evidence.py --audit artifacts/body-shape-v4-preparation/audit-new --output artifacts/body-shape-v4-preparation/evidence-new
python -B -m unittest discover -s artifacts/body-shape-v4-preparation -p test_preparation.py -v
```

Full dHash rất nhiễu với mask, giới hạn output chung 20.000 cặp và ghi rõ truncated.
File near-duplicate lịch sử quét riêng đầy đủ; tất cả cặp đều cần người xác nhận.
Không tự xóa ảnh hoặc gộp ID bằng hash cảm nhận. Exact duplicates là pixel đã giải mã
chuẩn hóa EXIF/dimension/RGB; khác hash schema cũ. Script split kiểm tra lại byte/pixel.

## Duyệt nhãn và tạo release sau này

Các file đầu vào do người duyệt tạo mới trong thư mục này. Không sửa source dataset.
Template review là JSONL, một dòng mỗi hồ sơ BodyM hoặc ảnh V3. Điền `reviewer_id`,
`protocol_version`, `reviewed_at` ISO8601, `decision`, `label`, `evidence`; giữ nguyên
`review_key`, `image_paths`, `image_sha256`. Chỉ dùng `decision=approve` khi đủ cơ sở.
Nếu uncertain/exclude/out_of_scope thì không phê duyệt. Hai người không xem phiếu nhau.
Review BodyM áp dụng nhãn ở mức subject; QC vẫn chọn đúng từng ảnh front có thể dùng.

QC có một dòng/item. Các boolean phải là JSON true thực sự và evidence phải trỏ tới
biên bản/nguồn xác minh cụ thể. Đặc biệt: subject_id thật đã xác minh; `identity_group`
đồng nhất xuyên dataset nếu là cùng người; view=`front`; geometry/protocol số đo,
quality/license; `duplicate_review_evidence`; `protocol_version` đã thống nhất.
Chỉ clear hard_holds sau điều tra, ghi cách giải quyết vào evidence tương ứng.
Không đổi `domain` của mask thành ảnh RGB. Với V3 thiếu gốc, việc điền true không
thay được bằng chứng; phải kiểm toán ảnh nguồn khôi phục thành candidate mới.

```powershell
python -B artifacts/body-shape-v4-preparation/assemble_reviews.py --candidates artifacts/body-shape-v4-preparation/audit-20261107/candidates_unapproved.jsonl --reviewer-a artifacts/body-shape-v4-preparation/reviews/A.completed.jsonl --reviewer-b artifacts/body-shape-v4-preparation/reviews/B.completed.jsonl --qc artifacts/body-shape-v4-preparation/reviews/QC.completed.jsonl --output artifacts/body-shape-v4-preparation/review-merged
```

`approved.jsonl` chưa tự trở thành release: cần review duplicate và chọn đại diện
pixel vào file mới; không sửa file nguồn hoặc phiếu đã niêm phong. Tất cả ảnh/view/session
cùng người phải có cùng subject/identity_group. Không tạo ID khác nhau cho các ảnh
không rõ danh tính để vượt gate. Quá trình review không thể được xác minh chỉ bằng
boolean trong JSON; người phụ trách phải kiểm tra bằng chứng và niêm phong export.

```powershell
python -B artifacts/body-shape-v4-preparation/prepare_splits.py --manifest artifacts/body-shape-v4-preparation/reviews/selected-approved.jsonl --data-root . --output artifacts/body-shape-v4-preparation/release-v4
python -B artifacts/body-shape-v4-preparation/package_kaggle.py --manifest artifacts/body-shape-v4-preparation/release-v4/manifest.jsonl --data-root . --output artifacts/body-shape-v4-preparation/kaggle-package
```

Release phải đủ lớp theo từng split/domain. BodyM testA/testB luôn test, train chỉ tách
train/validation; có ID trùng official split thì bị chặn. Dữ liệu khác chia theo người
và stratify label/domain; số lượng quá nhỏ được báo qua preflight. Người dùng phải
đăng ký trước test RGB độc lập bằng role=`external_real_test`. Tập test mới có thể là
manifest chỉ gồm test; vẫn phải đúng contract và không trùng development của checkpoint.

## Kaggle GPU — hướng dẫn chuẩn bị, chưa thực thi train

Mã đã kiểm tra cú pháp; máy local không có torch/torchvision. Kaggle cần bật GPU,
kiểm tra cặp torch/torchvision có sẵn tương thích và Pillow/numpy/matplotlib.
Không cần sklearn cho metric. Không tự pip upgrade môi trường Kaggle khi chưa kiểm tra.
Package chỉ upload riêng tư khi có quyền sử dụng/phân phối; đợt này chưa upload.

Đặt các `.py` ở `/kaggle/working/artifacts/body-shape-v4-preparation/`.
Gắn package dữ liệu đã duyệt ở `/kaggle/input/<package>/` và ImageNet ResNet18 weights
ở input chỉ đọc. Chuẩn bị `policy.approved.json` mới sau khi protocol/domain/minimum
được người phụ trách duyệt. Không sửa draft thành approved khi chưa có phê duyệt thật.
`status=approved`, `approved_by`, `approved_at`, protocol_version phải khớp review/QC.

Cell kiểm tra an toàn, không import torch hoặc chạy train:

```python
import os, subprocess, sys
code = '/kaggle/working/artifacts/body-shape-v4-preparation'
data = '/kaggle/input/YOUR_REVIEWED_PACKAGE'
policy = code + '/policy.approved.json'
base_command = [sys.executable, '-B', code + '/train_kaggle.py',
    '--manifest', data + '/manifest.jsonl', '--data-root', data,
    '--policy', policy]
subprocess.run(base_command + ['--output', code + '/preflight-001'], check=True)
```

Chỉ dùng cell sau trong phiên huấn luyện được yêu cầu sau này. Cờ để **False**:

```python
RUN_TRAINING = False
if RUN_TRAINING:
    subprocess.run(base_command + ['--output', code + '/training-001', '--train',
        '--imagenet-weights', '/kaggle/input/YOUR_WEIGHTS/resnet18-f37072fd.pth',
        '--epochs', '30', '--batch-size', '32'], check=True)
```

Train không tải pretrained weights qua mạng; local file phải là ImageNet state dict
của torchvision ResNet18, kiểm tra nguồn/hash trước khi sử dụng. Chỉ chọn checkpoint
bằng validation subject Macro-F1. Checkpoint giữ danh sách subject/hash development
để chặn leakage khi đánh giá. Không khẳng định mã GPU đã được smoke-test.

## Đánh giá checkpoint đóng băng và kiểm thử ảnh người thật

Sau train được phép ở phiên sau, lấy tên best_checkpoint từ `run.json`.
Lệnh mẫu trên Kaggle, đường dẫn thay bằng release/checkpoint thật:

```bash
python -B /kaggle/working/artifacts/body-shape-v4-preparation/evaluate.py --manifest /kaggle/input/YOUR_REVIEWED_PACKAGE/manifest.jsonl --data-root /kaggle/input/YOUR_REVIEWED_PACKAGE --checkpoint /kaggle/working/artifacts/body-shape-v4-preparation/training-001/epoch-XXX.pt --domain silhouette --output /kaggle/working/artifacts/body-shape-v4-preparation/test-mask-001
```

Đổi manifest/data-root sang benchmark ảnh người thật đã duyệt và `--domain real_clothed`
để kiểm thử RGB. Nếu checkpoint train silhouette, report đánh dấu `cross_domain_test=true`.
Chưa có benchmark này đạt contract V4 nên không chạy hoặc bịa điểm số. Chỉ số output:
Accuracy, Macro-F1 đủ năm lớp, per-class support, CM CSV/PNG, subject metrics, bootstrap
CI theo subject cho image metrics và subgroup nếu có metadata clothing/capture.
Không chỉnh protocol, checkpoint hay threshold theo test. Thử trực quan ảnh chưa
nhãn chỉ là case study, không được báo Accuracy/F1.

## Các kiểm chứng chưa hoàn tất

Chưa review nhãn thật, xác minh toàn bộ view/session/định nghĩa số đo, kiểm nghiệm
domain gap, smoke-test CUDA/forward/backward, train hay infer checkpoint. Unit test có
metadata ký hiệu trong RAM để kiểm tra thuật toán; không tạo ảnh hoặc nhãn giả cho dataset.
