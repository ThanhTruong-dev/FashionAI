# Chuẩn bị dataset P0 — không tự train

Phiên bản tạo ngày 07/11/2026:

- `datasets/body_shape_p0_v3_20261107`: ảnh tham khảo cách ly, không có ảnh được duyệt để train.
- `datasets/recommendation_body_shape_v2_p0_20261107`: snapshot development, tách legacy-test khỏi final-test độc lập.

Chạy từ `ai-service` với Python của `.venv`. Các lệnh dưới đây chỉ kiểm tra:

```powershell
.\.venv\Scripts\python.exe -B -m training.dataset_p0.prepare verify-body --dataset datasets/body_shape_p0_v3_20261107
.\.venv\Scripts\python.exe -B training/recommendation_scorer_v1/train_and_evaluate.py preflight --dataset datasets/recommendation_body_shape_v2_p0_20261107
```

Lệnh chuẩn bị `body --output ...` và `recommendation --output ...` chỉ tạo thư mục mới, từ chối ghi đè. Dữ liệu gốc và checkpoint không được sửa.

## Body Shape

`reference_images` chỉ dùng duyệt, không được chuyển trực tiếp vào train. `candidate_split` là kế hoạch theo nhóm nguồn, không phải split đã phê duyệt hay test độc lập. `approved_images/train`, `validation`, `test` đều rỗng.

Mở `review.html`, ưu tiên lọc **Nhóm nhãn mâu thuẫn**, hoặc dùng `priority_review.csv`. Có thể giữ pending/uncertain, loại khỏi phiên bản mới hoặc duyệt nhãn tham khảo. Điền người duyệt, nguồn ảnh gốc, SHA-256, nhóm nguồn/người và bằng chứng giữ tỷ lệ nếu thực sự có. Xuất JSON để giữ quyết định gắn với hash manifest. Nhãn nguồn hoặc dự đoán model không tự trở thành nhãn được duyệt.

Chưa có ảnh trước Stretch hoặc kích thước gốc xác thực. Không tự kéo ngược ảnh vuông, không lấy bbox người làm kích thước gốc, không dùng generative fill. `letterbox_original` giữ tỷ lệ của ảnh đầu vào đã được kiểm chứng; nó không phục hồi được tỷ lệ bị mất trước đó. Unit test kiểm tra đúng scale đồng đều và padding trên ảnh tổng hợp, không được tính thành số ảnh thật đã khôi phục.

Khi có ảnh gốc/review, cần phát hành **phiên bản kế tiếp**: đối chiếu hash/provenance, gộp nhóm nguồn/người và ảnh trùng trước split, xác nhận nhãn/geometry, rồi mới tạo derived images. Không sửa manifest V3 đã gắn với quyết định review. Những ảnh/nhóm đã được xem trước chỉ làm development/audit, chưa phải final-test mới. Hiện không có lệnh tự nhập review để đưa ảnh vào train.

## Recommendation

`splits_manifest.json` gắn SHA-256 với từng snapshot. Membership hiện tại: train 400 cặp/80 sản phẩm; validation 50/10; legacy_test 40/8; final_test 0. 10 nhãn null nằm trong pending. Manifest thiết kế V1 425/25/50 không được chỉnh đè; bản mới ghi rõ reconstruction thực tế.

Entrypoint cũ được thay bằng CLI có subcommand, không còn chạy train khi gọi không tham số. Nếu sau này có chỉ thị train riêng, subcommand `train` còn đòi `--authorize-training` và output là thư mục chưa tồn tại dưới `models/recommendation_scorer_runs`. Mặc định không ghi vào scorer đang phục vụ API.

Preprocessing chỉ fit train; selection dùng validation Macro-F1 cố định ba lớp. Không transform/evaluate legacy hoặc final test để chọn model. Validation hiện chứa nhãn AI-assisted nên cần giữ cảnh báo này khi đánh giá chất lượng.

Final evaluation tách riêng: cần dataset mới với sản phẩm/family/pixel chưa có trong development hoặc 100 sản phẩm đã lộ; nhãn human reviewed, blind với model, provenance/reviewer đầy đủ; đủ năm shape queries và ba lớp suitability. Cần `--authorize-final-evaluation`, kiểm checksum model/preprocessor đã seal và ghi marker độc quyền để không âm thầm đánh giá lại test. Với bản V2 hiện tại, final-test rỗng nên lệnh phải bị chặn. Không đổi tên legacy-test để vượt chặn.

Không có thao tác fit model thật, cập nhật checkpoint, database hay Git trong đợt chuẩn bị này.
