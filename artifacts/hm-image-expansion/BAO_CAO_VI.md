# Kiểm kê và chuẩn bị mở rộng ảnh H&M cho FashionAI

Ngày: **07/11/2026 — Asia/Saigon**. Đã hoàn tất công cụ và kế hoạch; **chưa tải,
nhập hay phát hành ảnh bổ sung**. Không train, không đổi checkpoint hoặc số lượng Top 3.
Mọi file tạo mới nằm trong `artifacts/hm-image-expansion/`.

## 1. Kết quả kiểm kê thực tế

`products.csv` có **105.100 dòng và 105.100 article_id riêng**, tất cả là chuỗi 10 chữ
số. Giữ nguyên số 0 đầu ID, thứ tự dòng và nội dung CSV.

| Phạm vi catalog | Sản phẩm | Có ảnh đọc được trên đĩa | Thiếu ảnh |
|---|---:|---:|---:|
| Toàn catalog | 105.100 | 100 | 105.000 |
| Trang phục người lớn theo bộ lọc hiện hành | 50.382 | 100 | 50.282 |
| Baby/Children | 34.579 | 0 | 34.579 |
| Nhóm khác ngoài trang phục đích / chưa xác định | 20.139 | 0 | 20.139 |

“Trang phục người lớn” ở đây tái hiện đúng phạm vi metadata của
`ai-service/app/services/catalog_hybrid.py`: `product_group_name` thuộc Garment Upper
body, Garment Lower body hoặc Garment Full body, đồng thời `index_group_name` khác
Baby/Children. Đây không phải xác minh tuổi người mẫu. **20.139 sản phẩm nhóm khác
không được tự gọi là đồ trẻ em**: có phụ kiện, giày, nội y, đồ bơi và các nhóm khác
ngoài phạm vi ba nhóm trang phục của luồng hiện tại.

| Audience metadata | Toàn catalog | Trong phạm vi trang phục đích | Có ảnh hiện tại |
|---|---:|---:|---:|
| Ladieswear | 39.552 | 25.402 | 93 |
| Divided | 15.084 | 12.984 | 7 |
| Menswear | 12.504 | 9.314 | 0 |
| Sport | 3.381 | 2.682 | 0 |
| Baby/Children | 34.579 | 0 | 0 |

Ảnh hiện tại bao phủ khoảng **0,095% toàn catalog** và **0,198% phạm vi trang phục
người lớn**. Tập 100 ảnh chưa đại diện đầy đủ cho loại đồ, màu và audience.

Quét discovery xét 51.156 file trong workspace, bỏ qua `.git`, node_modules,
virtualenv/cache và chính thư mục artifact mới. Tìm thư mục có ảnh raster tên số
9–12 chữ số, đồng thời luôn kiểm tra hai root H&M mà dịch vụ đang dùng.
Sau đó đọc toàn bộ file ảnh trong các root được phát hiện:

| Thư mục | File ảnh |
|---|---:|
| `ai-service/datasets/recommendation_body_shape_v1/images/` | 100 |
| `ai-service/datasets/recommendation_body_shape_v2_p0_20261107/images/` | 100 |
| `ai-service/uploads/local-merge-backup-20261105/files/ai-service/datasets/recommendation_body_shape_v1/images/` | 100 |

**300 file là ba bản sao cho cùng 100 article_id**, không phải 300 sản phẩm có ảnh.
Tổng dung lượng các bản sao là 83.092.185 byte. Không có file lỗi giải mã, ID lạ,
tên file sai định dạng hoặc cùng ID nhưng khác pixel giữa các bản sao.
Có 100 nhóm trùng pixel, 0 nhóm trùng pixel xuyên article_id.

Một cặp gần trùng cần xem thủ công: `0769755002` và `0798969001`, dHash Hamming = 2.
Đây chỉ là tín hiệu hình ảnh tương tự, chưa chứng minh cùng sản phẩm, ảnh sai hoặc
ảnh cần loại. Không hợp nhất ID hay xóa ảnh từ tín hiệu này.

Phạm vi quét là workspace hiện có; không bao gồm ổ ngoài, tài khoản Drive, file chỉ
có trên cloud hoặc ảnh nhúng bên trong HTML. Ảnh nhúng ở công cụ Review V3 là bản
hiển thị dẫn xuất, không được cộng thành kho sản phẩm mới. Không đọc/sửa tiến độ duyệt.

## 2. Ánh xạ article_id và mức độ xác minh

Toàn bộ 300 file có basename đúng article_id trong catalog; mỗi tên sản phẩm được
join bằng ID chính xác, không ghép bằng tên gần giống hoặc product_code.
Những điều đã kiểm tra: tồn tại, số byte, decode, kích thước, hash file, hash pixel,
ID catalog và sự nhất quán giữa bản V1/V2/backup.

**Chưa có receipt/hash từ bản Kaggle chính thức để đối chiếu độc lập.** Đợt này không
khẳng định đã xác minh lại nội dung thực sự của từng ảnh so với từng sản phẩm nguồn.
Trạng thái “100 ảnh thật đã xác minh” là bối cảnh trước đó; kết quả mới xác nhận
100 ảnh đọc được và khớp khóa catalog, chưa phê duyệt lại quyền sử dụng hoặc chất lượng.

`download_images.py` cũ dùng mirror Hugging Face
`einrafh/hnm-fashion-recommendations-data`, dựng đường dẫn theo prefix ID và không
lưu receipt hash nguồn trong kết quả tải. Nó còn cập nhật dataset gốc khi chạy.
**Không chạy lại script đó trong nhiệm vụ này.** Card của mirror dẫn về Kaggle và
nêu việc dùng dữ liệu phụ thuộc điều kiện nguồn; không có căn cứ từ card để tự coi
ảnh mirror là giấy phép thương mại độc lập.
[Nguồn mirror đã kiểm tra](https://huggingface.co/datasets/einrafh/hnm-fashion-recommendations-data).

Quy ước local member của bộ ảnh Kaggle là `images/<3 số đầu>/<article_id>.jpg`;
tài liệu lưu ý không phải mọi ID đều có ảnh. Các đường dẫn trong plan chỉ là vị trí
để tra inventory, **không phải xác nhận file tồn tại và không phải HTTP URL**.
[Mô tả dữ liệu Kaggle](https://www.kaggle.com/competitions/h-and-m-personalized-fashion-recommendations/data?select=transactions_train.csv).

Giữ ID dưới dạng text. Không tự zfill file có ID sai, đoán ảnh theo product_code,
thay ảnh bằng sản phẩm cùng tên/màu khác hoặc lấy ảnh sản phẩm hiện hành để gán cho
article_id lịch sử. File đúng tên vẫn cần evidence nguồn và người kiểm tra nội dung.

## 3. Nguồn mở rộng và điều kiện sử dụng

Ưu tiên nguồn Kaggle chính thức hoặc bản archive đã lấy hợp lệ, có receipt/version.
Rules giới hạn mục đích phi thương mại/nghiên cứu; §7B hạn chế cung cấp dữ liệu cho
người không đủ quyền tham gia và yêu cầu bảo vệ truy cập. Không mặc định được dùng
ảnh cho FashionAI thương mại hoặc chia sẻ Drive công khai.
[Competition Rules, §7](https://www.kaggle.com/c/h-and-m-personalized-fashion-recommendations/rules).

Phương án thực hiện đề xuất:

1. Người phụ trách kiểm tra điều khoản hiện hành bằng tài khoản của mình và xác
   nhận phạm vi dùng/phân phối. Lưu bản điều khoản, thời điểm, nguồn và phạm vi quyền.
2. Xem **inventory thực** bằng công cụ Kaggle chính thức trước khi chọn file tải.
   Không đoán URL CDN hoặc coi mirror là nguồn được cấp quyền tự động.
3. Nếu có archive hợp lệ sẵn trên máy/Drive, dùng `inventory_source.py` kiểm tra từng
   batch được chọn. Không cần giải nén cả bộ; không lấy customers/transactions.
4. Khi chưa có nguồn local, đề nghị phê duyệt **một đợt cụ thể**, gồm các ID, nguồn,
   số lượng, dung lượng dự kiến và quyền dùng. Chỉ sau đó mới thực hiện tải các file
   thực sự có trong inventory. Đợt này chưa chạy lệnh tải.
5. Nếu cần triển khai thương mại hoặc chia sẻ ngoài phạm vi được phép, làm việc với
   H&M/chủ quyền để có thỏa thuận phù hợp; có thể dùng kho ảnh do merchant sở hữu
   nhưng phải giữ namespace/catalog riêng, không gán chúng thành ảnh H&M lịch sử.

Không có chức năng quét web, bypass đăng nhập, tải mirror hàng loạt hoặc tự chế URL
trong công cụ mới. Các script import/pack/restore chỉ xử lý nguồn local được chỉ định.

## 4. Kế hoạch ưu tiên đã chuẩn bị

Đã tạo `priority-plan-1000/priority-plan.csv`: **1.000 ID người lớn đang thiếu ảnh**,
chia **10 batch × 100 sản phẩm**. Chưa xác nhận những ID này đều có ảnh ở nguồn chính thức.

Plan phủ **22 loại trang phục, 40 nhóm màu**, có Ladieswear, Divided, Menswear và Sport.
Chọn round-robin theo loại đồ; trong mỗi loại ưu tiên màu/audience/pattern/style hint
đang thiếu độ phủ. Dùng inventory 100 ảnh hiện tại làm mức bao phủ ban đầu.
Không chọn theo thứ tự 1.000 dòng đầu CSV hoặc chỉ theo số lượng nhãn đã duyệt.

Style hint có 5 nhóm gồm tailoring, casual, occasion, sport và unclassified,
**chỉ là phân nhóm từ từ khóa để lập kế hoạch**, không phải nhãn phong cách do người
duyệt xác nhận. Không dùng các hint này để tự sửa Recommendation V3.

Lộ trình đề xuất: duyệt tính khả thi của batch đầu 100 ảnh; sau QA và kiểm tra quyền
mới tăng đến 300 rồi 1.000. Đánh giá lại độ phủ và lỗi sau mỗi đợt, thay vì nhập cả
50.282 ảnh thiếu. Có thể tách pilot Ladieswear/Divided cho mục tiêu styling nữ;
phạm vi Menswear/Sport cần được đánh giá riêng, không mặc định model đã được kiểm
chứng về chất lượng styling cho tất cả audience.

## 5. Công cụ nhập theo đợt

| Script | Chức năng | Có copy ảnh mặc định? |
|---|---|---|
| `audit_inventory.py` | Kiểm kê CSV/ảnh/trùng và embedding ledger | Không |
| `plan_batches.py` | Tạo danh sách ưu tiên đa dạng | Không |
| `inventory_source.py` | Đọc ảnh batch từ nguồn folder/ZIP, tính hash local | Không |
| `import_batch.py` | Kiểm tra manifest, pairing, quyền, decoder, hash, duplicate | Không, mặc định dry-run |
| `drive_bundle.py` | Preview đóng gói/khôi phục bundle đã QA | Không, mặc định preview |
| `check_integration.py` | Kiểm tra tĩnh Top 3/feature/candidate/cache | Không |
| `test_tools.py` | Kiểm thử contract và checksum | Không nhập ảnh; ZIP thử trong RAM |

Manifest bắt buộc có article_id, đường dẫn nguồn, SHA256, loại nguồn, dataset/version,
inventory/receipt, evidence quyền dùng, người xác minh pairing, evidence pairing và
use_scope. **Hash tự tính từ local chỉ chứng minh tính nhất quán, không chứng minh
nguồn chính thức.** Curator phải kiểm tra nguồn trước khi dùng hash đó làm receipt.

`import_batch.py` mặc định tối đa 100 file; cap 200 file một lần. Không tự mở rộng batch.
Nó kiểm tra ID 10 số, catalog, adult garment scope, basename, prefix Kaggle, byte hash,
decoder/magic format, ảnh rỗng/hỏng/HTML giả ảnh, kích thước quá lớn và path traversal.
Giữ nguyên ảnh gốc, không resize hoặc chuyển đổi định dạng âm thầm.

- Trùng cùng article/pixel: skip, không tạo bản copy mới.
- Trùng pixel khác article: quarantine, không coi hai ID tương đương.
- Gần trùng dHash ≤3, ảnh quá nhỏ/tỷ lệ cực đoan hoặc ID đã có ảnh khác: chờ review.
- File không đạt: ghi rejected kèm lý do; không chạm dataset nguồn.
- File kỹ thuật đạt: vẫn `qa_status=pending_human_review`, `runtime_eligible=false`.

Crop/mờ/sai sản phẩm không được xác nhận chỉ bằng kích thước/hash. Người QA phải
xem ảnh đầy đủ, đối chiếu phiên bản/màu/kiểu và evidence nguồn. Không có model tự
động phát hiện crop/mờ được giả lập trong công cụ. Cờ kỹ thuật không phải kết luận ảnh sai.

Muốn copy sau này phải có `--apply --authorization-ref <biên bản đợt đã duyệt>`.
Chỉ copy sang kho staging dẫn xuất trong artifact mới; không viết V1/V2/V3 hoặc
root phục vụ ứng dụng. Không tự đưa ảnh vào training data hay chuyển nhãn.

## 6. Lưu ngoài GitHub và phục hồi qua Google Drive

Đề xuất mỗi release có các bundle nhỏ khoảng 100 ảnh và manifest/checksum riêng.
Ảnh JPEG hiện tại trung bình khoảng 277 KB/file; dự trù thô 100 ảnh ~28 MB,
1.000 ảnh ~277 MB trước overhead. Đây là ước lượng từ mẫu hiện tại, không phải
kích thước cam kết của ảnh nguồn mới.

Cấu trúc Drive đề xuất (chưa tạo/upload):

```text
FashionAI-HM-Images-Restricted/
  release-YYYYMMDD/
    source-and-rights-records/
    batch-001/hm-images.zip
    batch-001/archive-receipt.json
    batch-002/...
    release-index.json
```

Trong ZIP: `manifest.json` và `images/<prefix>/<article_id>.jpg`; manifest giữ SHA256
file/pixel, thông tin nguồn, QA reviewer/evidence, quyền dùng và hash catalog.
Không đính kèm tài khoản, token Kaggle, dữ liệu khách hàng hoặc SQL export.

Phân quyền đề xuất: Restricted, chỉ thành viên đã được xác minh có quyền truy cập
nguồn; một curator quản lý release, người khôi phục dùng Viewer phù hợp. Không dùng
“Anyone with the link”. Google Drive cho phép chia sẻ theo người/nhóm và chọn vai
trò; quyền thư mục ảnh hưởng các file con.
[Google Drive Help](https://support.google.com/drive/answer/2494822?hl=en).

Nếu chưa đủ cơ sở chia sẻ lại ảnh, chỉ chia sẻ công cụ/checksum/manifest phù hợp
và để từng thành viên lấy ảnh bằng quyền nguồn của chính họ. Chuyển sang Drive
không tự tạo quyền phân phối dataset.

`drive_bundle.py pack` từ chối ảnh chưa QA approved hoặc thiếu evidence. Không upload.
Restore kiểm hash ZIP từ receipt, allowlist member, path an toàn, ảnh/hash từng file,
ID/phạm vi catalog và version CSV; không dùng `extractall`. Chỉ phục hồi sang thư mục
artifact mới, không ghi đè kho chạy thật. Giới hạn bundle 200 ảnh/512 MiB giải nén.

File `.gitignore` mới trong artifact bảo vệ staging/restored/bundles, ảnh và ZIP,
không sửa `.gitignore` gốc. Các thành viên nên lưu kho ảnh ngoài checkout trên Drive
Desktop hoặc thư mục dữ liệu riêng khi tích hợp ở nhiệm vụ sau. Repo chỉ nên giữ code,
manifest được phép chia sẻ, hash, version và hướng dẫn — không phải file ảnh nặng.

## 7. Dùng ảnh mới mà không train lại: được về kỹ thuật, chưa tích hợp runtime

Ma trận `product_emb.npy` có shape **105.100 × 256**, float32. Số dòng, ordered ID
ledger và hash CSV/embedding đều khớp `catalog.lock.json`. Điều đó chứng minh phiên
bản local còn nhất quán; không chứng minh lại provenance huấn luyện embedding gốc.

Scorer hiện tại dùng metadata/từ khóa/TF-IDF và tương tác với dáng người; bước
`FashionFeaturePipeline.transform` không tham chiếu pixel, image_path hoặc image_url.
Bổ sung file ảnh cho **article_id đã có trong catalog** không thay feature model.
Không cần fit lại RandomForest hay ghi đè FashionNet/embedding chỉ để hiển thị ảnh.

Ảnh có thể thay đổi **candidate availability và tập Top 3 được chọn**: mã H&M hiện
chỉ phát candidate có ảnh local và ưu tiên candidate có ảnh. Đây là mở rộng tập ứng
viên, không đổi quy tắc Top 3; hàm selector hiện dừng ở 3 sản phẩm. Chưa chạy live
Recommendation hoặc kiểm thử SQL trong nhiệm vụ này; kết luận dựa trên mã nguồn và ledger.

Những việc tích hợp còn lại, thuộc nhiệm vụ được phép sửa runtime sau này:

1. Bổ sung root ảnh độc lập ngoài các dataset đang duyệt và đăng ký resolver/route.
   Hiện `HM_IMAGE_DIRS` chỉ trỏ V1/V2; staging trong artifact **không tự được ứng dụng thấy**.
2. Xử lý lru_cache của danh sách ID ảnh và audit khi phát hành release mới, bằng
   reload/invalidation có kiểm soát. Đợt này không dừng hoặc khởi động lại service.
3. Nếu chạy container, mount root mới read-only theo kế hoạch triển khai được duyệt.
   Đợt này không sửa Docker hoặc các thư mục dataset V1/V2.
4. Chỉ tạo URL phục vụ khi file đã tồn tại trong root được đăng ký; kiểm tra HTTP 200,
   MIME, decode và đúng article sau triển khai. Không tạo URL hiện tại cho ảnh chưa nhập.
5. Regression trên bộ preference cố định và nguồn H&M/SQL mock phù hợp: Top 3, khử
   trùng, adult filter, ảnh/metadata đúng ID. Không cần truy vấn SQL thật để kiểm thử contract.

Nếu upstream có ID ngoài 105.100 ID local, importer sẽ từ chối. Không thêm/sort/reindex
CSV để ép khớp ảnh: làm vậy phá mapping row → embedding. Mở rộng catalog thực sự cần
workflow version hóa metadata/embedding riêng, không nằm trong nhiệm vụ này.

## 8. Kiểm chứng và phần còn thiếu

Đã kiểm kê 300 file vật lý, catalog 105.100 dòng, kiểm tra ledger/embedding và tạo
plan 1.000 ID. **18 kiểm thử công cụ đạt**, gồm ID mất số 0, scope trẻ em, hash sai,
ảnh HTML, duplicate, metadata thiếu quyền, traversal/ZIP symlink, checksum round-trip
trong RAM, QA gate và tính tái lập plan. Không có ảnh được nhập trong các kiểm thử.

Chưa có archive/receipt Kaggle chính thức được cung cấp để xác minh upstream;
chưa có xác nhận quyền sử dụng/phân phối cho release mở rộng; chưa QA crop/mờ/nội dung
từng ảnh mới; chưa đóng gói/upload Drive hoặc cập nhật resolver/cache/mount runtime.
Không biến các phần thiếu này thành dữ liệu hay quyền dùng giả.

Đề xuất bước tiếp theo: người phụ trách duyệt nguồn/quyền và batch-001 trước.
Sau đó kiểm kê nguồn local, hoàn thành manifest, chạy dry-run, QA rồi mới cho phép
staging/import và tích hợp root ảnh độc lập ở một nhiệm vụ riêng.
