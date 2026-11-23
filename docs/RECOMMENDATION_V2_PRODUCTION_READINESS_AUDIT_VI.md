# Báo Cáo Kiểm Toán Mức Độ Sẵn Sàng Production — Recommendation Model V2 (`LogisticRegression_v2_Balanced` & `GradientBoosting_v2_Weighted`)

**Ngày kiểm toán:** 10/11/2026  
**Phạm vi kiểm toán:** Chỉ đọc (Read-only Audit) trên dữ liệu, quy trình chống rò rỉ, kết quả đánh giá định lượng và khả năng tích hợp runtime của Recommendation Model V2 so với mô hình Production hiện tại (`RandomForest_v1_Production`).  
**Trạng thái an toàn:** Không thay đổi mô hình production (`ai-service/models/recommendation_scorer_v1`), không ghi đè checkpoint, không sửa nhãn Review V3 hoặc dữ liệu gốc, không tác động `fashionai_db`, không commit/push Git.

---

## 1. Kiểm Tra Dữ Liệu & Chống Rò Rỉ (Data & Leakage Audit)

### 1.1. Xác minh 395 nhãn đã duyệt và phân bố `249 / 88 / 58`
Kiểm tra trực tiếp tệp xuất từ công cụ Review V3 tại [review_v3_batch.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_review_v3_reviewed/review_v3_batch.json) và [review_v3_batch.csv](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_review_v3_reviewed/review_v3_batch.csv):

| Chỉ tiêu kiểm tra | Giá trị thực tế | Ghi chú kiểm toán |
| :--- | :---: | :--- |
| **Tổng số mẫu trong lô Review V3** | `395` | Khớp chính xác 395 mẫu mục tiêu (`pending = 0`, `uncertain = 0`) |
| **Nhãn `2` (Phù hợp / Tôn dáng — Flattering)** | `249` (`63.04%`) | Khớp chính xác phân bố `249/88/58` |
| **Nhãn `1` (Trung bình — Neutral)** | `88` (`22.28%`) | Khớp chính xác phân bố `249/88/58` |
| **Nhãn `0` (Ít phù hợp — Unflattering)** | `58` (`14.68%`) | Khớp chính xác phân bố `249/88/58` |
| **Số mẫu / mã sản phẩm bị loại (`excluded`)** | `0` (`0` bài) | 2 mã `0834369001` và `0798969001` từng được đánh dấu loại thử nghiệm nhưng đã hoàn tác (`restored`) |
| **Nguồn gốc nhãn (`label_source`)** | `100% ai_suggested` (`395/395`) | `ai_only = 395`, `corrected = 0`, `human_verified = false` trên toàn bộ 395 mẫu |
| **Đủ điều kiện làm Final-Test độc lập** | `0` (`false`) | `independent_final_test_eligible = false`, `ready_for_high_quality_training = false` |

> [!WARNING]
> **Phát hiện quan trọng về chất lượng nhãn (Label Provenance):**
> Toàn bộ `395/395` mẫu trong `review_v3_batch.json` được tạo bằng chức năng **"✨ AI đánh giá tất cả 395 mẫu"** (bộ luật `fashionai-expert-styling-v1`, `engine_type = "existing_metadata_rule"`) và được xuất trực tiếp với `corrected = 0` (chưa có mẫu nào được người duyệt chỉnh sửa thủ công hoặc gán nhãn độc lập trước khi xem AI).
> - Khi hợp nhất vào bộ dữ liệu sạch `prepared_v2` ([prepare_and_train_v2.py](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/training/recommendation_scorer_v1/prepare_and_train_v2.py#L466)), toàn bộ các mẫu `ai_suggested` đã được hạ trọng số học xuống `sample_weight = 0.45`, trong khi `105` mẫu `human_verified` nguyên bản không nằm trong lô 395 (`47` mẫu ở `train`, `20` mẫu ở `validation`, `38` mẫu ở `legacy_test`) giữ nguyên `sample_weight = 1.0`.
> - Đối chiếu nhãn giữa bộ gốc `recommendation_body_shape_v2_p0_20261107` (100% `human_verified`) và `prepared_v2`:
>   - Trên `train` (395 mẫu chung): chỉ có `5/395` mẫu thay đổi giá trị nhãn (`ground_truth_label`), cộng thêm `10` mẫu mới từ `pending_labels.json` thành `405` mẫu.
>   - Trên `validation` (50 mẫu): `0/50` mẫu thay đổi giá trị nhãn (nhãn số học giữ nguyên 100%, chỉ có `30/50` mẫu đổi `label_source` sang `ai_suggested`).
>   - Trên `legacy_test` (40 mẫu): `2/40` mẫu thay đổi giá trị nhãn (từ nhãn `2` sang nhãn `0` ở 2 mẫu `ai_suggested`).

---

### 1.2. Kiểm tra trùng lặp và rò rỉ dữ liệu theo 5 khóa chống rò rỉ
Trong [prepare_and_train_v2.py](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/training/recommendation_scorer_v1/prepare_and_train_v2.py#L418-L492), hàm `build_leak_free_v2_splits` xây dựng đồ thị thành phần liên thông (*connected components*) trên toàn bộ **5 khóa chống rò rỉ**. Kiểm toán độc lập giao tập giữa `Train` ([train.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/prepared_v2/train.json)), `Validation` ([validation.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/prepared_v2/validation.json)) và `Legacy Test` ([legacy_test.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/prepared_v2/legacy_test.json)) cho kết quả:

| Khóa chống rò rỉ (Anti-Leakage Key) | Số giá trị phân biệt (`Train` / `Val` / `Legacy Test`) | Giao `Train ∩ Val` | Giao `Train ∩ Legacy Test` | Giao `Val ∩ Legacy Test` | Kết luận |
| :--- | :---: | :---: | :---: | :---: | :---: |
| 1. `article_id` (Mã bài viết 10 chữ số) | `81` / `10` / `8` | `0` | `0` | `0` | **0% rò rỉ (PASS)** |
| 2. `product_code` (Họ sản phẩm 6 chữ số đầu) | `81` / `10` / `8` | `0` | `0` | `0` | **0% rò rỉ (PASS)** |
| 3. `image_pixel_sha256` (Băm SHA-256 điểm ảnh gốc) | `81` / `10` / `8` | `0` | `0` | `0` | **0% rò rỉ (PASS)** |
| 4. `normalized_desc_sha256` (Băm SHA-256 mô tả chuẩn hóa) | `79` / `10` / `7` | `0` | `0` | `0` | **0% rò rỉ (PASS)** |
| 5. `canonical_garment_name` (Tên trang phục chuẩn hóa) | `79` / `10` / `7` | `0` | `0` | `0` | **0% rò rỉ (PASS)** |

- **Xử lý mẫu trùng lặp liên thông:** 5 mẫu của mã `0858381001` (*Davis tunic*, trùng tên chuẩn hóa và mô tả với `0759482001`) đã được cô lập hoàn toàn vào [quarantined_pairs.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/prepared_v2/quarantined_pairs.json), không xuất hiện trong bất kỳ tập huấn luyện hay đánh giá nào.
- **Xác minh bổ sung cho mã `0659293001`:** 5 mẫu của `0659293001` được chuyển từ `pending_labels.json` vào `train.json` từng được điền khóa tạm `pixel_0659293001`. Kiểm toán đã tính trực tiếp mã băm SHA-256 thực tế của file ảnh `0659293001.jpg` (`5394a37dfbc3b5c75b185bc79c59c9340f9c0dca8227ef73987b14ef4c5c00f8`) và đối chiếu với toàn bộ ảnh trong `Validation` và `Legacy Test`: **không có bất kỳ sự trùng lặp nào (`overlap = 0`)**.

---

### 1.3. Kiểm tra việc chuẩn hóa dữ liệu và xử lý thiếu giá trị có chỉ sử dụng `Train` hay không
Kiểm tra mã nguồn tại [prepare_and_train_v2.py](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/training/recommendation_scorer_v1/prepare_and_train_v2.py#L559-L565) và [`FashionFeaturePipeline`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/training/recommendation_scorer_v1/feature_pipeline.py#L358-L444):
1. **Khớp bộ biến đổi (`fit`) chỉ trên `Train`:**
   - `pipeline = FashionFeaturePipeline(tfidf_max_features=60, include_preference_features=True)`
   - `X_train = pipeline.fit_transform(train_rows)` chỉ học danh mục `OneHotEncoder` (`body_shape`, `product_type`) và từ điển `TfidfVectorizer(max_features=60, ngram_range=(1, 2), stop_words="english")` trên `405` mẫu của `train_rows`.
   - `X_val = pipeline.transform(val_rows)` chỉ áp dụng phép chiếu từ điển đã học từ `Train`, tuyệt đối không gọi `.fit()` trên `Validation` hay `Legacy Test`.
2. **Xử lý thiếu giá trị (Missing Values) không rò rỉ thống kê:**
   - Các trường thiếu giá trị được điền bằng hằng số mặc định theo từng bản ghi độc lập (`body_shape -> "unknown"`, `product_type -> "other"`, `detail_desc -> ""`), kết hợp `OneHotEncoder(handle_unknown="ignore")`. Không sử dụng trung bình/trung vị toàn cục tính trên tập đánh giá. **Đạt chuẩn chống rò rỉ tiền xử lý (PASS).**

---

### 1.4. Xác định trạng thái tập `Final-Test` độc lập
- Kiểm tra tệp [final_test.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/prepared_v2/final_test.json): **Rỗng (`[]`, `0` mẫu)**.
- Kiểm tra tệp [splits_manifest.json](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/datasets/recommendation_body_shape_v2_clean_20261110/prepared_v2/splits_manifest.json): `final_test_count = 0`, `independent_final_test = 0`.
- **Kết luận:** Hiện tại dự án **CHƯA CÓ tập `Final-Test` độc lập** chưa từng dùng để huấn luyện hoặc chọn mô hình. Tập `legacy_test.json` (40 mẫu, 8 sản phẩm) đã từng được sử dụng ở vòng V1 nên chỉ được phép dùng làm **tập đối chiếu lịch sử (`Legacy Test`)**, tuyệt đối không dùng `Validation` hay `Legacy Test` để tuyên bố kết quả `Final-Test`.

---

## 2. Kiểm Tra Kết Quả Định Lượng (Quantitative Evaluation Audit)

### 2.1. Kiểm tra công thức tính `NDCG@3`, cách gom nhóm sản phẩm và nhãn relevance `0/1/2`
Kiểm tra hàm [`compute_top_k_final_ndcg`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/training/recommendation_scorer_v1/safe_workflow.py#L69-L142):
- **Đơn vị truy vấn (Query Grouping):** Gom nhóm các ứng viên theo từng `body_shape` trong 5 dáng người (`apple`, `pear`, `hourglass`, `rectangle`, `inverted_triangle`). Trong mỗi dáng người, nếu có nhiều bản ghi trùng `article_id` thì gộp thành một ứng viên duy nhất trước khi xếp hạng.
- **Quy tắc sắp xếp ứng viên:** Sắp xếp giảm dần theo khóa bộ tứ `(-final_score, -preference_points, -p_flattering_2, article_id)`, trong đó `final_score` (khi không có điểm sở thích bổ sung) được tính từ xác suất dự đoán của mô hình:
  $$\text{score} = 0.0 \cdot P(\text{class}=0) + 0.5 \cdot P(\text{class}=1) + 1.0 \cdot P(\text{class}=2)$$
- **Hàm mức độ phù hợp (Relevance Gain) và công thức `NDCG@3`:** Sử dụng nhãn thực tế $\text{rel}_i \in \{0, 1, 2\}$ với trọng số lũy thừa $2^{\text{rel}_i} - 1 \in \{0, 1, 3\}$:
  $$DCG@3 = \sum_{i=1}^{3} \frac{2^{\text{rel}_i} - 1}{\log_2(i + 1)}, \qquad IDCG@3 = \sum_{i=1}^{3} \frac{2^{\text{rel}^*_i} - 1}{\log_2(i + 1)}, \qquad NDCG@3 = \frac{DCG@3}{IDCG@3}$$

> [!IMPORTANT]
> **Phát hiện kiểm toán về hạn chế của `NDCG@3` trên tập `Validation` (50 mẫu = 10 sản phẩm × 5 dáng người):**
> 1. **Dáng `hourglass` không thể tính `NDCG@3` trên Validation:** Cả `10/10` sản phẩm trong tập `Validation` đều mang nhãn thực tế bằng `2` đối với dáng `hourglass` (`Counter({2: 10})`). Do mọi sản phẩm đều có cùng nhãn `2` (`len(set(rels)) == 1`), bất kỳ hoán vị nào cũng cho $DCG@3 = IDCG@3$, nên `compute_top_k_final_ndcg` loại `hourglass` vào danh sách `ranking_queries_not_evaluated: ["hourglass"]` và chỉ lấy trung bình `NDCG@3` trên **4 dáng người còn lại**.
> 2. **Mất cân bằng lớp nghiêm trọng trên Validation:** Trong 50 mẫu Validation, có tới **41 mẫu nhãn `2` (`82.0%`)**, chỉ có **5 mẫu nhãn `1` (`10.0%`)** và **4 mẫu nhãn `0` (`8.0%`)**. Với 8–9/10 sản phẩm thuộc nhãn `2` ở mỗi dáng người, chỉ số `NDCG@3` trên Validation dễ dàng đạt `0.92–0.96` và có độ phân biệt thấp giữa các mô hình.
> 3. **Nguyên nhân `RandomForest_v2_Balanced` bị tụt điểm trong `training_summary_v2.json`:** Trong kịch bản huấn luyện thử nghiệm `prepare_and_train_v2.py`, ứng viên `RandomForest_v2_Balanced` vừa bật `class_weight="balanced_subsample"` vừa truyền thêm `sample_weight=balanced_sample_weights` vào `.fit()`, dẫn đến việc **nhân đôi trọng số lớp thiểu số (double class-balancing)** khiến mô hình dự đoán lệch hẳn về lớp `0` (`Accuracy = 0.2800`). Ngược lại, mô hình Production hiện tại (`RandomForest_v1_Production`) không bị lỗi nhân đôi trọng số này và đạt kết quả rất cao trên cùng tập Validation (`Accuracy = 0.8800`, `Macro-F1 = 0.7021`, `NDCG@3 = 0.9609`).

---

### 2.2. Kết quả chi tiết trên Tập `Validation` (50 mẫu: 10 sản phẩm × 5 dáng người; Lớp `0`: 4, Lớp `1`: 5, Lớp `2`: 41)
*(Lưu ý: Toàn bộ 50 nhãn số học của `V2 Validation` và `P0 Original Validation` giống hệt nhau 100%).*

| Chỉ số đánh giá | `RandomForest_v1_Production` (Hiện tại) | `LogisticRegression_v2_Balanced` (V2 Mới #1) | `GradientBoosting_v2_Weighted` (V2 Mới #2) |
| :--- | :---: | :---: | :---: |
| **Accuracy** | **`0.8800`** | `0.8600` | **`0.8800`** |
| **Balanced Accuracy** | **`0.7004`** | `0.6923` | `0.6252` |
| **Macro-F1** | **`0.7021`** | `0.6793` | `0.6709` |
| **Lớp `0` (`n=4`) — Precision / Recall / F1** | `0.6000` / **`0.7500`** / **`0.6667`** | `0.6000` / **`0.7500`** / **`0.6667`** | `0.5000` / `0.5000` / `0.5000` |
| **Lớp `1` (`n=5`) — Precision / Recall / F1** | `0.6667` / `0.4000` / `0.5000` | `0.5000` / `0.4000` / `0.4444` | **`1.0000`** / `0.4000` / **`0.5714`** |
| **Lớp `2` (`n=41`) — Precision / Recall / F1** | **`0.9286`** / `0.9512` / `0.9398` | `0.9268` / `0.9268` / `0.9268` | `0.9091` / **`0.9756`** / **`0.9412`** |
| **NDCG@3 (Trung bình 4 dáng, bỏ `hourglass`)** | **`0.9609`** | `0.9218` | `0.9507` |
| **NDCG@3 theo dáng (`apple` / `pear` / `rect` / `inv_tri`)** | `1.000` / **`0.8436`** / `1.000` / `1.000` | `1.000` / `0.6871` / `1.000` / `1.000` | `1.000` / `0.8026` / `1.000` / `1.000` |
| **Top-3 Mean Relevance (trên thang 2.0)** | `1.9167` | `1.9167` | `1.9167` |
| **Confusion Matrix** *(Hàng: Thực tế `0,1,2`; Cột: Dự đoán `0,1,2`)* | `[[3, 0, 1], [1, 2, 2], [1, 1, 39]]` | `[[3, 0, 1], [1, 2, 2], [1, 2, 38]]` | `[[2, 0, 2], [1, 2, 2], [1, 0, 40]]` |

---

### 2.3. Kết quả chi tiết trên Tập `Legacy Test` (40 mẫu: 8 sản phẩm × 5 dáng người)
Để đảm bảo tính khách quan tối đa, kiểm toán báo cáo kết quả trên cả **V2 Legacy Test** (38 mẫu `human_verified` + 2 mẫu `ai_suggested`; phân bố lớp `0: 9, 1: 3, 2: 28`) và **P0 Original Legacy Test** (100% `human_verified` nguyên bản; phân bố lớp `0: 7, 1: 3, 2: 30`):

#### A. Trên `V2 Legacy Test` (40 mẫu — Lớp `0`: 9, Lớp `1`: 3, Lớp `2`: 28)

| Chỉ số đánh giá | `RandomForest_v1_Production` (Hiện tại) | `LogisticRegression_v2_Balanced` (V2 Mới #1) | `GradientBoosting_v2_Weighted` (V2 Mới #2) |
| :--- | :---: | :---: | :---: |
| **Accuracy** | **`0.8250`** | `0.7500` | `0.7750` |
| **Balanced Accuracy** | `0.5437` | `0.4828` | **`0.5688`** |
| **Macro-F1** | `0.5451` | `0.5000` | **`0.5905`** |
| **Lớp `0` (`n=9`) — Precision / Recall / F1** | **`0.8571`** / **`0.6667`** / **`0.7500`** | `0.8333` / `0.5556` / `0.6667` | `0.8000` / `0.4444` / `0.5714` |
| **Lớp `1` (`n=3`) — Precision / Recall / F1** | `0.0000` / `0.0000` / `0.0000` | `0.0000` / `0.0000` / `0.0000` | **`0.3333`** / **`0.3333`** / **`0.3333`** |
| **Lớp `2` (`n=28`) — Precision / Recall / F1** | **`0.8182`** / **`0.9643`** / **`0.8852`** | `0.7812` / `0.8929` / `0.8333` | `0.8125` / `0.9286` / `0.8667` |
| **NDCG@3 (Đủ cả 5 dáng người)** | `0.7184` | `0.8313` | **`0.8905`** |
| **NDCG@3 (`apple` / `pear` / `hourglass` / `rect` / `inv_tri`)** | `0.5307` / `0.6871` / `0.6871` / `0.6871` / **`1.000`** | `0.7039` / `0.6871` / **`1.000`** / **`1.000`** / `0.7654` | **`0.7654`** / `0.6871` / **`1.000`** / **`1.000`** / **`1.000`** |
| **Top-3 Mean Relevance (trên thang 2.0)** | `1.6667` | `1.6667` | **`1.8000`** |
| **Confusion Matrix** *(Hàng: Thực tế `0,1,2`; Cột: Dự đoán `0,1,2`)* | `[[6, 0, 3], [0, 0, 3], [1, 0, 27]]` | `[[5, 0, 4], [0, 0, 3], [1, 2, 25]]` | `[[4, 1, 4], [0, 1, 2], [1, 1, 26]]` |

#### B. Trên `P0 Original Legacy Test` (40 mẫu 100% `human_verified` — Lớp `0`: 7, Lớp `1`: 3, Lớp `2`: 30)

| Chỉ số đánh giá | `RandomForest_v1_Production` (Hiện tại) | `LogisticRegression_v2_Balanced` (V2 Mới #1) | `GradientBoosting_v2_Weighted` (V2 Mới #2) |
| :--- | :---: | :---: | :---: |
| **Accuracy** | **`0.7750`** | `0.7000` | `0.7250` |
| **Balanced Accuracy** | `0.4905` | `0.4206` | **`0.4952`** |
| **Macro-F1** | `0.4762` | `0.4227` | **`0.5018`** |
| **Lớp `0` (`n=7`) — Precision / Recall / F1** | **`0.5714`** / **`0.5714`** / **`0.5714`** | `0.5000` / `0.4286` / `0.4615` | `0.4000` / `0.2857` / `0.3333` |
| **Lớp `1` (`n=3`) — Precision / Recall / F1** | `0.0000` / `0.0000` / `0.0000` | `0.0000` / `0.0000` / `0.0000` | **`0.3333`** / **`0.3333`** / **`0.3333`** |
| **Lớp `2` (`n=30`) — Precision / Recall / F1** | **`0.8182`** / **`0.9000`** / **`0.8571`** | `0.7812` / `0.8333` / `0.8065` | `0.8125` / `0.8667` / `0.8387` |
| **NDCG@3 (Đủ cả 5 dáng người)** | `0.7184` | `0.8313` | **`0.8905`** |
| **Top-3 Mean Relevance (trên thang 2.0)** | `1.6667` | `1.6667` | **`1.8000`** |
| **Confusion Matrix** *(Hàng: Thực tế `0,1,2`; Cột: Dự đoán `0,1,2`)* | `[[4, 0, 3], [0, 0, 3], [3, 0, 27]]` | `[[3, 0, 4], [0, 0, 3], [3, 2, 25]]` | `[[2, 1, 4], [0, 1, 2], [3, 1, 26]]` |

**Nhận xét định lượng:**
1. `LogisticRegression_v2_Balanced` (mô hình được chọn tự động trong `run_v2_clean_20261110`) **thua `RandomForest_v1_Production` trên cả tập Validation lẫn tập Legacy Test** ở hầu hết các chỉ số phân loại (`Accuracy`, `Balanced Accuracy`, `Macro-F1`, `F1 lớp 0`, `F1 lớp 2`), và vẫn có `F1 lớp 1 = 0.0000` trên Legacy Test.
2. `GradientBoosting_v2_Weighted` cải thiện rõ rệt `NDCG@3` trên Legacy Test (`0.8905` so với `0.7184`) và là mô hình duy nhất có `F1 lớp 1 > 0` (`0.3333`) trên Legacy Test, nhưng lại **suy giảm khả năng phát hiện lớp `0` (Unflattering)** trên tập 100% `human_verified` (`Recall lớp 0` giảm từ `57.14%` ở RF v1 xuống còn `28.57%`, tức bỏ lọt 5/7 trang phục không phù hợp thành phù hợp/trung bình).

---

## 3. Kiểm Tra Khả Năng Tích Hợp Runtime (Integration & Runtime Audit)

Kiểm toán đã nạp trực tiếp cả 3 mô hình vào [`RecommendationScorer`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/app/services/recommendation_scorer.py#L30-L254) và gọi luồng gợi ý hợp nhất [`recommend()`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/app/services/unified_recommendation.py#L547-L659) với danh mục lai (**H&M Catalog CSV** + **SQL Server Merchant** tiếng Việt + sản phẩm `Baby/Children` + sản phẩm lỗi URL ảnh).

### 3.1. Những hạng mục tương thích đạt yêu cầu (PASS)
1. **Nạp model & pipeline không lỗi:** `RecommendationScorer` tải thành công `model.joblib` và `preprocessor.joblib` của V2 (`236` đặc trưng).
2. **Bảo toàn tuyệt đối các chốt chặn an toàn sản phẩm:**
   - Giữ cố định **Top 3** (`returned_count = 3`) không trùng lặp (`_select_top3_deduplicated`).
   - Loại bỏ chính xác 100% sản phẩm `Baby/Children` (`BAD-BABY-01` bị chặn bởi `_is_adult_product`, ghi nhận cảnh báo `baby_children_products_excluded`).
   - Loại bỏ chính xác 100% sản phẩm có URL ảnh giả hoặc không truy cập được (`https://example.com/fake-dress.jpg` bị chặn bởi `_has_valid_image_url`, ghi nhận cảnh báo `invalid_or_missing_image_products_excluded`).
   - Sinh câu giải thích tiếng Việt tự nhiên kèm các đặc trưng phom dáng (`CUE_VI_MAP`) và lý do khớp sở thích.

### 3.2. Ba lỗi tương thích phát hiện khi ghép mô hình V2 vào luồng Production (FAIL / BLOCKERS)

> [!CAUTION]
> **Lỗi tích hợp #1 (Nghiêm trọng): Bão hòa xác suất kết hợp giới hạn trần `min(0.92, ...)` trong `_recommend_ml` làm sản phẩm SQL Server Merchant bị loại khỏi Top 3!**
> - Tại [`unified_recommendation.py` (dòng 360–361)](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/app/services/unified_recommendation.py#L360-L361):
>   ```python
>   if has_csv and has_non_csv and product.source != 'csv' and not is_unknown and shape != 'unknown' and pred_lbl == 2 and active_cues:
>       raw_suit_score = round(min(0.92, raw_suit_score + 0.04 * min(len(active_cues), 3)), 4)
>   ```
> - Với `RandomForest_v1_Production`, xác suất đầu ra được điều hòa ở mức `0.70–0.82`. Sản phẩm SQL Server Merchant (`MERCH-WRAP-DRESS-01 - Đầm Midi Cổ Chữ V Vạt Chéo Tôn Dáng`) có điểm gốc `0.7025`, được cộng thưởng lên `0.8225` (`score = 78.9125`) và **đứng Hạng #1 trong Top 3**.
> - Ngược lại, `LogisticRegression_v2_Balanced` và `GradientBoosting_v2_Weighted` xuất xác suất bão hòa sát `1.0` (`0.97–0.998`). Dù `LogisticRegression_v2_Balanced` chấm `MERCH-WRAP-DRESS-01` rất cao (`0.9791`), khi đi qua dòng 361 lại bị hàm `min(0.92, ...)` **cắt tụt điểm từ `0.9791` xuống `0.9200`**, trong khi các sản phẩm H&M CSV không bị áp trần `0.92` (`0.9975`, `0.9943`, `0.9928`)! Hậu quả là **toàn bộ sản phẩm của Merchant trong SQL Server bị đẩy văng khỏi Top 3** ở cả hai mô hình V2!

- **Lỗi tích hợp #2: Lệch schema 6 đặc trưng sở thích (`preference_features`) ở bước chấm điểm đơn lẻ (`score_single_product`):**
  - Pipeline V2 được huấn luyện với `include_preference_features = True` (`236` đặc trưng = `230` đặc trưng phom dáng/văn bản + `6` đặc trưng khớp sở thích `PREFERENCE_FEATURE_NAMES`).
  - Tuy nhiên, hàm [`RecommendationScorer._normalize_product_dict`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/app/services/recommendation_scorer.py#L57-L121) chỉ nhận `(raw_prod, body_shape)` mà **không truyền `request.preferences`** vào bản ghi chuẩn hóa. Do đó, khi chạy inference trong production, `extract_preference_vector` luôn nhận `preferences = {}` và gán cả 6 đặc trưng cuối bằng `0.0`.
- **Lỗi tích hợp #3: Chưa đồng bộ từ khóa `stand-up collar` và thông tin phiên bản mô hình:**
  - Trong `SILHOUETTE_KEYWORDS`, khóa `turtleneck` đang chứa cụm `"stand-up collar"`, khiến các mẫu đầm H&M có cổ dựng nhỏ kết hợp cổ chữ V (như `0878013001 Florida` hoặc `0534373001 Silvana dress`) bị gắn đồng thời cả hai nhãn đối lập `cổ chữ V thanh thoát` và `turtleneck` trong lời giải thích.
  - Ngoài ra, `_recommend_ml` đang gắn cứng `engine_version = 'recommendation_3.5_ml_rf_v1'` và cảnh báo `'ml_model_random_forest_v1_active'`, đồng thời xuất hiện `InconsistentVersionWarning` giữa `scikit-learn 1.9.1` (lúc đóng gói `.joblib`) và `1.8.0` (runtime).

---

## 4. Kết Luận Kiểm Toán & Bảng So Sánh Tổng Hợp

### 4.1. Quyết định kiểm toán: **`NO-GO`** (Chưa đủ điều kiện thay thế mô hình Production hiện tại)

Dựa trên bằng chứng thực nghiệm ở cả 3 trụ cột (Dữ liệu, Định lượng và Tích hợp Runtime), quyết định kiểm toán đối với việc đưa `LogisticRegression_v2_Balanced` hoặc `GradientBoosting_v2_Weighted` lên thay thế `RandomForest_v1_Production` trong AI Stylist production hiện tại là **`NO-GO`** vì 4 lý do cốt lõi:

1. **Chưa có tập `Final-Test` độc lập và nhãn V3 mới chỉ là `ai_suggested`:** Tập `final_test.json` đang rỗng (`0` mẫu) và toàn bộ `395/395` mẫu trong `review_v3_batch.json` có `label_source = "ai_suggested"`, `corrected = 0`, `human_verified = false`. Mô hình V2 hiện mới chỉ học chưng cất từ bộ luật gợi ý thay vì dữ liệu đã được con người kiểm chứng độc lập.
2. **Không vượt qua `RandomForest_v1_Production` trên tập Validation:** Trên cùng tập `Validation` (50 mẫu), `RandomForest_v1_Production` đạt kết quả tốt nhất ở tất cả các chỉ số chính (`Accuracy = 0.8800`, `Balanced Accuracy = 0.7004`, `Macro-F1 = 0.7021`, `NDCG@3 = 0.9609`), cao hơn cả hai mô hình V2 mới.
3. **Đánh đổi rủi ro ở lớp `0` (Unflattering) trên tập `Legacy Test`:** Dù `GradientBoosting_v2_Weighted` đạt `NDCG@3` cao hơn trên Legacy Test (`0.8905` so với `0.7184`), khả năng nhận diện trang phục **Ít phù hợp (Lớp `0`)** trên tập 100% `human_verified` lại tụt từ `F1 = 0.5714` (`Recall = 57.14%`) xuống `F1 = 0.3333` (`Recall = 28.57%`), làm tăng nguy cơ gợi ý nhầm trang phục lộ khuyết điểm cơ thể.
4. **Lỗi tương thích trần điểm số `min(0.92, ...)` trong `_recommend_ml`:** Xác suất bão hòa (`0.97–0.998`) của hai mô hình V2 khi đi qua dòng 361 của `unified_recommendation.py` làm giảm điểm sản phẩm SQL Server Merchant xuống `0.9200`, khiến sản phẩm của Merchant bị loại khỏi Top 3 khi xếp hạng chung với H&M Catalog.

### 4.2. Điều kiện cần hoàn tất trước khi xét duyệt lại (`Path to Conditional Go / Go`)
Để chuyển trạng thái sang **`GO`** ở vòng tiếp theo, cần thực hiện 4 bước:
1. **Bổ sung tập `Final-Test` độc lập (`human_verified = true`):** Duyệt độc lập (chọn nhãn trước khi mở gợi ý AI) tối thiểu 10–15 họ sản phẩm mới (`50–75` mẫu trên 5 dáng người) hoàn toàn tách biệt по 5 khóa chống rò rỉ để làm tập `final_test.json`.
2. **Sửa lỗi nhân đôi trọng số lớp (`double class-balancing`) trong `prepare_and_train_v2.py`:** Không truyền đồng thời cả `class_weight="balanced_subsample"` lẫn `sample_weight=balanced_sample_weights` cho `RandomForest_v2_Balanced` và `ExtraTrees_v2_Balanced`.
3. **Đồng bộ `preferences` và gỡ bỏ giới hạn trần `min(0.92, ...)` gây hại cho sản phẩm SQL Server:**
   - Trong `unified_recommendation.py` (dòng 361): sửa `min(0.92, raw_suit_score + ...)` thành `max(raw_suit_score, min(0.98, raw_suit_score + ...))` để không bao giờ làm giảm điểm gốc của sản phẩm SQL Server Merchant.
   - Truyền `preferences` vào `score_single_product` (hoặc huấn luyện scorer thuần phom dáng `include_preference_features=False` vì điểm sở thích đã được cộng riêng qua `pref_points` trong `_recommend_ml`).
4. **Hiệu chuẩn xác suất (`CalibratedClassifierCV`)** cho `GradientBoosting` / `LogisticRegression` để điểm `suitability_score` phân bố mượt trong khoảng `[0.0, 1.0]` thay vì bão hòa ở `0.99+`.

---

### 4.3. Bảng So Sánh Tổng Hợp Mô Hình Cũ (Production V1) Và Hai Mô Hình Mới (V2)

| Tiêu chí đối chiếu | `RandomForest_v1_Production` (Mô hình Production hiện tại) | `LogisticRegression_v2_Balanced` (Mô hình V2 Mới #1) | `GradientBoosting_v2_Weighted` (Mô hình V2 Mới #2) |
| :--- | :---: | :---: | :---: |
| **Đường dẫn Checkpoint** | `models/recommendation_scorer_v1` | `models/recommendation_scorer_runs/run_v2_clean_20261110` | Huấn luyện cùng pipeline V2 (`in-memory`) |
| **Số chiều đặc trưng (`feature_count`)** | `230` (`include_preference_features=False`) | `236` (`include_preference_features=True`) | `236` (`include_preference_features=True`) |
| **Nguồn nhãn huấn luyện** | `100% human_verified` (P0) | `47 human_verified` (`w=1.0`) + `358 ai_suggested` (`w=0.45`) | `47 human_verified` (`w=1.0`) + `358 ai_suggested` (`w=0.45`) |
| **Validation (`n=50`) — Accuracy** | **`0.8800`** | `0.8600` | **`0.8800`** |
| **Validation (`n=50`) — Balanced Accuracy** | **`0.7004`** | `0.6923` | `0.6252` |
| **Validation (`n=50`) — Macro-F1** | **`0.7021`** | `0.6793` | `0.6709` |
| **Validation (`n=50`) — F1 từng lớp (`0` / `1` / `2`)** | **`0.6667`** / `0.5000` / `0.9398` | **`0.6667`** / `0.4444` / `0.9268` | `0.5000` / **`0.5714`** / **`0.9412`** |
| **Validation (`n=50`) — NDCG@3 (4 dáng)** | **`0.9609`** | `0.9218` | `0.9507` |
| **V2 Legacy Test (`n=40`) — Accuracy** | **`0.8250`** | `0.7500` | `0.7750` |
| **V2 Legacy Test (`n=40`) — Balanced Accuracy** | `0.5437` | `0.4828` | **`0.5688`** |
| **V2 Legacy Test (`n=40`) — Macro-F1** | `0.5451` | `0.5000` | **`0.5905`** |
| **V2 Legacy Test (`n=40`) — F1 từng lớp (`0` / `1` / `2`)** | **`0.7500`** / `0.0000` / **`0.8852`** | `0.6667` / `0.0000` / `0.8333` | `0.5714` / **`0.3333`** / `0.8667` |
| **P0 Legacy Test 100% Human (`n=40`) — Accuracy / Macro-F1** | **`0.7750`** / `0.4762` | `0.7000` / `0.4227` | `0.7250` / **`0.5018`** |
| **P0 Legacy Test 100% Human (`n=40`) — F1 từng lớp (`0` / `1` / `2`)** | **`0.5714`** / `0.0000` / **`0.8571`** | `0.4615` / `0.0000` / `0.8065` | `0.3333` / **`0.3333`** / `0.8387` |
| **Legacy Test (`n=40`) — NDCG@3 (5 dáng)** | `0.7184` | `0.8313` | **`0.8905`** |
| **Xếp hạng công bằng giữa H&M CSV & SQL Server Merchant** | **ĐẠT (PASS)** — Sản phẩm Merchant phù hợp đạt Hạng #1 (`suit=0.8225`) | **LỖI (FAIL)** — Xác suất bão hòa gặp trần `min(0.92)` làm chìm sản phẩm Merchant | **LỖI (FAIL)** — Xác suất bão hòa gặp trần `min(0.92)` làm chìm sản phẩm Merchant |
| **Tương thích `score_single_product` với 6 cột Preference** | **ĐẠT (PASS)** — Không phụ thuộc 6 cột Preference ở tầng Scorer | **LỆCH SCHEMA** — 6 cột Preference luôn bằng `0.0` khi gọi `score_single_product` | **LỆCH SCHEMA** — 6 cột Preference luôn bằng `0.0` khi gọi `score_single_product` |
| **Quyết định tích hợp Production** | **GIỮ NGUYÊN TRONG PRODUCTION** | **NO-GO (Chưa tích hợp)** | **NO-GO (Chưa tích hợp; ứng viên số 1 sau khi hiệu chuẩn & sửa trần `0.92`)** |
