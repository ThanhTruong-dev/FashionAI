# Datasets

Chưa có dataset phân loại dáng người đủ tin cậy để train. Ghi nguồn, giấy phép,
hồ sơ đo, quy tắc gán nhãn và cách chia train/validation/test tại đây.
Ảnh và nhãn huấn luyện không được commit vào Git.

## BodyM — số đo từ người thật

Đã tải CSV chính thức vào `body_shape_measurements/` và chạy bộ chuyển đổi do
người dùng cung cấp. Bảng `bodym_measurements_real.csv` có 2.505 bản ghi số đo,
2.504 subject_id khác nhau; một ID trùng giữa testA/testB cần rà nguồn. Có 34
dòng chênh chiều cao metadata/mesh >5 cm, chưa tự sửa hoặc loại.

Mọi nhãn dáng người là unknown; chưa tải/ghép ảnh và chưa train. Nguồn số đo
thật chưa đồng nghĩa có dataset phân loại 5 dáng đã xác thực. Xem
[nguồn, kiểm tra và kế hoạch mapping](../data_prep/bodym/README.md) và
[báo cáo dữ liệu thực tế](body_shape_measurements/audit_v1/REPORT_VI.md).

## Dataset kiểm chứng Model 2.2

`model_2_2_validation/` đã có manifest rỗng và các thư mục images, annotations,
permissions, runs, reports. Chưa thêm ảnh người thật hoặc nhãn dáng người.
Xem [hướng dẫn và mẫu](../validation/model_2_2/README.md).
Các file dataset local bị Git bỏ qua theo cấu hình hiện có; dùng lệnh `init`
để tạo lại cấu trúc trên máy khác. Không đưa ảnh/quyền sử dụng cá nhân vào Git.

## Dataset riêng cho fine-tuning 5 dáng người

`body_shape_classification/` được khởi tạo rỗng bằng
`python -B manage_body_shape_dataset.py init`. Gồm images/real,
images/synthetic_3d, evidence, permissions, assets, splits, reports,
manifest.json và protocol.json nháp. Không tự sao chép dữ liệu Model 2.2.

Nhãn dự kiến: pear, apple, hourglass, rectangle, inverted_triangle;
unknown là trạng thái chưa kết luận, không phải lớp supervised thứ sáu.
Xem [hướng dẫn và mẫu metadata](../data_prep/body_shapes/README.md).
