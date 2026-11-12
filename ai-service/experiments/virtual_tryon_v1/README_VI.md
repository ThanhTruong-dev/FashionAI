# 3.6 Virtual Try-On — thử nghiệm có điều kiện

**Trạng thái hiện tại: BLOCKED phần sinh ảnh.** Đã chạy preflight và HTTP validation/readiness thật; chưa chạy inference VTO, chưa có ảnh thử đồ hoặc metric chất lượng. API không thay ảnh sinh bằng ảnh gốc, collage, overlay hay ảnh do model khác tạo.

## Phương án đã chọn và bằng chứng nguồn

Chọn **CatVTON bản SD1.5 có mask** làm ứng viên thử nghiệm nghiên cứu: giao diện ba ảnh người/sản phẩm/mask phù hợp với API, giảm phụ thuộc vào auto human parsing. Tác giả công bố khoảng dưới 8 GB VRAM tại 1024×768 và giấy phép CC BY-NC-SA 4.0 cho code/checkpoint/demo. Đây là số liệu của tác giả, chưa benchmark trên máy này. [Repo chính thức](https://github.com/Zheng-Chong/CatVTON), [model card](https://huggingface.co/zhengchong/CatVTON).

IDM-VTON cũng được tác giả công bố dưới CC BY-NC-SA 4.0, với bộ phụ thuộc/preprocessing riêng; chưa có tài nguyên cục bộ hoặc bằng chứng để ưu tiên nó trên máy này. [Repo IDM-VTON](https://github.com/yisol/IDM-VTON). Không tự thay sang bản FLUX hoặc model khác có yêu cầu tài nguyên/giấy phép khác.

Không có quyền sử dụng thương mại được xác nhận cho VTO. Backend C# hoàn thành không tự giải quyết giới hạn này; cần lựa chọn model/provider có quyền phù hợp trước khi dùng cho sản phẩm thương mại. Cấu hình hiện chỉ nhận scope `noncommercial_research`.

## Tài nguyên đã kiểm tra

- Môi trường hiện có: PyTorch `2.14.1+cpu`, `torch.cuda.is_available()=False`. Điều này xác nhận môi trường hiện không chạy CUDA; không đủ để kết luận máy vật lý tuyệt đối không có GPU NVIDIA.
- RAM hệ thống đọc được: 14.702.026.752 byte, khoảng 13,69 GiB; ổ C còn khoảng 11,74 GiB tại thời điểm preflight. Chưa chứng minh đủ chỗ cho toàn bộ models/cache/dependencies mới.
- Chưa có `diffusers`, `transformers`, `accelerate`, `safetensors`, `huggingface_hub`, code CatVTON local, attention/base inpainting weights, VAE cache hoặc deployment license review.
- Chưa có bộ ảnh người–sản phẩm–mask được review, có quyền sử dụng, hoặc paired ground truth VTO. Không suy garment mask từ mask toàn người YOLO Seg.

Xem [preflight thực tế](../../validation/virtual_tryon_v1/preflight_20261101.json). Không cài thêm/hạ phiên bản thư viện trong môi trường FashionNet/YOLO, không tự tải hàng GB weights.

## Code đã chuẩn bị

`app/services/virtual_tryon.py` kiểm tra dependency, CUDA, ngân sách GPU tối thiểu 8 GiB theo chính sách thử nghiệm, local paths, thành phần base/attention/VAE, license evidence và asset hashes. `available=true` chỉ nghĩa là cấu hình qua preflight; trạng thái vẫn là `configured_unverified`, không chứng minh chất lượng hay khả năng inference.

`worker.py` là adapter tùy chọn cho API công khai `CatVTONPipeline`, tham chiếu [mã pipeline chính thức](https://github.com/Zheng-Chong/CatVTON/blob/main/model/pipeline.py). **Worker chưa được xác minh với weights thật.** Nó chạy trong subprocess, đặt offline/cache variables trước khi import diffusion stack, dùng local base/attention và cache VAE chính thức `stabilityai/sd-vae-ft-mse`; giữ safety checker của model. Timeout 240 giây; một request VTO mỗi service process, request tiếp theo nhận 429. Model được nạp mới cho mỗi subprocess; chưa tối ưu warm cache hoặc throughput.

Khi có máy GPU/môi trường riêng phù hợp:

1. Đọc, chốt revision của repo CatVTON và giấy phép riêng của base model/VAE/weights; lấy assets được phép từ nguồn chính thức. Tách môi trường GPU khỏi `.venv` đang hoạt động; không trộn các bản dependencies cũ/mới tùy tiện.
2. Đặt repo/weights/cache local trong `ai-service`; path config không nhận remote URL hoặc đường dẫn client.
3. Dùng `deployment.template.json` làm cấu trúc, ghi thành file **mới** `models/virtual_tryon/deployment.json` sau review. `asset_sha256` phải liệt kê đầy đủ file code/model/cache trong bốn thư mục runtime, trừ `.git` và `__pycache__`; không ghi SHA giả. Các weights không kèm trong repository này.
4. Ghi reviewer/time/evidence/hash thật cho license review. Preflight chỉ kiểm tra thông tin được khai báo và hash, không tự chứng minh giấy phép đúng hoặc người duyệt có thẩm quyền.
5. Chạy API này trong môi trường GPU đã chuẩn bị, gọi readiness rồi inference với ảnh/mask có quyền sử dụng. Lưu báo cáo riêng bằng tên mới, kiểm tra logo/chữ/texture, tay/mặt, biên mask, tư thế, và các lỗi sinh hình.

```powershell
.\.venv\Scripts\python.exe -X utf8 -B experiments/virtual_tryon_v1/preflight.py --output validation/virtual_tryon_v1/NEW_REPORT.json
```

Có thể thêm `--person`, `--garment`, `--mask` để kiểm tra file local thật trong `ai-service`. Preflight không sinh ảnh; exit 2 là bị chặn có chủ đích. Gọi API mới để thực hiện inference sau khi đã qua prerequisites. Không dùng môi trường CPU hiện tại để suy rằng thời gian sinh ảnh hoặc chất lượng đã được đo.

## Dữ liệu và đánh giá cần có

[VITON-HD](https://github.com/shadow2496/VITON-HD) được nhóm tác giả mô tả cho nghiên cứu và công bố CC BY-NC 4.0. [Dress Code](https://github.com/aimagelab/dress-code) yêu cầu nộp đơn/thỏa thuận, email tổ chức và ghi rõ không phát hành cho công ty tư nhân. Chưa tải hoặc xin quyền hai bộ này. Ảnh catalog Shopee/Lazada không tự có quyền dùng để train/evaluate VTO.

Với dữ liệu tự thu, cần consent/quyền ảnh người và sản phẩm, source ID, subject ID, garment ID, mask đã kiểm tra, paired target nếu có, split độc lập theo người/sản phẩm và provenance. Không tạo target bằng chính model rồi dùng làm nhãn thật.

Đánh giá paired chỉ dùng SSIM/LPIPS khi ảnh target thực sự tương ứng người/sản phẩm và điều kiện chụp đã kiểm tra; không tính trên cặp unpaired tùy ý. FID/KID cần bộ ảnh đủ lớn, protocol và feature extractor được khóa. Unpaired cần chấm mù bởi người đánh giá về giữ sản phẩm, giữ danh tính, lỗi hình học và độ tự nhiên. Mọi ô metric hiện là `null`. Preview không xác nhận size, số đo hay độ vừa thực tế.
