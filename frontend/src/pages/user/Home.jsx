import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  Box,
  Check,
  Heart,
  Layers,
  LockKeyhole,
  Scan,
  Shirt,
  Sparkles,
  Users,
  Wand2,
  X,
} from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import { useCommunity } from "../../contexts/CommunityContext";
import { getRecommendationProducts } from "../../services/catalogService";
import { trackCampaignClick } from "../../services/campaignService";
import { isRealApi } from "../../config/features";
import { guestOccasions, guestOutfits, guestStyles, howItWorks } from "../../mocks/guestLanding";
import heroEditorialImg from "../../assets/images/home-hero-editorial.jpg";

const sourceTabs = [
  { id: "all", label: "Tất cả", apiValue: "all" },
  { id: "fashionai", label: "Kho FashionAI", apiValue: "sql_server" },
  { id: "marketplace", label: "Shopee / Lazada", apiValue: "external" },
];

const bodyShapeGuides = [
  {
    id: "hourglass",
    name: "Đồng hồ cát",
    ratio: "Vai ≈ Hông · Eo thon rõ",
    tip: "Ưu tiên đầm wrap, blazer chiết eo, quần cạp cao tôn đường cong tự nhiên mà vẫn thanh lịch.",
    tags: ["Wrap Dress", "Blazer chiết eo", "Cạp cao"],
  },
  {
    id: "pear",
    name: "Quả lê",
    ratio: "Hông rộng hơn vai",
    tip: "Tạo điểm nhấn phần thân trên bằng áo cổ thuyền, vai bồng nhẹ hoặc gam sáng phối cùng quần ống suông tối màu.",
    tags: ["Áo cổ thuyền", "Chân váy chữ A", "Quần ống suông"],
  },
  {
    id: "apple",
    name: "Quả táo",
    ratio: "Vòng eo đầy đặn",
    tip: "Chọn áo cổ chữ V, đầm suông chữ A hoặc cardigan dáng dài tạo hiệu ứng kéo dài thân trên gọn gàng.",
    tags: ["Cổ chữ V", "Đầm chữ A", "Cardigan dài"],
  },
  {
    id: "rectangle",
    name: "Chữ nhật",
    ratio: "Vai · Eo · Hông cân bằng",
    tip: "Tạo điểm nhấn vòng eo với thắt lưng mảnh, peplum hoặc layering blazer + chân váy xếp ly tăng chiều sâu.",
    tags: ["Peplum", "Thắt lưng mảnh", "Xếp ly"],
  },
  {
    id: "inverted_triangle",
    name: "Tam giác ngược",
    ratio: "Vai rộng hơn hông",
    tip: "Cân đối tổng thể bằng áo tối giản cổ chữ V kết hợp quần ống rộng, chân váy xòe hoặc xếp ly sáng màu.",
    tags: ["Quần ống rộng", "Váy xòe", "Áo cổ V tối giản"],
  },
];

function BodyScanSilhouette() {
  return (
    <div
      className="relative flex h-34 w-28 shrink-0 flex-col items-center justify-center overflow-hidden rounded-2xl border border-[#e3cbb6] bg-gradient-to-b from-[#fffdfa] via-[#f8efe7] to-[#f1e1d6] p-2 shadow-[inset_0_1px_0_rgba(255,255,255,0.95),0_10px_26px_rgba(100,23,43,0.12)]"
      aria-hidden="true"
    >
      {/* Luxury editorial viewfinder corner brackets */}
      <span className="pointer-events-none absolute top-2 left-2 size-2.5 rounded-tl-[3px] border-t-[1.5px] border-l-[1.5px] border-[#64172b]/45" />
      <span className="pointer-events-none absolute top-2 right-2 size-2.5 rounded-tr-[3px] border-t-[1.5px] border-r-[1.5px] border-[#64172b]/45" />
      <span className="pointer-events-none absolute bottom-2 left-2 size-2.5 rounded-bl-[3px] border-b-[1.5px] border-l-[1.5px] border-[#64172b]/45" />
      <span className="pointer-events-none absolute right-2 bottom-2 size-2.5 rounded-br-[3px] border-r-[1.5px] border-b-[1.5px] border-[#64172b]/45" />

      {/* Soft ambient studio glow */}
      <div className="pointer-events-none absolute inset-x-3 top-4 bottom-5 rounded-full bg-radial from-[#e7d2b8]/65 via-[#64172b]/10 to-transparent blur-md" />

      {/* Haute-Couture Atelier Dress Form + Precision Measurement Arcs */}
      <svg viewBox="0 0 100 130" className="relative z-10 h-[108px] w-auto drop-shadow-[0_6px_14px_rgba(100,23,43,0.16)]">
        <defs>
          <linearGradient id="coutureBodiceGrad" x1="0.15" y1="0" x2="0.85" y2="1">
            <stop offset="0%" stopColor="#f3e5d8" />
            <stop offset="45%" stopColor="#dfc2aa" />
            <stop offset="100%" stopColor="#c59c80" />
          </linearGradient>
          <linearGradient id="coutureHighlight" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#ffffff" stopOpacity="0.6" />
            <stop offset="45%" stopColor="#ffffff" stopOpacity="0.05" />
            <stop offset="100%" stopColor="#64172b" stopOpacity="0.12" />
          </linearGradient>
          <linearGradient id="coutureStandGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#8b3148" />
            <stop offset="100%" stopColor="#561325" />
          </linearGradient>
          <linearGradient id="scanBeamGrad" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#64172b" stopOpacity="0" />
            <stop offset="50%" stopColor="#8f2943" stopOpacity="0.85" />
            <stop offset="100%" stopColor="#64172b" stopOpacity="0" />
          </linearGradient>
        </defs>

        {/* Wooden/champagne top finial & neck */}
        <circle cx="50" cy="11.5" r="3" fill="url(#coutureStandGrad)" />
        <path d="M46.5 14.5 L46.5 22 Q50 24 53.5 22 L53.5 14.5 Z" fill="#e5ccb8" stroke="#64172b" strokeOpacity="0.35" strokeWidth="0.8" />
        <line x1="46.2" y1="18.2" x2="53.8" y2="18.2" stroke="#64172b" strokeOpacity="0.45" strokeWidth="0.9" />

        {/* Sculpted haute-couture dress form silhouette */}
        <path
          d="M46 22 C38.5 23 31.5 26 28.5 32 C26.5 37.5 29.5 45.5 33.8 52.5 C36.8 57.5 38.2 62.5 36.2 68.5 C32.6 76.8 26.8 85 28 94.5 C29.2 99.5 38.5 102.5 50 102.5 C61.5 102.5 70.8 99.5 72 94.5 C73.2 85 67.4 76.8 63.8 68.5 C61.8 62.5 63.2 57.5 66.2 52.5 C70.5 45.5 73.5 37.5 71.5 32 C68.5 26 61.5 23 54 22 Z"
          fill="url(#coutureBodiceGrad)"
          stroke="#64172b"
          strokeOpacity="0.42"
          strokeWidth="1"
        />
        {/* Soft 3D editorial shading overlay */}
        <path
          d="M46 22 C38.5 23 31.5 26 28.5 32 C26.5 37.5 29.5 45.5 33.8 52.5 C36.8 57.5 38.2 62.5 36.2 68.5 C32.6 76.8 26.8 85 28 94.5 C29.2 99.5 38.5 102.5 50 102.5 C61.5 102.5 70.8 99.5 72 94.5 C73.2 85 67.4 76.8 63.8 68.5 C61.8 62.5 63.2 57.5 66.2 52.5 C70.5 45.5 73.5 37.5 71.5 32 C68.5 26 61.5 23 54 22 Z"
          fill="url(#coutureHighlight)"
        />

        {/* Atelier princess seams & tailored waist ribbon */}
        <path d="M50 23 L50 102" fill="none" stroke="#64172b" strokeOpacity="0.22" strokeWidth="0.7" />
        <path d="M41.5 24 C39.5 40 42.5 54 42.2 64.5 C42 76.5 38.2 90 38.5 101" fill="none" stroke="#64172b" strokeOpacity="0.18" strokeWidth="0.65" />
        <path d="M58.5 24 C60.5 40 57.5 54 57.8 64.5 C58 76.5 61.8 90 61.5 101" fill="none" stroke="#64172b" strokeOpacity="0.18" strokeWidth="0.65" />
        <path d="M36.5 64.5 Q50 68.5 63.5 64.5" fill="none" stroke="#64172b" strokeOpacity="0.72" strokeWidth="1.2" strokeLinecap="round" />

        {/* Slender atelier stand & tripod curve */}
        <line x1="50" y1="102.5" x2="50" y2="118.5" stroke="url(#coutureStandGrad)" strokeWidth="1.8" strokeLinecap="round" />
        <path d="M37 121 Q50 116 63 121" fill="none" stroke="url(#coutureStandGrad)" strokeWidth="1.6" strokeLinecap="round" />

        {/* Precision dashed AI 3-zone measurement guides */}
        <ellipse cx="50" cy="44" rx="23.5" ry="4" fill="none" stroke="#64172b" strokeWidth="0.9" strokeOpacity="0.55" strokeDasharray="2.5 2.2" />
        <ellipse cx="50" cy="65" rx="16.5" ry="3.2" fill="none" stroke="#8f2943" strokeWidth="1" strokeOpacity="0.7" strokeDasharray="2.5 2" />
        <ellipse cx="50" cy="89" rx="25" ry="4.4" fill="none" stroke="#64172b" strokeWidth="0.9" strokeOpacity="0.55" strokeDasharray="2.5 2.2" />

        {/* Keypoint measurement nodes */}
        <circle cx="26.5" cy="44" r="1.7" fill="#64172b" />
        <circle cx="73.5" cy="44" r="1.7" fill="#64172b" />
        <circle cx="33.5" cy="65" r="1.8" fill="#8f2943" />
        <circle cx="66.5" cy="65" r="1.8" fill="#8f2943" />
        <circle cx="25" cy="89" r="1.7" fill="#64172b" />
        <circle cx="75" cy="89" r="1.7" fill="#64172b" />

        {/* Animated luminous AI scan line */}
        <g className="animate-fashion-scan">
          <rect x="14" y="61" width="72" height="5" rx="2.5" fill="url(#scanBeamGrad)" opacity="0.22" />
          <line x1="16" y1="63.5" x2="84" y2="63.5" stroke="url(#scanBeamGrad)" strokeWidth="1.35" strokeLinecap="round" />
        </g>
      </svg>

      <span className="relative z-10 mt-0.5 text-[8px] font-bold tracking-[0.2em] text-[#64172b]/80 uppercase">
        AI · 3D Fit
      </span>
    </div>
  );
}

function GuestLoginModal({ onClose, location }) {
  useEffect(() => {
    const closeOnEscape = (event) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-ink/50 px-4 py-8 backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        aria-labelledby="guest-login-title"
        aria-modal="true"
        className="relative w-full max-w-md rounded-2xl border border-line bg-white p-7 shadow-2xl sm:p-9"
        role="dialog"
      >
        <button
          aria-label="Đóng hộp thoại"
          className="absolute top-4 right-4 rounded-full p-2 text-muted transition hover:bg-neutral-soft hover:text-ink focus-visible:outline-2 focus-visible:outline-primary"
          onClick={onClose}
          type="button"
        >
          <X size={18} />
        </button>
        <div className="mb-5 grid size-12 place-items-center rounded-full bg-primary-soft text-primary">
          <LockKeyhole size={20} />
        </div>
        <p className="mb-2 text-[10px] font-semibold tracking-[0.18em] text-primary uppercase">FashionAI Community</p>
        <h2 className="font-serif text-2xl font-bold text-ink" id="guest-login-title">Lưu lại phong cách bạn yêu thích</h2>
        <p className="mt-3 text-sm leading-6 text-muted">Đăng nhập miễn phí để lưu outfit, xem chi tiết sản phẩm và nhận gợi ý dành riêng cho bạn.</p>
        <div className="mt-7 flex flex-col gap-3 sm:flex-row">
          <Link
            className="inline-flex flex-1 items-center justify-center gap-2 rounded-full bg-primary px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#501020] focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4"
            state={{ from: location }}
            to="/login"
          >
            Đăng nhập <ArrowRight size={15} />
          </Link>
          <Link
            className="inline-flex flex-1 items-center justify-center rounded-full border border-line px-5 py-3 text-sm font-medium text-ink transition hover:bg-cream focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4"
            to="/register"
          >
            Tạo tài khoản
          </Link>
        </div>
      </section>
    </div>
  );
}

function OutfitCard({ outfit, isSaved, onSave, onProduct, onOpen }) {
  return (
    <article className="group mb-5 break-inside-avoid overflow-hidden rounded-2xl border border-[#e9dfd8] bg-white shadow-[0_4px_18px_rgba(46,25,31,0.045)] transition duration-300 hover:-translate-y-1.5 hover:border-[#d7b5bf] hover:shadow-[0_20px_48px_rgba(100,23,43,0.14)]">
      <div className="relative overflow-hidden bg-[#f6f3ee]">
        <img
          alt={outfit.title}
          className="block h-auto max-h-[480px] w-full object-contain transition duration-700 group-hover:scale-[1.03]"
          loading="lazy"
          src={outfit.image}
        />
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#2a0913]/55 via-transparent to-transparent opacity-0 transition duration-300 group-hover:opacity-100" />
        <div className="absolute inset-x-0 top-0 flex items-start justify-between p-3">
          <span className="rounded-full bg-white/92 px-3 py-1.5 text-[10px] font-semibold text-ink shadow-sm backdrop-blur">
            #{outfit.style?.replaceAll(" ", "") || "FashionAI"}
          </span>
          {outfit.sponsored && (
            <span className="rounded-full border border-[#e7d2b8]/60 bg-[#64172b]/90 px-2.5 py-1.5 text-[9px] font-bold tracking-wider text-[#faf7f2] shadow-sm backdrop-blur">
              TÀI TRỢ
            </span>
          )}
        </div>
        <button
          aria-label={isSaved ? "Bỏ lưu outfit" : "Lưu outfit"}
          aria-pressed={isSaved}
          className={`absolute right-3 bottom-3 grid size-10 place-items-center rounded-full border border-white/80 shadow-md backdrop-blur transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 ${
            isSaved ? "bg-primary text-white" : "bg-white/92 text-ink hover:bg-white hover:text-primary"
          }`}
          onClick={() => onSave(outfit)}
          type="button"
        >
          <Heart size={17} fill={isSaved ? "currentColor" : "none"} />
        </button>
        <button
          type="button"
          onClick={() => (outfit.communityPost ? onOpen(outfit) : onProduct(outfit))}
          className="absolute bottom-3 left-3 inline-flex translate-y-2 items-center gap-1.5 rounded-full bg-[#faf7f2]/95 px-3.5 py-2 text-[11px] font-semibold text-[#64172b] opacity-0 shadow-md backdrop-blur transition duration-300 group-hover:translate-y-0 group-hover:opacity-100 hover:bg-white"
        >
          {outfit.communityPost ? "Xem bài phối" : "Xem nhanh"} <ArrowUpRight size={13} />
        </button>
      </div>
      <div className="p-4 sm:p-5">
        <div className="mb-3 flex items-center gap-2.5">
          <span aria-hidden="true" className="grid size-8 shrink-0 place-items-center rounded-full bg-[#f5e7ea] font-serif text-xs font-bold text-primary">
            {outfit.author?.charAt(0) || "F"}
          </span>
          <span className="min-w-0 flex-1 truncate text-xs font-semibold text-ink">{outfit.author || "FashionAI Studio"}</span>
          <span className="text-[10px] text-muted">#{outfit.style?.replaceAll(" ", "") || "Style"}</span>
        </div>
        <h3 className="line-clamp-2 font-serif text-lg leading-snug text-ink">
          {outfit.communityPost ? (
            <button
              className="text-left transition hover:text-primary focus-visible:outline-2 focus-visible:outline-primary"
              onClick={() => onOpen(outfit)}
              type="button"
            >
              {outfit.title}
            </button>
          ) : (
            outfit.title
          )}
        </h3>
        <div className="mt-4 flex items-center justify-between gap-3 border-t border-divider pt-3">
          <span className="inline-flex items-center gap-1.5 text-xs text-muted">
            <Heart size={13} className="text-primary/70" /> {Number(outfit.likes || 0).toLocaleString("vi-VN")}
          </span>
          <button
            className="inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold text-primary transition hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary"
            onClick={() => onProduct(outfit)}
            type="button"
          >
            Xem sản phẩm <ArrowUpRight size={13} />
          </button>
        </div>
      </div>
    </article>
  );
}

export default function Home() {
  const { session } = useAuth();
  const {
    posts: communityPosts,
    creators,
    status: communityStatus,
    error: communityError,
    isLive: communityIsLive = false,
    savedIds: communitySavedIds = [],
    toggleSave: toggleCommunitySave,
  } = useCommunity();
  const location = useLocation();
  const navigate = useNavigate();
  const realCatalogActive = isRealApi("CATALOG_API");
  const [style, setStyle] = useState(guestStyles[0]);
  const [occasion, setOccasion] = useState(guestOccasions[0]);
  const [selectedShapeId, setSelectedShapeId] = useState(bodyShapeGuides[0].id);
  const [sourceFilter, setSourceFilter] = useState("all");
  const [apiItems, setApiItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const savedStorageKey = `fashionai_saved_catalog_${session?.id || "guest"}`;
  const [savedIds, setSavedIds] = useState(() => {
    try {
      const raw = localStorage.getItem(`fashionai_saved_catalog_${session?.id || "guest"}`);
      return new Set(raw ? JSON.parse(raw) : []);
    } catch {
      return new Set();
    }
  });

  useEffect(() => {
    try {
      const raw = localStorage.getItem(savedStorageKey);
      // oxlint-disable-next-line react/set-state-in-effect
      setSavedIds(new Set(raw ? JSON.parse(raw) : []));
    } catch {
      // Ignore storage errors
    }
  }, [savedStorageKey]);

  const communityOutfits = useMemo(() => communityPosts
    .map((post) => {
      const product = post.products?.[0];
      const productUrl = product?.shopUrl || "";
      const isMarketplace = /shopee|lazada/i.test(`${productUrl} ${product?.shopName || ""}`);
      const creator = creators.find((person) => String(person.id) === String(post.authorId));
      return {
        id: String(post.id),
        communityPost: true,
        image: post.image,
        title: post.title || post.caption || "Cảm hứng phối đồ từ cộng đồng",
        author: creator?.name || "Thành viên cộng đồng",
        style: post.styles?.[0] || post.hashtags?.[0] || "FashionAI",
        occasion: post.occasion || "Phối đồ hằng ngày",
        likes: post.likeCount || 0,
        sponsored: Boolean(post.isSponsored || post.type === "sponsored"),
        campaignId: post.campaignId ?? null,
        productId: product?.id ?? null,
        boostRank: post.boostTier === "Premium" ? 3 : post.boostTier === "Pro" ? 2 : post.isSponsored ? 1 : 0,
        source: isMarketplace ? "marketplace" : "fashionai",
        product: product?.name || "",
        productUrl,
      };
    })
    .filter((post) => post.image)
    .sort((a, b) => (b.boostRank - a.boostRank) || (Number(b.likes) - Number(a.likes))), [communityPosts, creators]);

  const quizItems = useMemo(() => {
    const matching = guestOutfits.filter((outfit) => outfit.style === style && outfit.occasion === occasion);
    const byStyle = guestOutfits.filter((outfit) => outfit.style === style && !matching.includes(outfit));
    const byOccasion = guestOutfits.filter((outfit) => outfit.occasion === occasion && !matching.includes(outfit) && !byStyle.includes(outfit));
    return [...matching, ...byStyle, ...byOccasion, ...guestOutfits.filter((outfit) => !matching.includes(outfit) && !byStyle.includes(outfit) && !byOccasion.includes(outfit))].slice(0, 3);
  }, [occasion, style]);

  const items = useMemo(() => {
    let sourceItems;
    if (communityIsLive) {
      sourceItems = communityOutfits;
    } else if (realCatalogActive) {
      sourceItems = apiItems;
    } else {
      sourceItems = [...communityOutfits, ...guestOutfits]
        .filter((outfit, index, all) => all.findIndex((candidate) => candidate.id === outfit.id) === index)
        .slice(0, 8);
    }
    return sourceItems.filter((outfit) => sourceFilter === "all" || outfit.source === sourceFilter);
  }, [apiItems, communityIsLive, communityOutfits, realCatalogActive, sourceFilter]);

  const floatingHeroCards = useMemo(() => {
    const pool = [...communityOutfits, ...guestOutfits].filter((item) => item?.image);
    return pool.slice(0, 4);
  }, [communityOutfits]);

  const loadProducts = useCallback(async (filter = sourceFilter) => {
    if (!realCatalogActive) return;

    setLoading(true);
    setError("");
    const apiSource = sourceTabs.find((tab) => tab.id === filter)?.apiValue || "all";
    try {
      const data = await getRecommendationProducts({ page: 1, pageSize: 8, source: apiSource });
      const products = (data.products || []).map((product) => {
        const productSource = product.source === "sql_server" ? "fashionai" : "marketplace";
        return {
          id: String(product.product_id || product.id),
          image: product.image_url || guestOutfits[0].image,
          title: product.name || "Sản phẩm thời trang",
          author: product.merchant_name || product.brand || (productSource === "fashionai" ? "Linen Studio" : product.marketplace || "Shopee / Lazada"),
          style: product.style || product.attributes?.style || style,
          occasion,
          likes: product.like_count || 0,
          sponsored: Boolean(product.is_sponsored),
          source: productSource,
          communityPost: false,
          product: product.name,
          productUrl: product.product_url,
        };
      });
      setApiItems(products);
    } catch (failure) {
      setError(failure.response?.data?.detail || failure.message || "Không thể tải sản phẩm từ máy chủ.");
    } finally {
      setLoading(false);
    }
  }, [occasion, realCatalogActive, sourceFilter, style]);

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- Sync the remote catalog on filter changes.
    if (realCatalogActive) loadProducts(sourceFilter);
  }, [loadProducts, realCatalogActive, sourceFilter]);

  const requireGuestLogin = useCallback(() => {
    if (session) return false;
    setModalOpen(true);
    return true;
  }, [session]);

  const handleSave = (outfit) => {
    if (requireGuestLogin()) return;
    if (outfit.communityPost) {
      toggleCommunitySave(outfit.id);
      return;
    }
    setSavedIds((current) => {
      const next = new Set(current);
      if (next.has(outfit.id)) next.delete(outfit.id);
      else next.add(outfit.id);
      try {
        localStorage.setItem(savedStorageKey, JSON.stringify([...next]));
      } catch {
        // Ignore storage errors
      }
      return next;
    });
  };

  const handleProduct = (outfit) => {
    if (requireGuestLogin()) return;
    if (outfit.campaignId && outfit.productId) {
      trackCampaignClick(outfit.campaignId, outfit.productId).catch(() => {});
    }
    if (outfit.productUrl) window.open(outfit.productUrl, "_blank", "noopener,noreferrer");
    else navigate(`/community/${outfit.id}`);
  };

  const handleOpenPost = (outfit) => {
    if (requireGuestLogin()) return;
    navigate(`/community/${outfit.id}`);
  };

  const feedError = communityIsLive ? communityError : error;
  const feedLoading = loading || (communityIsLive && communityStatus === "loading");
  const isCommunitySaved = (outfit) => (outfit.communityPost
    ? communitySavedIds.includes(String(outfit.id))
    : savedIds.has(outfit.id));

  const selectedShape = bodyShapeGuides.find((shape) => shape.id === selectedShapeId) || bodyShapeGuides[0];

  return (
    <div className="overflow-x-clip bg-[#faf7f2] text-ink">
      {/* 1. DRAMATIC DEEP-BURGUNDY EDITORIAL HERO + FLOATING FROSTED-CREAM AI DOCK */}
      <section className="relative isolate overflow-hidden bg-[#3a0a16] pb-16 sm:pb-20">
        {/* Full-bleed luxury photography backdrop */}
        <div className="pointer-events-none absolute inset-0">
          <img
            src={heroEditorialImg}
            alt=""
            className="size-full object-cover object-[72%_center] sm:object-center"
          />
          <div className="absolute inset-0 bg-gradient-to-r from-[#2c0610]/92 via-[#4a0e1f]/65 to-[#3b0b17]/20" />
          <div className="absolute inset-0 bg-gradient-to-t from-[#faf7f2] via-[#3b0b17]/15 via-18% to-transparent" />
          {/* Subtle animated champagne light ribbon */}
          <svg
            aria-hidden="true"
            viewBox="0 0 1440 520"
            className="absolute inset-x-0 bottom-24 hidden w-full opacity-55 lg:block"
            preserveAspectRatio="none"
          >
            <defs>
              <linearGradient id="ribbonGold" x1="0%" y1="0%" x2="100%" y2="0%">
                <stop offset="0%" stopColor="#e7d2b8" stopOpacity="0" />
                <stop offset="32%" stopColor="#f5e6d3" stopOpacity="0.85" />
                <stop offset="68%" stopColor="#e7d2b8" stopOpacity="0.55" />
                <stop offset="100%" stopColor="#e7d2b8" stopOpacity="0" />
              </linearGradient>
            </defs>
            <path
              d="M-20 350 C 260 470, 480 280, 760 330 C 1020 375, 1180 250, 1460 150"
              fill="none"
              stroke="url(#ribbonGold)"
              strokeWidth="2.5"
            />
          </svg>
        </div>

        {/* Hero main content grid */}
        <div className="relative mx-auto max-w-[1440px] px-5 pt-12 pb-12 sm:px-8 sm:pt-16 lg:px-14 lg:pt-20 lg:pb-16">
          <div className="grid items-center gap-10 lg:grid-cols-[1.05fr_0.95fr]">
            {/* Left Editorial Headline Block */}
            <div className="animate-fashion-fade-up max-w-xl">
              <p className="inline-flex items-center gap-2 font-serif text-lg italic tracking-wide text-[#e7d2b8] sm:text-xl">
                <span>FashionAI</span>
                <span aria-hidden="true" className="text-sm not-italic">✦</span>
              </p>
              <h1 className="mt-3 font-serif text-4xl leading-[1.08] font-bold tracking-tight text-[#faf7f2] sm:text-5xl lg:text-[clamp(3.1rem,4.7vw,4.5rem)]">
                Khám phá phong cách{" "}
                <span className="inline-block text-[#f5e6d3]">của riêng bạn</span>{" "}
                <span aria-hidden="true" className="text-[#e7d2b8]">✦</span>
              </h1>
              <p className="mt-5 max-w-lg text-sm leading-7 text-[#f2e4e7]/90 sm:text-base sm:leading-7">
                AI phân tích vóc dáng chuẩn xác, gợi ý outfit hợp gu từ cộng đồng &amp; thương hiệu Việt, kèm mặc thử 2D/3D trực quan ngay lập tức.
              </p>
              <div className="mt-7 flex flex-wrap items-center gap-3.5">
                <Link
                  to="/ai-stylist"
                  className="btn-fashion-shimmer group inline-flex items-center justify-center gap-2.5 rounded-full bg-[#faf7f2] px-7 py-3.5 text-sm font-bold text-[#64172b] shadow-[0_14px_34px_rgba(24,4,10,0.38)] transition hover:-translate-y-0.5 hover:bg-white focus-visible:outline-2 focus-visible:outline-[#e7d2b8] focus-visible:outline-offset-4"
                >
                  Trải nghiệm ngay
                  <ArrowRight size={16} className="transition group-hover:translate-x-1" />
                </Link>
                <a
                  href="#community"
                  className="inline-flex items-center justify-center gap-2 rounded-full border border-[#e7d2b8]/45 bg-white/10 px-6 py-3.5 text-sm font-semibold text-[#faf7f2] backdrop-blur-md transition hover:border-[#e7d2b8] hover:bg-white/20 focus-visible:outline-2 focus-visible:outline-[#e7d2b8] focus-visible:outline-offset-4"
                >
                  Khám phá cộng đồng <ArrowDown size={15} />
                </a>
              </div>
              <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-[11px] font-medium text-[#e7d2b8]/90">
                <span className="inline-flex items-center gap-1.5"><span className="size-1.5 rounded-full bg-[#e7d2b8]" /> 5 dáng người chuẩn AI</span>
                <span className="inline-flex items-center gap-1.5"><span className="size-1.5 rounded-full bg-[#e7d2b8]" /> Mặc thử 2D Cloud &amp; 3D</span>
                <span className="inline-flex items-center gap-1.5"><span className="size-1.5 rounded-full bg-[#e7d2b8]" /> Lọc theo ngân sách thực</span>
              </div>
            </div>

            {/* Right Interactive Floating Outfit Cards (conveying live motion over the editorial studio photo) */}
            <div className="relative hidden min-h-[380px] lg:block">
              <span
                aria-hidden="true"
                className="pointer-events-none absolute -top-6 right-0 font-serif text-7xl font-bold tracking-[0.18em] text-[#faf7f2]/10 select-none"
              >
                FASHION
              </span>

              {/* Floating Card 1 - Left of model */}
              {floatingHeroCards[0] && (
                <button
                  type="button"
                  onClick={() => handleOpenPost(floatingHeroCards[0])}
                  style={{ "--float-rot": "-3deg" }}
                  className="animate-fashion-float absolute bottom-10 left-2 w-28 overflow-hidden rounded-xl border border-[#faf7f2]/65 bg-white/15 p-1 text-left shadow-[0_16px_40px_rgba(26,4,10,0.45)] backdrop-blur-md transition hover:scale-105"
                >
                  <div className="aspect-[3/4] overflow-hidden rounded-lg">
                    <img src={floatingHeroCards[0].image} alt={floatingHeroCards[0].title} className="size-full object-cover" />
                  </div>
                </button>
              )}

              {/* Floating Card 2 - Featured Right Card with Sponsored badge */}
              {floatingHeroCards[1] && (
                <button
                  type="button"
                  onClick={() => handleOpenPost(floatingHeroCards[1])}
                  style={{ "--float-rot": "3deg" }}
                  className="animate-fashion-float-delayed absolute top-14 right-24 w-36 overflow-hidden rounded-xl border border-[#e7d2b8]/75 bg-white/20 p-1.5 text-left shadow-[0_20px_50px_rgba(26,4,10,0.5)] backdrop-blur-md transition hover:scale-105"
                >
                  <div className="relative aspect-[3/4] overflow-hidden rounded-lg">
                    <img src={floatingHeroCards[1].image} alt={floatingHeroCards[1].title} className="size-full bg-[#f6f3ee] object-contain" />
                    <span className="absolute top-2 right-2 rounded-full bg-[#64172b]/90 px-2 py-0.5 text-[8px] font-bold tracking-wider text-[#faf7f2]">
                      TÀI TRỢ
                    </span>
                  </div>
                </button>
              )}

              {/* Floating Card 3 - Far right tilted card */}
              {floatingHeroCards[2] && (
                <button
                  type="button"
                  onClick={() => handleOpenPost(floatingHeroCards[2])}
                  style={{ "--float-rot": "7deg" }}
                  className="animate-fashion-float absolute top-28 right-0 w-28 overflow-hidden rounded-xl border border-[#faf7f2]/60 bg-white/15 p-1 text-left shadow-[0_16px_38px_rgba(26,4,10,0.45)] backdrop-blur-md transition hover:scale-105"
                >
                  <div className="aspect-[3/4] overflow-hidden rounded-lg">
                    <img src={floatingHeroCards[2].image} alt={floatingHeroCards[2].title} className="size-full object-cover" />
                  </div>
                </button>
              )}

              <p
                aria-hidden="true"
                className="pointer-events-none absolute right-4 bottom-2 -rotate-3 font-serif text-xl italic text-[#faf7f2]/85 drop-shadow"
              >
                Be your own stylist ♡
              </p>
            </div>
          </div>

          {/* FLOATING FROSTED-CREAM AI STYLIST DOCK */}
          <div className="relative mt-10 rounded-[28px] border border-[#e7d2b8]/65 bg-gradient-to-r from-[#faf7f2]/95 via-[#f7f0e9]/94 to-[#faf7f2]/95 p-5 shadow-[0_24px_65px_rgba(52,10,22,0.22)] backdrop-blur-xl sm:p-7 lg:mt-12">
            <div className="grid items-center gap-6 lg:grid-cols-[1.1fr_auto_1.55fr_0.9fr]">
              {/* Dock Left: AI Stylist CTA */}
              <div>
                <div className="flex items-center gap-2.5">
                  <span className="grid size-8 place-items-center rounded-full bg-[#64172b] text-xs text-[#faf7f2] shadow-sm">
                    ✦
                  </span>
                  <h2 className="font-serif text-2xl font-bold text-[#2b1018]">AI Stylist</h2>
                </div>
                <p className="mt-2 text-xs font-medium text-[#5c484e] sm:text-sm">
                  Đoán dáng – Gợi ý đồ – Mặc thử 2D &amp; 3D
                </p>
                <Link
                  to="/ai-stylist"
                  className="btn-fashion-shimmer mt-4 inline-flex items-center gap-2 rounded-full bg-[#64172b] px-5 py-2.5 text-xs font-bold text-[#faf7f2] shadow-[0_10px_22px_rgba(100,23,43,0.28)] transition hover:-translate-y-0.5 hover:bg-[#4e1020] focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
                >
                  Bắt đầu tư vấn <ArrowRight size={14} />
                </Link>
              </div>

              {/* Dock Center-Left: Animated Body-Scan Silhouette */}
              <div className="hidden justify-center sm:flex">
                <BodyScanSilhouette />
              </div>

              {/* Dock Center: 4 Real FashionAI Feature Buttons */}
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {[
                  { label: "Phân tích vóc dáng", icon: Scan, to: "/ai-stylist" },
                  { label: "Gợi ý outfit AI", icon: Shirt, to: "/ai-stylist" },
                  { label: "Mặc thử 2D & 3D", icon: Box, to: "/ai-stylist" },
                  { label: "Cộng đồng phối đồ", icon: Users, to: "/community" },
                ].map((feat) => {
                  const Icon = feat.icon;
                  return (
                    <Link
                      key={feat.label}
                      to={feat.to}
                      className="group flex flex-col items-center rounded-2xl p-2.5 text-center transition hover:-translate-y-1 hover:bg-white/80 focus-visible:outline-2 focus-visible:outline-primary"
                    >
                      <span className="grid size-12 place-items-center rounded-full border border-[#64172b]/25 bg-white text-[#64172b] shadow-sm transition group-hover:border-[#64172b] group-hover:bg-[#64172b] group-hover:text-[#faf7f2]">
                        <Icon size={20} strokeWidth={1.7} />
                      </span>
                      <span className="mt-2.5 text-[11px] leading-4 font-semibold text-[#2b1018] group-hover:text-[#64172b]">
                        {feat.label}
                      </span>
                    </Link>
                  );
                })}
              </div>

              {/* Dock Right: Angled Mini Lookbook Preview + Free Trial Badge */}
              <div className="relative hidden items-center justify-end lg:flex">
                <div className="relative flex items-center">
                  {floatingHeroCards[0] && (
                    <div className="-rotate-6 overflow-hidden rounded-xl border-2 border-white bg-white shadow-lg transition duration-300 hover:z-20 hover:rotate-0">
                      <img src={floatingHeroCards[0].image} alt="" className="h-28 w-20 object-cover" />
                    </div>
                  )}
                  {floatingHeroCards[3] && (
                    <div className="-ml-4 rotate-6 overflow-hidden rounded-xl border-2 border-white bg-white shadow-lg transition duration-300 hover:z-20 hover:rotate-0">
                      <img src={floatingHeroCards[3].image} alt="" className="h-28 w-20 object-cover" />
                    </div>
                  )}
                  <Link
                    to="/ai-stylist"
                    className="absolute -top-3 -right-2 rounded-full border border-[#e7d2b8] bg-[#faf7f2] px-3 py-1.5 text-[10px] font-bold text-[#64172b] shadow-md transition hover:scale-105 hover:bg-white"
                  >
                    Thử AI miễn phí ✦
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* 2. COMMUNITY & EXPLORE MASONRY FEED */}
      <section className="py-14 sm:py-18" id="community" aria-labelledby="community-title">
        <div className="mx-auto max-w-[1440px] px-5 sm:px-8 lg:px-14">
          <div className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
            <div>
              <p className="text-[10px] font-bold tracking-[0.22em] text-primary uppercase">Cộng đồng chọn lọc · 2026</p>
              <h2 className="mt-2 font-serif text-3xl font-bold text-ink sm:text-4xl" id="community-title">
                Khám phá nổi bật hôm nay
              </h2>
              <p className="mt-2 text-sm text-muted">
                Cảm hứng phối đồ thật từ cộng đồng và các sản phẩm tài trợ được tuyển chọn.
              </p>
            </div>
            <div
              aria-label="Lọc nguồn bài viết"
              className="inline-flex w-fit rounded-full border border-[#e5d9d2] bg-white p-1 shadow-xs"
              role="group"
            >
              {sourceTabs.map((tab) => (
                <button
                  aria-pressed={sourceFilter === tab.id}
                  className={`rounded-full px-4 py-2 text-xs font-semibold transition ${
                    sourceFilter === tab.id
                      ? "bg-[#64172b] text-[#faf7f2] shadow-sm"
                      : "text-muted hover:text-primary"
                  }`}
                  key={tab.id}
                  onClick={() => setSourceFilter(tab.id)}
                  type="button"
                >
                  {tab.label}
                </button>
              ))}
            </div>
          </div>

          {feedError && (
            <div className="mt-5 flex items-center justify-between rounded-xl border border-danger/20 bg-white px-4 py-3 text-xs text-danger" role="alert">
              <span>{feedError}</span>
              {!communityIsLive && (
                <button className="font-semibold underline" onClick={() => loadProducts(sourceFilter)} type="button">
                  Thử lại
                </button>
              )}
            </div>
          )}

          {feedLoading ? (
            <div aria-live="polite" className="py-20 text-center text-sm text-muted">
              Đang tải outfit nổi bật…
            </div>
          ) : items.length === 0 ? (
            <div className="mt-8 rounded-2xl border border-dashed border-line bg-white p-12 text-center text-sm text-muted">
              Chưa có outfit cho bộ lọc này. Hãy thử một nguồn khác.
            </div>
          ) : (
            <div className="mt-8 columns-1 gap-5 sm:columns-2 lg:columns-4">
              {items.map((outfit) => (
                <OutfitCard
                  key={outfit.id}
                  isSaved={isCommunitySaved(outfit)}
                  onOpen={handleOpenPost}
                  onProduct={handleProduct}
                  onSave={handleSave}
                  outfit={outfit}
                />
              ))}
            </div>
          )}

          <div className="mt-8 text-center">
            <Link
              className="inline-flex items-center gap-2 rounded-full border border-[#64172b]/25 bg-white px-6 py-3 text-xs font-bold text-[#64172b] shadow-xs transition hover:-translate-y-0.5 hover:border-[#64172b] hover:bg-[#64172b] hover:text-[#faf7f2] focus-visible:outline-2 focus-visible:outline-primary"
              to="/community"
            >
              Xem toàn bộ bảng tin cộng đồng <ArrowRight size={14} />
            </Link>
          </div>
        </div>
      </section>

      {/* 3. INTERACTIVE 5 BODY SHAPES + 10-SECOND STYLE STUDIO */}
      <section className="border-y border-[#ebe1db] bg-white py-16 sm:py-20" aria-labelledby="quiz-title">
        <div className="mx-auto max-w-[1440px] px-5 sm:px-8 lg:px-14">
          {/* Interactive 5 Body-Shape Explorer */}
          <div className="rounded-3xl border border-[#ebdfd8] bg-gradient-to-br from-[#faf7f2] via-white to-[#f6ecef] p-6 shadow-xs sm:p-9">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
              <div>
                <p className="inline-flex items-center gap-1.5 text-[10px] font-bold tracking-[0.2em] text-primary uppercase">
                  <Sparkles size={12} /> Cẩm nang 5 dáng người AI
                </p>
                <h2 className="mt-2 font-serif text-2xl font-bold text-ink sm:text-3xl">
                  Chọn dáng người để xem bí quyết phối đồ tôn dáng
                </h2>
              </div>
              <Link
                to="/ai-stylist"
                className="inline-flex w-fit items-center gap-1.5 text-xs font-bold text-primary hover:underline"
              >
                Chưa biết dáng mình? Để AI quét ảnh ngay <ArrowRight size={14} />
              </Link>
            </div>

            <div className="mt-6 flex flex-wrap gap-2.5">
              {bodyShapeGuides.map((shape) => (
                <button
                  key={shape.id}
                  type="button"
                  aria-pressed={selectedShapeId === shape.id}
                  onClick={() => setSelectedShapeId(shape.id)}
                  className={`rounded-full border px-4 py-2 text-xs font-semibold transition ${
                    selectedShapeId === shape.id
                      ? "border-[#64172b] bg-[#64172b] text-[#faf7f2] shadow-sm"
                      : "border-[#e5d9d2] bg-white text-ink hover:border-[#64172b]/45 hover:text-primary"
                  }`}
                >
                  {shape.name}
                </button>
              ))}
            </div>

            <div className="mt-6 grid items-center gap-6 rounded-2xl border border-[#eee2dc] bg-white p-5 sm:p-6 lg:grid-cols-[1.4fr_auto]">
              <div>
                <div className="flex flex-wrap items-center gap-2.5">
                  <h3 className="font-serif text-xl font-bold text-[#64172b]">{selectedShape.name}</h3>
                  <span className="rounded-full bg-[#f5ebed] px-3 py-1 text-[11px] font-semibold text-primary">
                    {selectedShape.ratio}
                  </span>
                </div>
                <p className="mt-2.5 text-sm leading-6 text-muted">{selectedShape.tip}</p>
                <div className="mt-3.5 flex flex-wrap gap-2">
                  {selectedShape.tags.map((tag) => (
                    <span key={tag} className="rounded-full border border-[#e7d7dd] bg-[#faf7f2] px-3 py-1 text-[11px] font-medium text-ink">
                      ✦ {tag}
                    </span>
                  ))}
                </div>
              </div>
              <Link
                to="/ai-stylist"
                className="btn-fashion-shimmer inline-flex items-center justify-center gap-2 rounded-full bg-[#64172b] px-5 py-3 text-xs font-bold text-[#faf7f2] transition hover:bg-[#4e1020]"
              >
                <Wand2 size={14} /> Gợi ý riêng cho dáng này
              </Link>
            </div>
          </div>

          {/* 10-second Style & Occasion Picker */}
          <div className="mt-14">
            <div className="mx-auto max-w-3xl text-center">
              <p className="text-[10px] font-bold tracking-[0.22em] text-primary uppercase">A little inspiration</p>
              <h2 className="mt-2.5 font-serif text-3xl font-bold text-ink sm:text-4xl" id="quiz-title">
                Trải nghiệm gợi ý nhanh trong 10 giây
              </h2>
              <p className="mt-2.5 text-sm leading-6 text-muted">
                Chọn phong cách và dịp sử dụng để xem nhanh những bản phối tương ứng.
              </p>
            </div>
            <div className="mt-8 grid gap-6 rounded-2xl border border-[#eae0da] bg-[#faf7f2] p-5 sm:p-7 lg:grid-cols-[1fr_1fr_auto] lg:items-end">
              <fieldset>
                <legend className="mb-3 text-xs font-bold text-ink">Phong cách bạn yêu thích</legend>
                <div className="flex flex-wrap gap-2">
                  {guestStyles.map((value) => (
                    <button
                      aria-pressed={style === value}
                      className={`rounded-full border px-3.5 py-2 text-xs font-medium transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 ${
                        style === value
                          ? "border-primary bg-primary text-white shadow-xs"
                          : "border-line bg-white text-muted hover:border-primary/40 hover:text-primary"
                      }`}
                      key={value}
                      onClick={() => setStyle(value)}
                      type="button"
                    >
                      {value}
                    </button>
                  ))}
                </div>
              </fieldset>
              <fieldset>
                <legend className="mb-3 text-xs font-bold text-ink">Bạn muốn mặc đẹp khi</legend>
                <div className="flex flex-wrap gap-2">
                  {guestOccasions.map((value) => (
                    <button
                      aria-pressed={occasion === value}
                      className={`rounded-full border px-3.5 py-2 text-xs font-medium transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 ${
                        occasion === value
                          ? "border-primary bg-primary text-white shadow-xs"
                          : "border-line bg-white text-muted hover:border-primary/40 hover:text-primary"
                      }`}
                      key={value}
                      onClick={() => setOccasion(value)}
                      type="button"
                    >
                      {value}
                    </button>
                  ))}
                </div>
              </fieldset>
              <span className="inline-flex items-center gap-2 text-[11px] font-semibold text-success">
                <Check size={14} /> Gợi ý cập nhật tức thì
              </span>
            </div>
            <div className="mt-6 grid gap-4 sm:grid-cols-3">
              {quizItems.map((outfit, index) => (
                <article
                  className="group flex items-center gap-4 rounded-2xl border border-[#eae0da] bg-white p-3.5 transition duration-300 hover:-translate-y-1 hover:border-[#d7b5bf] hover:shadow-[0_14px_34px_rgba(100,23,43,0.1)]"
                  key={`quiz-${outfit.id}`}
                >
                  <img
                    alt=""
                    className="size-20 shrink-0 rounded-xl object-cover transition duration-500 group-hover:scale-105"
                    src={outfit.image}
                  />
                  <div className="min-w-0 flex-1">
                    <p className="text-[9px] font-bold tracking-wider text-primary uppercase">Outfit 0{index + 1}</p>
                    <h3 className="mt-1 line-clamp-2 font-serif text-sm font-bold text-ink">{outfit.title}</h3>
                    <p className="mt-1 text-[10px] text-muted">{outfit.style} · {outfit.occasion}</p>
                  </div>
                  <button
                    aria-label={`Xem chi tiết ${outfit.title}`}
                    className="grid size-9 shrink-0 place-items-center rounded-full bg-[#faf7f2] text-primary transition group-hover:bg-primary group-hover:text-white focus-visible:outline-2 focus-visible:outline-primary"
                    onClick={() => requireGuestLogin() || navigate(`/community/${outfit.id}`)}
                    type="button"
                  >
                    <ArrowUpRight size={15} />
                  </button>
                </article>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* 4. 2D/3D TRY-ON SPOTLIGHT & 3-STEP EDITORIAL WORKFLOW */}
      <section className="mx-auto max-w-[1440px] px-5 py-16 sm:px-8 sm:py-20 lg:px-14" aria-labelledby="how-title">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-[10px] font-bold tracking-[0.22em] text-primary uppercase">Virtual Fitting &amp; AI Workflow</p>
          <h2 className="mt-3 font-serif text-3xl font-bold text-ink sm:text-4xl" id="how-title">
            Từ ảnh chụp đến Outfit hoàn hảo
          </h2>
          <p className="mt-3 text-sm leading-6 text-muted">
            Trọn vẹn trong 3 bước đơn giản — kèm công nghệ Mặc thử 2D Cloud &amp; Mô hình 3D xoay 360°.
          </p>
        </div>

        <div className="mt-10 grid gap-5 md:grid-cols-3">
          {howItWorks.map((step) => (
            <article
              className="group relative overflow-hidden rounded-2xl border border-[#eae0da] bg-white p-6 transition duration-300 hover:-translate-y-1.5 hover:border-[#d7b5bf] hover:shadow-[0_18px_42px_rgba(100,23,43,0.1)] sm:p-8"
              key={step.number}
            >
              <span className="font-serif text-4xl font-bold text-[#dfc8ce] transition group-hover:text-primary">
                {step.number}
              </span>
              <div className="my-5 h-px w-12 bg-[#d8c0c7] transition-all duration-300 group-hover:w-24 group-hover:bg-primary" />
              <h3 className="font-serif text-xl font-bold text-ink">{step.title}</h3>
              <p className="mt-3 text-sm leading-6 text-muted">{step.description}</p>
            </article>
          ))}
        </div>

        {/* Highlight strip for 2D Cloud & 3D Try-On */}
        <div className="mt-6 grid gap-4 md:grid-cols-2">
          <div className="flex items-start gap-4 rounded-2xl border border-[#e7d7dd] bg-white p-6 shadow-xs">
            <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-[#f5ebed] text-primary">
              <Layers size={22} />
            </span>
            <div>
              <h3 className="font-serif text-lg font-bold text-ink">Mặc thử 2D Cloud trực tiếp lên ảnh thật</h3>
              <p className="mt-1.5 text-xs leading-5 text-muted">
                Ghép trực tiếp áo, váy hoặc nguyên bộ trang phục gợi ý lên chính ảnh dáng của bạn chỉ trong vài giây trước khi quyết định mua.
              </p>
            </div>
          </div>
          <div className="flex items-start gap-4 rounded-2xl border border-[#e7d7dd] bg-white p-6 shadow-xs">
            <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-[#f5ebed] text-primary">
              <Box size={22} />
            </span>
            <div>
              <h3 className="font-serif text-lg font-bold text-ink">Xem dáng 3D xoay 360° chuẩn tỷ lệ</h3>
              <p className="mt-1.5 text-xs leading-5 text-muted">
                Mô phỏng 5 dáng cơ thể 3D trực tiếp trên trình duyệt, tùy biến tay áo, độ ôm váy và họa tiết trang phục mượt mà.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 5. LUXURY DEEP-BURGUNDY MERCHANT CALLOUT BANNER */}
      <section className="px-5 pb-16 sm:px-8 sm:pb-20 lg:px-14">
        <div className="relative mx-auto flex max-w-[1440px] flex-col gap-7 overflow-hidden rounded-3xl bg-gradient-to-r from-[#3f0b19] via-[#64172b] to-[#4a0f20] px-6 py-10 text-[#faf7f2] shadow-[0_24px_55px_rgba(59,11,23,0.24)] sm:px-10 sm:py-12 lg:flex-row lg:items-center lg:justify-between lg:px-14">
          <div aria-hidden="true" className="pointer-events-none absolute -top-24 -right-12 size-80 rounded-full bg-[#e7d2b8]/12 blur-2xl" />
          <div aria-hidden="true" className="pointer-events-none absolute -right-10 -bottom-36 size-96 rounded-full border border-[#e7d2b8]/20" />
          <div className="relative max-w-2xl">
            <p className="text-[10px] font-bold tracking-[0.2em] text-[#e7d2b8] uppercase">For independent labels · Sponsored Studio</p>
            <h2 className="mt-3 font-serif text-2xl leading-snug font-bold text-[#faf7f2] sm:text-3xl">
              Bạn là thương hiệu thời trang?
            </h2>
            <p className="mt-3 text-sm leading-6 text-[#f2e4e7]/85">
              Mở Studio Nhà bán hàng để tiếp cận đúng khách hàng mục tiêu qua AI Stylist &amp; chạy chiến dịch tài trợ chỉ từ 10.000 ₫/ngày, kích hoạt tự động qua VietQR.
            </p>
          </div>
          <Link
            className="btn-fashion-shimmer relative inline-flex shrink-0 items-center justify-center gap-2 rounded-full bg-[#faf7f2] px-6 py-3.5 text-sm font-bold text-[#64172b] shadow-lg transition hover:-translate-y-0.5 hover:bg-white focus-visible:outline-2 focus-visible:outline-[#e7d2b8] focus-visible:outline-offset-4"
            to={session ? "/merchant" : "/login"}
          >
            Mở Studio Nhà bán hàng <ArrowRight size={15} />
          </Link>
        </div>
      </section>

      {modalOpen && <GuestLoginModal location={location} onClose={() => setModalOpen(false)} />}
    </div>
  );
}
