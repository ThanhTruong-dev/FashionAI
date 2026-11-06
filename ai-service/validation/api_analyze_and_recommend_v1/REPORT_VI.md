# Kết quả API 3.4–3.5 — 24/10/2026

Đã thêm `POST /analyze-and-recommend` vào router body_shape hiện có của `app.main:app`. Gọi nguyên `ReferenceStylistSession.run()` của ai_stylist_v2; không sao chép hoặc thay đổi thuật toán, checkpoint, catalog, dataset, Backend/Frontend/CSDL.

## Kết quả chạy HTTP thật

Uvicorn local tại `127.0.0.1:8011`, một worker, Python `.venv`, model thật CPU. Server kiểm thử đã được dừng sau khi hoàn tất.

- `body_test_01.jpg` + sở thích mẫu: HTTP 200, `rectangle`, softmax **0.5480589270591736**, mức **low**, 10 sản phẩm, ngân sách dáng **0.00685073658823967**. Nhãn không được coi là đã kiểm chứng.
- Sản phẩm đầu: mã **0649274001**, tên **Luna**, loại **Dress**, màu **Dark Blue**, họa tiết **Solid**, ranking **100.0**. Đây là điểm ranking theo yêu cầu, không phải xác suất. Lý do có khớp loại/màu/họa tiết và hai rule rectangle trong mô tả gốc.
- Ảnh không có người: HTTP 200, unknown, 10 sản phẩm theo sở thích, điểm dáng 0.
- Cùng ảnh RGB không có sở thích: HTTP 200, 10 sản phẩm; tái sử dụng session/model đã nạp.
- Ảnh hỏng: 422; MIME không hỗ trợ: 415; JSON hỏng: 422; ảnh >10 MiB: 413; gửi JSON đường dẫn server thay vì upload: 422.
- `/health` trước/sau inference: HTTP 200, `{"status":"ok"}`. Hai route `/analyze-body`, `/clip-score` giữ 501 như cũ.
- Sau các request không còn thư mục `_api_...` của thử nghiệm trong cả ba tầng pipeline. Không trả đường dẫn server hoặc trace, giá bán, URL ảnh sản phẩm.

Xem [JSON thực tế đầy đủ](20261024T094904_9115ab4c/actual_response.json), [12 kiểm tra HTTP](20261024T094904_9115ab4c/summary.json), [log Uvicorn](20261024T094904_9115ab4c/uvicorn.log).

## Kiểm thử và tính toàn vẹn

- **22/22 test API đạt**: hợp lệ, thiếu/rỗng sở thích, low, unknown, bytes ảnh sai, MIME giả, APNG, giới hạn pixel/dung lượng, JSON sai, chống chèn đường dẫn/nhãn, filename traversal, lỗi khởi tạo/inference, cleanup cả khi lỗi, cache giữa request, request đồng thời, schema và route cũ.
- Test API dùng classifier stub để kiểm tra hợp đồng nhưng sản phẩm/ranking dùng catalog H&M thật. Không coi các fixture này là kết quả người thật.
- **102/102 test hồi quy pipeline cũ đạt**.
- **12/12 kiểm tra HTTP qua Uvicorn/model thật đạt**; không tính Accuracy/MAE.
- [integrity_after.json](integrity_after.json): 48 checksum file nguồn/model/catalog được đối chiếu; chỉ main và route body_shape thay đổi theo yêu cầu API. Các pipeline cũ, trọng số, products.csv, embeddings giữ nguyên. Các file schema/model_loader là stub TODO được triển khai thêm, ngoài danh sách checksum này.
- Đã thêm dependency web vào `.venv`; không phiên bản package hiện có nào bị đổi. Xem `before.json`, `dependency_plan.json` và `integrity_after.json`. Không cài lại hoặc train thư viện/model ML.

## File tạo/sửa

- Sửa: `app/main.py`, `app/api/routes/body_shape.py`, `app/schemas/body_shape.py`, `app/models/model_loader.py`, phần hướng dẫn API của `README.md`.
- Tạo: `app/services/analyze_recommend_service.py`, `tests/test_analyze_recommend_api.py`, `test_analyze_recommend_http.py`, `requirements-api-test.txt`, `API_ANALYZE_RECOMMEND_VI.md`, các bằng chứng JSON/log trong thư mục validation này.

Model/catalog được nạp lười một lần mỗi process; khóa inference bảo vệ cache/YOLO. File upload cùng mọi ảnh/tensor/report trung gian do request tạo được quản lý bằng context tạm và dọn trên luồng xử lý thành công/lỗi. JSON chỉ whitelist các trường công khai. Thiếu thông tin hình thể khác với file ảnh hỏng: trường hợp đầu có thể fallback preferences HTTP 200, trường hợp sau trả 422.

Giới hạn chất lượng dự đoán, đồ rộng, che khuất, reliability chưa hiệu chỉnh và nhãn train tham khảo giữ nguyên như v2. API chỉ đóng gói chức năng; không làm model chính xác hơn. Chưa tích hợp C#/React/SQL Server, chưa Virtual Try-On. Xem [tài liệu chạy và hợp đồng Backend](../../API_ANALYZE_RECOMMEND_VI.md).
