import { Link } from 'react-router-dom';
import FeaturedOutfitCard from '../../components/home/FeaturedOutfitCard';

const featuredOutfits = [
  {
    "id": "1",
    "image": "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=600&auto=format&fit=crop&q=60",
    "alt": "Outfit Minimalist",
    "tag": "#Minimalist",
    "title": "Minimalist Công Sở Tối Giản",
    "description": "Phù hợp: 1m60 - 50kg • Đi làm • Phong cách Hàn Quốc",
    "price": 1097000
  },
  {
    "id": "2",
    "image": "https://images.unsplash.com/photo-1434389677669-e08b4cac3105?w=600&auto=format&fit=crop&q=60",
    "alt": "Outfit Smart Casual",
    "tag": "#SmartCasual",
    "title": "Soft Tailoring Năng Động",
    "description": "Phù hợp: 1m65 - 55kg • Đi chơi, Sự kiện",
    "price": 1250000
  },
  {
    "id": "3",
    "image": "https://images.unsplash.com/photo-1483985988355-763728e1935b?w=600&auto=format&fit=crop&q=60",
    "alt": "Outfit Streetwear",
    "tag": "#Streetwear",
    "title": "Casual Friday Cá Tính",
    "description": "Phù hợp: 1m70 - 62kg • Dạo phố cuối tuần",
    "price": 897000
  }
];

export default function Home() {
  return (
    <div className="min-h-screen bg-slate-50 font-sans text-gray-800">
      {/* Hero Section */}
      <section className="relative bg-gradient-to-br from-pink-50 via-white to-purple-50 py-20 px-4 sm:px-6 lg:px-8 text-center">
        <div className="max-w-4xl mx-auto space-y-6">
          <span className="inline-block bg-pink-100 text-pink-700 text-xs font-semibold px-3 py-1 rounded-full uppercase tracking-wider">
            Phong cách cá nhân hóa cùng AI
          </span>
          <h1 className="text-4xl sm:text-6xl font-extrabold text-gray-900 tracking-tight leading-tight">
            Khám phá phong cách của bạn với <span className="text-pink-600">FashionAI</span>
          </h1>
          <p className="text-lg text-gray-600 max-w-2xl mx-auto">
            Trợ lý thời trang cá nhân hóa kết hợp cùng cộng đồng phối đồ sáng tạo. Tìm ngay outfit hoàn hảo dựa trên vóc dáng và gu thẩm mỹ của bạn.
          </p>
          <div className="flex justify-center gap-4 pt-4">
            <Link to="/ai-stylist" className="px-6 py-3 bg-pink-600 hover:bg-pink-700 text-white font-semibold rounded-xl shadow-lg hover:shadow-pink-200 transition">
              Tư vấn AI Stylist ngay ➔
            </Link>
            <Link to="/community" className="px-6 py-3 bg-white hover:bg-gray-50 text-gray-700 font-semibold border border-gray-200 rounded-xl transition">
              Xem Bảng tin Cộng đồng
            </Link>
          </div>
        </div>
      </section>

      {/* Gợi ý Outfit Demo */}
      <section className="max-w-7xl mx-auto px-4 py-16">
        <h2 className="text-2xl font-bold text-gray-900 mb-8 text-center">Outfit Nổi Bật Hôm Nay</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-8">
          
          {featuredOutfits.map((outfit) => <FeaturedOutfitCard key={outfit.id} outfit={outfit} />)}

        </div>
      </section>

    </div>
  );
}
