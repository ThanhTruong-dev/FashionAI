import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Bell, BarChart2, Package, Megaphone, HelpCircle, Plus, Upload } from 'lucide-react';

export default function SponsoredCampaigns() {
    const location = useLocation();
    const [campaignName, setCampaignName] = useState('Soft tailoring');
    const [caption, setCaption] = useState('Soft tailoring — công sở, theo cách riêng. Blazer Sand và quần Tailored tạo một tổng thể gọn gàng cho nhịp sống công sở.');
    const [budget, setBudget] = useState('1.500.000');
    const [startDate, setStartDate] = useState('10/10/2026');
    const [endDate, setEndDate] = useState('31/10/2026');
    const [agreed, setAgreed] = useState(true);

    const campaigns = [
        { name: "Linen đi làm · 01–31/10/2026", position: "Thịnh hành", budget: "3.000.000 đ", metrics: "28.800 / 1.008", ctr: "3,50%", status: "Đang chạy", statusColor: "bg-emerald-50 text-emerald-700" },
        { name: "Capsule thu tháng 11 · 01–15/11/2026", position: "Thịnh hành", budget: "2.000.000 đ", metrics: "— / —", ctr: "—", status: "Chờ duyệt", statusColor: "bg-amber-50 text-amber-700" },
        { name: "Soft tailoring · 10–31/10/2026", position: "Thịnh hành", budget: "1.500.000 đ", metrics: "— / —", ctr: "—", status: "Bản nháp", statusColor: "bg-gray-100 text-gray-600" }
    ];

    return (
        <div className="flex h-screen bg-[#faf8f7] font-sans text-gray-800 overflow-hidden">

            {/* 1. SIDEBAR */}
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
                            <Link to="/vendor/dashboard" className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${location.pathname === '/vendor/dashboard' ? 'bg-[#fcf2f4] text-[#800020] font-semibold' : 'text-gray-600 hover:bg-gray-50'}`}>
                                <BarChart2 size={18} /> Tổng quan & CTR
              </Link>
                            <Link to="/vendor/products" className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${location.pathname === '/vendor/products' ? 'bg-[#fcf2f4] text-[#800020] font-semibold' : 'text-gray-600 hover:bg-gray-50'}`}>
                                <Package size={18} /> Danh mục sản phẩm
              </Link>
                            <Link to="/vendor/campaigns" className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition ${location.pathname === '/vendor/campaigns' ? 'bg-[#fcf2f4] text-[#800020] font-semibold' : 'text-gray-600 hover:bg-gray-50'}`}>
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

            {/* 2. MAIN CONTENT */}
            <div className="flex-1 flex flex-col overflow-y-auto">

                {/* HEADER TOP */}
                <header className="bg-white border-b border-gray-200/80 h-16 flex items-center justify-between px-8 sticky top-0 z-10 shrink-0">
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

                <main className="p-8 max-w-7xl mx-auto w-full space-y-6">

                    <div className="flex justify-between items-start">
                        <div>
                            <h1 className="text-3xl font-serif font-bold text-gray-900 tracking-tight">Chiến dịch tài trợ</h1>
                            <p className="text-xs text-gray-500 mt-1">Ưu tiên khám phá trong Thịnh hành, luôn có nhãn Tài trợ.</p>
                        </div>
                        <button className="bg-[#800020] hover:bg-[#66001a] text-white px-4 py-2 rounded-lg text-xs font-semibold flex items-center gap-2 transition shadow-sm">
                            <Plus size={16} /> Tạo chiến dịch
            </button>
                    </div>

                    <div className="bg-white rounded-xl border border-gray-200/80 shadow-sm overflow-hidden">
                        <div className="p-5 border-b border-gray-100 flex justify-between items-center bg-white">
                            <h4 className="font-bold text-gray-900 text-sm">Chiến dịch của bạn</h4>
                            <span className="text-xs text-gray-400">Dữ liệu mẫu · 01–09/10/2026</span>
                        </div>

                        <table className="w-full text-left border-collapse text-xs">
                            <thead>
                                <tr className="bg-[#faf8f7] text-gray-500 border-b border-gray-100">
                                    <th className="p-4 font-semibold">Chiến dịch / Lịch chạy</th>
                                    <th className="p-4 font-semibold">Vị trí</th>
                                    <th className="p-4 font-semibold">Ngân sách</th>
                                    <th className="p-4 font-semibold">Hiển thị / Nhấp</th>
                                    <th className="p-4 font-semibold">CTR</th>
                                    <th className="p-4 font-semibold">Trạng thái</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-100 text-gray-700 font-medium">
                                {campaigns.map((item, index) => (
                                    <tr key={index} className="hover:bg-gray-50/50 transition">
                                        <td className="p-4 font-bold text-gray-900">{item.name}</td>
                                        <td className="p-4 text-gray-600">{item.position}</td>
                                        <td className="p-4 text-gray-800">{item.budget}</td>
                                        <td className="p-4 text-gray-600">{item.metrics}</td>
                                        <td className="p-4 text-gray-600">{item.ctr}</td>
                                        <td className="p-4"><span className={`px-2.5 py-1 rounded-full font-bold text-[10px] ${item.statusColor}`}>{item.status}</span></td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>

                    {/* Form & Preview */}
                    <div className="grid grid-cols-3 gap-6 mb-12">
                        <div className="col-span-2 bg-white p-6 rounded-xl border border-gray-200/80 shadow-sm space-y-5">
                            <div className="flex justify-between items-center border-b border-gray-100 pb-3">
                                <h3 className="font-bold text-gray-900 text-sm">Tạo chiến dịch · Soft tailoring</h3>
                                <span className="text-[10px] bg-gray-100 text-gray-600 px-2.5 py-0.5 rounded font-bold">Bản nháp</span>
                            </div>

                            <div>
                                <label className="block text-xs font-semibold text-gray-700 mb-1">Tên chiến dịch</label>
                                <input type="text" value={campaignName} onChange={(e) => setCampaignName(e.target.value)} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs" />
                            </div>

                            <div>
                                <label className="block text-xs font-semibold text-gray-700 mb-1">Ảnh outfit / bài tài trợ</label>
                                <div className="border-2 border-dashed border-rose-200 bg-rose-50/30 rounded-xl p-6 text-center space-y-2 cursor-pointer">
                                    <div className="w-40 h-28 mx-auto rounded-lg overflow-hidden border border-gray-200 shadow-sm">
                                        <img src="https://images.unsplash.com/photo-1534349762230-e0cadf39f574?auto=format&fit=crop&w=400&q=80" alt="" className="w-full h-full object-cover" />
                                    </div>
                                    <div className="flex items-center justify-center gap-1.5 text-xs font-semibold text-[#800020]">
                                        <Upload size={14} /> Chọn ảnh từ máy tính
                  </div>
                                </div>
                            </div>

                            <div>
                                <label className="block text-xs font-semibold text-gray-700 mb-1">Chú thích bài tài trợ</label>
                                <textarea rows="3" value={caption} onChange={(e) => setCaption(e.target.value)} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs"></textarea>
                            </div>

                            <div className="grid grid-cols-2 gap-4">
                                <div>
                                    <label className="block text-xs font-semibold text-gray-700 mb-1">Ngày bắt đầu</label>
                                    <input type="text" value={startDate} onChange={(e) => setStartDate(e.target.value)} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs" />
                                </div>
                                <div>
                                    <label className="block text-xs font-semibold text-gray-700 mb-1">Ngày kết thúc</label>
                                    <input type="text" value={endDate} onChange={(e) => setEndDate(e.target.value)} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs" />
                                </div>
                            </div>

                            <div className="grid grid-cols-2 gap-4">
                                <div>
                                    <label className="block text-xs font-semibold text-gray-700 mb-1">Ngân sách tối đa (VND)</label>
                                    <input type="text" value={budget} onChange={(e) => setBudget(e.target.value)} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs" />
                                </div>
                                <div>
                                    <label className="block text-xs font-semibold text-gray-700 mb-1">Vị trí hiển thị</label>
                                    <input type="text" disabled value="Thịnh hành · Ưu tiên tài trợ" className="w-full px-3 py-2 bg-gray-100 border border-gray-200 rounded-lg text-xs text-gray-500" />
                                </div>
                            </div>

                            <div className="flex items-center gap-2 pt-2">
                                <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} className="rounded text-[#800020]" />
                                <span className="text-xs text-gray-700 font-medium">Tôi xác nhận quyền sử dụng ảnh và tính chính xác của sản phẩm.</span>
                            </div>

                            <div className="flex gap-3 pt-4 border-t border-gray-100">
                                <button className="bg-[#800020] hover:bg-[#66001a] text-white px-5 py-2.5 rounded-lg text-xs font-bold shadow-sm">Gửi xét duyệt</button>
                                <button className="border border-gray-300 hover:bg-gray-50 text-gray-700 px-5 py-2.5 rounded-lg text-xs font-bold">Lưu bản nháp</button>
                            </div>
                        </div>

                        {/* Preview */}
                        <div className="space-y-6">
                            <div className="bg-white p-5 rounded-xl border border-gray-200/80 shadow-sm space-y-4">
                                <div className="flex justify-between items-center text-xs border-b border-gray-100 pb-2">
                                    <span className="font-bold text-gray-900">XEM TRƯỚC · ĐẦU TAB THỊNH HÀNH</span>
                                </div>
                                <div className="border border-gray-200 rounded-xl overflow-hidden shadow-sm bg-white">
                                    <div className="p-3 bg-gray-50 border-b border-gray-100 flex justify-between items-center text-[11px]">
                                        <span className="font-bold text-gray-900">Linen Studio</span>
                                        <span className="bg-rose-100 text-[#800020] px-2 py-0.5 rounded font-bold text-[9px]">Tài trợ</span>
                                    </div>
                                    <div className="h-56 overflow-hidden">
                                        <img src="https://images.unsplash.com/photo-1534349762230-e0cadf39f574?auto=format&fit=crop&w=400&q=80" alt="" className="w-full h-full object-cover" />
                                    </div>
                                    <div className="p-3 space-y-2 text-xs">
                                        <p className="font-bold text-gray-900">Soft tailoring — công sở, theo cách riêng.</p>
                                        <p className="text-gray-600 text-[11px] line-clamp-2">{caption}</p>
                                    </div>
                                </div>
                            </div>

                            <div className="bg-white p-5 rounded-xl border border-gray-200/80 shadow-sm space-y-3">
                                <h4 className="font-bold text-gray-900 text-xs">Quy trình xét duyệt</h4>
                                <div className="space-y-2 text-xs text-gray-600">
                                    <p><b>01.</b> Bản nháp — hoàn thiện nội dung.</p>
                                    <p><b>02.</b> Chờ duyệt — kiểm tra ảnh, nhãn tài trợ và URL.</p>
                                    <p><b>03.</b> Đã duyệt — hiển thị theo lịch.</p>
                                </div>
                            </div>
                        </div>
                    </div>

                </main>
            </div>
        </div>
    );
}