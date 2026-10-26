# FashionAI - Trợ lý thời trang AI

Ứng dụng web giúp người dùng tạo và quản lý hồ sơ thời trang cá nhân, với các tính năng AI Stylist.

## Tính năng

- ✨ Giao diện hiện đại, responsive
- 🏠 Trang chủ với điều hướng
- 👤 Quản lý hồ sơ thời trang cá nhân
- 🎨 Chọn phong cách thời trang ưa thích (tối đa 3)
- 💰 Đặt ngân sách cho outfit
- 📍 Chọn địa điểm sử dụng thường xuyên
- 💾 Lưu và cập nhật hồ sơ
- 🔔 Thông báo khi lưu thành công

## Cấu trúc dự án

```
FashionAI/
├── index.html                      # Trang chủ
├── pages/                          # Các trang con
│   ├── 1-ho-so-thoi-trang.html   # Trang hồ sơ thời trang
│   ├── 2-ai-stylist.html         # Trang AI Stylist
│   ├── explore.html               # Trang khám phá (placeholder)
│   └── community.html             # Trang cộng đồng (placeholder)
├── assets/                         # Tài nguyên
│   ├── css/
│   │   ├── common.css             # CSS dùng chung
│   │   ├── home.css               # CSS trang chủ
│   │   ├── 1-ho-so-thoi-trang.css # CSS trang profile
│   │   └── 2-ai-stylist.css       # CSS trang AI Stylist
│   └── js/
│       ├── common.js              # JavaScript dùng chung
│       ├── 1-ho-so-thoi-trang.js  # JavaScript trang profile
│       └── 2-ai-stylist.js        # JavaScript trang AI Stylist
└── README.md                       # Tài liệu này
```

## Cách sử dụng

### Chạy dự án
```powershell
# Mở trang chủ
start index.html
```

### Điều hướng
- **Trang chủ** (`index.html`): Tổng quan và điều hướng đến các trang khác
- **Hồ sơ thời trang** (`pages/profile.html`): Quản lý thông tin cá nhân
- **Các trang khác**: Đang được phát triển

### Sử dụng trang Hồ sơ
1. Từ trang chủ, click vào "Hồ sơ thời trang"
2. Điền thông tin cá nhân:
   - Chiều cao và cân nặng
   - Chọn 1-3 phong cách thời trang
   - Đặt ngân sách từ X đến Y VNĐ
   - Chọn địa điểm sử dụng (đi làm, đi chơi, sự kiện, du lịch)
3. Nhấn "Lưu hồ sơ thời trang"
4. Xem preview hồ sơ cập nhật ở bên phải

## Các phong cách có sẵn

- Minimalist
- Smart casual
- Streetwear
- Vintage
- Feminine
- Sporty
- Classic

## Công nghệ sử dụng

- HTML5
- CSS3 (Grid, Flexbox, Animations)
- Vanilla JavaScript (ES6+)
- Responsive Design

## Thêm trang mới

### Bước 1: Tạo file HTML mới
Tạo file trong folder `pages/`, ví dụ `pages/new-page.html`:

```html
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>FashionAI - Trang mới</title>
    <link rel="stylesheet" href="../assets/css/common.css">
    <link rel="stylesheet" href="../assets/css/new-page.css">
</head>
<body>
    <!-- Copy header từ trang khác -->
    <!-- Thêm nội dung của bạn -->
    <!-- Copy footer từ trang khác -->
    
    <script src="../assets/js/common.js"></script>
    <script src="../assets/js/new-page.js"></script>
</body>
</html>
```

### Bước 2: Tạo CSS riêng (nếu cần)
Tạo file `assets/css/new-page.css` với styles riêng cho trang đó.

### Bước 3: Tạo JavaScript riêng (nếu cần)
Tạo file `assets/js/new-page.js` với chức năng riêng cho trang đó.

### Bước 4: Thêm link vào navigation
Cập nhật menu trong tất cả các trang:
```html
<a href="new-page.html" class="nav-link">Trang mới</a>
```

## Tùy chỉnh

### Thay đổi màu chủ đạo
Trong file `assets/css/common.css`:

```css
/* Màu chính (tím) */
#8b5cf6

/* Màu nút chính (nâu đỏ) */
#7c2d12
```

### Thay đổi hình ảnh profile
Trong file `pages/profile.html`, tìm thẻ `<img>` trong `.profile-image` và thay URL:

```html
<img src="YOUR_IMAGE_URL" alt="Profile">
```

## Trình duyệt hỗ trợ

- ✅ Chrome/Edge (phiên bản mới nhất)
- ✅ Firefox (phiên bản mới nhất)
- ✅ Safari (phiên bản mới nhất)

## Tác giả

FashionAI © 2026

## License

MIT License
