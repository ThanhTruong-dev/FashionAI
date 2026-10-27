export const communityStyles = [
  "Minimalist",
  "Smart casual",
  "Streetwear",
  "Vintage",
  "Classic",
  "Feminine",
];

export const communityTabs = [
  { id: "for-you", label: "Dành cho bạn" },
  { id: "following", label: "Đang theo dõi" },
  { id: "trending", label: "Thịnh hành" },
  { id: "latest", label: "Mới nhất" },
];

export const communityTopics = [
  { tag: "PhoiDoDiLam", posts: 128 },
  { tag: "MotChiecBlazer", posts: 96 },
  { tag: "ThuDong2026", posts: 84 },
];

export const communityCreators = [
  {
    id: "creator-linh",
    name: "Linh Nguyễn",
    handle: "@linh.wardrobe",
    avatar:
      "https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=120&h=120&fit=crop&crop=faces",
    bio: "Phối đồ tối giản, mặc đẹp mỗi ngày.",
  },
  {
    id: "creator-minh",
    name: "Minh Châu",
    handle: "@minhchau.style",
    avatar:
      "https://images.unsplash.com/photo-1524504388940-b1c1722653e1?w=120&h=120&fit=crop&crop=faces",
    bio: "Một chút vintage cho ngày thường.",
  },
  {
    id: "creator-khanh",
    name: "Khánh Trần",
    handle: "@khanh.onstreet",
    avatar:
      "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=120&h=120&fit=crop&crop=faces",
    bio: "Streetwear và những chuyến đi.",
  },
  {
    id: "current-user",
    name: "Minh Anh",
    handle: "@minhanh",
    avatar:
      "https://images.unsplash.com/photo-1544005313-94ddf0286df2?w=120&h=120&fit=crop&crop=faces",
    bio: "Yêu những món đồ có thể mặc nhiều lần.",
  },
];

export const sponsoredProduct = {
  id: "sponsored-trench",
  name: "Trench coat dáng dài",
  brand: "Lụa Studio",
  price: 890000,
  image:
    "https://images.unsplash.com/photo-1539533018447-63fcce2678e3?w=720&auto=format&fit=crop&q=80",
  shopUrl: "https://shopee.vn/search?keyword=trench%20coat",
};

export const mockCommunityPosts = [
  {
    id: "post-linh-neutral",
    authorId: "creator-linh",
    createdAt: "2026-10-27T09:30:00+07:00",
    type: "featured",
    title: "Một bảng màu trung tính cho ngày bận rộn",
    caption:
      "Sơ mi trắng, quần suông và chiếc túi da đã đủ cho một ngày dài. Mình thích cách những món đồ cơ bản luôn khiến buổi sáng chọn đồ nhẹ nhàng hơn.",
    image:
      "https://images.unsplash.com/photo-1539109136881-3be0616acf4b?w=1200&auto=format&fit=crop&q=85",
    styles: ["Minimalist", "Classic"],
    hashtags: ["Minimalist", "PhoiDoDiLam", "NeutralLook"],
    likeCount: 248,
    commentCount: 6,
    products: [
      {
        id: "product-linen-shirt",
        name: "Sơ mi linen cổ điển",
        price: 459000,
        image:
          "https://images.unsplash.com/photo-1598033129183-c4f50c736f10?w=260&auto=format&fit=crop&q=80",
        shopUrl: "https://shopee.vn/search?keyword=so%20mi%20linen",
        shopName: "Lụa Studio",
      },
      {
        id: "product-straight-pants",
        name: "Quần suông cạp cao",
        price: 520000,
        image:
          "https://images.unsplash.com/photo-1434389677669-e08b4cac3105?w=260&auto=format&fit=crop&q=80",
        shopUrl: "https://shopee.vn/search?keyword=quan%20suong%20cap%20cao",
        shopName: "Mộc Closet",
      },
    ],
    comments: [
      {
        id: "comment-linh-1",
        authorId: "creator-minh",
        text: "Bảng màu này mặc đi làm ngày nào cũng hợp!",
        createdAt: "2026-10-27T10:00:00+07:00",
      },
      {
        id: "comment-linh-2",
        authorId: "creator-khanh",
        text: "Mình thích nhất cách phối túi cùng tông.",
        createdAt: "2026-10-27T10:15:00+07:00",
      },
      {
        id: "comment-linh-3",
        authorId: "current-user",
        text: "Outfit tối giản mà vẫn có điểm nhấn rất tinh tế.",
        createdAt: "2026-10-27T10:35:00+07:00",
      },
      {
        id: "comment-linh-4",
        authorId: "creator-minh",
        text: "Bạn chọn size quần như thế nào vậy?",
        createdAt: "2026-10-27T10:50:00+07:00",
      },
      {
        id: "comment-linh-5",
        authorId: "creator-khanh",
        text: "Sơ mi trắng đúng là món đồ không thể thiếu.",
        createdAt: "2026-10-27T11:10:00+07:00",
      },
      {
        id: "comment-linh-6",
        authorId: "current-user",
        text: "Màu sắc nhẹ nhàng rất hợp mùa này.",
        createdAt: "2026-10-27T11:25:00+07:00",
      },
    ],
  },
  {
    id: "post-minh-vintage",
    authorId: "creator-minh",
    createdAt: "2026-10-26T16:20:00+07:00",
    type: "horizontal",
    title: "Săn nắng chiều cùng một chút vintage",
    caption:
      "Áo cardigan len mỏng và chân váy midi là công thức mình luôn quay lại mỗi độ thu. Thêm một đôi Mary Jane là vừa vặn.",
    image:
      "https://images.unsplash.com/photo-1483985988355-763728e1935b?w=1100&auto=format&fit=crop&q=85",
    styles: ["Vintage", "Feminine"],
    hashtags: ["Vintage", "ThuDong2026", "MidiSkirt"],
    likeCount: 186,
    commentCount: 1,
    products: [
      {
        id: "product-knit",
        name: "Cardigan len mỏng",
        price: 620000,
        image:
          "https://images.unsplash.com/photo-1434389677669-e08b4cac3105?w=260&auto=format&fit=crop&q=80",
        shopUrl: "https://shopee.vn/search?keyword=cardigan%20len",
        shopName: "Ngày Thơ",
      },
    ],
    comments: [
      {
        id: "comment-minh-1",
        authorId: "creator-linh",
        text: "Màu cardigan xinh quá Châu ơi.",
        createdAt: "2026-10-26T17:10:00+07:00",
      },
    ],
  },
  {
    id: "post-khanh-street",
    authorId: "creator-khanh",
    createdAt: "2026-10-25T13:05:00+07:00",
    type: "featured",
    title: "Streetwear cuối tuần, thoải mái mà vẫn có điểm nhấn",
    caption:
      "Layer áo thun với sơ mi khoác ngoài và jeans dáng rộng. Mình chọn sneaker trắng để tổng thể trông gọn hơn.",
    image:
      "https://images.unsplash.com/photo-1529139574466-a303027c1d8b?w=1200&auto=format&fit=crop&q=85",
    styles: ["Streetwear", "Smart casual"],
    hashtags: ["Streetwear", "WeekendFit", "MotChiecBlazer"],
    likeCount: 312,
    commentCount: 1,
    products: [
      {
        id: "product-denim",
        name: "Jeans ống rộng denim",
        price: 750000,
        image:
          "https://images.unsplash.com/photo-1542272604-787c3835535d?w=260&auto=format&fit=crop&q=80",
        shopUrl: "https://shopee.vn/search?keyword=jeans%20ong%20rong",
        shopName: "Basic Lab",
      },
      {
        id: "product-sneaker",
        name: "Sneaker trắng tối giản",
        price: 990000,
        image:
          "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=260&auto=format&fit=crop&q=80",
        shopUrl: "https://shopee.vn/search?keyword=sneaker%20trang",
        shopName: "Step Up",
      },
    ],
    comments: [
      {
        id: "comment-khanh-1",
        authorId: "creator-minh",
        text: "Outfit này đi cafe cuối tuần là chuẩn!",
        createdAt: "2026-10-25T14:00:00+07:00",
      },
    ],
  },
];
