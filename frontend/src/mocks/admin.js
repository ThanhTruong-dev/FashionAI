export const reports = [
  {
    id: "R-102",
    subject: "Bình luận Tuấn Huy",
    reason: "Spam liên kết",
    time: "08:42",
    status: "Đang xem xét",
  },
  {
    id: "R-103",
    subject: "Bài đăng Hà Linh",
    reason: "Gây hiểu lầm",
    time: "08:50",
    status: "Chờ xử lý",
  },
  {
    id: "R-104",
    subject: "Ảnh Urban Demo",
    reason: "Bản quyền ảnh",
    time: "09:02",
    status: "Cần ngữ cảnh",
  },
  {
    id: "R-105",
    subject: "Bình luận An",
    reason: "Ngôn từ không phù hợp",
    time: "09:14",
    status: "Chờ xử lý",
  },
];
export const merchants = [
  { name: "Mộc Wear", date: "08/10 · 14:20", check: "Quyền quản lý cửa hàng" },
  { name: "Maison Demo", date: "08/10 · 16:45", check: "Hồ sơ chủ sở hữu" },
  { name: "Nếp Studio", date: "09/10 · 08:15", check: "URL cửa hàng" },
  { name: "Lụa House", date: "09/10 · 09:00", check: "Hồ sơ chủ sở hữu" },
  {
    name: "Urban Demo",
    date: "09/10 · 09:10",
    check: "Quyền quản lý cửa hàng",
  },
  { name: "Mây Boutique", date: "09/10 · 09:20", check: "URL cửa hàng" },
];
export const masterGroups = [
  {
    key: "styles",
    icon: "tag",
    name: "Thẻ phong cách",
    count: "7 thẻ",
    items: [
      { name: "Minimalist", code: "minimalist", description: "Phong cách tối giản, ưu tiên đường nét gọn, màu trung tính và các món dễ phối.", isActive: true, sortOrder: 1 },
      { name: "Smart casual", code: "smart-casual", description: "Phong cách thanh lịch vừa đủ, kết hợp trang phục công sở và thường ngày.", isActive: true, sortOrder: 2 },
      { name: "Streetwear", code: "streetwear", description: "Trang phục đường phố năng động, cá tính và thoải mái.", isActive: true, sortOrder: 3 },
      { name: "Vintage", code: "vintage", description: "Cảm hứng thời trang cổ điển với màu sắc và phom dáng hoài niệm.", isActive: true, sortOrder: 4 },
      { name: "Feminine", code: "feminine", description: "Phong cách nữ tính với đường nét mềm mại và chi tiết tinh tế.", isActive: true, sortOrder: 5 },
      { name: "Sporty", code: "sporty", description: "Trang phục thể thao tiện dụng, linh hoạt cho các hoạt động hằng ngày.", isActive: true, sortOrder: 6 },
      { name: "Classic", code: "classic", description: "Phong cách cổ điển, bền dáng và dễ ứng dụng trong nhiều dịp.", isActive: true, sortOrder: 7 },
    ],
  },
  {
    key: "occasions",
    icon: "calendar",
    name: "Dịp sử dụng",
    count: "4 dịp",
    items: [
      { name: "Đi làm", code: "work", description: "Trang phục phù hợp môi trường làm việc.", isActive: true, sortOrder: 1 },
      { name: "Đi chơi", code: "casual", description: "Trang phục thoải mái cho các hoạt động thường ngày.", isActive: true, sortOrder: 2 },
      { name: "Sự kiện", code: "event", description: "Trang phục dành cho các dịp gặp gỡ và sự kiện.", isActive: true, sortOrder: 3 },
      { name: "Du lịch", code: "travel", description: "Trang phục tiện dụng khi di chuyển và khám phá.", isActive: true, sortOrder: 4 },
    ],
  },
  {
    key: "categories",
    icon: "bag",
    name: "Danh mục sản phẩm",
    count: "6 danh mục",
    items: [
      { name: "Áo sơ mi", code: "shirt", description: "Danh mục áo sơ mi.", isActive: true, sortOrder: 1 },
      { name: "Áo thun / tank", code: "top", description: "Danh mục áo thun và áo tank.", isActive: true, sortOrder: 2 },
      { name: "Quần", code: "trousers", description: "Danh mục quần dài và quần ngắn.", isActive: true, sortOrder: 3 },
      { name: "Áo khoác", code: "outerwear", description: "Danh mục áo khoác và trang phục mặc ngoài.", isActive: true, sortOrder: 4 },
      { name: "Giày", code: "shoes", description: "Danh mục giày dép.", isActive: true, sortOrder: 5 },
      { name: "Phụ kiện", code: "accessories", description: "Danh mục phụ kiện thời trang.", isActive: true, sortOrder: 6 },
    ],
  },
];
//dữ liệu mẫu khi kết nối Các hàm gọi API  đặt trong services/adminService.js thì xóa đi
export const reportStatuses = [
  { label: "Chờ xử lý", count: 11, color: "bg-ink" },
  { label: "Đang xem xét", count: 4, color: "bg-primary" },
  { label: "Cần thêm ngữ cảnh", count: 3, color: "bg-context" },
];

export const openReportCount = reportStatuses.reduce(
  (total, status) => total + status.count,
  0,
);

export const stats = [
  {
    label: "Tổng tài khoản",
    value: "1.328",
    note: "1.260 shopper · 60 merchant · 8 admin",
  },
  {
    label: "Báo cáo chưa giải quyết",
    value: openReportCount,
    note: "11 bài đăng · 5 bình luận · 2 hình ảnh",
  },
  {
    label: "Merchant cần xét duyệt",
    value: merchants.length,
    note: "Trong tổng 60 nhà bán hàng",
  },
  {
    label: "Báo cáo xử lý hôm nay",
    value: 7,
    note: `Tách khỏi ${openReportCount} báo cáo đang mở`,
  },
];
