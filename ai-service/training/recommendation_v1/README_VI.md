# Recommendation Model riêng — pipeline offline v1

Đã chuẩn bị code train/evaluate, **chưa train model dự án** vì chưa có nhãn relevance đáng tin cậy. Baseline đa nguồn đang phục vụ HTTP được giữ nguyên. Công cụ này không tạo nhãn từ heuristic, prediction dáng, FashionNet, click giả hay sản phẩm mock.

## Model và phạm vi

Mô hình đầu tiên là linear pairwise ranker, học sáu trọng số trên tín hiệu khớp `product_types`, `colours`, `patterns`, `keywords`, `styles`, `occasions` giống baseline 3.5. Không dùng source/ID làm feature; không dùng embedding H&M cho mã ngoài; không dùng nhãn dáng chưa xác minh. Đây là thí nghiệm supervised nhỏ chạy CPU, chưa phải encoder cá nhân hóa hoặc mô hình ảnh đa phương thức.

Từ các **điểm relevance do con người đánh giá**, train lấy các cặp có điểm khác nhau trong cùng query, tối ưu logistic pairwise loss + L2. Query phải có ít nhất hai ứng viên, tất cả đã được chấm độc lập và ít nhất hai mức điểm khác nhau. Không có nhãn cho một item thì preflight từ chối query; không tự coi item đó là negative. Giới hạn tối đa một triệu cặp ứng viên trước khi cấp phát ma trận.

Hyperparameter cố định trong code: learning rate 0,1, L2 0,01, tối đa 200 epoch, patience 20; chọn epoch theo validation NDCG@10. Test không tham gia optimizer hoặc chọn checkpoint. Feature binary không fit scaler trên test. Nếu feature không phân biệt được các cặp đã chấm, train bị chặn để tránh tạo model không có tín hiệu.

## Manifest dữ liệu

Sao chép `dataset.template.json` vào một thư mục **mới** trong `ai-service`, rồi bổ sung dữ liệu thật. Template hiện rỗng, protocol draft và không thể train. Không chỉnh dataset/checkpoint cũ. Mọi path evidence tương đối với thư mục manifest và phải ở trong thư mục đó; file không rỗng, có SHA256 khớp. Tất cả timestamp ISO-8601 có timezone.

| Nhóm | Field cần có |
|---|---|
| Root | `schema_version=1`, `purpose="human_recommendation_supervision"`, `protocol`, `product_snapshots`, `queries`, `labels`, `splits` |
| `protocol` | `status="approved"`, `approved_by`, `approved_at`, `rubric`, `evidence_path`, `evidence_sha256` |
| Mỗi `product_snapshots[]` | `snapshot_id` string duy nhất, `captured_at`, `rights_confirmed=true`, evidence, `products` theo contract 3.5 |
| Mỗi `queries[]` | `query_id` string duy nhất, `user_id` giả danh, `occurred_at`, `snapshot_id`, `candidate_keys` string[], `preferences` object, `consent_confirmed=true`, evidence |
| Mỗi `labels[]` | `query_id`, `product_key`, `relevance` int 0..3, `origin="human_review"`, `status="reviewed"`, `reviewer_id`, `reviewed_at`, evidence |
| `splits` | `train`, `validation`, `test`: mỗi field là danh sách query_id, không trùng, bao phủ tất cả query |

Relevance: 0=đã chấm là không liên quan, 1=yếu, 2=liên quan, 3=rất liên quan. Cần người phụ trách duyệt rubric, nguồn, evidence và chất lượng nhãn thực tế; một cờ `reviewed` hoặc hash **không chứng minh** người chấm trung thực hay nhãn đúng. Nếu có nhiều reviewer bất đồng, giải quyết bằng quy trình có lưu chứng cứ trước khi tạo một nhãn cuối cho query/item; pipeline không tự lấy trung bình hoặc majority label.

Mỗi candidate phải xuất hiện trong snapshot, `availability=available`, không trùng khóa. Snapshot không được mới hơn thời điểm query; review không được trước query. ID người dùng giữa ba tập phải rời nhau, đồng thời thời gian train < validation < test. Đây là kiểm thử cold-user theo thời gian. Không suy ID người dùng/nhóm từ tên file. Các phiên hoặc ảnh cùng người cần được nhóm về một `user_id` trước khi chia tập.

Hợp lệ cấu trúc chưa đủ kết luận số mẫu/độ phủ có ý nghĩa. Người duyệt cần xem phân bố nguồn, loại sản phẩm, sở thích, thời gian, vị trí hiển thị và selection bias. Các sản phẩm giống nhau qua nhiều nguồn cần được audit riêng; v1 chưa có nhận diện near-duplicate qua nguồn. V1 đánh giá trên tập ứng viên đã được chấm đầy đủ, không tuyên bố recall trên toàn bộ catalog hoặc hiệu quả kinh doanh.

## Lệnh chạy

Tại `ai-service`:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m training.recommendation_v1.pipeline preflight --manifest training/recommendation_v1/dataset.template.json --output validation/recommendation_training/preflight_NEW.json
```

Exit 2 và `status=blocked` là kết quả dự kiến khi thiếu dữ liệu; không phải test phần mềm thất bại. Output luôn dùng tên mới, không ghi đè.

Sau khi có dataset thật đã được kiểm tra, người khác với các reviewer relevance chuẩn bị file approval riêng, gồm `status="approved"`, `manifest_sha256` lấy từ preflight, `reviewed_by`, `reviewed_at`, `evidence_path`, `evidence_sha256`. Evidence của approval tương đối với thư mục file approval. Không điền sẵn người duyệt, chữ ký hoặc nhãn giả trong template.

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m training.recommendation_v1.pipeline train --manifest datasets/NEW_RECOMMENDATION/manifest.json --approval datasets/NEW_RECOMMENDATION/training_approval.json --output models/recommendation_v1/NEW_RUN
.\.venv\Scripts\python.exe -X utf8 -B -m training.recommendation_v1.pipeline evaluate --manifest datasets/NEW_RECOMMENDATION/manifest.json --run models/recommendation_v1/NEW_RUN
```

Các path NEW ở trên chưa tồn tại, chỉ là vị trí để nhóm điền sau khi thu dữ liệu thật. Lệnh train kiểm tra toàn bộ điều kiện **trước khi tạo thư mục model**. Lưu `model.json` bằng JSON, feature version, weights, manifest/approval/code hashes và `deployment_status=offline_candidate_not_deployed`. Không pickle hay thay model đang chạy.

Evaluate so sánh model mới với sáu trọng số baseline hiện hành trên cùng query/candidate test, cùng tie-break theo ID, cùng chính sách `body_shape=unknown`; báo macro NDCG@10, Recall@10, MRR@10 và delta. Tạo lock trước khi đánh giá để ngăn chạy test nhiều lần chọn model. Nếu dữ liệu/code thay đổi từ lúc train, evaluate từ chối. Không sửa/xóa lock; cần thí nghiệm mới và tập heldout độc lập khi phát triển tiếp.

Hiện không có `model.json` đã train hoặc `test_comparison.json` thật. Vì vậy không có con số cải thiện model mới so với baseline. Kiểm thử toán metric/gradient và validator dùng fixture phần mềm tạm; không xuất checkpoint hay dùng fixture làm bằng chứng chất lượng.

## Việc cần Backend và nhóm dữ liệu

Backend cần lưu product snapshot và impression thật: request/query ID, user/session giả danh, thời gian, product_key, vị trí, tập ứng viên, preferences, phiên bản engine. Thu click/save/like/purchase nếu được phép nhưng không tự chuyển chúng thành relevance cho pipeline human-review này. Bổ sung consent, nguồn/giấy phép dữ liệu và rubric đánh giá do con người duyệt.

Sau khi có model tốt hơn baseline trên heldout và review lỗi/độ phủ, mới thiết kế serving adapter hoặc A/B test. Pipeline hiện không tự triển khai model và không thay các API đang hoạt động.
