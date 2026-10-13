export const reports = [
  { id: 'R-102', subject: 'Bình luận Tuấn Huy', reason: 'Spam liên kết', time: '08:42', status: 'Đang xem xét' },
  { id: 'R-103', subject: 'Bài đăng Hà Linh', reason: 'Gây hiểu lầm', time: '08:50', status: 'Chờ xử lý' },
  { id: 'R-104', subject: 'Ảnh Urban Demo', reason: 'Bản quyền ảnh', time: '09:02', status: 'Cần ngữ cảnh' },
  { id: 'R-105', subject: 'Bình luận An', reason: 'Ngôn từ không phù hợp', time: '09:14', status: 'Chờ xử lý' },
];
export const merchants = [
  { name: 'Mộc Wear', date: '08/10 · 14:20', check: 'Quyền quản lý cửa hàng' },
  { name: 'Maison Demo', date: '08/10 · 16:45', check: 'Hồ sơ chủ sở hữu' },
  { name: 'Nếp Studio', date: '09/10 · 08:15', check: 'URL cửa hàng' },
  { name: 'Lụa House', date: '09/10 · 09:00', check: 'Hồ sơ chủ sở hữu' },
  { name: 'Urban Demo', date: '09/10 · 09:10', check: 'Quyền quản lý cửa hàng' },
  { name: 'Mây Boutique', date: '09/10 · 09:20', check: 'URL cửa hàng' },
];
export const masterGroups = [
  { icon: 'tag', name: 'Thẻ phong cách', count: '7 thẻ', items: ['Minimalist', 'Smart Casual', 'Streetwear', 'Vintage', 'Classic', 'Sporty', 'Bohemian'] },
  { icon: 'calendar', name: 'Dịp sử dụng', count: '4 dịp', items: ['Đi làm', 'Đi chơi', 'Sự kiện', 'Hằng ngày'] },
  { icon: 'bag', name: 'Danh mục sản phẩm', count: '6 danh mục', items: ['Áo', 'Quần', 'Váy', 'Đầm', 'Giày', 'Phụ kiện'] },
];
//dữ liệu mẫu khi kết nối Các hàm gọi API  đặt trong services/adminService.js thì xóa đi 