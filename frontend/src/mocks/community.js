const communityPosts = [
  {
    id: "community-1",
    author: "Mai Nguyễn",
    initials: "MN",
    title: "Thứ Hai gọn gàng, nhẹ đầu",
    postedMinutes: 18,
    postedLabel: "18 phút trước",
    image:
      "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=1000&auto=format&fit=crop&q=85",
    imageAlt: "Trang phục tối giản với áo sáng màu và quần tối màu",
    description:
      "Một set đồ gọn gàng cho ngày cần di chuyển nhiều. Mình ưu tiên phom dáng thoải mái và bảng màu trung tính.",
    style: "Minimalist",
    occasion: "Đi làm",
    likes: 128,
    comments: 12,
    products: [
      { id: "c1-p1", name: "Sơ mi cotton phom rộng", price: 329000 },
      { id: "c1-p2", name: "Quần âu ống đứng", price: 449000 },
      { id: "c1-p3", name: "Túi đeo chéo tối giản", price: 319000 },
    ],
  },
  {
    id: "community-2",
    author: "Linh Trần",
    initials: "LT",
    title: "Một chút mềm mại cho cuối tuần",
    postedMinutes: 52,
    postedLabel: "52 phút trước",
    image:
      "https://images.unsplash.com/photo-1434389677669-e08b4cac3105?w=1000&auto=format&fit=crop&q=85",
    imageAlt: "Trang phục casual thanh lịch với tông màu sáng",
    description:
      "Soft tailoring cho buổi cà phê cuối tuần: thêm một chiếc blazer nhẹ là set đồ cơ bản trông chỉn chu hơn.",
    style: "Casual",
    occasion: "Đi chơi",
    likes: 96,
    comments: 8,
    products: [
      { id: "c2-p1", name: "Blazer dáng mềm", price: 499000 },
      { id: "c2-p2", name: "Áo thun cổ tròn", price: 159000 },
      { id: "c2-p3", name: "Quần suông sáng màu", price: 329000 },
    ],
  },
  {
    id: "community-3",
    author: "Minh Anh",
    initials: "MA",
    title: "Casual Friday của mình",
    postedMinutes: 105,
    postedLabel: "1 giờ trước",
    image:
      "https://images.unsplash.com/photo-1483985988355-763728e1935b?w=1000&auto=format&fit=crop&q=85",
    imageAlt: "Trang phục dạo phố trẻ trung",
    description:
      "Casual Friday của mình: denim dễ phối, sneaker êm chân và một chiếc áo khoác vừa đủ tạo điểm nhấn.",
    style: "Streetwear",
    occasion: "Đi chơi",
    likes: 214,
    comments: 24,
    products: [
      { id: "c3-p1", name: "Áo khoác denim", price: 590000 },
      { id: "c3-p2", name: "Jeans ống đứng", price: 399000 },
      { id: "c3-p3", name: "Sneaker trắng cơ bản", price: 549000 },
    ],
  },
  {
    id: "community-4",
    author: "Thảo Phạm",
    initials: "TP",
    title: "Ngày hè ở văn phòng",
    postedMinutes: 180,
    postedLabel: "3 giờ trước",
    image:
      "https://images.unsplash.com/photo-1485230895905-ec40ba36b9bc?w=1000&auto=format&fit=crop&q=85",
    imageAlt: "Trang phục công sở phối màu trung tính",
    description:
      "Đi làm ngày nóng, mình chọn chất liệu thoáng và phụ kiện nhỏ để tổng thể vẫn lịch sự mà không nặng nề.",
    style: "Office",
    occasion: "Đi làm",
    likes: 87,
    comments: 6,
    products: [
      { id: "c4-p1", name: "Áo blouse tay ngắn", price: 289000 },
      { id: "c4-p2", name: "Chân váy chữ A", price: 359000 },
      { id: "c4-p3", name: "Túi tote công sở", price: 420000 },
    ],
  },
  {
    id: "community-5",
    author: "Ngọc Hà",
    initials: "NH",
    title: "Một buổi hẹn thật dịu dàng",
    postedMinutes: 260,
    postedLabel: "4 giờ trước",
    image:
      "https://images.unsplash.com/photo-1529139574466-a303027c1d8b?w=1000&auto=format&fit=crop&q=85",
    imageAlt: "Trang phục thanh lịch phù hợp buổi hẹn",
    description:
      "Một chút thanh lịch cho buổi hẹn tối. Mình giữ phụ kiện đơn giản để chiếc váy là điểm nhấn chính.",
    style: "Elegant",
    occasion: "Hẹn hò",
    likes: 176,
    comments: 19,
    products: [
      { id: "c5-p1", name: "Váy midi cổ vuông", price: 620000 },
      { id: "c5-p2", name: "Giày bệt mũi nhọn", price: 450000 },
      { id: "c5-p3", name: "Túi mini đeo vai", price: 390000 },
    ],
  },
  {
    id: "community-6",
    author: "Bảo Châu",
    initials: "BC",
    title: "Tìm thấy chiếc áo khoác vintage",
    postedMinutes: 390,
    postedLabel: "6 giờ trước",
    image:
      "https://images.unsplash.com/photo-1525507119028-ed4c629a60a3?w=1000&auto=format&fit=crop&q=85",
    imageAlt: "Trang phục vintage phối áo khoác và váy",
    description:
      "Thử phối đồ vintage với chiếc áo khoác tìm được ở cửa hàng đồ cũ. Món đồ cũ vẫn có thể có một vòng đời mới.",
    style: "Vintage",
    occasion: "Đi chơi",
    likes: 143,
    comments: 15,
    products: [
      { id: "c6-p1", name: "Áo khoác vintage tuyển chọn", price: 520000 },
      { id: "c6-p2", name: "Váy hoa nhí", price: 380000 },
      { id: "c6-p3", name: "Túi đeo vai cổ điển", price: 310000 },
    ],
  },
  {
    id: "community-7",
    author: "Quỳnh Lê",
    initials: "QL",
    title: "Thoải mái cả ngày dài",
    postedMinutes: 540,
    postedLabel: "9 giờ trước",
    image:
      "https://images.unsplash.com/photo-1506629905607-d9a7e5c9b2a0?w=1000&auto=format&fit=crop&q=85",
    imageAlt: "Trang phục năng động cho hoạt động ngoài trời",
    description:
      "Ưu tiên chuyển động thoải mái cho một ngày chạy việc khắp nơi. Tông màu đơn giản nên dễ phối lại với đồ sẵn có.",
    style: "Sporty",
    occasion: "Đi chơi",
    likes: 71,
    comments: 5,
    products: [
      { id: "c7-p1", name: "Áo thun thể thao", price: 220000 },
      { id: "c7-p2", name: "Quần jogger nhẹ", price: 350000 },
      { id: "c7-p3", name: "Giày sneaker đi bộ", price: 690000 },
    ],
  },
  {
    id: "community-8",
    author: "An Nhiên",
    initials: "AN",
    title: "Tối giản cho dịp đặc biệt",
    postedMinutes: 720,
    postedLabel: "12 giờ trước",
    image:
      "https://images.unsplash.com/photo-1485968579580-b6d095142e6e?w=1000&auto=format&fit=crop&q=85",
    imageAlt: "Trang phục trang trọng với phom dáng tối giản",
    description:
      "Một lựa chọn trang trọng nhưng vẫn nhẹ nhàng cho dịp đặc biệt. Phom dáng vừa vặn giúp mình tự tin suốt buổi.",
    style: "Formal",
    occasion: "Dự tiệc",
    likes: 102,
    comments: 9,
    products: [
      { id: "c8-p1", name: "Đầm dự tiệc dáng suông", price: 790000 },
      { id: "c8-p2", name: "Giày cao gót quai mảnh", price: 560000 },
      { id: "c8-p3", name: "Ví cầm tay tối giản", price: 340000 },
    ],
  },
];

export const communityStyles = [
  "Minimalist",
  "Casual",
  "Streetwear",
  "Office",
  "Elegant",
  "Vintage",
  "Sporty",
  "Formal",
];

export const communityOccasions = [
  "Đi học",
  "Đi làm",
  "Đi chơi",
  "Hẹn hò",
  "Du lịch",
  "Dự tiệc",
  "Hằng ngày",
];

const productCategory = (name) => {
  const normalizedName = name.toLocaleLowerCase("vi");
  if (/áo|blazer|sơ mi|blouse|cardigan/.test(normalizedName)) return "Áo";
  if (/quần|jeans|jogger/.test(normalizedName)) return "Quần";
  if (/váy|đầm/.test(normalizedName)) return "Váy";
  if (/giày|sneaker|loafer/.test(normalizedName)) return "Giày";
  return "Phụ kiện";
};

export const communityProducts = Array.from(
  new Map(
    communityPosts.flatMap((post) =>
      post.products.map((product) => [
        product.id,
        {
          ...product,
          category: productCategory(product.name),
          brand: "Nhãn hàng minh họa",
        },
      ]),
    ),
  ).values(),
);

  export const communityComments = {
    "community-1": [
      {
        id: "community-1-comment-1",
        author: "Thảo Phạm",
        initials: "TP",
        postedLabel: "12 phút trước",
        text: "Set đồ gọn gàng mà vẫn rất có điểm nhấn, mình thích cách phối màu này.",
      },
      {
        id: "community-1-comment-2",
        author: "Linh Trần",
        initials: "LT",
        postedLabel: "5 phút trước",
        text: "Cho mình hỏi chiếc túi này có đựng vừa ví dài không bạn?",
      },
    ],
  };

  export default communityPosts;
