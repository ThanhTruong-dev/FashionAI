# BÁO CÁO KIỂM TRA DỮ LIỆU & CHUẨN BỊ BENCHMARK FINAL-TEST
**Dự án:** FashionAI — Recommendation V2  
**Thời gian lập:** 14/11/2026  
**Trạng thái kiểm tra:** **CONDITIONAL PASS (ĐẠT CÓ ĐIỀU KIỆN)**  
**Số mẫu đủ điều kiện nghiêm ngặt hiện tại (`human_verified = true`):** **5 / 100 mẫu**  
**Số mẫu đã hoàn tất xem xét & có nhãn duyệt (`draft_label`):** **100 / 100 mẫu**

---

## 1. TỔNG QUAN & KẾT QUẢ KIỂM TRA DỮ LIỆU (PHẦN 1)

Đã kiểm tra 3 file xuất tại thư mục [exports/](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/exports/):
1. [final_test_reviewed_2026-11-14T04-12-22.csv](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/exports/final_test_reviewed_2026-11-14T04-12-22.csv)
2. [final_test_reviewed_2026-11-14T04-12-24.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/exports/final_test_reviewed_2026-11-14T04-12-24.json)
3. [final_test_audit_log_2026-11-14T04-12-25.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/exports/final_test_audit_log_2026-11-14T04-12-25.json)

### 1.1. Kết quả kiểm tra tính toàn vẹn 100 cặp mẫu (`pair_id`)
* **Tổng số mẫu:** Đủ **100 / 100 mẫu** (`FINAL_TEST_001` đến `FINAL_TEST_100`).
* **Trùng lặp ID:** **0 mẫu trùng** (100 ID phân biệt duy nhất).
* **Bảo toàn thứ tự:** Thứ tự các `pair_id` trong file CSV và JSON khớp chính xác 100% với danh sách gốc [final_test_pairs_100.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/final_test_pairs_100.json).

### 1.2. Đối chiếu nhãn AI đề xuất và quyết định duyệt của con người
Toàn bộ 100 mẫu đều đã được người dùng xem xét trực tiếp trên giao diện Review (`viewed = true` cho cả 100 mẫu qua 10 lượt chuyển trang trong audit log):
* **Nhãn được người dùng đồng ý (`accepted`):** **95 mẫu**. Người dùng đã xem ảnh, tên sản phẩm và đồng ý với đề xuất của AI.
* **Mẫu AI đánh dấu `uncertain` ban đầu:** Gồm đúng **5 mẫu** thuộc sản phẩm `0631607001` (Fine-knit top, ảnh chụp góc lưng/sau nên AI thiếu góc nhìn trực diện phía trước).
* **Xử lý mẫu `uncertain`:** Người dùng đã trực tiếp đánh giá và gán nhãn thủ công (`corrected`) cho cả 5 mẫu này, không có trường hợp nào bị hệ thống tự động suy đoán hoặc gán nhãn tùy tiện:
  - `FINAL_TEST_041` (apple): AI đề xuất `uncertain` $\rightarrow$ Người dùng chọn nhãn `1` (Neutral).
  - `FINAL_TEST_042` (pear): AI đề xuất `uncertain` $\rightarrow$ Người dùng chọn nhãn `2` (Flattering).
  - `FINAL_TEST_043` (hourglass): AI đề xuất `uncertain` $\rightarrow$ Người dùng chọn nhãn `1` (Neutral).
  - `FINAL_TEST_044` (rectangle): AI đề xuất `uncertain` $\rightarrow$ Người dùng chọn nhãn `1` (Neutral).
  - `FINAL_TEST_045` (inverted_triangle): AI đề xuất `uncertain` $\rightarrow$ Người dùng chọn nhãn `2` (Flattering).

### 1.3. Đối chiếu 3 chiều giữa CSV, JSON và Audit Log
* **Số lỗi bất nhất (Mismatches):** **0**.
* Dữ liệu giữa file CSV và JSON khớp nhau từng trường dữ liệu: `human_verified`, `human_label_0_1_2`, `decision_status`, `human_draft_label` / `draft_label`.
* Audit log ghi nhận 119 sự kiện minh bạch:
  - 10 sự kiện `samples_viewed` (100 mẫu đã hiển thị).
  - 95 sự kiện `human_accepted_ai`.
  - 7 sự kiện `human_corrected_ai` (người dùng tinh chỉnh các mẫu uncertain).
  - 1 sự kiện `batch_confirmed_human_verified` (5 mẫu được chọn checkbox và bấm nút xác nhận hàng loạt).

### 1.4. Phát hiện kỹ thuật quan trọng về trạng thái xác nhận
> [!WARNING]
> **Chỉ có 5 / 100 mẫu mang cờ `human_verified = true`:**
> - Trên giao diện review, thao tác nhấn **"Đồng ý"** hoặc **"Sửa nhãn"** đã lưu thành công lựa chọn vào `draft_label` và chuyển trạng thái sang `accepted` / `corrected`.
> - Tuy nhiên, cơ chế kích hoạt cờ xác nhận chính thức `human_verified = true` (đồng thời sao chép `draft_label` sang `human_label_0_1_2`) yêu cầu người dùng phải tích chọn ô checkbox bên trái và nhấn nút **"Xác nhận hàng loạt"**.
> - Trong phiên làm việc, người dùng mới chỉ tích chọn và bấm xác nhận hàng loạt cho **5 mẫu trên trang đầu tiên** (`FINAL_TEST_011`, `FINAL_TEST_012`, `FINAL_TEST_031`, `FINAL_TEST_041`, `FINAL_TEST_042`).
> - Do đó:
>   - Số mẫu có `human_verified = true` và `human_label_0_1_2 != null`: **5 mẫu**.
>   - Số mẫu có `human_verified = false` (nhưng đã có `draft_label`): **95 mẫu**.

---

## 2. TẠO DATASET FINAL-TEST CHÍNH THỨC (PHẦN 2)

Tuân thủ nghiêm ngặt nguyên tắc: **Chỉ lấy nhãn con người đã xác nhận chính thức làm Ground Truth**.

Đã tạo bộ Snapshot độc lập tại thư mục:  
[snapshot_final_test_official/](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/snapshot_final_test_official/)

### Danh mục file dataset trong Snapshot:
1. **[final_test_verified_ground_truth.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/snapshot_final_test_official/final_test_verified_ground_truth.json)** (và file CSV tương ứng):
   - Chứa đúng **5 mẫu** đã có `human_verified = true`.
   - Các mẫu này đủ điều kiện làm ground truth chuẩn mực không tranh chấp.
2. **[final_test_unverified_reviewed.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/snapshot_final_test_official/final_test_unverified_reviewed.json)**:
   - Chứa **95 mẫu** đã được người dùng xem và chọn nhãn duyệt (`draft_label`), nhưng chưa kích hoạt cờ `human_verified`.
   - Các mẫu này được cách ly riêng, không bị tự ý đưa vào ground truth.
3. **[final_test_all_100_reviewed.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/snapshot_final_test_official/final_test_all_100_reviewed.json)**:
   - Chứa đầy đủ **100 mẫu** với toàn bộ metadata, đề xuất AI ban đầu, giải thích, draft labels và audit trail phục vụ cho việc đồng bộ đầy đủ sau này.
4. **[snapshot_manifest.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/snapshot_final_test_official/snapshot_manifest.json)**:
   - Ghi nhận mã băm SHA-256 của các file nguồn, thông số thống kê phân bố và cam kết không rò rỉ dữ liệu.

### Thống kê phân bố nhãn & dáng người:
| Chỉ số | 5 Mẫu Strictly Verified | 95 Mẫu Unverified Reviewed | Toàn bộ 100 Mẫu (Draft View) |
| :--- | :--- | :--- | :--- |
| **Nhãn 0 (Not recommended)** | 2 (40.0%) | 23 (24.2%) | 25 (25.0%) |
| **Nhãn 1 (Neutral)** | 2 (40.0%) | 33 (34.7%) | 35 (35.0%) |
| **Nhãn 2 (Flattering)** | 1 (20.0%) | 39 (41.1%) | 40 (40.0%) |
| **Dáng Apple** | 3 mẫu | 17 mẫu | 20 mẫu |
| **Dáng Pear** | 2 mẫu | 18 mẫu | 20 mẫu |
| **Dáng Hourglass** | **0 mẫu** | 20 mẫu | 20 mẫu |
| **Dáng Rectangle** | **0 mẫu** | 20 mẫu | 20 mẫu |
| **Dáng Inverted Triangle** | **0 mẫu** | 20 mẫu | 20 mẫu |

### Cam kết bảo toàn dữ liệu (Safety Guarantee):
* Tập `Train` (245 mẫu) tại `prepared_v2/train.json`: **Không thay đổi** ($\Delta = 0$).
* Tập `Validation` (50 mẫu) tại `prepared_v2/validation.json`: **Không thay đổi** ($\Delta = 0$).
* Tập `Legacy Test` (100 mẫu) tại `prepared_v2/legacy_test.json`: **Không thay đổi** ($\Delta = 0$).
* Không có hiện tượng rò rỉ dữ liệu hay trùng lặp sản phẩm giữa Final-Test và các tập huấn luyện trước đó.

---

## 3. KIỂM TRA BENCHMARK HARNESS (PHẦN 3)

Đã xây dựng và kiểm thử thành công module Benchmark Harness tại:  
[benchmark_final_test_harness.py](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/training/recommendation_scorer_v1/benchmark_final_test_harness.py)

### 3.1. Đánh giá tính sẵn sàng của 3 mô hình
1. **RandomForest V1 Production:**
   - Preprocessor: [preprocessor.joblib](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/models/recommendation_scorer_v1/preprocessor.joblib) (230 features).
   - Checkpoint: [model.joblib](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/models/recommendation_scorer_v1/model.joblib).
   - Tốc độ suy luận: **~0.218 ms / mẫu**.
2. **LogisticRegression V2 Balanced:**
   - Preprocessor: [preprocessor.joblib](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/models/recommendation_scorer_runs/run_v2_clean_20261110/preprocessor.joblib) (236 features, bổ sung đặc trưng sở hữu trang phục song ngữ).
   - Checkpoint: [model.joblib](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/models/recommendation_scorer_runs/run_v2_clean_20261110/model.joblib).
   - Tốc độ suy luận: **~0.003 ms / mẫu** (nhanh gấp ~70 lần RandomForest).
3. **GradientBoosting V2 Weighted:**
   - Đã được huấn luyện và đánh giá trên tập Validation cùng các siêu tham số xác định (`n_estimators=100`, `learning_rate=0.05`, `max_depth=3`, `subsample=0.85`).
   - Kết quả đối chiếu trên tập Validation được ghi nhận tại [training_summary_v2.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/models/recommendation_scorer_runs/run_v2_clean_20261110/training_summary_v2.json): Macro-F1 = 0.6481, NDCG@3 = 0.9507.

### 3.2. Kết quả kiểm thử tích hợp Dry-Run
Harness đã vượt qua bài kiểm thử dry-run tích hợp trên tập validation với đầy đủ các phép đo:
* `Accuracy`
* `Balanced Accuracy`
* `Macro-F1` (chuẩn hóa trên 3 lớp: 0, 1, 2)
* `Precision, Recall, F1 từng lớp`
* `Confusion Matrix`
* `NDCG@3` (theo từng dáng người và trung bình)
* `Thời gian suy luận (latency ms)`

### 3.3. Tình trạng chạy Benchmark
> [!IMPORTANT]
> **ĐÃ TẠM DỪNG CHƯA CHẠY BENCHMARK FINAL-TEST CHÍNH THỨC:**
> 1. Tuân thủ tuyệt đối chỉ thị: *"Chưa chạy benchmark cho đến khi xác nhận dữ liệu hợp lệ"*.
> 2. Vấn đề giới hạn dữ liệu: Nếu chạy benchmark ngay trên **5 mẫu** đã xác nhận nghiêm ngặt:
>    - 3 dáng người (`hourglass`, `rectangle`, `inverted_triangle`) có **0 mẫu**.
>    - NDCG@3 yêu cầu xếp hạng top-3 sản phẩm phù hợp nhất cho từng dáng người. Khi không có mẫu, NDCG@3 cho 3 dáng người này sẽ bị `None` (không xác định), khiến kết quả benchmark bị khuyết tật nghiêm trọng.

---

## 4. KẾT LUẬN & KIẾN NGHỊ HÀNH ĐỘNG TIẾP THEO

### Kết luận đánh giá:
* **Kiểm tra tính toàn vẹn và sạch sẽ của dữ liệu:** **PASS** (100 mẫu duy nhất, 0 trùng lặp, thứ tự bảo toàn, đồng nhất CSV/JSON/Audit tuyệt đối).
* **Điều kiện số lượng mẫu cho Benchmark toàn diện:** **CHƯA ĐỦ ĐIỀU KIỆN (CONDITIONAL PASS)** do mới có 5 mẫu mang cờ `human_verified = true`, 95 mẫu còn lại đang ở trạng thái đã duyệt (`draft_label`).

### Hai phương án người dùng có thể lựa chọn:

* **Phương án A (Khuyến nghị): Đồng bộ xác nhận cho 95 mẫu đã duyệt**
  - Vì người dùng đã xem xét đầy đủ 100/100 mẫu trên UI và audit log đã ghi nhận rõ ràng việc chấp nhận 95 mẫu AI và sửa 5 mẫu uncertain.
  - Tiến hành chạy lệnh đồng bộ: cập nhật `human_verified = true` và `human_label_0_1_2 = draft_label` cho 95 mẫu này, tạo snapshot 100 mẫu ground truth hoàn chỉnh phủ đều 5 dáng người x 20 sản phẩm.
  - Sau đó, Benchmark Harness sẽ đánh giá toàn diện cả 3 mô hình trên trọn vẹn 100 mẫu.

* **Phương án B: Chạy Benchmark ngay trên 5 mẫu strictly verified**
  - Chạy Benchmark Harness chỉ trên đúng 5 mẫu đã xác nhận.
  - Báo cáo sẽ ghi nhận trung thực kết quả trên 5 mẫu này, đồng thời đánh dấu cảnh báo `NDCG@3` bị khuyết cho 3 dáng người không có dữ liệu.

Xin người dùng phản hồi lựa chọn (Phương án A hoặc Phương án B) để tiếp tục tiến trình benchmark.
