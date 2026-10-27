import React, { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Bell, BarChart2, Package, Megaphone, HelpCircle, Search, Plus, Upload } from 'lucide-react';

export default function ProductCatalog() {
    const location = useLocation();
    const [searchTerm, setSearchTerm] = useState('');
    const [statusFilter, setStatusFilter] = useState('Tất cả');
    const [styleFilter, setStyleFilter] = useState('Tất cả');

    const [selectedProduct, setSelectedProduct] = useState({
        name: 'Sơ mi Cotton Essential',
        sku: 'LS-SM-001',
        price: '329.000',
        category: 'Áo sơ mi',
        tags: ['Minimalist', 'Smart casual'],
        platform: 'Shopee',
        url: 'https://shopee.vn/linen-demo/cotton',
        description: 'Sơ mi cotton trắng, phom vừa, dễ phối cho ngày đi làm.',
        image: 'https://images.unsplash.com/photo-1521572267360-ee0c2909d518?auto=format&fit=crop&w=600&q=80',
        published: true
    });

    const products = [
        { id: 1, image: "https://images.unsplash.com/photo-1521572267360-ee0c2909d518?auto=format&fit=crop&w=200&q=80", name: "Sơ mi Cotton Essential", price: "329.000 đ", style: "Minimalist", url: "shopee.vn/linen-demo/cotton", status: "Đã xuất bản" },
        { id: 2, image: "https://images.unsplash.com/photo-1594633312681-425c7b97ccd1?auto=format&fit=crop&w=200&q=80", name: "Quần Tailored Straight", price: "449.000 đ", style: "Minimalist", url: "lazada.vn/linen-demo/tailored", status: "Đã xuất bản" },
        { id: 3, image: "https://images.unsplash.com/photo-1534349762230-e0cadf39f574?auto=format&fit=crop&w=200&q=80", name: "Blazer Linen Sand", price: "499.000 đ", style: "Smart casual", url: "shopee.vn/linen-demo/blazer", status: "Đã xuất bản" },
        { id: 4, image: "https://images.unsplash.com/photo-1543163521-1bf539c55dd2?auto=format&fit=crop&w=200&q=80", name: "Loafer Classic", price: "419.000 đ", style: "Classic", url: "shopee.vn/linen-demo/loafer", status: "Đã xuất bản" },
        { id: 5, image: "https://images.unsplash.com/photo-1503342217505-b0a15ec3261c?auto=format&fit=crop&w=200&q=80", name: "Áo Tank Rib Ivory", price: "199.000 đ", style: "Minimalist", url: "shopee.vn/linen-demo/tank", status: "Bản nháp" },
        { id: 6, image: "https://images.unsplash.com/photo-1509631179647-0177331693ae?auto=format&fit=crop&w=200&q=80", name: "Quần Linen Wide", price: "399.000 đ", style: "Minimalist", url: "lazada.vn/linen-demo/linen", status: "Bản nháp" }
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
                            <h1 className="text-3xl font-serif font-bold text-gray-900 tracking-tight">Danh mục sản phẩm</h1>
                            <p className="text-xs text-gray-500 mt-1">6 sản phẩm · 4 đã xuất bản · 2 bản nháp[cite: 13].</p>
                        </div>
                        <button className="bg-[#800020] hover:bg-[#66001a] text-white px-4 py-2 rounded-lg text-xs font-semibold flex items-center gap-2 transition shadow-sm">
                            <Plus size={16} /> Thêm sản phẩm
            </button>
                    </div>

                    {/* Filter Bar */}
                    <div className="bg-white p-4 rounded-xl border border-gray-200/80 shadow-sm grid grid-cols-3 gap-4">
                        <div>
                            <label className="block text-xs font-semibold text-gray-600 mb-1">Tìm sản phẩm</label>
                            <div className="relative">
                                <Search size={16} className="absolute left-3 top-2.5 text-gray-400" />
                                <input type="text" placeholder="Tên sản phẩm, SKU..." value={searchTerm} onChange={(e) => setSearchTerm(e.target.value)} className="w-full pl-9 pr-4 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs focus:outline-none focus:border-[#800020]" />
                            </div>
                        </div>
                        <div>
                            <label className="block text-xs font-semibold text-gray-600 mb-1">Trạng thái</label>
                            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs text-gray-700">
                                <option value="Tất cả">Tất cả</option>
                                <option value="Đã xuất bản">Đã xuất bản</option>
                                <option value="Bản nháp">Bản nháp</option>
                            </select>
                        </div>
                        <div>
                            <label className="block text-xs font-semibold text-gray-600 mb-1">Phong cách</label>
                            <select value={styleFilter} onChange={(e) => setStyleFilter(e.target.value)} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs text-gray-700">
                                <option value="Tất cả">Tất cả</option>
                                <option value="Minimalist">Minimalist</option>
                                <option value="Smart casual">Smart casual</option>
                            </select>
                        </div>
                    </div>

                    {/* Table */}
                    <div className="bg-white rounded-xl border border-gray-200/80 shadow-sm overflow-hidden">
                        <table className="w-full text-left border-collapse text-xs">
                            <thead>
                                <tr className="bg-[#faf8f7] text-gray-500 border-b border-gray-200/80">
                                    <th className="p-4 font-semibold w-16">Ảnh</th>
                                    <th className="p-4 font-semibold">Sản phẩm</th>
                                    <th className="p-4 font-semibold">Giá</th>
                                    <th className="p-4 font-semibold">Phong cách</th>
                                    <th className="p-4 font-semibold">URL cửa hàng mẫu</th>
                                    <th className="p-4 font-semibold">Trạng thái</th>
                                    <th className="p-4 font-semibold text-right">Thao tác</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-100 text-gray-700 font-medium">
                                {products.map((item) => (
                                    <tr key={item.id} className="hover:bg-gray-50/50 transition">
                                        <td className="p-3"><img src={item.image} alt="" className="w-10 h-10 object-cover rounded-lg border border-gray-200" /></td>
                                        <td className="p-4 font-bold text-gray-900">{item.name}</td>
                                        <td className="p-4 text-gray-700">{item.price}</td>
                                        <td className="p-4 text-gray-600">{item.style}</td>
                                        <td className="p-4"><a href={`https://${item.url}`} target="_blank" rel="noreferrer" className="text-rose-700 hover:underline">{item.url} ↗</a></td>
                                        <td className="p-4">
                                            {item.status === 'Đã xuất bản' ? (
                                                <span className="px-2.5 py-1 bg-emerald-50 text-emerald-700 rounded-full font-bold text-[10px]">Đã xuất bản</span>
                                            ) : (
                                                    <span className="px-2.5 py-1 bg-gray-100 text-gray-600 rounded-full font-bold text-[10px]">Bản nháp</span>
                                                )}
                                        </td>
                                        <td className="p-4 text-right">
                                            <button onClick={() => setSelectedProduct({ ...selectedProduct, name: item.name })} className="border border-gray-300 hover:bg-gray-50 px-3 py-1.5 rounded-lg text-xs font-semibold text-gray-700 shadow-sm">Sửa</button>
                                        </td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>

                    {/* FORM CHỈNH SỬA SẢN PHẨM (ẢNH 1)[cite: 18] */}
                    <div className="bg-white p-6 rounded-xl border border-gray-200/80 shadow-sm space-y-6">
                        <div className="flex justify-between items-center border-b border-gray-100 pb-4">
                            <div>
                                <span className="text-[10px] uppercase font-bold tracking-widest text-[#800020] bg-rose-50 px-2 py-0.5 rounded">
                                    TRÌNH CHỈNH SỬA · SẢN PHẨM ĐANG CHỌN[cite: 18]
                </span>
                                <h3 className="text-xl font-serif font-bold text-gray-900 mt-1">{selectedProduct.name}[cite: 18]</h3>
                            </div>
                            <button className="border border-gray-300 px-3 py-1.5 rounded-lg text-xs font-semibold text-gray-700 hover:bg-gray-50">Đóng trình chỉnh sửa[cite: 18]</button>
                        </div>

                        <div className="grid grid-cols-3 gap-8">
                            <div className="space-y-4">
                                <div className="w-full h-80 rounded-xl overflow-hidden border border-gray-200 bg-gray-50">
                                    <img src={selectedProduct.image} alt="" className="w-full h-full object-cover" />
                                </div>
                                <button className="w-full border border-gray-300 py-2 rounded-lg text-xs font-semibold text-gray-700 hover:bg-gray-50">Thay ảnh chính[cite: 18]</button>
                                <div className="border-2 border-dashed border-rose-200 bg-rose-50/30 rounded-xl p-5 text-center space-y-2 cursor-pointer hover:bg-rose-50/50 transition">
                                    <Upload size={20} className="mx-auto text-[#800020]" />
                                    <p className="text-xs font-bold text-gray-800">Thêm ảnh chi tiết[cite: 18]</p>
                                    <p className="text-[10px] text-gray-400">JPG, PNG · 10 MB · Tối đa 6 ảnh[cite: 18]</p>
                                    <button className="bg-white border border-gray-300 text-xs font-semibold text-gray-700 px-3 py-1.5 rounded-lg shadow-sm mt-1">+ Chọn ảnh từ máy tính[cite: 18]</button>
                                </div>
                            </div>

                            <div className="col-span-2 space-y-4">
                                <div className="grid grid-cols-2 gap-4">
                                    <div>
                                        <label className="block text-xs font-semibold text-gray-700 mb-1">Tên sản phẩm[cite: 18]</label>
                                        <input type="text" value={selectedProduct.name} onChange={(e) => setSelectedProduct({ ...selectedProduct, name: e.target.value })} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs" />
                                    </div>
                                    <div>
                                        <label className="block text-xs font-semibold text-gray-700 mb-1">Mã sản phẩm (SKU)[cite: 18]</label>
                                        <input type="text" value={selectedProduct.sku} onChange={(e) => setSelectedProduct({ ...selectedProduct, sku: e.target.value })} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs" />
                                    </div>
                                </div>

                                <div className="grid grid-cols-2 gap-4">
                                    <div>
                                        <label className="block text-xs font-semibold text-gray-700 mb-1">Giá bán (VND)[cite: 18]</label>
                                        <input type="text" value={selectedProduct.price} onChange={(e) => setSelectedProduct({ ...selectedProduct, price: e.target.value })} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs" />
                                    </div>
                                    <div>
                                        <label className="block text-xs font-semibold text-gray-700 mb-1">Danh mục[cite: 18]</label>
                                        <select value={selectedProduct.category} onChange={(e) => setSelectedProduct({ ...selectedProduct, category: e.target.value })} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs text-gray-700">
                                            <option value="Áo sơ mi">Áo sơ mi[cite: 18]</option>
                                            <option value="Quần tây">Quần tây</option>
                                        </select>
                                    </div>
                                </div>

                                <div>
                                    <label className="block text-xs font-semibold text-gray-700 mb-1">Thẻ phong cách[cite: 18]</label>
                                    <div className="flex gap-2 p-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs">
                                        <span className="bg-white border border-gray-200 px-2 py-1 rounded shadow-sm">Minimalist ×[cite: 18]</span>
                                        <span className="bg-white border border-gray-200 px-2 py-1 rounded shadow-sm">Smart casual ×[cite: 18]</span>
                                    </div>
                                </div>

                                <div>
                                    <label className="block text-xs font-semibold text-gray-700 mb-1">Nền tảng cửa hàng[cite: 18]</label>
                                    <select value={selectedProduct.platform} onChange={(e) => setSelectedProduct({ ...selectedProduct, platform: e.target.value })} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs text-gray-700">
                                        <option value="Shopee">Shopee[cite: 18]</option>
                                        <option value="Lazada">Lazada</option>
                                    </select>
                                </div>

                                <div>
                                    <label className="block text-xs font-semibold text-gray-700 mb-1">URL cửa hàng[cite: 18]</label>
                                    <input type="text" value={selectedProduct.url} onChange={(e) => setSelectedProduct({ ...selectedProduct, url: e.target.value })} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs" />
                                </div>

                                <div>
                                    <label className="block text-xs font-semibold text-gray-700 mb-1">Mô tả ngắn[cite: 18]</label>
                                    <textarea rows="3" value={selectedProduct.description} onChange={(e) => setSelectedProduct({ ...selectedProduct, description: e.target.value })} className="w-full px-3 py-2 bg-[#faf8f7] border border-gray-200 rounded-lg text-xs"></textarea>
                                </div>

                                <div className="flex items-center gap-2 pt-1">
                                    <input type="checkbox" checked={selectedProduct.published} onChange={(e) => setSelectedProduct({ ...selectedProduct, published: e.target.checked })} className="rounded text-[#800020]" />
                                    <span className="text-xs text-gray-700 font-semibold">Xuất bản sản phẩm trong danh mục FashionAI[cite: 18]</span>
                                </div>

                                <div className="flex gap-3 pt-3">
                                    <button className="bg-[#800020] hover:bg-[#66001a] text-white px-5 py-2 rounded-lg text-xs font-bold shadow-sm">Lưu thay đổi[cite: 18]</button>
                                    <button className="border border-gray-300 hover:bg-gray-50 text-gray-700 px-5 py-2 rounded-lg text-xs font-bold">Hủy[cite: 18]</button>
                                </div>
                            </div>
                        </div>
                    </div>

                </main>
            </div>
        </div>
    );
}