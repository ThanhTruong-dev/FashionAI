import React from 'react';
import Navbar from '../../components/Navbar';
import { useNavigate } from 'react-router-dom';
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
            <button className="px-6 py-3 bg-pink-600 hover:bg-pink-700 text-white font-semibold rounded-xl shadow-lg hover:shadow-pink-200 transition">
              Tư vấn AI Stylist ngay ➔
            </button>
            <button className="px-6 py-3 bg-white hover:bg-gray-50 text-gray-700 font-semibold border border-gray-200 rounded-xl transition">
              Xem Bảng tin Cộng đồng
            </button>
          </div>
        </div>
      </section>

      {/* Gợi ý Outfit Demo */}
      <section className="max-w-7xl mx-auto px-4 py-16">
        <h2 className="text-2xl font-bold text-gray-900 mb-8 text-center">Outfit Nổi Bật Hôm Nay</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-8">
          
          {/* Card mẫu 1 */}
          <div className="bg-white rounded-2xl overflow-hidden shadow-sm border border-gray-100 hover:shadow-md transition">
            <div className="h-64 bg-gray-200 relative">
              <img 
                src="https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=600&auto=format&fit=crop&q=60" 
                alt="Outfit Minimalist" 
                className="w-full h-full object-cover"
              />
              <span className="absolute top-3 left-3 bg-white/80 backdrop-blur-md text-xs font-semibold px-2.5 py-1 rounded-full text-gray-700">
                #Minimalist
              </span>
            </div>
            <div className="p-5 space-y-3">
              <h3 className="font-bold text-gray-900 text-lg">Minimalist Công Sở Tối Giản</h3>
              <p className="text-xs text-gray-500">Phù hợp: 1m60 - 50kg • Đi làm • Phong cách Hàn Quốc</p>
              <div className="flex justify-between items-center pt-2">
                <span className="font-extrabold text-pink-600 text-lg">1.097.000 ₫</span>
                <button className="px-3 py-1.5 text-xs bg-gray-900 hover:bg-gray-800 text-white font-medium rounded-lg transition">
                  Mở Cửa Hàng
                </button>
              </div>
            </div>
          </div>

          {/* Card mẫu 2 */}
          <div className="bg-white rounded-2xl overflow-hidden shadow-sm border border-gray-100 hover:shadow-md transition">
            <div className="h-64 bg-gray-200 relative">
              <img 
                src="https://images.unsplash.com/photo-1434389677669-e08b4cac3105?w=600&auto=format&fit=crop&q=60" 
                alt="Outfit Smart Casual" 
                className="w-full h-full object-cover"
              />
              <span className="absolute top-3 left-3 bg-white/80 backdrop-blur-md text-xs font-semibold px-2.5 py-1 rounded-full text-gray-700">
                #SmartCasual
              </span>
            </div>
            <div className="p-5 space-y-3">
              <h3 className="font-bold text-gray-900 text-lg">Soft Tailoring Năng Động</h3>
              <p className="text-xs text-gray-500">Phù hợp: 1m65 - 55kg • Đi chơi, Sự kiện</p>
              <div className="flex justify-between items-center pt-2">
                <span className="font-extrabold text-pink-600 text-lg">1.250.000 ₫</span>
                <button className="px-3 py-1.5 text-xs bg-gray-900 hover:bg-gray-800 text-white font-medium rounded-lg transition">
                  Mở Cửa Hàng
                </button>
              </div>
            </div>
          </div>

          {/* Card mẫu 3 */}
          <div className="bg-white rounded-2xl overflow-hidden shadow-sm border border-gray-100 hover:shadow-md transition">
            <div className="h-64 bg-gray-200 relative">
              <img 
                src="https://images.unsplash.com/photo-1483985988355-763728e1935b?w=600&auto=format&fit=crop&q=60" 
                alt="Outfit Streetwear" 
                className="w-full h-full object-cover"
              />
              <span className="absolute top-3 left-3 bg-white/80 backdrop-blur-md text-xs font-semibold px-2.5 py-1 rounded-full text-gray-700">
                #Streetwear
              </span>
            </div>
            <div className="p-5 space-y-3">
              <h3 className="font-bold text-gray-900 text-lg">Casual Friday Cá Tính</h3>
              <p className="text-xs text-gray-500">Phù hợp: 1m70 - 62kg • Dạo phố cuối tuần</p>
              <div className="flex justify-between items-center pt-2">
                <span className="font-extrabold text-pink-600 text-lg">897.000 ₫</span>
                <button className="px-3 py-1.5 text-xs bg-gray-900 hover:bg-gray-800 text-white font-medium rounded-lg transition">
                  Mở Cửa Hàng
                </button>
              </div>
            </div>
          </div>

        </div>
      </section>

      {/* Footer */}
      <footer className="bg-white border-t border-gray-100 py-8 text-center text-xs text-gray-400">
        © 2026 FashionAI Platform. Đồ án Tốt nghiệp Kỹ thuật Phần mềm.
      </footer>
    </div>
  );
}