import React from 'react';
import { Link } from 'react-router-dom';

export default function NotFound() {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-gray-50 px-4 text-center">
      <h1 className="text-9xl font-black text-pink-200">404</h1>
      <p className="text-2xl font-bold text-gray-800 mt-4">Không tìm thấy trang!</p>
      <p className="text-gray-500 mt-2 mb-6">Đường dẫn bạn truy cập không tồn tại hoặc đã bị dời đi.</p>
      <Link 
        to="/" 
        className="px-6 py-3 bg-pink-600 hover:bg-pink-700 text-white font-semibold rounded-xl transition shadow-md"
      >
        Quay lại Trang chủ
      </Link>
    </div>
  );
}