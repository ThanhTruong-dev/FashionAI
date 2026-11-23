# Báo Cáo Khắc Phục Lỗi Recommendation V2 & Chuẩn Bị Đánh Giá Vòng Tiếp Theo (Pre-Production)

**Ngày thực hiện:** `2026-11-10`  
**Trạng thái hiện tại:** Đã hoàn tất sửa lỗi công cụ Review V3, chuẩn hóa xếp hạng đa nguồn H&M + SQL Server Merchant, truyền đầy đủ `preferences` cho schema `236 features`, bổ sung bộ regression tests và xác định kế hoạch dữ liệu `Final-Test` độc lập.  
**Tuân thủ giới hạn an toàn:**
- **KHÔNG** cập nhật V2 lên Production.
- **KHÔNG** ghi đè checkpoint `RandomForest V1` tại `ai-service/models/recommendation_scorer_v1/`.
- **KHÔNG** retrain lại mô hình.
- **KHÔNG** sửa dữ liệu gốc hoặc dữ liệu Review V3 đã xuất (`ai-service/datasets/recommendation_review_v3_reviewed/`).
- **KHÔNG** sửa database chính (`fashionai_db`).
- **KHÔNG** `git commit` / `git push`.
- **KHÔNG** thay đổi cấu trúc trả về Top 3.

---

## 1. Kiểm Tra Nguồn Gốc 395 Nhãn `ai_suggested` & Bổ Sung Cơ Chế Xác Nhận Chủ Động

### 1.1. Nguyên nhân vì sao toàn bộ 395 nhãn trong bản xuất trước đều là `ai_suggested`
Qua kiểm tra mã nguồn tại [`batch-core.js`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/artifacts/recommendation-review-v3-codex/batch-core.js) và [`batch-app.js`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/artifacts/recommendation-review-v3-codex/batch-app.js):
1. **Không có nút hoặc bảng trạng thái lưu thao tác "Đồng ý với AI":**
   - Khi người dùng bấm `"✨ AI đánh giá tất cả 395 mẫu"`, hàm `applyAllAI()` tự động điền toàn bộ 395 nhãn vào bảng `state.ai_suggestions` và tô sáng nút nhãn (`.selected`) trên mọi thẻ.
   - Thông báo hướng dẫn trước đây ghi: *"Bạn chỉ cần chọn lại những nhãn không đồng ý."* Do đó, khi người dùng lướt xem toàn bộ 395 mẫu và đồng ý với đề xuất của AI, người dùng không có nút nào để ghi nhận sự đồng ý, dẫn đến `state.user_edits` vẫn bằng `0`.
2. **Hàm `effective()` gán cứng `human_verified: false`:**
   - Trong phiên bản trước của [`batch-core.js`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/artifacts/recommendation-review-v3-codex/batch-core.js), mọi mẫu chỉ có 2 trạng thái nguồn nhãn: `user_edited` (khi đổi nhãn khác AI) hoặc `ai_suggested` (mặc định khi giữ nguyên nhãn AI), và trường `human_verified` bị gán cứng bằng `false`.

### 1.2. Các thay đổi đã thực hiện trên công cụ Recommendation Review V3 (`artifacts/recommendation-review-v3-codex/`)
Để khắc phục triệt để mà vẫn đảm bảo **không tự động biến nhãn AI thành `human_verified`** và **không tự động xác nhận dữ liệu cũ**:
1. **Bổ sung theo dõi mẫu đã xem (`viewed_samples`) và xác nhận của người thật (`confirmations`) trong [`batch-core.js`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/artifacts/recommendation-review-v3-codex/batch-core.js):**
   - `ensureOptionalTables(s)` tự động khởi tạo `viewed_samples: {}` và `confirmations: {}` mà vẫn tương thích ngược 100% với dữ liệu `v3.1` đã lưu trong `localStorage` hoặc file JSON cũ (dữ liệu cũ giữ nguyên `ai_suggested`, `human_verified: false`).
   - `markViewed(s, sampleIds)` tự động đánh dấu các mẫu trên trang hiện tại đã được hiển thị cho người duyệt xem.
   - `confirmSample(s, sampleId)` cho phép người dùng xác nhận từng mẫu đơn lẻ (hoặc bấm lại trực tiếp vào nút nhãn đang chọn).
   - `confirmRemainingAI(s)` chỉ cho phép xác nhận hàng loạt các mẫu `ai_suggested` còn lại **sau khi toàn bộ 395 mẫu đã có đề xuất AI và đã được người dùng mở xem qua đủ các trang** (`can_confirm_remaining === true`).
2. **Cập nhật giao diện [`batch-app.js`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/artifacts/recommendation-review-v3-codex/batch-app.js), [`batch-template.html`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/artifacts/recommendation-review-v3-codex/batch-template.html), [`batch-style.css`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/artifacts/recommendation-review-v3-codex/batch-style.css) và build lại [`index.html`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/artifacts/recommendation-review-v3-codex/index.html):**
   - Thêm nút **`"✅ Xác nhận các nhãn AI còn lại"`** (`#confirmRemainingAI`) trên thanh công cụ chính. Nút này hiển thị tiến độ đã xem (`Đã xem X/395 mẫu`) và bị khóa (`disabled`) cho đến khi người dùng đã xem đủ 395/395 mẫu.
   - Thêm nút **`"✓ Đồng ý / Xác nhận nhãn này"`** (`data-action="confirm"`) trên từng thẻ sản phẩm để xác nhận nhanh từng mẫu.
   - Khi và chỉ khi người dùng chủ động xác nhận (đơn lẻ hoặc qua nút xác nhận các nhãn AI còn lại sau khi đã xem hết), mẫu mới chuyển sang `label_source: "human_verified"` và `human_verified: true` (đồng thời vẫn giữ `independent_final_test_eligible: false` vì đã xem gợi ý AI trước).

---

## 2. Sửa Lỗi Xếp Hạng, Truyền `preferences` & Chuẩn Hóa Schema 236 Features

### 2.1. Loại bỏ giới hạn trần bất đối xứng `min(0.92, ...)` và chuẩn hóa điểm H&M vs SQL Server Merchant
- **Nguyên nhân lỗi trước khi sửa:**
  - Trong [`unified_recommendation.py`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/app/services/unified_recommendation.py), các sản phẩm `sql_server` (Merchant) không nằm trong bảng embedding H&M CSV nên rơi vào nhánh `if product.source != 'csv' and active_cues:` với công thức cũ:
    `raw_suit_score = round(min(0.92, raw_suit_score + cue_bonus), 4)`.
  - Với `RandomForest V1` (điểm xác suất gốc khoảng `0.69–0.70`), trần `0.92` đóng vai trò cộng thưởng (`0.6912 -> 0.8112`). Nhưng với `LogisticRegression_v2_Balanced` và `GradientBoosting_v2_Weighted` (điểm xác suất gốc đạt `0.9673–0.9791`), hàm `min(0.92, ...)` vô tình **cắt giảm điểm của sản phẩm Merchant xuống `0.9200`**, trong khi sản phẩm H&M (`source == 'csv'`) giữ nguyên điểm `0.992–0.998`.
  - Ngoài ra, nhánh `if similarities:` cộng thêm `5.0 * similarity` cho sản phẩm H&M nhưng lại gán `similarity = 0.0` cho sản phẩm Merchant; đồng thời `_evaluate_preferences` chưa bắc cầu từ khóa tiếng Việt (`"cổ chữ V"`, `"xòe chữ A"`) sang từ khóa tiếng Anh (`"v-neck"`, `"a-line"`).
- **Cách khắc phục trong [`unified_recommendation.py`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/app/services/unified_recommendation.py):**
  1. Thay thế công thức `min(0.92, ...)` bằng **cue bridge tỷ lệ theo khoảng trống xác suất còn lại (headroom-proportional cue bridge)**:
     $$\text{cue\_bridge} = \min\left(0.04 \times \text{cue\_count},\; 0.90 \times \max(0.0,\; 1.0 - s_{\text{base}})\right)$$
     $$s_{\text{raw}} = \text{round}\left(\min(1.0,\; s_{\text{base}} + \text{cue\_bridge}),\; 4\right)$$
     Công thức này không bao giờ làm giảm điểm gốc $s_{\text{base}}$ của mô hình V2 khi $s_{\text{base}} > 0.92$, đồng thời vẫn giữ hiệu ứng bù thông tin phom dáng cho cả V1 và V2.
  2. Chuẩn hóa `similarity` cho sản phẩm ngoài CSV (`product.source != 'csv'`) khi so sánh chung với H&M: tính độ tương đồng ngữ nghĩa dựa trên tỷ lệ khớp sở thích $\text{similarity} = \min(1.0, \text{pref\_points} / \text{max\_pref\_possible})$ thay vì để `0.0`.
  3. Bổ sung bắc cầu Việt–Anh trong `_evaluate_preferences` cho chiều `keywords` để sản phẩm tiếng Việt của Merchant khớp chính xác với từ khóa `"v-neck"`, `"a-line"`, v.v.

### 2.2. Truyền đầy đủ `preferences` vào `score_single_product` và chuẩn hóa 236 features
- **Trong [`recommendation_scorer.py`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/app/services/recommendation_scorer.py):**
  - Cập nhật `_normalize_product_dict`, `score_single_product(raw_prod, body_shape, preferences=...)` và `rank_products(..., preferences=...)` để nhận và truyền đầy đủ `preferences`, `styles`, `occasions`, `attributes` xuống `FashionFeaturePipeline.transform`.
  - Trả về đầy đủ `preference_features` (dict 6 đặc trưng), `preference_match_count` (`0..6`) và `feature_count` (`230` cho V1, `236` cho V2).
  - Thêm cả `AI_SERVICE_ROOT` và `TRAINING_DIR` vào `sys.path` để nạp sạch cả `preprocessor.joblib` của V1 lẫn V2.
- **Trong [`feature_pipeline.py`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/training/recommendation_scorer_v1/feature_pipeline.py):**
  - Đảm bảo thứ tự 236 features của V2 khớp tuyệt đối với schema đã huấn luyện:
    - `0..4` (`5` features): `shape_apple`, `shape_pear`, `shape_hourglass`, `shape_rectangle`, `shape_inverted_triangle`
    - `5..13` (`9` features): `ptype_*`
    - `14..39` (`26` features): `sil_*`
    - `40..169` (`130` features): `inter_{shape}_x_{sil}`
    - `170..229` (`60` features): `tfidf_*`
    - `230..235` (`6` features): `pref_product_type_match`, `pref_colour_match`, `pref_pattern_match`, `pref_style_match`, `pref_occasion_match`, `pref_keyword_match`
  - Mở rộng `STYLE_SYNONYM_GROUPS`, `OCCASION_SYNONYM_GROUPS` và `VI_TO_EN_TFIDF_BRIDGE` để trích xuất 6 đặc trưng sở thích song ngữ Việt–Anh đồng nhất giữa H&M và SQL Server Merchant.

---

## 3. Kết Quả Kiểm Thử Thực Tế & So Sánh Trước / Sau Khi Sửa

### 3.1. Kết quả chạy bộ kiểm thử tự động (Unit & Regression Tests)
1. **Kiểm thử công cụ Review V3 (`test-batch.cjs`):**
   - Lệnh: `node --test artifacts/recommendation-review-v3-codex/test-batch.cjs`
   - Kết quả: **12/12 tests PASS** (bao gồm 2 bài test mới kiểm tra khóa nút `"✅ Xác nhận các nhãn AI còn lại"` khi chưa xem đủ 395 mẫu và chỉ chuyển sang `human_verified = true` sau khi người dùng đã xem đủ 395 mẫu và bấm xác nhận).
2. **Kiểm thử Python Regression Suite (`test_recommendation_v2_remediation.py`, `test_recommendation_training.py`, `test_recommendation_diversity.py`):**
   - Kết quả: **100% PASS** cho toàn bộ bài kiểm thử schema 230/236 features, truyền `preferences` song ngữ Việt–Anh, xếp hạng công bằng H&M + Merchant không còn trần `0.92`, lọc `Baby/Children` và lọc URL ảnh giả.

### 3.2. So sánh điểm và thứ hạng Trước vs Sau khi sửa (Hybrid H&M + SQL Server Merchant, dáng `pear`, có `preferences`)
Tập ứng viên gồm `100` sản phẩm H&M có ảnh thật + sản phẩm Merchant hợp lệ (`MERCH-WRAP-DRESS-01`, `MERCH-BLAZER-02`, `MERCH-TROUSERS-03`) + 2 sản phẩm vi phạm (`BAD-BABY-01` thuộc `Baby/Children`, `BAD-PLACEHOLDER-02` dùng ảnh giả `example.com`).

| Mô hình | Sản phẩm `MERCH-WRAP-DRESS-01` (Trước sửa) | Sản phẩm `MERCH-WRAP-DRESS-01` (Sau sửa) | Top 3 Hybrid (Sau sửa) | Lọc `Baby/Children` & Ảnh giả |
| :--- | :--- | :--- | :--- | :--- |
| **`RandomForest_v1_Production`** (`230` features) | `suit=0.8225`, `score=79.1250` (**Hạng #1**) | `suit=0.8512`, `score=82.7520` (**Hạng #1**) | **#1** `[sql_server] MERCH-WRAP-DRESS-01` (`82.752`)<br>**#2** `[csv] 0882888002` (`72.1699`)<br>**#3** `[csv] 0575236001` (`72.1630`) | Đạt (`BAD-BABY-01` & `BAD-PLACEHOLDER-02` bị loại) |
| **`LogisticRegression_v2_Balanced`** (`236` features) | `suit=0.9200` *(bị trần 0.92 cắt từ 0.9791)*, `score=87.4000` (**Rớt khỏi Top 3**) | `suit=0.9979`, `score=95.2215` (**Hạng #1**) | **#1** `[sql_server] MERCH-WRAP-DRESS-01` (`95.2215`)<br>**#2** `[csv] 0765123001 - Tan dress` (`95.0072`)<br>**#3** `[csv] 0878013001 - Florida` (`94.7411`) | Đạt (`BAD-BABY-01` & `BAD-PLACEHOLDER-02` bị loại) |
| **`GradientBoosting_v2_Weighted`** (`236` features) | `suit=0.9200` *(bị trần 0.92 cắt từ 0.9673)*, `score=87.4000` (**Rớt khỏi Top 3**) | `suit=0.9967`, `score=95.1195` (**Hạng #1**) | **#1** `[sql_server] MERCH-WRAP-DRESS-01` (`95.1195`)<br>**#2** `[csv] 0817253001 - Raki Dress` (`93.5373`)<br>**#3** `[csv] 0824087002 - Washington Dress` (`93.3612`) | Đạt (`BAD-BABY-01` & `BAD-PLACEHOLDER-02` bị loại) |

### 3.3. Kiểm thử riêng từng nguồn (H&M riêng, Merchant riêng) và Có vs Không có `preferences`
| Kịch bản kiểm thử | `RF_v1_Prod` (Top 1 / Điểm) | `LR_v2_Balanced` (Top 1 / Điểm) | `GB_v2_Weighted` (Top 1 / Điểm) | Nhận xét |
| :--- | :--- | :--- | :--- | :--- |
| **H&M riêng (`csv`) — Có `preferences`** | `0704690001` (`score=73.9346`) | `0824087002` (`score=95.7534`) | `0824087002` (`score=94.5209`) | Đầy đủ giải thích tiếng Việt + khớp sở thích (`styles`, `occasions`, `keywords`). |
| **H&M riêng (`csv`) — Không `preferences`** | `0704690001` (`score=68.9346`) | `0824087002` (`score=90.7534`) | `0824087002` (`score=89.5209`) | Khi không có `preferences`, điểm giảm đúng `5.0` điểm thưởng sở thích/embedding. |
| **Merchant riêng (`sql_server`) — Có `preferences`** | `MERCH-WRAP-DRESS-01` (`score=63.7520`) | `MERCH-WRAP-DRESS-01` (`score=88.2235`) | `MERCH-WRAP-DRESS-01` (`score=87.2205`) | Trích xuất đúng `5/6` đặc trưng sở thích tiếng Việt (`preference_match_count = 5`). |
| **Merchant riêng (`sql_server`) — Không `preferences`** | `MERCH-WRAP-DRESS-01` (`score=58.7520`) | `MERCH-WRAP-DRESS-01` (`score=83.2235`) | `MERCH-WRAP-DRESS-01` (`score=82.2205`) | Thứ hạng nội bộ ổn định; điểm thấp hơn đúng `5.0` điểm so với khi khớp `preferences`. |
| **Hybrid (`csv` + `sql_server`) — Có `preferences`** | `MERCH-WRAP-DRESS-01` (`score=82.7520`, #1) | `MERCH-WRAP-DRESS-01` (`score=95.2215`, #1) | `MERCH-WRAP-DRESS-01` (`score=95.1195`, #1) | Sản phẩm Merchant và H&M cạnh tranh công bằng trong Top 3 trên cả 3 mô hình. |
| **Hybrid (`csv` + `sql_server`) — Không `preferences`** | `MERCH-WRAP-DRESS-01` (`score=72.3520`, #1) | `0765123001` (`85.0072`, #1), `MERCH-WRAP-DRESS-01` (`84.8215`, #3) | `MERCH-WRAP-DRESS-01` (`score=84.7195`, #1) | Không có trần `0.92`; cả H&M và Merchant đều nằm trong Top 3 dựa thuần vào độ phù hợp dáng người. |

---

## 4. Chuẩn Bị Đánh Giá Vòng Tiếp Theo: Thiết Kế Tập `Final-Test` Độc Lập & Điều Kiện Đạt `GO`

### 4.1. Hiện trạng kho dữ liệu và ảnh cục bộ
- Toàn bộ `100` file ảnh cục bộ trong `ai-service/datasets/recommendation_body_shape_v2_p0_20261107/images` hiện đã được phân bổ hết:
  - `81` sản phẩm (`405` mẫu; `395` mẫu sau khi loại 2 sản phẩm thiếu ảnh) thuộc tập `train`.
  - `10` sản phẩm (`50` mẫu) thuộc tập `validation`.
  - `8` sản phẩm (`40` mẫu) thuộc tập `legacy_test`.
  - `1` sản phẩm (`0659293001`, `5` mẫu) thuộc tập `quarantined` (trùng SHA256 pixel ảnh).
- Tập `final_test.json` hiện tại có `0` mẫu (`[]`). Theo đúng nguyên tắc kiểm toán, **tuyệt đối không lấy `Validation` (`50` mẫu) hoặc `Legacy Test` (`40` mẫu) để khai báo làm `Final-Test`**.

### 4.2. Đặc tả dữ liệu cần bổ sung để tạo `Final-Test` độc lập
Để có một tập `Final-Test` đủ điều kiện thống kê cho quyết định `GO`:
1. **Quy mô tối thiểu:**
   - **16 đến 20 sản phẩm người lớn mới** $\times$ **5 dáng người** (`apple`, `pear`, `hourglass`, `rectangle`, `inverted_triangle`) = **80 đến 100 mẫu (`pair_id`)**.
2. **Nguồn sản phẩm và ảnh thật:**
   - Chọn từ `73,000+` sản phẩm người lớn (`Ladieswear`, `Divided`, `Menswear` — loại bỏ hoàn toàn `Baby/Children`) trong `articles.csv` có tải ảnh sản phẩm thật (`.jpg`), **hoặc** kết hợp thêm các sản phẩm thật từ `SQL Server Merchant` có ảnh thật và mô tả đầy đủ.
3. **Cách ly tuyệt đối theo 5 khóa chống rò rỉ (5 Anti-Leakage Keys):**
   - Toàn bộ sản phẩm trong `Final-Test` phải có giao bằng `0` (`overlap = 0`) với cả `Train`, `Validation` và `Legacy Test` trên cả 5 khóa:
     1. `article_id`
     2. `product_code` (7 chữ số đầu của mã H&M hoặc mã gốc sản phẩm)
     3. `image_pixel_sha256` (hash nội dung file ảnh thật)
     4. `normalized_desc_sha256` (hash mô tả sau chuẩn hóa)
     5. `canonical_garment_name` (tên chuẩn hóa của trang phục)
4. **Quy trình gán nhãn độc lập (`Blind Human-First Review`):**
   - Người duyệt chọn nhãn `0 / 1 / 2` **trước khi xem gợi ý AI** (`human_verified = true`, `label_source = "human_verified"`, `ai_seen_at_decision = false`, `independent_final_test_eligible = true`).
   - Đảm bảo trên mỗi dáng người đều có đủ cả 3 mức độ phù hợp (`0`: Ít phù hợp, `1`: Trung bình, `2`: Tôn dáng) để phép đo `NDCG@3` và `Macro-F1` phản ánh đúng chất lượng xếp hạng trên cả 5/5 dáng người.

### 4.3. Danh mục điều kiện còn thiếu để chuyển từ `NO-GO` sang `GO`
| Hạng mục | Trạng thái hiện tại | Hành động cần thực hiện tiếp theo |
| :--- | :--- | :--- |
| **1. Cơ chế xác nhận nhãn `human_verified` trên Review V3** | **ĐÃ HOÀN THÀNH** | Người dùng mở `artifacts/recommendation-review-v3-codex/index.html`, xem qua các trang và bấm `"✅ Xác nhận các nhãn AI còn lại"` để xuất bản `review_v3_batch.json` có `human_verified = true`. |
| **2. Công bằng xếp hạng H&M + SQL Server Merchant & bỏ trần `min(0.92)`** | **ĐÃ HOÀN THÀNH** | Đã sửa trong [`unified_recommendation.py`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/app/services/unified_recommendation.py) và kiểm chứng bằng regression tests. |
| **3. Truyền `preferences` vào `score_single_product` & khớp 236 features** | **ĐÃ HOÀN THÀNH** | Đã sửa trong [`recommendation_scorer.py`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/app/services/recommendation_scorer.py) và [`feature_pipeline.py`](file:///c:/Users/LENOVO/Documents/GitHub/FashionAI/ai-service/training/recommendation_scorer_v1/feature_pipeline.py). *(Lưu ý: Khi retrain V2 ở bước sau, cần sinh tổ hợp `preferences` trong `train.json` hoặc chỉ giữ `230` features ở tầng model để 6 cột cuối không có phương sai bằng 0 khi fit).* |
| **4. Khôi phục 100% nhãn `human_verified` cho `Validation` (`50` mẫu) & `Legacy Test` (`40` mẫu)** | **CHỜ THỰC HIỆN** | Giữ nguyên 90 nhãn `human_verified` từ bản gốc `P0` cho `validation.json` và `legacy_test.json` (bao gồm khôi phục nhãn lớp `2` cho dáng `hourglass`) khi chạy lại bước chuẩn bị dữ liệu. |
| **5. Xây dựng tập `Final-Test` độc lập (`80–100` mẫu, `16–20` sản phẩm mới)** | **CHỜ THỰC HIỆN** | Thu thập 16–20 sản phẩm người lớn mới có ảnh thật, duyệt mù (`human_verified = true`, `ai_seen_at_decision = false`) và chạy đánh giá cuối cùng trước khi mở khóa Production. |
