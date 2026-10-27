import React, { useState, useEffect } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Bell, BarChart2, Package, Megaphone, HelpCircle } from 'lucide-react';

export default function VendorDashboard() {
    const location = useLocation();
    const [activeTab, setActiveTab] = useState('overview');

    // Lắng nghe sự kiện cuộn chuột để tự động đổi trạng thái active trên thanh điều hướng
    useEffect(() => {
        const handleScroll = () => {
            const overviewEl = document.getElementById('section-overview');
            const productsEl = document.getElementById('section-products');
            const campaignsEl = document.getElementById('section-campaigns');

            const scrollPosition = window.scrollY + 200;

            if (campaignsEl && scrollPosition >= campaignsEl.offsetTop) {
                setActiveTab('campaigns');
            } else if (productsEl && scrollPosition >= productsEl.offsetTop) {
                setActiveTab('products');
            } else {
                setActiveTab('overview');
            }
        };

        const container = document.querySelector('.overflow-y-auto');
        if (container) {
            container.addEventListener('scroll', handleScroll);
            return () => container.removeEventListener('scroll', handleScroll);
        }
    }, []);

    const scrollToSection = (id, tabName) => {
        setActiveTab(tabName);
        const element = document.getElementById(id);
        if (element) {
            element.scrollIntoView({ behavior: 'smooth' });
        }
    };

    return (
        <div className="flex h-screen bg-[#faf8f7] font-sans text-gray-800 overflow-hidden">

            {/* 1. SIDEBAR BÊN TRÁI */}
            <aside className="w-64 bg-white border-r border-gray-200/80 flex flex-col justify-between shrink-0">
                <div>
                    <div className="p-6 border-b border-gray-100">
                        <span className="text-xl font-serif font-bold tracking-tight text-[#800020] flex items-center gap-1">
                            FashionAI <span className="text-xs">✦</span>
                        </span>
                    </div>

                    <div className="p-4">
                        <p className="text-[11px] font-bold text-gray-400 uppercase tracking-widest mb-3 px-3">
                            Không gian nhà bán hàng
            </p>
                        <nav className="space-y-1">
                            <Link
                                to="/vendor/dashboard"
                                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${location.pathname === '/vendor/dashboard' ? 'bg-[#fcf2f4] text-[#800020] font-semibold' : 'text-gray-600 hover:bg-gray-50'}`}
                            >
                                <BarChart2 size={18} /> Tổng quan & CTR
              </Link>
                            <Link
                                to="/vendor/products"
                                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${location.pathname === '/vendor/products' ? 'bg-[#fcf2f4] text-[#800020] font-semibold' : 'text-gray-600 hover:bg-gray-50'}`}
                            >
                                <Package size={18} /> Danh mục sản phẩm
              </Link>
                            <Link
                                to="/vendor/campaigns"
                                className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${location.pathname === '/vendor/campaigns' ? 'bg-[#fcf2f4] text-[#800020] font-semibold' : 'text-gray-600 hover:bg-gray-50'}`}
                            >
                                <Megaphone size={18} /> Chiến dịch tài trợ
              </Link>
                        </nav>
                    </div>
                </div>

                <div className="p-4 border-t border-gray-100 text-xs text-gray-500 space-y-2">
                    <div className="font-semibold text-gray-800">Linen Studio • Đã xác minh</div>
                    <div className="text-rose-700 cursor-pointer hover:underline font-medium">Dữ liệu minh họa</div>
                    <div className="flex items-center gap-1.5 text-gray-500 cursor-pointer pt-1 hover:text-gray-800">
                        <HelpCircle size={14} /> Trung tâm trợ giúp ↗
          </div>
                </div>
            </aside>

            {/* 2. NỘI DUNG CHÍNH BÊN PHẢI */}
            <div className="flex-1 flex flex-col overflow-y-auto">

                {/* HEADER TOP */}
                <header className="bg-white border-b border-gray-200/80 h-16 flex items-center justify-between px-8 sticky top-0 z-20 shrink-0">
                    <div className="flex items-center gap-4">
                        <span className="text-xl font-serif font-bold tracking-tight text-[#800020] flex items-center gap-1">
                            FashionAI <span className="text-xs">✦</span>
                        </span>
                        <span className="text-[10px] bg-[#f5e8e8] text-[#800020] px-2.5 py-1 rounded-md font-bold uppercase tracking-wider">
                            STUDIO NHÀ BÁN HÀNG
            </span>
                    </div>

                    <div className="flex items-center gap-4">
                        <button className="p-2 text-gray-500 hover:text-gray-700 rounded-full hover:bg-gray-100">
                            <Bell size={18} />
                        </button>
                        <div className="flex items-center gap-2.5 border-l pl-4 border-gray-200">
                            <div className="w-8 h-8 rounded-full bg-[#fcf2f4] border border-rose-200 flex items-center justify-center text-[#800020] font-bold text-xs">
                                LS
              </div>
                            <span className="text-sm font-semibold text-gray-800">Linen Studio</span>
                        </div>
                    </div>
                </header>

                {/* Main Body Content */}
                <main className="p-8 max-w-7xl mx-auto w-full space-y-6">

                    <div className="flex justify-between items-start">
                        <div>
                            <h1 className="text-3xl font-serif font-bold text-gray-900 tracking-tight">
                                Hiểu hiệu quả khám phá sản phẩm
              </h1>
                            <p className="text-xs text-gray-500 mt-1">
                                Dữ liệu mẫu · 01–09/10/2026 · Không phải báo cáo của một doanh nghiệp đang hoạt động.
              </p>
                        </div>
                        <button className="border border-gray-300 px-4 py-2 rounded-lg text-xs font-semibold text-gray-700 hover:bg-gray-50 bg-white transition shadow-sm">
                            Xuất báo cáo
            </button>
                    </div>

                    {/* THANH ĐIỀU HƯỚNG PHỤ (STICKY & TỰ ĐỘNG ĐỔI TRẠNG THÁI ACTIVE KHI CUỘN) */}
                    <div className="sticky top-16 bg-[#faf8f7] pt-2 pb-2 z-10 border-b border-gray-200 flex justify-between items-center">
                        <div className="flex gap-8 text-sm font-semibold">
                            <button
                                onClick={() => scrollToSection('section-overview', 'overview')}
                                className={`pb-2 transition ${activeTab === 'overview' ? 'text-[#800020] border-b-2 border-[#800020]' : 'text-gray-400 hover:text-gray-700'}`}
                            >
                                Tổng quan
              </button>
                            <button
                                onClick={() => scrollToSection('section-products', 'products')}
                                className={`pb-2 transition ${activeTab === 'products' ? 'text-[#800020] border-b-2 border-[#800020]' : 'text-gray-400 hover:text-gray-700'}`}
                            >
                                Theo sản phẩm
              </button>
                            <button
                                onClick={() => scrollToSection('section-campaigns', 'campaigns')}
                                className={`pb-2 transition ${activeTab === 'campaigns' ? 'text-[#800020] border-b-2 border-[#800020]' : 'text-gray-400 hover:text-gray-700'}`}
                            >
                                Theo chiến dịch
              </button>
                        </div>
                        <div className="text-xs bg-white border border-gray-200 px-3 py-1.5 rounded-lg text-gray-700 font-semibold shadow-sm">
                            01/10 – 09/10/2026 ▾
            </div>
                    </div>

                    {/* SECTION 1: TỔNG QUAN */}
                    <div id="section-overview" className="space-y-6 pt-2">
                        {/* Cards */}
                        <div className="grid grid-cols-4 gap-4">
                            <div className="bg-white p-5 rounded-xl border border-gray-200 shadow-sm">
                                <p className="text-xs font-semibold text-gray-500 mb-2">Lượt hiển thị</p>
                                <h3 className="text-2xl font-bold text-gray-900">48.000</h3>
                                <p className="text-[11px] text-gray-400 mt-2">28.800 tài trợ + 19.200 tự nhiên</p>
                            </div>
                            <div className="bg-white p-5 rounded-xl border border-gray-200 shadow-sm">
                                <p className="text-xs font-semibold text-gray-500 mb-2">Nhấp Mở cửa hàng</p>
                                <h3 className="text-2xl font-bold text-gray-900">1.440</h3>
                                <p className="text-[11px] text-gray-400 mt-2">Không phải số đơn hàng</p>
                            </div>
                            <div className="bg-white p-5 rounded-xl border border-gray-200 shadow-sm">
                                <p className="text-xs font-semibold text-gray-500 mb-2">CTR tổng</p>
                                <h3 className="text-2xl font-bold text-gray-900">3,00%</h3>
                                <p className="text-[11px] text-gray-400 mt-2">1.440 / 48.000 × 100</p>
                            </div>
                            <div className="bg-white p-5 rounded-xl border border-gray-200 shadow-sm">
                                <p className="text-xs font-semibold text-gray-500 mb-2">Doanh số ước tính</p>
                                <h3 className="text-2xl font-bold text-[#800020]">28,8 triệu đ</h3>
                                <p className="text-[11px] text-gray-400 mt-2">Giả định minh họa, chưa xác minh</p>
                            </div>
                        </div>

                        {/* Chart & Guide */}
                        <div className="grid grid-cols-3 gap-6">
                            <div className="col-span-2 bg-white p-6 rounded-xl border border-gray-200 shadow-sm flex flex-col justify-between">
                                <div>
                                    <div className="flex justify-between items-center mb-6">
                                        <h4 className="font-bold text-gray-800 text-sm">Xu hướng tỷ lệ nhấp</h4>
                                        <span className="text-[10px] font-bold bg-rose-50 text-rose-800 px-2 py-0.5 rounded">CTR theo ngày</span>
                                    </div>
                                    <div className="h-44 w-full relative pt-4 pb-2">
                                        <svg className="w-full h-full overflow-visible" viewBox="0 0 500 120">
                                            <line x1="0" y1="20" x2="500" y2="20" stroke="#f3f4f6" strokeDasharray="3 3" />
                                            <line x1="0" y1="60" x2="500" y2="60" stroke="#f3f4f6" strokeDasharray="3 3" />
                                            <line x1="0" y1="100" x2="500" y2="100" stroke="#f3f4f6" strokeDasharray="3 3" />
                                            <text x="0" y="24" className="text-[10px] fill-gray-400">4%</text>
                                            <text x="0" y="64" className="text-[10px] fill-gray-400">3%</text>
                                            <text x="0" y="104" className="text-[10px] fill-gray-400">2%</text>
                                            <path d="M 30,100 L 90,88 L 150,94 L 210,72 L 270,88 L 330,52 L 390,56 L 450,36" fill="none" stroke="#800020" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
                                        </svg>
                                        <div className="flex justify-between text-[10px] text-gray-400 pl-8 pr-4 mt-2 font-medium">
                                            <span>01/10</span><span>03/10</span><span>05/10</span><span>07/10</span><span>09/10</span>
                                        </div>
                                    </div>
                                </div>
                                <p className="text-[11px] text-gray-400 mt-4">Đường xu hướng minh họa · CTR tổng được tính theo tổng lượt nhấp / tổng lượt hiển thị.</p>
                            </div>

                            <div className="bg-white p-6 rounded-xl border border-gray-200 shadow-sm flex flex-col justify-between">
                                <div>
                                    <h4 className="font-bold text-gray-800 text-sm mb-4">Cách đọc doanh số ước tính</h4>
                                    <p className="text-xs text-gray-600 leading-relaxed mb-3">1.440 lượt nhấp × tỷ lệ chuyển đổi giả định 5% = 72 đơn ước tính.</p>
                                    <p className="text-xs text-gray-600 leading-relaxed mb-4">72 × giá trị đơn giả định 400.000 đ = 28.800.000 đ.</p>
                                    <div className="inline-block bg-amber-50 text-amber-800 border border-amber-200 text-[10px] px-2.5 py-1 rounded font-semibold mb-4">
                                        Không có dữ liệu đơn hàng xác minh
                  </div>
                                </div>
                                <p className="text-[11px] text-gray-400">FashionAI chỉ ghi nhận hiển thị và nhấp trong sản phẩm.</p>
                            </div>
                        </div>
                    </div>

                    {/* SECTION 2: THEO SẢN PHẨM */}
                    <div id="section-products" className="space-y-6 pt-4">
                        <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
                            <div className="p-5 border-b border-gray-100 flex justify-between items-center bg-white">
                                <h4 className="font-bold text-gray-900 text-sm">Hiệu quả sản phẩm</h4>
                                <span className="text-xs text-gray-400">4 sản phẩm · Tổng cùng kỳ 48.000 / 1.440</span>
                            </div>
                            <table className="w-full text-left border-collapse text-xs">
                                <thead>
                                    <tr className="bg-gray-50 text-gray-500 border-b border-gray-100">
                                        <th className="p-4 font-semibold">Sản phẩm</th>
                                        <th className="p-4 font-semibold">Hiển thị</th>
                                        <th className="p-4 font-semibold">Nhấp cửa hàng</th>
                                        <th className="p-4 font-semibold">CTR</th>
                                        <th className="p-4 font-semibold">Nguồn</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-gray-100 text-gray-700 font-medium">
                                    <tr><td className="p-4 font-bold text-gray-900">Sơ mi Cotton Essential</td><td className="p-4">18.000</td><td className="p-4">600</td><td className="p-4">3,33%</td><td className="p-4">Shopee</td></tr>
                                    <tr><td className="p-4 font-bold text-gray-900">Quần Tailored Straight</td><td className="p-4">14.000</td><td className="p-4">420</td><td className="p-4">3,00%</td><td className="p-4">Lazada</td></tr>
                                    <tr><td className="p-4 font-bold text-gray-900">Blazer Linen Sand</td><td className="p-4">10.000</td><td className="p-4">280</td><td className="p-4">2,80%</td><td className="p-4">Shopee</td></tr>
                                    <tr><td className="p-4 font-bold text-gray-900">Loafer Classic</td><td className="p-4">6.000</td><td className="p-4">140</td><td className="p-4">2,33%</td><td className="p-4">Shopee</td></tr>
                                </tbody>
                            </table>
                        </div>
                    </div>

                    {/* SECTION 3: THEO CHIẾN DỊCH */}
                    <div id="section-campaigns" className="space-y-6 pt-4 pb-12">
                        <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
                            <div className="p-5 border-b border-gray-100 flex justify-between items-center bg-white">
                                <h4 className="font-bold text-gray-900 text-sm">Phân bổ theo chiến dịch / nguồn[cite: 6]</h4>
                            </div>
                            <table className="w-full text-left border-collapse text-xs">
                                <thead>
                                    <tr className="bg-gray-50 text-gray-500 border-b border-gray-100">
                                        <th className="p-4 font-semibold">Chiến dịch / Nguồn[cite: 6]</th>
                                        <th className="p-4 font-semibold">Hiển thị[cite: 6]</th>
                                        <th className="p-4 font-semibold">Nhấp[cite: 6]</th>
                                        <th className="p-4 font-semibold">CTR[cite: 6]</th>
                                        <th className="p-4 font-semibold">Trạng thái[cite: 6]</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-gray-100 text-gray-700 font-medium">
                                    <tr>
                                        <td className="p-4 font-bold text-gray-900">Linen đi làm · Trending[cite: 6]</td>
                                        <td className="p-4">28.800[cite: 6]</td>
                                        <td className="p-4">1.008[cite: 6]</td>
                                        <td className="p-4">3,50%[cite: 6]</td>
                                        <td className="p-4"><span className="px-2.5 py-1 bg-emerald-50 text-emerald-700 rounded-full font-bold text-[10px]">Đang chạy[cite: 6]</span></td>
                                    </tr>
                                    <tr>
                                        <td className="p-4 font-bold text-gray-900">Nội dung tự nhiên[cite: 6]</td>
                                        <td className="p-4">19.200[cite: 6]</td>
                                        <td className="p-4">432[cite: 6]</td>
                                        <td className="p-4">2,25%[cite: 6]</td>
                                        <td className="p-4"><span className="px-2.5 py-1 bg-gray-100 text-gray-600 rounded-full font-bold text-[10px]">Không tài trợ[cite: 6]</span></td>
                                    </tr>
                                </tbody>
                            </table>
                        </div>
                    </div>

                </main>
            </div>
        </div>
    );
}