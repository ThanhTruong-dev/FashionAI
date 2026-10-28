export const mockFashionProfile = {
  height: 160,
  weight: 50,
  style: "Minimalist",
  styles: ["Minimalist"],
  budgetMin: 500000,
  budgetMax: 1200000,
  occasions: ["Đi làm"],
  updatedAt: "2026-10-08",
};
export const occasions = [
  "Đi làm",
  "Đi chơi",
  "Sự kiện",
  "Du lịch",
];
export const styles = [
  "Minimalist",
  "Smart casual",
  "Streetwear",
  "Vintage",
  "Feminine",
  "Sporty",
  "Classic",
];

// TODO: Replace illustrative product details/reasons with the second design image.
// That reference was not included with the request. Prices and shops are demo data.
export const mockOutfits = [
  {
    id: "outfit-1",
    rank: 1,
    title: "Minimalist công sở",
    isSponsored: false,
    image: "/images/outfits/outfit-1.jpg",
    items: [
      {
        id: "shirt-1",
        name: "Sơ mi Cotton Essential",
        price: 329000,
        source: "MERCHANT",
        shopUrl: "https://shopee.vn/search?keyword=so%20mi%20cotton",
      },
      {
        id: "pants-1",
        name: "Quần âu dáng thẳng",
        price: 449000,
        source: "SHOPEE",
        shopUrl: "https://shopee.vn/search?keyword=quan%20au%20dang%20thang",
      },
      {
        id: "shoes-1",
        name: "Loafer tối giản",
        price: 319000,
        source: "LAZADA",
        shopUrl: "https://www.lazada.vn/catalog/?q=loafer",
      },
    ],
    reasons: [
      "1m60 / 50kg: Quần dáng thẳng và sơ mi gọn giúp tạo tỉ lệ cân đối.",
      "Minimalist: Bảng màu trung tính, ít chi tiết và dễ kết hợp.",
      "Đi làm: Sơ mi và loafer tạo vẻ chỉn chu cho ngày công sở.",
      "Ngân sách: Tổng outfit nằm trong khoảng 500.000–1.200.000 ₫.",
    ],
    alternative: {
      text: "Đổi loafer sang sneaker trắng 249.000 ₫",
      newTotal: 1027000,
      overBudget: 0,
    },
  },
  {
    id: "outfit-2",
    rank: 2,
    title: "Soft tailoring",
    isSponsored: false,
    image: "/images/outfits/outfit-2.jpg",
    items: [
      {
        id: "blazer-2",
        name: "Blazer dáng mềm",
        price: 499000,
        source: "MERCHANT",
        shopUrl: "https://shopee.vn/search?keyword=blazer",
      },
      {
        id: "shirt-2",
        name: "Áo thun cổ tròn",
        price: 159000,
        source: "SHOPEE",
        shopUrl: "https://shopee.vn/search?keyword=ao%20thun%20co%20tron",
      },
      {
        id: "pants-2",
        name: "Quần suông thanh lịch",
        price: 329000,
        source: "LAZADA",
        shopUrl: "https://www.lazada.vn/catalog/?q=quan%20suong",
      },
    ],
    reasons: [
      "1m60 / 50kg: Áo khoác vừa vặn kết hợp quần suông tạo đường nét mềm mại.",
      "Minimalist: Các món đồ trơn màu giúp tổng thể gọn gàng.",
      "Đi làm: Phù hợp môi trường công sở linh hoạt.",
      "Ngân sách: Các món đồ có thể mặc lại trong nhiều cách phối.",
    ],
    alternative: {
      text: "Đổi blazer sang cardigan 359.000 ₫",
      newTotal: 847000,
      overBudget: 0,
    },
  },
  {
    id: "outfit-3",
    rank: 3,
    title: "Casual Friday",
    isSponsored: false,
    image: "/images/outfits/outfit-3.jpg",
    items: [
      {
        id: "shirt-3",
        name: "Áo thun sọc tối giản",
        price: 199000,
        source: "SHOPEE",
        shopUrl: "https://shopee.vn/search?keyword=ao%20thun%20soc",
      },
      {
        id: "jeans-3",
        name: "Jeans ống đứng",
        price: 399000,
        source: "MERCHANT",
        shopUrl: "https://shopee.vn/search?keyword=jeans%20ong%20dung",
      },
      {
        id: "shoes-3",
        name: "Sneaker trắng cơ bản",
        price: 249000,
        source: "LAZADA",
        shopUrl: "https://www.lazada.vn/catalog/?q=sneaker%20trang",
      },
    ],
    reasons: [
      "1m60 / 50kg: Jeans ống đứng giúp tổng thể cân đối và dễ di chuyển.",
      "Minimalist: Họa tiết sọc nhẹ tạo điểm nhấn vừa đủ.",
      "Đi làm: Gợi ý cho ngày thứ sáu với dress code thoải mái.",
      "Ngân sách: Một lựa chọn tiết kiệm, dễ tái sử dụng.",
    ],
    alternative: {
      text: "Đổi jeans sang quần kaki 349.000 ₫",
      newTotal: 797000,
      overBudget: 0,
    },
  },
];
