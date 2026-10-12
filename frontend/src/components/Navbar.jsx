import React from 'react';
import { Link, useLocation } from 'react-router-dom';

export default function Navbar() {
  const location = useLocation();

  // Hàm kiểm tra trang hiện tại để Highlight menu
  const isActive = (path) => location.pathname === path;

  return (
    <nav className="bg-white border-b border-gray-100 shadow-sm sticky top-0 z-50">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        
        {/* Logo */}
        <Link to="/" className="flex items-center space-x-2">
          <span className="text-2xl font-extrabold text-pink-600">FashionAI</span>
          <span className="text-xs bg-pink-100 text-pink-700 px-2 py-0.5 rounded-full font-medium">BETA</span>
        </Link>

        {/* Menu chính - Dùng Link thay cho thẻ <a> */}
        <div className="hidden md:flex space-x-8 text-sm font-medium">
          <Link 
            to="/" 
            className={isActive('/') ? "text-pink-600 font-semibold" : "text-gray-600 hover:text-pink-600 transition"}
          >
            Trang chủ
          </Link>
          <Link 
            to="/ai-stylist" 
            className={isActive('/ai-stylist') ? "text-pink-600 font-semibold" : "text-gray-600 hover:text-pink-600 transition"}
          >
            AI Stylist
          </Link>
          <Link 
            to="/community" 
            className={isActive('/community') ? "text-pink-600 font-semibold" : "text-gray-600 hover:text-pink-600 transition"}
          >
            Cộng đồng
          </Link>
          <Link 
            to="/merchant" 
            className={isActive('/merchant') ? "text-pink-600 font-semibold" : "text-gray-600 hover:text-pink-600 transition"}
          >
            Merchant Portal
          </Link>
        </div>

        {/* Nút Đăng nhập / Đăng ký */}
        <div className="flex items-center space-x-3">
          <Link 
            to="/login" 
            className="px-4 py-2 text-sm font-medium text-gray-700 hover:text-pink-600 transition"
          >
            Đăng nhập
          </Link>
          <Link 
            to="/register" 
            className="px-4 py-2 text-sm font-medium text-white bg-pink-600 hover:bg-pink-700 rounded-lg shadow-sm transition"
          >
            Đăng ký
          </Link>
        </div>

      </div>
    </nav>
  );
}