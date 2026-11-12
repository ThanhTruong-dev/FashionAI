# Bộ kiểm chứng nhỏ Model 2.2 — chưa phải dataset train

Dataset thật hiện rỗng. Công cụ không tự tải ảnh, không sao chép `body.jpg`,
không dùng fixture tổng hợp làm bằng chứng người thật và không sinh nhãn 5 dáng.
Không chỉnh model, ngưỡng suy luận, FashionNet hoặc Pose trong bước này.

## Cấu trúc

```text
ai-service/
  validation/model_2_2/       Mẫu và hướng dẫn có thể đưa vào Git
    metadata.template.json
    annotation.template.json
    acceptance_criteria.json
  datasets/model_2_2_validation/   Dữ liệu local, đã bị .gitignore gốc bỏ qua
    manifest.json
    images/
    annotations/
      masks/
    permissions/
    runs/
    reports/
```

Mẫu không phải dữ liệu đã thu thập. `manifest.json` có `items: []`. Các thông tin
quyền sử dụng, nguồn ảnh và người chấm do người quản lý xác nhận; công cụ chỉ
kiểm tra khai báo đầy đủ, không tự xác minh giấy phép hay ảnh có phải ảnh AI không.
Không có trường nhãn dáng người. Chỉ có quyết định thủ công: `estimate`, `reject`,
`uncertain` về việc có thể ước lượng đường viền theo điều kiện của nguyên mẫu.

## Chọn 20–30 ảnh thật

Ưu tiên ảnh tự chụp người trưởng thành tình nguyện, đồng ý dùng cho mục đích
kiểm chứng của nhóm. Hoặc dùng ảnh đã được cấp phép/cho phép đúng phạm vi này.
Ghi nguồn, căn cứ cho phép và phạm vi sử dụng; lưu bằng chứng local trong
`permissions/` nếu có. Không coi ảnh tìm thấy trên mạng hoặc ảnh có sẵn trong
`uploads/` là mặc nhiên được phép. Không tự công khai ảnh/metadata người tham gia.
Đặt mã `subject_001`, không cần tên thật hay số đo cơ thể.

Một phương án 26 ảnh:

| Nhóm (`group`) | Số ảnh | Mục tiêu |
|---|---:|---|
| `eligible` | 12 | Chính diện, toàn thân, áo ôm vừa, tay tách thân, sáng rõ |
| `arms_near` | 4 | Tay sát thân, gồm trường hợp có/không có khoảng nền rõ |
| `arms_occluded` | 3 | Tay thực sự che bụng/eo/hông |
| `view_tilt` | 3 | Xoay người, nghiêng hoặc quay lưng |
| `loose_clothing` | 2 | Áo rộng/áo khoác che đường viền |
| `cropped_or_poor_image` | 2 | Thiếu đầu/chân, ảnh tối hoặc mờ |

Ít nhất 5 người; thay đổi nền, ánh sáng, trang phục. Không lấy nhiều frame gần
như giống hệt nhau để tăng số lượng. Có thể có nhiều ảnh của cùng một người,
nhưng giữ toàn bộ ảnh người đó trong cùng một tập.

Chọn trước khoảng 8–10 ảnh `holdout` (ít nhất 4 ảnh người chấm cho là ước lượng
được và 4 ảnh nên từ chối). Người trong holdout không xuất hiện ở `development`.
Development dùng để tìm lỗi. Không xem holdout rồi sửa ngưỡng cho vừa kết quả;
nếu đã dùng để sửa, cần một holdout mới để đánh giá lần cuối.

## Thêm ảnh và metadata

```powershell
Set-Location "C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service"
.\.venv\Scripts\python.exe -B .\manage_body_outline_dataset.py init

# Chỉ sau khi bạn đã xác nhận ảnh được phép dùng:
Copy-Item -LiteralPath "C:\AnhDuocPhep\anh_001.jpg" -Destination .\datasets\model_2_2_validation\images\img_001.jpg
.\.venv\Scripts\python.exe -B .\manage_body_outline_dataset.py add img_001 --file images/img_001.jpg
```

Lệnh `add` không tự xác nhận quyền/ảnh thật. Mở manifest và điền item vừa thêm:

- `image_kind`: `real_photo` chỉ khi biết đó là ảnh người thật.
- `include`: `true` để dùng; `false` để giữ hồ sơ nhưng loại khỏi mẫu đánh giá.
- `subject_id`, `split`: `development` hoặc `holdout`; `group` theo bảng trên.
- `source.kind`: `own_photo`, `licensed` hoặc `permission_granted`.
- `source.reference`, `source.usage_note`: nguồn và phạm vi cho phép; sau khi
  kiểm tra thật mới đặt `rights_status: confirmed`. Không dùng `pending` để chạy.
- `capture.view`: `front`, `side`, `back`, `unknown`.
- `capture.pose`: mô tả tư thế, ví dụ `standing_neutral`, `leaning`, `twisted`.
- `capture.full_body`: `yes`, `no`, `uncertain`.
- `capture.occlusion`: `none`, `mild`, `severe`, `uncertain`.
- `capture.arms`: `clear`, `near_body`, `over_torso`, `uncertain`.
- `capture.clothing_fit`: `fitted`, `loose`, `unknown`; `clothing_type`: mô tả áo/quần.
- `manual_review`: người chấm xem ảnh gốc trước khi xem dự đoán; ghi `reviewed`,
  mã người chấm, thời điểm ISO có múi giờ, `expected` và `reason_notes` độc lập.
  Ví dụ định dạng ngày: `2026-10-18T09:00:00Z`; phải điền thời điểm đánh giá thật.
- `second_review`: người thứ hai xem độc lập holdout, nhập `agree` hoặc `disagree`,
  mã người chấm khác. Không tự đặt đồng ý nếu chưa có người chấm thứ hai.
- `duplicate_review`: mặc định `pending`; chỉ đặt `distinct` sau khi xem những
  cặp công cụ nghi trùng và xác nhận chúng thực sự là ảnh khác nên giữ.

Ảnh có thể hợp lệ về định dạng nhưng không phù hợp để đo. Đó là mẫu âm hữu ích,
không phải lỗi dataset. Không đổi `view/clothing` sai thực tế để ép model trả tỷ lệ.

## Đánh dấu thủ công trên ảnh gốc

Chỉ cần tham chiếu rõ cho những ảnh người chấm cho là đo được. Với ảnh áo rộng,
tay che thân, đường viền không thấy: ghi `reject`/`uncertain`, không vẽ phần cơ thể
tưởng tượng sau áo/tay. Không mở overlay hoặc sao chép tọa độ YOLO làm ground truth.

```powershell
.\.venv\Scripts\python.exe -B .\manage_body_outline_dataset.py annotate img_001 --reviewer reviewer_a
```

Cửa sổ Tkinter dùng Python có sẵn, không tải/cài thư viện. Bấm lần lượt:

1. Bốn mốc vai trái ảnh, vai phải ảnh, hông trái ảnh, hông phải ảnh, được người
   đánh dấu ước lượng độc lập từ ảnh. Nếu không nhìn rõ mốc, để chất lượng chưa chắc.
2. Công cụ tính dải vai +3%, eo proxy 60%, hông 100% từ **mốc thủ công** này.
   Đây là cùng định nghĩa proxy cần kiểm chứng, không phải eo/hông giải phẫu.
3. Bấm mép trái rồi mép phải **đường viền trang phục/thân nhìn thấy** tại mỗi
   dải. Điểm sẽ bám theo y của dải. Không lấy mép ngoài tay nếu tay tách khỏi thân.
   Nếu không tách được tay/thân hoặc mép áo bị che, chọn `Chưa chắc`.
4. Dùng `+/-` để zoom, thanh cuộn để di chuyển; Backspace hoàn tác. Chỉ chọn
   `Rõ` khi đã kiểm tra, rồi S lưu. Esc thoát không lưu. Không ghi đè annotation cũ.

Tham chiếu lưu `annotations/img_001.json`, gắn hash ảnh và tọa độ pixel **sau
xoay EXIF**. GUI chưa được chấm thủ công trên dataset thật vì chưa có ảnh.
Nếu không dùng GUI, có thể điền `annotation.template.json` theo cùng định nghĩa,
nhưng phải dùng công cụ xem pixel và tọa độ ảnh đã xoay EXIF đúng.

Tùy chọn: vẽ mask toàn người thủ công bằng công cụ chỉnh ảnh, cùng kích thước ảnh
đã xoay EXIF; trắng = người/trang phục nhìn thấy, đen = nền. Lưu vào
`annotations/masks/`, điền `person_mask_path`. Không sao chép mask YOLO.
IoU mask là chỉ số phụ, không thay thế đánh giá cục bộ vai/eo/hông.

## Kiểm tra và chạy model sau khi đã có ảnh

```powershell
# Chỉ đọc, chưa chạy YOLO:
.\.venv\Scripts\python.exe -B .\manage_body_outline_dataset.py check

# Chỉ khi đủ khai báo quyền, ảnh thật và đánh giá độc lập:
.\.venv\Scripts\python.exe -B .\manage_body_outline_dataset.py run --split development

# Đánh giá cuối khi đã cố định phương pháp/ngưỡng, không chỉnh tiếp theo holdout:
.\.venv\Scripts\python.exe -B .\manage_body_outline_dataset.py run --split all

# Thay tên thư mục bằng run mà lệnh trên in ra:
.\.venv\Scripts\python.exe -B .\manage_body_outline_dataset.py report --run .\datasets\model_2_2_validation\runs\run_TEN_THUC_TE
```

`check`: kiểm tra đọc ảnh/EXIF/giới hạn dung lượng, metadata, SHA256 file, hash pixel
và dHash 64-bit. dHash gần nhau (Hamming <=5) chỉ là **nghi trùng**, có thể báo
nhầm hoặc bỏ sót ảnh crop/đổi màu; không tự xóa hoặc tự chọn ảnh cần giữ.
Trùng chính xác chặn chạy. Loại một ảnh khỏi mẫu bằng `include:false`, không cần xóa.
Kiểm tra người trùng giữa development/holdout cũng chặn chạy.

`run`: load hai model một lần, không train. Mỗi ảnh lưu overlay, mask nếu có và
JSON; `index.json` ghi hash ảnh/model/code, snapshot manifest và tiêu chí đã cố
định. Lỗi suy luận tách riêng `error`, không đổi thành `cannot_estimate`.
Không có ảnh thì không load model. Không có nhãn dáng người được sinh ra.

`report`: thống kê `estimated_visible_outline`, `cannot_estimate`, lỗi, lý do và
nhóm ảnh. Chỉ tính metric từ kết quả khớp hash; thay ảnh, manifest hoặc tham chiếu
sau run thì không được dùng kết quả cũ. Cần chạy một snapshot mới. Không sửa đánh
giá thủ công theo đầu ra model; nếu cần sửa sau khi đã xem thì không còn là holdout mù.

## Đủ tin cậy để bước tiếp chưa?

Tiêu chí trong `acceptance_criteria.json` là **mục tiêu thử nghiệm của dự án**,
không phải chuẩn độ chính xác khoa học. Chốt trước khi xem holdout:

- 20–30 ảnh thật, ít nhất 5 người, không trùng/lẫn người giữa hai tập.
- Đánh giá thủ công hoàn tất, không còn `uncertain`; holdout có người thứ hai đồng ý.
- Holdout ít nhất 4 mẫu đo được và 4 mẫu phải từ chối; không lỗi suy luận.
- Model đo được ít nhất 80% mẫu holdout đủ điều kiện, không chấp nhận mẫu phải từ chối.
- Ít nhất 4 lần thành công holdout có tham chiếu thủ công rõ; mọi lần thành công
  holdout đủ điều kiện đều phải có tham chiếu, không chỉ chọn những ảnh dễ chấm.
- Trung vị sai số tương đối của 3 tỷ lệ <=5%, sai số tỷ lệ lớn nhất <=10%.
- Sai lệch trung bình vị trí dải <=5% chiều cao vai–hông thủ công.

Thống kê kèm khoảng Wilson 95% và số mẫu. Zero lỗi trên vài ảnh không chứng minh
an toàn/độ chính xác cao; nhiều ảnh cùng người càng làm bằng chứng yếu hơn.
Tỷ lệ chấp nhận đơn thuần không phải accuracy: phải xem chấp nhận sai, từ chối
nhầm, sai số đường viền/vị trí và ảnh cụ thể. Chiều rộng thủ công tại dòng giữa
được so với trung vị dải model, nên còn khác biệt về định nghĩa cần ghi nhận.

Đạt pilot chỉ hỗ trợ quyết định **chuẩn bị dataset classifier có nhãn do người
gán theo định nghĩa thống nhất**. Báo cáo luôn giữ `ready_to_train_body_shape_classifier:false`:
20–30 ảnh kiểm chứng không phải dataset train 5 dáng và chưa có nhãn 5 dáng.
Không tự chuyển sang train. Dataset rỗng/mất tham chiếu không được báo đạt.

```powershell
.\.venv\Scripts\python.exe -B .\manage_body_outline_dataset.py report
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p "test_outline_validation*.py" -v
```

Lệnh report không chỉ định run báo rõ chưa có bằng chứng, không tự lấy ảnh thử
hoặc kết quả fixture tổng hợp để điền số liệu kiểm chứng người thật.
