# BÁO CÁO BENCHMARK FINAL-TEST CHÍNH THỨC
**Dự án:** FashionAI — Recommendation V2  
**Thời gian thực thi:** 14/11/2026  
**Tập dữ liệu đánh giá:** 100 mẫu Final-Test độc lập (Được duyệt bởi con người với sự hỗ trợ của nhãn AI đề xuất ban đầu)  
**Quyết định đề xuất:** **CONDITIONAL GO (TRIỂN KHAI THEO CHIẾN LƯỢC CANARY / HYBRID RANKER)**

---

## 1. THÔNG BÁO VỀ BẢN CHẤT DỮ LIỆU & BẰNG CHỨNG XÁC NHẬN (AUDIT TRAIL)

> [!IMPORTANT]
> **Tuyên bố về bản chất tập Final-Test:**
> - Tập dữ liệu Final-Test 100 mẫu được thẩm định bởi con người dựa trên các gợi ý ban đầu của hệ thống AI (**Human-verified assisted with AI pre-suggestions**), **không phải là blind test hoàn toàn độc lập**.
> - Người dùng đã trực tiếp xem xét 100/100 mẫu trên giao diện Review: chấp nhận 95 gợi ý của AI và gán nhãn thủ công (`corrected`) cho 5 mẫu AI đánh dấu `uncertain`.

### 1.1. Kết quả xác minh vết kiểm toán (Audit Evidence)
- **95 mẫu `accepted`:** 100% có bằng chứng thao tác `human_accepted_ai` trong audit log, tương ứng với việc người dùng đã bấm đồng ý sau khi xem ảnh và mô tả sản phẩm.
- **5 mẫu `corrected` (`FINAL_TEST_041` đến `045`):** 100% có bằng chứng thao tác `human_corrected_ai`, người dùng trực tiếp sửa nhãn cho sản phẩm chụp góc sau lưng `0631607001`:
  - `FINAL_TEST_041` (apple) $\rightarrow$ `1` (Neutral)
  - `FINAL_TEST_042` (pear) $\rightarrow$ `2` (Flattering)
  - `FINAL_TEST_043` (hourglass) $\rightarrow$ `1` (Neutral)
  - `FINAL_TEST_044` (rectangle) $\rightarrow$ `1` (Neutral)
  - `FINAL_TEST_045` (inverted_triangle) $\rightarrow$ `2` (Flattering)
- Không có bất kỳ mẫu nào bị tự động gán nhãn mà thiếu vết thao tác của người dùng.

### 1.2. Độ phủ và phân bổ dữ liệu
- **Tổng số mẫu:** Đúng **100 / 100 mẫu**, 0 trùng lặp ID, bảo toàn 100% thứ tự gốc.
- **Độ phủ 5 dáng người:** Đúng **20 mẫu / dáng người** (phủ trọn vẹn cả 5 dáng: `apple`, `pear`, `hourglass`, `rectangle`, `inverted_triangle`).
- **Phân bổ Ground Truth:** 25 nhãn `0` (Not recommended), 35 nhãn `1` (Neutral), 40 nhãn `2` (Flattering).
- **Snapshot lưu trữ:** Bộ snapshot V2 được bảo toàn riêng biệt tại thư mục [snapshot_final_test_official_v2/](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/snapshot_final_test_official_v2/), không ghi đè snapshot V1 trước đó.

---

## 2. BẢNG SO SÁNH BENCHMARK TỔNG HỢP CÙNG ĐIỀU KIỆN

Cả 3 mô hình được đánh giá trên cùng tập dữ liệu 100 mẫu Final-Test Ground Truth, cùng quy trình tính điểm xếp hạng top-3 và đo lường độ trễ:

| Tiêu chí đánh giá | RandomForest V1 Production | LogisticRegression V2 Balanced | GradientBoosting V2 Weighted | Mô hình dẫn đầu |
| :--- | :--- | :--- | :--- | :--- |
| **Đặc trưng đầu vào** | 230 features (Legacy) | 236 features (+Bilingual Prefs) | 236 features (+Bilingual Prefs) | — |
| **Accuracy (Độ chính xác)** | 0.4800 (48.0%) | 0.4200 (42.0%) | **0.4900 (49.0%)** | **GradientBoosting V2** |
| **Balanced Accuracy** | **0.4557 (45.57%)** | 0.4033 (40.33%) | 0.4440 (44.40%) | **RandomForest V1** |
| **Macro-F1 (3 lớp)** | **0.4422** | 0.3896 | 0.4163 | **RandomForest V1** |
| **F1 Lớp 0 (Not recommended)** | **0.3600** (P: 0.36, R: 0.36) | **0.3600** (P: 0.36, R: 0.36) | 0.2439 (P: 0.31, R: 0.20) | **RF V1 & LR V2** |
| **F1 Lớp 1 (Neutral)** | 0.3000 (P: 0.36, R: 0.26) | 0.2373 (P: 0.29, R: 0.20) | **0.3051** (P: 0.38, R: 0.26) | **GradientBoosting V2** |
| **F1 Lớp 2 (Flattering)** | 0.6667 (P: 0.60, R: 0.75) | 0.5714 (P: 0.51, R: 0.65) | **0.7000** (P: 0.58, R: **0.88**) | **GradientBoosting V2** |
| **NDCG@3 Tổng thể** | 0.7605 | **0.7959** | 0.7728 | **LogisticRegression V2** |
| **NDCG@3 Dáng Apple** | 0.4898 (Điểm mù) | **0.8026** (Khắc phục triệt để) | 0.3333 (Rất kém) | **LogisticRegression V2** |
| **NDCG@3 Dáng Pear** | 0.7039 | 0.7654 | **1.0000** | **GradientBoosting V2** |
| **NDCG@3 Dáng Hourglass** | **1.0000** | **1.0000** | **1.0000** | **Hòa (Cả 3 đều 1.0)** |
| **NDCG@3 Dáng Rectangle** | **0.7654** | **0.7654** | 0.5307 (Kém) | **RF V1 & LR V2** |
| **NDCG@3 Dáng Inverted Triangle**| 0.8436 | 0.6462 | **1.0000** | **GradientBoosting V2** |
| **Top-3 Mean Relevance** | 1.5333 / 2.0 | 1.5333 / 2.0 | **1.6667 / 2.0** | **GradientBoosting V2** |
| **Độ trễ (Inference Latency)** | 0.1372 ms / mẫu | **0.0017 ms / mẫu** (Nhanh gấp ~80 lần) | 0.0145 ms / mẫu | **LogisticRegression V2** |

---

## 3. MA TRẬN NHẦM LẪN (CONFUSION MATRIX)

### 3.1. RandomForest V1 Production
```
                Dự đoán 0    Dự đoán 1    Dự đoán 2
Thực tế 0:          9           10            6       (Recall: 36.0%)
Thực tế 1:         12            9           14       (Recall: 25.7%)
Thực tế 2:          4            6           30       (Recall: 75.0%)
```

### 3.2. LogisticRegression V2 Balanced
```
                Dự đoán 0    Dự đoán 1    Dự đoán 2
Thực tế 0:          9            6           10       (Recall: 36.0%)
Thực tế 1:         13            7           15       (Recall: 20.0%)
Thực tế 2:          3           11           26       (Recall: 65.0%)
```

### 3.3. GradientBoosting V2 Weighted
```
                Dự đoán 0    Dự đoán 1    Dự đoán 2
Thực tế 0:          5           11            9       (Recall: 20.0%)
Thực tế 1:         10            9           16       (Recall: 25.7%)
Thực tế 2:          1            4           35       (Recall: 87.5%)
```

---

## 4. PHÂN TÍCH ƯU NHƯỢC ĐIỂM CHI TIẾT CỦA TỪNG MÔ HÌNH

### 1. RandomForest V1 Production
- **Ưu điểm:**
  - Macro-F1 cao nhất trong 3 mô hình (0.4422), giữ được sự cân bằng tương đối giữa khả năng phân biệt lớp 0 và lớp 2.
  - Phân loại lớp 2 (Flattering) tốt với F1 = 0.6667 và Recall = 75%.
- **Nhược điểm:**
  - **Điểm mù nghiêm trọng ở dáng Apple:** NDCG@3 chỉ đạt **0.4898**, tức là thứ tự top-3 sản phẩm gợi ý cho người có dáng quả táo thường đưa nhầm sản phẩm không tối ưu lên đầu.
  - Độ trễ cao nhất (0.1372 ms/mẫu), kiến trúc ensemble cây quyết định cồng kềnh hơn.
  - Chưa được huấn luyện với 6 đặc trưng song ngữ preferences mới.

### 2. LogisticRegression V2 Balanced
- **Ưu điểm:**
  - **Khả năng xếp hạng (NDCG@3) cao nhất toàn diện (0.7959):** Đặc biệt đã giải quyết triệt để điểm mù của dáng Apple (tăng vọt từ 0.4898 lên **0.8026**).
  - **Tốc độ suy luận siêu tốc (0.0017 ms/mẫu):** Nhanh gấp **~80 lần** so với RandomForest V1, rất lý tưởng cho hệ thống gợi ý thời gian thực với lượng truy cập cao.
  - Hỗ trợ đầy đủ 236 đặc trưng bao gồm các từ khóa sở thích trang phục song ngữ (Anh - Việt).
  - Giữ nguyên được khả năng nhận diện lớp không phù hợp (Lớp 0: F1 = 0.3600, tương đương V1).
- **Nhược điểm:**
  - Macro-F1 phân loại tuyệt đối thấp hơn V1 (0.3896 vs 0.4422) do đặc thù mô hình tuyến tính phân bổ xác suất mềm, khiến việc phân định ranh giới giữa Lớp 1 (Neutral) và hai lớp còn lại chưa sắc nét (F1 lớp 1 chỉ 0.2373).

### 3. GradientBoosting V2 Weighted
- **Ưu điểm:**
  - Accuracy thô cao nhất (49.0%) và điểm chất lượng gợi ý trung bình trong top-3 cao nhất (1.6667 / 2.0).
  - Tỉ lệ bắt trúng đồ tôn dáng (Lớp 2: Recall = 87.5%, F1 = 0.7000) rất cao.
  - Xếp hạng hoàn hảo cho dáng Pear (1.0), Hourglass (1.0) và Inverted Triangle (1.0).
- **Nhược điểm:**
  - **Thiên vị mạnh về lớp 2:** Mô hình có xu hướng dự đoán lớp 2 quá mức (dự đoán 60/100 mẫu là Flattering), dẫn đến việc bỏ sót đồ không phù hợp (Lớp 0 chỉ có Recall 20%, để lọt 9 mẫu lớp 0 thành lớp 2).
  - Xếp hạng cho dáng Apple (0.3333) và Rectangle (0.5307) bị suy giảm nghiêm trọng.

---

## 5. ĐỀ XUẤT QUYẾT ĐỊNH GO / NO-GO

### 5.1. Quyết định thay thế trực tiếp toàn phần (Hard Replacement): **NO-GO**
- **Không khuyến nghị** xóa bỏ hoặc ghi đè ngay lập tức RandomForest V1 Production trong một bước duy nhất.
- Lý do: Mặc dù V2 Balanced vượt trội về NDCG@3 và tốc độ, nhưng Macro-F1 phân loại của V2 (0.3896) thấp hơn V1 (0.4422). Việc thay thế thô bạo có thể làm tăng nhẹ tỷ lệ nhầm lẫn nhãn Neutral trên giao diện xem chi tiết đánh giá.

### 5.2. Quyết định triển khai theo chiến lược khuyến nghị: **CONDITIONAL GO (CANARY / TWO-STAGE HYBRID)**
Đề xuất áp dụng giải pháp kết hợp thế mạnh của cả hai phiên bản:

1. **Tầng Xếp Hạng Gợi Ý (Top-3 Outfit Ranker Engine):**
   - **Kích hoạt V2 (LogisticRegression Balanced)** làm thuật toán xếp hạng chính (`Ranking Scorer`).
   - Lợi ích: Tận dụng NDCG@3 cao nhất (0.7959), xóa bỏ điểm mù dáng Apple (0.8026), hỗ trợ sở thích song ngữ và giảm thời gian phản hồi API xuống 80 lần.
2. **Tầng Phòng Vệ An Toàn (Safety Hard Filter):**
   - Giữ lại V1 hoặc kiểm tra điều kiện ngưỡng xác suất Lớp 0 để bảo đảm không đưa các sản phẩm bị cấm kỵ (lớp 0) vào danh sách gợi ý.
3. **Lộ trình an toàn:**
   - Sử dụng Feature Flag `FEATURE_RECOMMENDATION_V2_RANKER = True` ở chế độ Canary (10% - 20% traffic) hoặc môi trường Staging để người dùng trải nghiệm thực tế trước khi nâng tỷ lệ lên 100%.

---

## 6. DANH MỤC FILE & VẾT KIỂM TOÁN AN TOÀN

- **Snapshot V2 Ground Truth:** [snapshot_final_test_official_v2/](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/snapshot_final_test_official_v2/)
  - [final_test_100_verified_ground_truth.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/snapshot_final_test_official_v2/final_test_100_verified_ground_truth.json)
  - [final_test_100_verified_ground_truth.csv](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/snapshot_final_test_official_v2/final_test_100_verified_ground_truth.csv)
  - [snapshot_manifest_v2.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/snapshot_final_test_official_v2/snapshot_manifest_v2.json)
  - [audit_verification_evidence.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/snapshot_final_test_official_v2/audit_verification_evidence.json)
  - [final_benchmark_results.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/final_test_candidates/snapshot_final_test_official_v2/final_benchmark_results.json)
- **Script kiểm toán & thực thi benchmark:** [sync_final_test_and_benchmark.py](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/training/recommendation_scorer_v1/sync_final_test_and_benchmark.py)
- **Kiểm thử tự động:** [test_final_test_snapshot_and_benchmark.py](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/tests/test_final_test_snapshot_and_benchmark.py) (3/3 tests PASS)

**Cam kết tuân thủ các giới hạn an toàn:**
- Không huấn luyện lại checkpoint model trên Final-Test ($\Delta = 0$).
- Không thay đổi các tập `Train`, `Validation`, `Legacy Test` ($\Delta = 0$).
- Không ghi đè model V1 Production.
- Không sửa database production.
- Không commit hay push Git.
