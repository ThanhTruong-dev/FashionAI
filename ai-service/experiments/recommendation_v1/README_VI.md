# FashionAI 3.5 — Recommendation Engine thử nghiệm

Engine đã được hoàn thiện từ `catalog.py`, `engine.py`, `rules.json` hiện có, không viết lại từ đầu. Chạy CPU với Python/NumPy trong `.venv`, không cần cài thêm thư viện, train hoặc gọi các model AI cũ. Chưa tích hợp API hoặc website.

## Chạy thử bằng PowerShell

```powershell
Set-Location 'C:\Users\LENOVO\Documents\GitHub\FashionAI\ai-service'
.\.venv\Scripts\python.exe -X utf8 -B .\test_recommendation.py --demo
```

Demo gồm 9 kịch bản: apple, pear, hourglass, rectangle, inverted_triangle, unknown, dự đoán confidence thấp, trạng thái quan sát uncertain, và embedding của sản phẩm yêu thích. Mỗi kịch bản lấy Top 10 sản phẩm thật từ catalog. Các dáng người trong demo là **đầu vào giả định để test code**, không phải nhãn thật được gán cho người hay sản phẩm.

Thay sở thích bằng JSON mẫu:

```powershell
.\.venv\Scripts\python.exe -X utf8 -B .\test_recommendation.py --request .\experiments\recommendation_v1\request.example.json
```

JSON mẫu ưu tiên áo T-shirt/Blouse, màu Dark Red/White, họa tiết Solid, mô tả có cotton. Đây là sở thích thử nghiệm, không phải kết quả model nhận diện ảnh.

## Đầu vào

- `preferences`: loại quần áo (`product_types`), màu (`colours`), họa tiết (`patterns`), từ khóa mô tả (`keywords`). Một chiều khớp ít nhất một giá trị sẽ nhận trọng số của chiều đó. Từ khóa là cụm từ, không khớp một phần tùy tiện của từ khác.
- `filters`: điều kiện bắt buộc theo `product_types`, `colours`, `patterns`, `audiences`; dùng tiền tố `exclude_` để loại trừ. Bộ lọc khác sở thích: không tự bỏ bộ lọc để cố đủ 10 kết quả.
- `liked_product_ids`: mã sản phẩm đã thích để tìm tương tự bằng centroid cosine embedding FashionNet đã lưu. Các mã này không được đưa lại vào kết quả.
- `exclude_product_ids`: mã sản phẩm không muốn nhận.
- `body_shape`: một trong năm dáng hoặc `unknown`.
- `body_shape_source`: `predicted`, `user_selected` hoặc `unknown`. Mặc định `predicted`, nên thiếu confidence sẽ không tự coi dáng là đã xác nhận.
- `body_shape_confidence`: điểm [0,1] hoặc null, chỉ dùng giảm/bỏ điểm quy tắc dáng; không coi là xác suất đúng giải phẫu.
- `body_observability`: `suitable`, `uncertain`, `unsuitable`, `not_assessed`. Chưa tự gọi hoặc tích hợp checker ảnh; đây chỉ là đầu vào có thể nhận từ bước khác sau này.
- `top_k`: mặc định 10, cho phép 1–100.

Mã sản phẩm phải là chuỗi đúng trong catalog, giữ số 0 đầu, ví dụ lấy từ `product_id` của báo cáo. Giá trị thuộc tính hợp lệ có trong `vocabulary.json` mỗi thư mục kết quả; không tự dịch tên màu/loại thành dữ liệu không có. Các giá trị được so khớp không phân biệt hoa/thường.

Phạm vi mặc định: 50.382 sản phẩm quần áo Upper body/Lower body/Full body, bỏ nhóm Baby/Children. Toàn bộ 105.100 sản phẩm vẫn được giữ nguyên trong catalog/embedding. Không suy giới tính từ dáng người; `audiences` là trường phân nhóm có sẵn của H&M để người dùng chọn.

## Xếp hạng và độ tin cậy

1. Áp dụng phạm vi danh mục và bộ lọc cứng, loại mã đã thích/đã loại.
2. Điểm sở thích: loại 3, màu 2, họa tiết 1, từ khóa 1; chỉ tính chiều được yêu cầu.
3. Nếu có sản phẩm yêu thích, cosine chuẩn hóa [0,1] nhận tối đa 0,25 điểm phụ.
4. Điểm quy tắc dáng người tối đa 0,10 nếu do người dùng chọn. Với dự đoán: thiếu confidence hoặc dưới 0,60 thì **0 điểm**; nếu đủ ngưỡng chỉ tối đa `0,05 × confidence`. Quan sát uncertain/unsuitable cũng cho 0 điểm dù confidence cao.
5. Tổng tất cả điểm phụ nhỏ hơn một đơn vị điểm sở thích. Vì vậy chúng không lấn át một đơn vị ưu tiên sở thích. Điểm bằng nhau thì dùng mã sản phẩm làm thứ tự cố định; mỗi `product_code` chỉ lấy một biến thể.

Điểm hiển thị `100 × tổng điểm / tổng điểm tối đa của yêu cầu`. Đây là **điểm xếp hạng**, không phải phần trăm phù hợp, không so trực tiếp giữa các yêu cầu khác nhau. Ngưỡng confidence 0,60 là mặc định kỹ thuật chưa hiệu chỉnh. Confidence cao không chứng minh dáng đúng; engine không xác nhận giải phẫu.

Không có sở thích, dáng người hoặc lịch sử yêu thích thì vẫn trả mẫu sản phẩm theo thứ tự cố định, ghi rõ chưa cá nhân hóa, không tự gọi là bán chạy/phổ biến.

## Quy tắc có thể chỉnh sửa

Sửa bản sao [rules.json](rules.json), rồi truyền `--rules <đường dẫn bản sao>`. Không cần thay model:

- Apple: tham khảo cổ V/vạt chéo từ mô tả.
- Pear: tham khảo chi tiết phần trên hoặc phần dưới dáng thẳng/chữ A.
- Hourglass: tham khảo đai eo/vạt chéo nếu người dùng thích.
- Rectangle: tham khảo bèo, chi tiết tạo điểm nhấn hoặc đai eo.
- Inverted triangle: tham khảo chi tiết phần dưới hoặc cổ V.

Mỗi quy tắc có loại sản phẩm, từ khóa, trọng số, lý do tiếng Việt và ID. Chỉ có điểm cộng, không cấm kiểu đồ theo hình thể. Đây là lựa chọn phong cách chủ quan, **không phải quy tắc khoa học hoặc cam kết mặc phù hợp**. Từ khóa mô tả chưa phải bộ hiểu ngôn ngữ đầy đủ; cần xem sản phẩm thực tế. Bước này gợi ý sản phẩm đơn, chưa tạo bộ outfit hoàn chỉnh.

## Ánh xạ sản phẩm và embedding

CSV có 105.100 mã `article_id` duy nhất; embedding float32 có shape `(105100, 256)`, không NaN/Inf/vector rỗng. Dòng dữ liệu CSV số `i` ghép với vector `i`, không tính header. Không sắp xếp/lọc riêng một phía.

Notebook xuất CSV theo `df` và embedding theo chỉ số `X` liên tiếp; kiểm tra hàng xóm embedding cũng hỗ trợ tính nhất quán. Tuy nhiên không có ảnh H&M gốc hoặc `imgs.npy` tại máy để tính lại và chứng minh từng vector. Notebook cũ còn có nhánh tái sử dụng `imgs.npy` chỉ bằng shape. Vì vậy **chưa chứng minh độc lập ánh xạ nội dung từng ảnh gốc**.

`catalog.lock.json` khóa checksum hai file và toàn bộ thứ tự mã sản phẩm, ngăn thay nguồn, đảo dòng hoặc đổi ledger âm thầm từ thời điểm này. Không tự tạo lại lock khi có lỗi. `catalog_audit.json` giữ bằng chứng code xuất và giới hạn; không cần lặp lại audit đã hoàn thành.

CSV có 29 cột, 404 mô tả trống và các lớp hiếm đã gộp thành `Other` trong notebook FashionNet. Không có giá, URL ảnh, đường dẫn ảnh hoặc tồn kho. Engine không tự tạo các thông tin này hoặc khẳng định sản phẩm còn mua được.

## Đầu ra và kiểm thử

Mỗi lần chạy tạo thư mục mới `uploads/recommendation_v1/<UTC>_<id>/`, gồm:

- `index.html`: xem kịch bản, 10 sản phẩm, thuộc tính, điểm và lý do.
- `results.json`: `scenarios[].result.items[]` chứa product_id, tên, thuộc tính, dòng CSV/embedding, điểm, thành phần điểm và bằng chứng lý do.
- `summary.json`, `run_config.json`, `integrity.json`, `catalog_audit.json`, `vocabulary.json`.

```powershell
.\.venv\Scripts\python.exe -X utf8 -B -m unittest discover -s tests -p test_recommendation.py -v
```

Các test dùng fixture tổng hợp chỉ để kiểm tra phần mềm; demo và báo cáo sản phẩm dùng dữ liệu H&M thật. Chưa đo chất lượng cá nhân hóa, CTR, mức hài lòng hoặc độ phù hợp theo dáng người vì chưa có phản hồi/nhãn đánh giá. Xem [REPORT_VI.md](REPORT_VI.md) để biết kết quả đã chạy.
