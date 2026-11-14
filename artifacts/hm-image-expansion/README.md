# H&M image expansion — hướng dẫn thực hiện

Đọc [báo cáo tiếng Việt](BAO_CAO_VI.md). Bộ công cụ **chưa tải/nhập ảnh** và không sửa
Recommendation V2/V3, Top 3, frontend/backend/Docker/SQL hoặc model.
Chạy từ repo root bằng Python có Pillow/numpy; thêm `-B` để không tạo cache nguồn.
Mọi output phải là thư mục **mới** trong `artifacts/hm-image-expansion/`.

## Kết quả hiện có

- `audit-20261107/summary.json`: 105.100 sản phẩm, 100 ID có ảnh, 105.000 thiếu.
- `audit-20261107/catalog_image_coverage.csv`: trạng thái ảnh từng dòng, giữ csv_row_index.
- `audit-20261107/image_inventory.jsonl`: 300 file ở V1/V2/backup, hash và mapping.
- `audit-20261107/coverage_breakdown.json`: độ phủ theo audience/type/colour/pattern.
- `audit-20261107/exact_duplicate_groups.json`, `near_duplicate_candidates.json`.
- `audit-20261107/embedding_mapping_check.json`: CSV/embedding/ledger khớp.
- `priority-plan-1000/priority-plan.csv`: 10 batch × 100 ID trang phục người lớn thiếu ảnh.
- `integration-check-20261107/integration-check.json`: kiểm tra tĩnh code, không gọi API/SQL.
- `verification-20261107/verification.json`: kết quả kiểm thử, cú pháp và checksum nguồn.

Đường dẫn `expected_kaggle_member_path` trong plan chưa xác nhận tồn tại.
`image_url` để trống có chủ ý. Không dùng plan như manifest nhập hoàn chỉnh.

## 1. Kiểm kê và lập kế hoạch lại khi dữ liệu thay đổi

```powershell
python -B artifacts/hm-image-expansion/audit_inventory.py --output artifacts/hm-image-expansion/audit-new
python -B artifacts/hm-image-expansion/plan_batches.py --audit artifacts/hm-image-expansion/audit-new --count 1000 --batch-size 100 --output artifacts/hm-image-expansion/plan-new
python -B -m unittest discover -s artifacts/hm-image-expansion -p test_tools.py -v
```

Audit quét trong workspace và giải mã/hash ảnh ở các thư mục H&M được phát hiện.
Không thể tự tìm file chỉ có trên Drive/ổ ngoài hoặc chứng minh ảnh đúng sản phẩm bằng tên.

## 2. Chọn nguồn hợp lệ — chưa thực hiện tải trong phiên này

Dùng nguồn [Kaggle chính thức](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/data).
Người phụ trách tự kiểm tra/đồng ý điều khoản nếu phù hợp. Không lưu token vào repo,
manifest hay log; công cụ mới không đọc credentials và không có downloader.

Tài liệu CLI chính thức có lệnh xem danh sách và tải file cụ thể. Cú pháp tham khảo
sau đây **chưa chạy**, cần đối chiếu phiên bản CLI bạn dùng:

```text
kaggle competitions files h-and-m-personalized-fashion-recommendations --page-size 200 --csv
```

Chỉ sau khi được phép tải một batch, dùng `competitions download` với `-f` là **tên
thực sự trong inventory**, không chạy lệnh không có `-f` để tải cả cuộc thi.
Xem [Kaggle CLI competitions](https://github.com/Kaggle/kaggle-cli/blob/main/docs/competitions.md).
Nếu API chỉ cung cấp archive lớn, cần phê duyệt riêng dung lượng; không tự chuyển
sang mirror/scrape để né việc đó. Không tải customer/transaction data cho nhiệm vụ ảnh.

Nếu đã có archive hợp lệ, dùng ngay nguồn local ở bước 3. Không chạy script cũ
`recommendation_body_shape_v1/download_images.py`, vì script đó ghi lại dataset gốc.

## 3. Đối chiếu inventory một batch từ nguồn local

Lệnh mẫu cho archive chính thức do người dùng cung cấp sau này; không tạo ảnh copy:

```powershell
python -B artifacts/hm-image-expansion/inventory_source.py --source 'D:/Approved-HM-Source/hm-images.zip' --plan artifacts/hm-image-expansion/priority-plan-1000/priority-plan.csv --batch batch-001 --output artifacts/hm-image-expansion/source-check-batch-001
```

Nguồn có thể là folder chứa `images/` hoặc ZIP chứa member canonical
`images/<first3>/<article_id>.jpg`. `present=false` ghi rõ file thiếu/hỏng; không thay
bằng ảnh gần giống. Hash output là **computed_local_sha256**, chưa phải upstream receipt.

## 4. Hoàn thành manifest nhập riêng

Copy header của `import-manifest.template.csv` sang file mới, một primary image/ID:

| Trường | Yêu cầu |
|---|---|
| article_id | Text chính xác 10 chữ số, có trong products.csv |
| source_relative_path | Member thực, POSIX; đúng basename và prefix ID |
| source_sha256 | SHA256 đã kiểm tra với inventory/receipt được duyệt |
| source_type | `official_kaggle_archive` hoặc `licensed_partner_archive` |
| source_dataset, source_version | Nguồn/phiên bản thật; không dùng “latest” không truy vết |
| source_inventory_ref | Hồ sơ nguồn/download receipt được curator xác minh |
| rights_evidence | Hồ sơ quyền dùng thật, không chỉ ghi “public URL” |
| pairing_verified_by, pairing_evidence | Người xác nhận file nguồn ↔ đúng ID/màu/kiểu |
| use_scope | `noncommercial_research` hoặc `separately_licensed_use` theo quyền thực tế |

Không điền dummy ID, URL hoặc phê duyệt mẫu để chạy qua gate. Giữ ID dạng text trong
Excel/Sheets để không mất số 0. Không ghép theo tên, product_code hoặc màu tương tự.

## 5. Dry-run nhập — không copy ảnh

```powershell
python -B artifacts/hm-image-expansion/import_batch.py --manifest artifacts/hm-image-expansion/manifests/batch-001.approved-source.csv --source 'D:/Approved-HM-Source/hm-images.zip' --existing-inventory artifacts/hm-image-expansion/audit-20261107/image_inventory.jsonl --output artifacts/hm-image-expansion/staging/batch-001-dry-run
```

Mặc định tối đa 100 ảnh; cap 200. Output chỉ là kết quả kiểm tra/manifest, không có
ảnh object. Exit 2 nếu có rejected, xem `summary.json` và `staged_manifest.jsonl`.
Mọi file kỹ thuật đạt vẫn cần human QA, không tự trở thành ảnh runtime hợp lệ.

**Chỉ khi có yêu cầu/phê duyệt nhập batch cụ thể ở phiên sau:** dùng lại lệnh với
output mới, thêm `--apply --authorization-ref '<biên bản cho phép batch-001>'`.
Đó chỉ là copy staging vào `objects/<sha256>.<ext>` trong artifact, không nhập vào
dataset V2/V3 hoặc root ứng dụng. Duplicate cùng ID skip; cross-ID duplicate hoặc
near-duplicate chờ review. Không dùng record `already_present_skip` để đóng bundle mới.

Sau mỗi batch, truyền inventory gốc **cộng các record staging đã có** vào batch kế
tiếp qua file JSONL dẫn xuất mới để phát hiện trùng xuyên đợt. Không chỉ kiểm tra
từng batch riêng. Hàm so trùng dùng `sha256`, `pixel_sha256`, `dhash64`; giữ các trường
này và article_id khi tổng hợp inventory. Không có cơ chế tự xóa hay sửa nguồn.

## 6. QA và chuẩn bị bundle Drive

Người QA xem ảnh đầy đủ và metadata, kiểm crop/mờ/sai sản phẩm/màu, kiểm evidence
nguồn và quyền dùng. Tạo manifest mới chỉ gồm ảnh thực sự được duyệt, bổ sung:
`qa_status=approved`, `qa_reviewer`, `qa_evidence`. Giữ nguyên object_path/hash/lineage.
Không sửa manifest đã niêm phong hoặc đánh approved hàng loạt vì decode được.

Preview gói, không tạo ZIP:

```powershell
python -B artifacts/hm-image-expansion/drive_bundle.py pack --manifest artifacts/hm-image-expansion/manifests/batch-001.photo-qa.jsonl --object-root artifacts/hm-image-expansion/staging/batch-001-imported --output artifacts/hm-image-expansion/bundles/batch-001-preview
```

Khi được phép đóng gói: output mới + `--apply --authorization-ref '<phê duyệt đóng gói>'`.
Nhận `hm-images.zip`, `archive-receipt.json`; giữ SHA256 ZIP ngoài archive để kiểm tra
sau tải. Không convert PNG thành JPEG âm thầm; bundle phục vụ luồng hiện tại chỉ nhận
JPEG gốc đúng decoder. Công cụ không upload hoặc thay đổi quyền Google Drive.

Upload thủ công chỉ sau khi xác minh quyền chia sẻ cho các thành viên. Dùng Restricted,
không public link. Nếu quyền chưa rõ, mỗi người lấy ảnh bằng tài khoản nguồn của mình;
Drive có thể chỉ lưu công cụ/receipt/manifest phù hợp.

## 7. Khôi phục sau khi nhận bundle hợp lệ từ Drive

Preview kiểm tra toàn bộ checksum trước, chưa copy:

```powershell
python -B artifacts/hm-image-expansion/drive_bundle.py restore --archive 'D:/Approved-HM-Source/batch-001/hm-images.zip' --archive-sha256 '<SHA256 thật từ archive-receipt.json>' --output artifacts/hm-image-expansion/restored/batch-001-preview
```

Khi cho phép khôi phục, output mới + `--apply --authorization-ref '<phê duyệt restore>'`.
Không dùng `--force` hay chép đè dataset. Phải khớp hash catalog; lệch phiên bản dừng
để đối chiếu ID. Restore không đăng ký ảnh với ứng dụng và không thay model.

## 8. Tích hợp runtime ở nhiệm vụ riêng

Kết luận kỹ thuật: bổ sung ảnh cho **ID hiện có** không cần retrain scorer. Tuy vậy
root artifact hiện không nằm trong `HM_IMAGE_DIRS`; chỉ copy vào staging sẽ chưa làm
ảnh xuất hiện trên ứng dụng. Cần triển khai root ảnh độc lập, resolver/serving,
cache invalidation và read-only mount ở phạm vi được phép sau này. Không đặt ảnh mới
vào V2/V3 để tránh tác động người đang duyệt. Không đổi số lượng Top 3; tập sản phẩm
được chọn có thể đổi khi kho ảnh/candidate tăng lên.

Hiện chưa kiểm thử nhập/restore trên archive Kaggle thật vì chưa được cung cấp và
chưa được phép nhập. Test sử dụng ảnh hiện có trong RAM để kiểm decoder/hash và ZIP,
không tạo ảnh giả hoặc thêm ảnh vào dataset.
