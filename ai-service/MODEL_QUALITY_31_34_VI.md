# Chất lượng model và quy trình đánh giá 3.1–3.4

Tài liệu này phân biệt **model chạy được**, **test phần mềm đạt**, và **chất lượng được đo bằng ground truth**. Không chuyển số test pass, confidence, độ ổn định hoặc proxy embedding thành Accuracy.

## 3.1 FashionNet

Checkpoint `models/fashionnet.pt` nạp strict state dict thành công: ảnh đầu vào 128×128, embedding 256 chiều, 54 loại/40 màu/24 họa tiết. API tái sử dụng kiến trúc và hàm chuẩn bị ảnh của CLI `test_fashionnet.py`, lấy embedding trước ReLU và L2-normalize đúng cách notebook đã export. Không tính lại hoặc ghi đè `product_emb.npy`.

Test trên ảnh local `uploads/ao.jpg` cho cùng kết quả và embedding qua các lần lặp; chuẩn L2 xấp xỉ 1, không có logit/vector không hữu hạn. Ví dụ Top 1 thực tế: Dress, confidence khoảng 0,17535. Đây là quan sát inference, **không phải nhãn thật** hay độ chính xác. Chưa có bộ ảnh sản phẩm local gắn đúng nhãn/nguồn/tập heldout để tính Accuracy/Macro-F1 hiện tại.

Notebook cũ chia train/validation theo product_code. History epoch 20 ghi acc_type=79,64%, acc_colour=72,78%, acc_pattern=74,50%; đó là số validation lịch sử, chưa tính lại và không chứng minh chất lượng SQL/Shopee/Lazada hiện tại. Checkpoint không chứa epoch/test provenance đầy đủ để gắn trực tiếp ba số này vào một đánh giá độc lập hiện tại.

Để đánh giá tiếp: thu ảnh sản phẩm có quyền sử dụng với product/variant/nguồn ổn định; reviewer xác nhận loại/màu/họa tiết, cho phép unknown/N/A; giữ các biến thể/cùng product family trong cùng nhóm. Khóa tập test theo family và kiểm tra domain/nguồn, ánh sáng, nền, loại ảnh. Báo top-1, top-3, Macro-F1/confusion theo task, support từng lớp, coverage khi cho phép abstention và khoảng tin cậy theo nhóm độc lập. Chỉ hiệu chỉnh confidence/ngưỡng trên validation, không dùng bộ demo để chọn ngưỡng.

Catalog lock hiện hỗ trợ tính toàn vẹn CSV–embedding và thứ tự ID; original H&M images/imgs.npy chưa có local để kiểm chứng độc lập toàn bộ semantic row mapping. Proxy nearest-neighbour/attribute agreement không thay thế đánh giá truy xuất do người dùng chấm.

## 3.2 Pose và 3.3 Seg

Đã chạy weights COCO local YOLOv8n-Pose/YOLOv8n-Seg trên ảnh official sample/crop có sẵn: ảnh không người, một người, nửa thân và nhiều người. Pose giữ 17 keypoint, trả đủ mọi người, không tự chọn người chính. Seg mask đúng kích thước ảnh sau EXIF, bool/PNG 0–255, có diện tích hợp lệ. Mô hình và thresholds không đổi.

Bổ sung xử lý output lỗi: detection arrays không đồng nhất; bbox đảo chiều/không hữu hạn; confidence NaN hoặc ngoài [0,1]; mask không hữu hạn hoặc lệch kích thước. API giữ trường hợp thiếu mask tường minh thay vì bịa mask. Seg API giới hạn 4 triệu pixel và tối đa 10 mask trả về để hạn chế bộ nhớ/response; metadata có thể trả mọi detection.

Chưa có annotation COCO keypoint hoặc person mask độc lập trong registry đánh giá ứng dụng hiện tại. `datasets/model_2_2_validation/manifest.json` vẫn rỗng. **Pose mAP/OKS và Seg mAP/IoU trong miền FashionAI: null/chưa đo.** Không lấy kết quả model làm ground truth hoặc gán nhãn hình thể từ crop của ảnh mẫu.

Để đánh giá tiếp:

1. Thu ảnh người có consent/quyền sử dụng, subject/group ID và các nhóm khó: thiếu khớp, đồ rộng, tay che thân, nhiều người, xoay/nghiêng, crop, nền và ánh sáng khác nhau. Không dùng cùng người cho development và test.
2. Annotation keypoint theo đúng 17 điểm COCO, visibility và bbox; reviewer độc lập/kiểm tra mẫu bất đồng. Annotation mask phải là vùng người nhìn thấy, không vẽ phần cơ thể bị quần áo che.
3. Khóa dataset/version/weights/thresholds và đánh giá mAP theo OKS cho Pose; mask mAP và IoU/Dice cho Seg, thêm recall/no-person false positives, nhóm khó, latency và lỗi bộ nhớ. Không lấy metrics công bố COCO làm metrics của ứng dụng.
4. Dùng pipeline registry [Model 2.2](validation/model_2_2/README.md) cho review/annotation visible outline và đánh giá proxy tương ứng; nó không thay thế annotation COCO đầy đủ hay nhãn 5 dáng. Các file `training/yolo_pose/train.py` và `evaluate.py` cũ vẫn chỉ là scaffold, chưa phải công cụ fine-tune/evaluate có dữ liệu đã duyệt.

## 3.4 Body Shape

Giữ ResNet18 reference classifier và preprocessing/checksum/label map đã khóa. Giữ nhánh MobileNetV3 BodyM tỷ lệ ở cổng cũ; không suy năm dáng từ hai tỷ lệ, không trộn logits/tỷ lệ để tạo confidence. Chưa tính lại MAE tỷ lệ trên RGB thật. Nhãn shape vẫn là tham khảo và `shape_verified=false`.

[Audit mới](validation/body_shape_rgb_evaluation_v1/audit_full_completion_20261101.json) xác nhận **0 nhãn RGB thật đáng tin cậy ở cả năm lớp**, protocol draft. Trusted Accuracy/F1 phải null. Số Accuracy 64,52% trên 31 nhãn nguồn lịch sử chỉ là mức khớp nhãn chưa xác minh; không dùng để tuyên bố đúng hình thể thật. Dấu hiệu overfitting và sai khác softmax cao vẫn cần xử lý bằng dữ liệu độc lập, không tăng confidence để vượt demo.

Quy trình hiện có đã được kiểm thử, không xây lại:

1. Đọc `datasets/body_shape_classification/protocol.json`, nhờ người phụ trách chuyên môn chốt phạm vi/định nghĩa/quy tắc biên, evidence và approvals. Không tự đặt ngưỡng hình thể rồi đánh dấu protocol approved.
2. Đăng ký ảnh RGB thật có quyền sử dụng, subject ID giả danh/leakage group, SHA256 ảnh, đo đạc gắn đúng subject nếu dùng nhãn hình thể, và hai reviewer độc lập theo schema hiện có. [Hướng dẫn registry](data_prep/body_shapes/README.md).
3. Review view/clothing/occlusion/shape visibility độc lập trước khi xem prediction. Giữ nhãn tham chiếu thủ công và nhãn đo đạc verified thành hai mức chứng cứ khác nhau; không tự nâng loại thứ nhất thành loại thứ hai.
4. Khóa split theo subject/nguồn/thời gian, tách development/validation/test và kiểm tra trùng ảnh/người. Tạo review checksum-bound bằng CLI hiện có, đối chiếu source/results hashes.
5. Chấm `unknown` như abstention; không loại nó khỏi mẫu số. Báo confusion 5×6, coverage, Accuracy, selective accuracy, Macro-F1 và support từng lớp. Lớp thiếu mẫu giữ `not_evaluated`/null, không tự điền 0% hoặc 100%.

```powershell
.\.venv\Scripts\python.exe -X utf8 -B evaluate_body_shape_rgb.py audit --output validation/body_shape_rgb_evaluation_v1/NEW_AUDIT.json
.\.venv\Scripts\python.exe -X utf8 -B evaluate_body_shape_rgb.py prepare-review --results uploads/ai_stylist_v2/EXISTING_RUN/results.json --output validation/body_shape_rgb_evaluation_v1/NEW_REVIEW.json
.\.venv\Scripts\python.exe -X utf8 -B evaluate_body_shape_rgb.py score --results uploads/ai_stylist_v2/EXISTING_RUN/results.json --review validation/body_shape_rgb_evaluation_v1/REVIEWED_FILE.json --output validation/body_shape_rgb_evaluation_v1/NEW_SCORE.json
```

Path NEW/EXISTING ở ví dụ là chỗ nhóm điền dữ liệu thực, không phải artifact đã được tạo hay nhãn đã được review. Chi tiết [đánh giá RGB hiện có](validation/body_shape_rgb_evaluation_v1/README_VI.md) và [đánh giá tham chiếu/A-B](validation/quality_assessment_v1/README_VI.md).

Đồ rộng/che khuất/tư thế có thể làm reference classifier nhầm ngay cả khi cổng RGB cho qua. Lặp lại cùng dự đoán chỉ kiểm tra tính ổn định kỹ thuật. Hiện chưa có đủ dữ liệu để chọn fine-tune mới, so sánh Accuracy mới/cũ hay khẳng định độ tin cậy đã hiệu chỉnh.
