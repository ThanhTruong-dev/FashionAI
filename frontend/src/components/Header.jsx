import React from 'react';
import { Link } from 'react-router-dom';
import { Bell, Sparkles } from 'lucide-react';

export default function Header() {
    const userName = localStorage.getItem('userName') || 'User';

    return (
        <header className="w-full bg-white border-b border-gray-100 py-4 px-8 flex items-center justify-between sticky top-0 z-40">
            {/* Logo & Menu Điều Hướng */}
            <div className="flex items-center gap-10">
                <Link to="/home" className="text-2xl font-bold tracking-wider text-gray-900 flex items-center gap-1">
                    FashionAI <span className="text-rose-600 text-xs">✦</span>
                </Link>

                <nav className="flex items-center gap-8 text-sm font-medium text-gray-600">
                    {/* CHÚ Ý: Dùng <Link to="/home"> để không bị reload nhảy về Đăng nhập */}
                    <Link to="/home" className="hover:text-rose-600 transition">
                        Khám phá
          </Link>

                    {/* Dùng <Link to="/ai-stylist"> để mở giao diện AI Stylist đã làm */}
                    <Link to="/ai-stylist" className="hover:text-rose-600 transition">
                        AI Stylist
          </Link>

                    <Link to="/community" className="hover:text-rose-600 transition">
                        Cộng đồng
          </Link>
                </nav>
            </div>

            {/* Thông tin User & Lượt dùng AI */}
            <div className="flex items-center gap-4">
                <div className="flex items-center gap-1.5 bg-rose-50 text-rose-700 px-3 py-1 rounded-full text-xs font-semibold">
                    <Sparkles size={14} />
                    <span>+ 12 lượt AI</span>
                </div>

                <button className="p-2 text-gray-500 hover:text-gray-700">
                    <Bell size={18} />
                </button>

                <div className="flex items-center gap-2 border-l pl-4 border-gray-200">
                    <div className="w-8 h-8 rounded-full bg-gray-100 border border-gray-200 flex items-center justify-center font-bold text-gray-600 text-xs">
                        {userName.charAt(0).toUpperCase()}
                    </div>
                    <span className="text-sm font-medium text-gray-700">{userName}</span>
                </div>
            </div>
        </header>
    );
}