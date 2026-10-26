# AI Stylist frontend

## Xem giao diện

Chạy `npm run dev` trong `frontend/`, mở `/ai-stylist`.
Trang kết quả `/ai-stylist/result` cần được mở từ nút tạo đề xuất; khi thiếu state sẽ quay về form.

## Phạm vi

- Chỉ frontend, chưa gọi API thật. Quota mặc định 12 nằm trong context, dùng chung với header, reset khi tải lại ứng dụng.
- Mock có 3 outfit. Top-4/Top-5 hiển thị toàn bộ 3 outfit và ghi rõ giới hạn dữ liệu mẫu.
- Tổng giá tính từ items. Lượt AI chỉ bị trừ sau khi nhận kết quả thành công, chặn bấm tạo trùng.
- Giữ tiêu chí và ảnh trong router state khi quay lại chỉnh sửa. Ảnh chỉ nằm trên trình duyệt; không gửi lên server trong bản demo.
- Nút lưu outfit là toggle trong phiên xem hiện tại, chưa lưu vào tài khoản.
- Ảnh form được tham chiếu từ tin nhắn trước. Ảnh thiết kế kết quả thứ hai không có trong attachment; sản phẩm, lý do và lựa chọn thay thế chưa có thông tin được dùng dữ liệu minh họa có TODO trong mock.
- Ảnh outfit dùng fallback Picsum cho đến khi bổ sung file thật. Đây là placeholder ngẫu nhiên, không phải ảnh sản phẩm.
- `/profile`, `/community` và các trang thông tin chưa được triển khai trong yêu cầu này.

## File tạo mới

- `src/contexts/AiQuotaContext.jsx`
- `src/mocks/recommend.js`
- `src/services/recommendService.js`
- `src/utils/formatPrice.js`
- `src/utils/formatHeight.js`
- `src/components/Header.jsx`
- `src/components/common/Button.jsx`
- `src/components/common/Badge.jsx`
- `src/components/common/Card.jsx`
- `src/components/common/Select.jsx`
- `src/components/common/Input.jsx`
- `src/components/recommendation/ImageUploadBox.jsx`
- `src/components/recommendation/PreferenceForm.jsx`
- `src/components/recommendation/AiQuotaBox.jsx`
- `src/components/recommendation/LoadingAnalysis.jsx`
- `src/components/recommendation/OutfitCard.jsx`
- `src/components/recommendation/useGenerateRecommendations.js`
- `src/pages/user/AIStylist.jsx`
- `src/pages/user/AIStylistResult.jsx`
- `public/images/outfits/README.md`
- `AI_STYLIST_NOTES.md`

## File sửa

- `src/App.jsx`: provider, thêm 2 route dưới UserLayout; giữ route cũ.
- `src/index.css`: bổ sung font Inter và token success/danger, không tạo CSS mới.
- `src/layouts/UserLayout.jsx`: dùng Header, token theme và class trực tiếp.
- `src/components/Navbar.jsx`: re-export Header để tương thích tên cũ.
- `src/components/Footer.jsx`: token theme, class trực tiếp, text nhỏ tối thiểu text-xs.
- `package.json`, `package-lock.json`: lucide-react và font Inter.

## Kiểm tra

- `npm run build`
- `npm run lint`
- Kiểm tra mock service và server render: Top-N, tổng giá, format tiền, form/header/kết quả, nhánh redirect khi thiếu state.
- Chưa xác minh thao tác trực tiếp trong trình duyệt vì không có browser kết nối với công cụ.
