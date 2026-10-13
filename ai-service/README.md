# FashionAI AI Service

Khung thư mục AI service dùng FastAPI, tách riêng code API và training.

## Chạy khung API

```powershell
cd ai-service
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

- `GET /health`: kiểm tra service sống, chưa kiểm tra model.
- `POST /analyze-body`: placeholder, trả HTTP 501.
- `POST /clip-score`: placeholder Sprint 3, trả HTTP 501.
- Swagger: http://localhost:8000/docs

`.env` hiện là cấu hình mẫu. Việc đọc cấu hình và load model trong lifespan chưa triển khai. Các module services, schemas, training và tests là khung TODO, chưa có logic AI hay bài test thực tế. Chưa cài hoặc tải YOLO/CLIP; bổ sung thư viện tương ứng khi triển khai model.

17 keypoints của YOLO-pose không có điểm eo; không thể đo trực tiếp độ rộng eo chỉ bằng bộ keypoints này. Cần chọn thêm phương pháp phân đoạn/các mốc cơ thể và kiểm chứng cách phân loại trước khi triển khai.

## Docker độc lập

Chạy từ thư mục gốc repo:

```powershell
docker build -t fashionai-ai ./ai-service
docker run --rm -p 8000:8000 --env-file ai-service/.env fashionai-ai
```

Docker Compose hiện tại chưa tích hợp AI service. Khi triển khai model, cần cấu hình mount weights, tài nguyên CPU/GPU và kết nối backend riêng.

Không commit `.env`, ảnh huấn luyện, weights hoặc ảnh upload. Khung API chưa nhận hay lưu ảnh; khi bổ sung upload cần đảm bảo xóa ảnh tạm sau xử lý, kể cả khi có lỗi.
