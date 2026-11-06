# Woman Body Shape v3 — bản rà soát cleaned_v1

Đây là bộ dữ liệu để chuẩn bị một baseline thử nghiệm trên **nhãn tham khảo**.
Không có nhãn được xác thực bằng số đo; chưa chứng minh độc lập theo người.
Không train model trong quy trình này. Không thay đổi FashionNet hoặc code/weights YOLO.

## Mở kết quả đang có

Từ thư mục gốc FashionAI, PowerShell:

```powershell
Set-Location .\ai-service
.\.venv\Scripts\python.exe -B .\prepare_roboflow_cleaned.py check
Invoke-Item .\datasets\body_shape_classification\cleaned_v1\review\index.html
Get-Content .\datasets\body_shape_classification\cleaned_v1\reports\summary.md -Encoding UTF8
```

`check` chỉ đọc: đối chiếu mọi file raw, ảnh bản sao, nhãn thư mục và nhóm split.
Trang HTML dùng ảnh local trong raw, không tải ảnh lên dịch vụ ngoài. Có ảnh đại
diện, lý do chờ và bằng chứng từng cặp. Cờ tự động là **yêu cầu rà soát**, không
khẳng định ảnh sai. Người xem phải kiểm tra lại trên ảnh lớn/hồ sơ nguồn.

## Các file quan trọng

```text
datasets/body_shape_classification/
  raw_roboflow/                     # giữ nguyên toàn bộ 1.250 ảnh + README
  cleaned_v1/
    train/<nhãn>/*.jpg              # bản sao độc lập, giữ nguyên byte ảnh đã chọn
    valid/<nhãn>/*.jpg
    test/<nhãn>/*.jpg
    audit.json                     # ảnh/hash, nhóm tên, quan hệ và phương pháp
    quality.json                   # YOLO Pose local, keypoint và cờ chất lượng
    review_additions.json          # đánh dấu nội dung bổ sung, ràng buộc SHA256
    manifest.json                  # phân hoạch từng file raw: giữ/loại/chờ
    source_groups.json             # nhóm nguồn + split được dành trước
    exclusions.json                # bản sao xác nhận và biến thể không được copy
    review_queue.json              # ảnh/cặp cần người kiểm tra, mâu thuẫn nhãn
    checksums.json                 # hash raw, ảnh copy và code
    reports/summary.json
    reports/summary.md
    review/index.html
```

Dataset và hồ sơ local bị Git bỏ qua theo cấu hình sẵn có. Code, tài liệu và hai
file `roboflow_v3_*review*.json` nằm ngoài datasets để có thể chia sẻ quy trình.
Không dùng `manage_body_shape_dataset.py check` để đánh giá bộ này: manifest của
công cụ đó yêu cầu nhãn có hồ sơ đo và protocol được phê duyệt, là mục đích khác.

## Quy tắc thực tế

1. Hash toàn bộ raw trước/sau các giai đoạn. Mọi thay đổi, file thiếu hoặc file
   thêm đều chặn tái sử dụng kết quả cũ. Output phải nằm trong ai-service, tách
   khỏi raw; không ghi đè phiên bản đã tạo, không hard-link ảnh tới raw.
2. Gom filename trước `.rf.<hash>`. Chỉ chọn một bản có sẵn mỗi nhóm. Các bản
   train cũ vốn đã augmentation; không thể suy ngược chính xác ảnh gốc hoặc
   khẳng định bản chọn là ảnh chưa tăng cường. **Không tạo augmentation mới.**
3. Tìm pixel trùng chính xác; pHash/dHash xét cả lật; SIFT/RANSAC xét toàn bộ
   ảnh đại diện, bổ sung crop/ảnh con/nền lặp. Ghi tham số trong audit.json.
4. Chỉ loại bản sao khỏi phần copy khi pixel trùng hoặc đã có quyết định rà soát
   trực quan ràng buộc hash. Ví dụ pear_57/58 và hourglass_11/68.
5. Cùng nội dung nhưng khác nhãn: chờ kiểm tra **cả hai**, không chọn nhãn mới.
   Trường hợp đã biết: inverted_triangle_30 và rectangle_52.
6. Cặp chỉ nghi cùng nguồn chưa được giải quyết: giữ nguyên raw, tạo bằng chứng,
   đưa ảnh đại diện vào hàng chờ; không tự xác nhận là bản sao. Gom nhóm nguồn
   thận trọng để cả khi duyệt sau này cũng không đưa chúng sang các tập khác.
7. YOLO Pose chỉ sàng lọc số người/keypoint và độ đầy đủ khung. Thiếu keypoint,
   nhiều người, không có mốc mặt hoặc bbox chạm mép: chờ người đánh giá. Không
   dùng các cờ này để tính tỷ lệ hoặc suy nhãn dáng người. Việc có keypoint mặt
   không phải nhận diện danh tính. Không chạy nhận dạng khuôn mặt.
8. Bổ sung đánh dấu trực quan ảnh ghép, nhiều người nền, cắt người, quay lưng,
   ảnh nghiêng và người nhỏ. Có thể vẫn còn trường hợp thuật toán bỏ sót.
9. Union các quan hệ nguồn theo tính bắc cầu. Phân nhóm với seed 42, tỷ lệ yêu
   cầu 70/15/15; cân bằng riêng mẫu được giữ và mẫu chờ theo nhãn tham khảo.
   Tỷ lệ thực tế chỉ gần đúng do giữ nguyên nhóm. Split cũ chỉ là provenance.
10. Chỉ copy ảnh được giữ vào train/valid/test. Không crop, resize, đổi màu hoặc
    đổi nhãn trong lúc copy. File đã loại/chờ vẫn còn ở raw và trong báo cáo.

`reviewer: codex_visual_content_review` là rà soát nội dung ảnh của trợ lý, không
phải hội đồng người gán nhãn hay xác nhận số đo. Các file quyết định ghi lý do,
ảnh liên quan và SHA256; không dùng chúng để nâng nhãn thành `verified`.

## Hiểu các con số

Trong summary.json, `status_counts` phân loại mỗi file raw đúng một lần:

- `included_reference_label`: ảnh được copy vào một split.
- `excluded_existing_augmentation_variant`: bỏ chọn biến thể khác cùng tên nguồn.
- `excluded_confirmed_duplicate`: không copy nội dung trùng đã xác nhận, kể cả
  các biến thể của nguồn bị trùng; không xóa file gốc.
- `pending_review`: ảnh đại diện chưa được copy vì có cờ cần kiểm tra.

Tổng bốn trạng thái bằng số ảnh raw. `pending_reason_counts_nonexclusive` có thể
lớn hơn số ảnh chờ vì một ảnh có nhiều lý do. Review queue liên kết đầy đủ raw
siblings của mỗi nguồn thông qua manifest/audit, dù chỉ trình bày ảnh đại diện.

`source_components_included` là **ước tính nhóm nguồn**, không phải số người.
`baseline_loader_ready` chỉ nói có dữ liệu cho cả 5 nhãn trong cả ba tập. Nó không
xác nhận nhãn đúng, đủ mẫu thống kê hoặc độc lập theo người.
`official_finetuning_ready` và `labels_measurement_verified` luôn false ở bước này.

## Tạo một phiên bản mới khi có quyết định rà soát mới

Không sửa raw, không sửa cleaned_v1 sau khi đóng băng. Ví dụ tái lập cleaned_v2:

```powershell
.\.venv\Scripts\python.exe -B .\prepare_roboflow_cleaned.py --output .\datasets\body_shape_classification\cleaned_v2 audit
.\.venv\Scripts\python.exe -B .\prepare_roboflow_cleaned.py --output .\datasets\body_shape_classification\cleaned_v2 quality
Copy-Item -LiteralPath .\data_prep\body_shapes\roboflow_v3_review_additions.json -Destination .\datasets\body_shape_classification\cleaned_v2\review_additions.json
.\.venv\Scripts\python.exe -B .\prepare_roboflow_cleaned.py --output .\datasets\body_shape_classification\cleaned_v2 build --seed 42
.\.venv\Scripts\python.exe -B .\prepare_roboflow_cleaned.py --output .\datasets\body_shape_classification\cleaned_v2 check
```

Các lệnh audit/quality/build từ chối ghi đè file đã có. Giai đoạn quality dùng
weights Pose local, không tải/cài tự động. Nhãn mâu thuẫn vẫn cần hồ sơ độc lập;
không sửa JSON để cưỡng ép đưa vào train. Một quyết định `distinct_content` chỉ
gỡ nghi trùng của cặp đã xem; nhóm nguồn vẫn giữ chung split thận trọng.

Trước khi thử nghiệm model, khóa phiên bản split. Không đổi seed để lựa chọn kết
quả test đẹp. Nếu sau này có ảnh gốc chưa augmentation, ưu tiên lập bộ mới từ
ảnh đó rồi mới augmentation trên train.

## Kiểm thử và giới hạn

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_roboflow_cleaning.py -v
```

Test dùng ảnh tạm giả lập để kiểm tra code, không phải bằng chứng trên người thật.
Còn thiếu: subject/source/session ID đáng tin cậy, đo cơ thể/protocol, xác minh
nguồn từng ảnh, rà nhãn và đánh giá ngoài dataset. Có thể còn ảnh cùng người hoặc
bối cảnh không được phát hiện. Quần áo rộng và tư thế vẫn gây sai lệch.
Baseline nếu chạy sau này chỉ đánh giá kỹ thuật trên nhãn tham khảo; chưa đo
độ chính xác nhận dạng dáng cơ thể thật. Chưa chạy baseline hoặc fine-tuning.
