import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import FeaturedOutfitCard from '../../components/home/FeaturedOutfitCard';
import { getRecommendationProducts } from '../../services/catalogService';
import { isRealApi } from '../../config/features';
import { RefreshCw, AlertCircle, Database } from 'lucide-react';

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
  const [items, setItems] = useState(() => isRealApi("CATALOG_API") ? [] : featuredOutfits);
  const [sourceFilter, setSourceFilter] = useState("all");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [isReal, setIsReal] = useState(false);

  const realCatalogActive = isRealApi("CATALOG_API");

  async function loadProducts(source = "all") {
    if (!realCatalogActive) {
      setItems(featuredOutfits);
      setIsReal(false);
      return;
    }

    setLoading(true);
    setError("");
    try {
      const data = await getRecommendationProducts({
        page: 1,
        pageSize: 6,
        source: source,
      });

      const prods = (data.products || []).map((p) => ({
        id: String(p.product_id || p.id),
        image: p.image_url || "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=600&auto=format&fit=crop&q=60",
        alt: p.name,
        tag: `#${p.source === "sql_server" ? "FashionAI" : (p.marketplace || "Sàn TMĐT")}`,
        title: p.name,
        description: `${p.category || "Sản phẩm"} • ${p.attributes?.product_type_name || p.garment_type || "Trang phục"} • ${p.attributes?.colour_group_name || p.color || ""}`.trim(),
        price: Number(p.price) || 0,
        shopUrl: p.product_url,
      }));

      setItems(prods);
      setIsReal(true);
    } catch (err) {
      // KHÔNG TỰ ĐỘNG FALLBACK VỀ MOCK KHI BẬT REAL API
      setError(err.response?.data?.detail || err.message || "Không thể tải sản phẩm gợi ý từ máy chủ.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadProducts(sourceFilter);
  }, [realCatalogActive, sourceFilter]);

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

      {/* Gợi ý Sản phẩm / Outfit */}
      <section className="max-w-7xl mx-auto px-4 py-16">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-8">
          <div>
            <div className="flex items-center gap-2 mb-1">
              <h2 className="text-2xl font-bold text-gray-900">
                {isReal ? "Sản Phẩm & Outfit Gợi Ý Nổi Bật" : "Outfit Nổi Bật Hôm Nay"}
              </h2>
              {isReal ? (
                <span className="inline-flex items-center gap-1 rounded bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                  <Database size={11} /> Live SQL Server
                </span>
              ) : (
                <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                  Dữ liệu mẫu (Mock)
                </span>
              )}
            </div>
            <p className="text-xs text-gray-500">
              {isReal ? "Đồng bộ từ kho sản phẩm nội bộ và sàn thương mại điện tử Shopee / Lazada." : "Gợi ý mẫu minh họa phong cách."}
            </p>
          </div>

          {realCatalogActive && (
            <div className="flex items-center gap-2">
              <div className="inline-flex rounded-lg border border-gray-200 bg-white p-1 text-xs">
                {[
                  { id: "all", label: "Tất cả" },
                  { id: "sql_server", label: "Kho FashionAI" },
                  { id: "external", label: "Shopee / Lazada" },
                ].map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setSourceFilter(tab.id)}
                    className={`rounded-md px-3 py-1 font-medium transition ${
                      sourceFilter === tab.id
                        ? "bg-pink-600 text-white"
                        : "text-gray-600 hover:text-gray-900"
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>

              <button
                type="button"
                onClick={() => loadProducts(sourceFilter)}
                disabled={loading}
                className="p-1.5 border border-gray-200 rounded-lg bg-white hover:bg-gray-50 text-gray-600 transition"
                title="Tải lại sản phẩm"
              >
                <RefreshCw size={14} className={loading ? "animate-spin" : ""} />
              </button>
            </div>
          )}
        </div>

        {error && (
          <div className="mb-6 rounded-xl border border-red-200 bg-red-50 p-4 text-xs text-red-700 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertCircle size={16} />
              <span>{error}</span>
            </div>
            <button
              type="button"
              onClick={() => loadProducts(sourceFilter)}
              className="underline font-semibold"
            >
              Thử lại
            </button>
          </div>
        )}

        {loading ? (
          <div className="py-20 text-center text-xs text-gray-400">
            Đang tải dữ liệu sản phẩm từ SQL Server...
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-8">
            {items.map((outfit) => (
              <FeaturedOutfitCard key={outfit.id} outfit={outfit} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
