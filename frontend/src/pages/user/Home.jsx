import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  ArrowDown,
  ArrowRight,
  ArrowUpRight,
  Check,
  Heart,
  LockKeyhole,
  Sparkles,
  X,
} from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import { useCommunity } from "../../contexts/CommunityContext";
import { getRecommendationProducts } from "../../services/catalogService";
import { isRealApi } from "../../config/features";
import { guestOccasions, guestOutfits, guestStyles, howItWorks } from "../../mocks/guestLanding";

const sourceTabs = [
  { id: "all", label: "Tất cả", apiValue: "all" },
  { id: "fashionai", label: "Kho FashionAI", apiValue: "sql_server" },
  { id: "marketplace", label: "Shopee / Lazada", apiValue: "external" },
];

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
      className="fixed inset-0 z-50 grid place-items-center bg-ink/40 px-4 py-8 backdrop-blur-sm"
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
            className="inline-flex flex-1 items-center justify-center gap-2 rounded-md bg-primary px-5 py-3 text-sm font-semibold text-white transition hover:bg-primary/90 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4"
            state={{ from: location }}
            to="/login"
          >
            Đăng nhập <ArrowRight size={15} />
          </Link>
          <Link className="inline-flex flex-1 items-center justify-center rounded-md border border-line px-5 py-3 text-sm font-medium text-ink transition hover:bg-cream focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4" to="/register">
            Tạo tài khoản
          </Link>
        </div>
      </section>
    </div>
  );
}

function OutfitCard({ outfit, isSaved, onSave, onProduct, onOpen }) {
  return (
    <article className="group mb-5 break-inside-avoid overflow-hidden rounded-xl border border-line bg-white shadow-[0_2px_12px_rgba(46,25,31,0.035)] transition duration-300 hover:-translate-y-0.5 hover:shadow-[0_14px_40px_rgba(46,25,31,0.10)]">
      <div className="relative aspect-[4/5] overflow-hidden bg-neutral-soft">
        <img
          alt={outfit.title}
          className="size-full object-cover transition duration-700 group-hover:scale-[1.035]"
          loading="lazy"
          src={outfit.image}
        />
        <div className="absolute inset-x-0 top-0 flex items-start justify-between p-3">
          <span className="rounded-full bg-white/90 px-3 py-1.5 text-[10px] font-medium text-ink shadow-sm backdrop-blur">
            #{outfit.style?.replaceAll(" ", "") || "FashionAI"}
          </span>
          {outfit.sponsored && <span className="rounded-full border border-white/50 bg-ink/55 px-2.5 py-1.5 text-[9px] font-semibold tracking-wide text-white backdrop-blur">TÀI TRỢ</span>}
        </div>
        <button
          aria-label={isSaved ? "Bỏ lưu outfit" : "Lưu outfit"}
          aria-pressed={isSaved}
          className={`absolute right-3 bottom-3 grid size-10 place-items-center rounded-full border border-white/70 shadow-sm backdrop-blur transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 ${isSaved ? "bg-primary text-white" : "bg-white/90 text-ink hover:bg-white hover:text-primary"}`}
          onClick={() => onSave(outfit)}
          type="button"
        >
          <Heart size={17} fill={isSaved ? "currentColor" : "none"} />
        </button>
      </div>
      <div className="p-4 sm:p-5">
        <div className="mb-3 flex items-center gap-2.5">
          <span aria-hidden="true" className="grid size-8 shrink-0 place-items-center rounded-full bg-[#f2e8e5] font-serif text-xs font-bold text-primary">{outfit.author?.charAt(0) || "F"}</span>
          <span className="min-w-0 flex-1 truncate text-xs font-semibold text-ink">{outfit.author || "FashionAI Studio"}</span>
          <span className="text-[10px] text-muted">#{outfit.style?.replaceAll(" ", "") || "Style"}</span>
        </div>
        <h3 className="line-clamp-2 font-serif text-lg leading-snug text-ink">
          {outfit.communityPost ? (
            <button className="text-left transition hover:text-primary focus-visible:outline-2 focus-visible:outline-primary" onClick={() => onOpen(outfit)} type="button">{outfit.title}</button>
          ) : outfit.title}
        </h3>
        <div className="mt-4 flex items-center justify-between gap-3 border-t border-divider pt-3">
          <span className="inline-flex items-center gap-1.5 text-xs text-muted"><Heart size={13} /> {Number(outfit.likes || 0).toLocaleString("vi-VN")}</span>
          <button className="inline-flex items-center gap-1.5 rounded-md px-2.5 py-2 text-xs font-semibold text-primary transition hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary" onClick={() => onProduct(outfit)} type="button">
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
  const [sourceFilter, setSourceFilter] = useState("all");
  const [apiItems, setApiItems] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [savedIds, setSavedIds] = useState(() => new Set());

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
        source: isMarketplace ? "marketplace" : "fashionai",
        product: product?.name || "",
        productUrl,
      };
    })
    .filter((post) => post.image)
    .sort((a, b) => Number(b.likes) - Number(a.likes)), [communityPosts, creators]);

  const quizItems = useMemo(() => {
    const matching = guestOutfits.filter((outfit) => outfit.style === style && outfit.occasion === occasion);
    const byStyle = guestOutfits.filter((outfit) => outfit.style === style && !matching.includes(outfit));
    const byOccasion = guestOutfits.filter((outfit) => outfit.occasion === occasion && !matching.includes(outfit) && !byStyle.includes(outfit));
    return [...matching, ...byStyle, ...byOccasion, ...guestOutfits.filter((outfit) => !matching.includes(outfit) && !byStyle.includes(outfit) && !byOccasion.includes(outfit))].slice(0, 3);
  }, [occasion, style]);

  const items = useMemo(() => {
    let sourceItems;
    if (communityIsLive) {
      // A live community feed is authoritative; do not mix demo content into API results.
      sourceItems = communityOutfits;
    } else if (realCatalogActive) {
      sourceItems = apiItems;
    } else {
      // Keep the eight-card guest preview while also surfacing locally shared community posts.
      sourceItems = [...communityOutfits, ...guestOutfits]
        .filter((outfit, index, all) => all.findIndex((candidate) => candidate.id === outfit.id) === index)
        .slice(0, 8);
    }
    return sourceItems.filter((outfit) => sourceFilter === "all" || outfit.source === sourceFilter);
  }, [apiItems, communityIsLive, communityOutfits, realCatalogActive, sourceFilter]);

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
      return next;
    });
  };

  const handleProduct = (outfit) => {
    if (requireGuestLogin()) return;
    if (outfit.productUrl) window.open(outfit.productUrl, "_blank", "noopener,noreferrer");
    else navigate(`/community/${outfit.id}`);
  };

  const handleOpenPost = (outfit) => {
    if (requireGuestLogin()) return;
    navigate(`/community/${outfit.id}`);
  };

  const feedError = communityIsLive ? communityError : error;
  const feedLoading = loading || (communityIsLive && communityStatus === "loading");
  const isCommunitySaved = (outfit) => outfit.communityPost
    ? communitySavedIds.includes(String(outfit.id))
    : savedIds.has(outfit.id);

  return (
    <div className="overflow-hidden bg-white text-ink">
      {/* 1. Split hero */}
      <section className="relative isolate bg-[#fbf8f7]">
        <div className="pointer-events-none absolute -top-32 -right-28 size-[34rem] rounded-full bg-[#f5e5e9]/70 blur-3xl" />
        <div className="relative mx-auto grid max-w-[1440px] items-center gap-12 px-5 py-14 sm:px-8 sm:py-20 lg:grid-cols-[1fr_0.9fr] lg:gap-20 lg:px-14 lg:py-24">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-2 rounded-full border border-[#ead8dc] bg-white/80 px-4 py-2 text-[10px] font-semibold tracking-[0.15em] text-primary uppercase shadow-sm">
              <Sparkles size={13} /> Phong cách cá nhân hóa cùng AI
            </span>
            <h1 className="mt-7 font-serif text-4xl leading-[1.12] tracking-tight text-ink sm:text-5xl lg:text-[clamp(3.25rem,5vw,5rem)]">
              Định hình phong cách riêng với Trợ lý <span className="text-primary">AI Stylist</span> cá nhân
            </h1>
            <p className="mt-6 max-w-xl text-sm leading-7 text-muted sm:text-base sm:leading-8">
              Kết hợp công nghệ Computer Vision và cộng đồng phối đồ sáng tạo. Tìm ngay outfit hoàn hảo dựa trên vóc dáng, dịp sử dụng và ngân sách của bạn.
            </p>
            <div className="mt-8 flex flex-col gap-3 sm:flex-row">
              <Link className="inline-flex items-center justify-center gap-2 rounded-md bg-primary px-6 py-3.5 text-sm font-semibold text-white shadow-[0_10px_25px_rgba(104,24,44,0.16)] transition hover:-translate-y-0.5 hover:bg-primary/90 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4" to="/ai-stylist">
                Thử phối đồ cùng AI ngay <ArrowRight size={16} />
              </Link>
              <a className="inline-flex items-center justify-center gap-2 rounded-md border border-line bg-white px-6 py-3.5 text-sm font-semibold text-ink transition hover:border-primary/30 hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4" href="#community">
                Khám phá cộng đồng <ArrowDown size={15} />
              </a>
            </div>
            <div className="mt-9 flex items-center gap-4 text-xs text-muted">
              <div className="flex -space-x-2" aria-hidden="true">
                {guestOutfits.slice(0, 3).map((outfit) => <img key={outfit.id} alt="" className="size-8 rounded-full border-2 border-[#fbf8f7] object-cover" src={outfit.image} />)}
              </div>
              <p><strong className="text-ink">Cộng đồng sáng tạo</strong><br />Cảm hứng phối đồ mỗi ngày</p>
            </div>
          </div>

          <div className="relative mx-auto w-full max-w-[470px] lg:mr-4">
            <div className="absolute -inset-4 rounded-[2rem] bg-gradient-to-br from-[#f2e4e7] via-white to-[#eee5dc] blur-sm" />
            <div className="relative overflow-hidden rounded-2xl border border-white bg-white p-2 shadow-[0_24px_75px_rgba(40,22,27,0.16)]">
              <div className="relative aspect-[4/5] overflow-hidden rounded-xl bg-neutral-soft">
                <img alt="Bản phối blazer linen phong cách tối giản" className="size-full object-cover object-center" src={guestOutfits[0].image} />
                <div className="absolute inset-0 bg-gradient-to-t from-[#201317]/70 via-transparent to-[#201317]/10" />
                <div className="absolute top-4 left-4 inline-flex items-center gap-2 rounded-full border border-white/40 bg-white/90 px-3 py-2 text-[10px] font-semibold text-ink backdrop-blur">
                  <span className="size-2 animate-pulse rounded-full bg-primary" /> AI đang phân tích outfit
                </div>
                <div className="absolute top-[37%] left-[25%] rounded-lg border border-white/80 bg-white/90 px-2.5 py-2 text-[9px] font-semibold text-ink shadow-lg backdrop-blur">
                  <span className="mb-1 block text-[8px] font-normal text-muted">Áo khoác</span>Blazer Linen Sand
                </div>
                <div className="absolute top-[62%] right-[6%] rounded-lg border border-white/80 bg-white/90 px-2.5 py-2 text-[9px] font-semibold text-ink shadow-lg backdrop-blur">
                  <span className="mb-1 block text-[8px] font-normal text-muted">Quần</span>Tailored Straight
                </div>
                <span aria-hidden="true" className="absolute top-[42%] left-[20%] size-3 rounded-full border-2 border-white bg-primary shadow-[0_0_0_5px_#68182c40]" />
                <span aria-hidden="true" className="absolute top-[68%] right-[31%] size-3 rounded-full border-2 border-white bg-primary shadow-[0_0_0_5px_#68182c40]" />
                <div className="absolute inset-x-4 bottom-4 rounded-xl border border-white/50 bg-white/95 p-4 shadow-xl backdrop-blur-md sm:inset-x-5 sm:bottom-5 sm:p-5">
                  <div className="flex items-center justify-between gap-3">
                    <div><p className="text-[9px] font-semibold tracking-[0.15em] text-primary uppercase">Gợi ý từ AI Stylist</p><p className="mt-1 font-serif text-lg font-bold text-ink">Soft tailoring</p></div>
                    <div className="grid size-14 shrink-0 place-items-center rounded-full border-[3px] border-[#ead8dc] bg-primary-soft text-center"><span className="text-sm font-bold text-primary">96%</span></div>
                  </div>
                  <p className="mt-2 text-[10px] leading-5 text-muted">Gam màu trung tính hài hòa với phong cách tối giản của bạn. Phù hợp cho ngày làm việc cần sự chỉn chu.</p>
                  <p className="mt-2 text-[9px] font-medium text-[#94776b]">Gemini AI · Match score</p>
                </div>
              </div>
            </div>
            <div className="absolute -right-2 -bottom-4 rounded-xl border border-line bg-white px-4 py-3 shadow-lg sm:-right-8 sm:bottom-10">
              <p className="text-[9px] text-muted">Dành cho phong cách</p><p className="mt-1 text-xs font-semibold text-ink">Minimalist · Đi làm</p>
            </div>
          </div>
        </div>
      </section>

      {/* 2. Quick style quiz */}
      <section className="mx-auto max-w-[1440px] px-5 py-16 sm:px-8 sm:py-20 lg:px-14" aria-labelledby="quiz-title">
        <div className="mx-auto max-w-3xl text-center">
          <p className="text-[10px] font-semibold tracking-[0.2em] text-primary uppercase">A little inspiration</p>
          <h2 className="mt-3 font-serif text-3xl text-ink sm:text-4xl" id="quiz-title">Trải nghiệm gợi ý nhanh trong 10 giây</h2>
          <p className="mt-3 text-sm leading-6 text-muted">Chọn phong cách và dịp sử dụng để khám phá những bản phối dành cho bạn.</p>
        </div>
        <div className="mt-9 grid gap-6 rounded-2xl border border-line bg-[#fbf8f7] p-5 sm:p-7 lg:grid-cols-[1fr_1fr_auto] lg:items-end">
          <fieldset>
            <legend className="mb-3 text-xs font-semibold text-ink">Phong cách bạn yêu thích</legend>
            <div className="flex flex-wrap gap-2">
              {guestStyles.map((value) => <button aria-pressed={style === value} className={`rounded-full border px-3 py-2 text-xs transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 ${style === value ? "border-primary bg-primary text-white" : "border-line bg-white text-muted hover:border-primary/40 hover:text-primary"}`} key={value} onClick={() => setStyle(value)} type="button">{value}</button>)}
            </div>
          </fieldset>
          <fieldset>
            <legend className="mb-3 text-xs font-semibold text-ink">Bạn muốn mặc đẹp khi</legend>
            <div className="flex flex-wrap gap-2">
              {guestOccasions.map((value) => <button aria-pressed={occasion === value} className={`rounded-full border px-3 py-2 text-xs transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 ${occasion === value ? "border-primary bg-primary text-white" : "border-line bg-white text-muted hover:border-primary/40 hover:text-primary"}`} key={value} onClick={() => setOccasion(value)} type="button">{value}</button>)}
            </div>
          </fieldset>
          <span className="inline-flex items-center gap-2 text-[10px] font-medium text-success"><Check size={14} /> Gợi ý cập nhật tức thì</span>
        </div>
        <div className="mt-6 grid gap-4 sm:grid-cols-3">
          {quizItems.map((outfit, index) => (
            <article className="flex items-center gap-4 rounded-xl border border-line bg-white p-3 transition hover:border-[#d9bdc4] hover:shadow-md" key={`quiz-${outfit.id}`}>
              <img alt="" className="size-20 shrink-0 rounded-lg object-cover" src={outfit.image} />
              <div className="min-w-0 flex-1"><p className="text-[9px] font-semibold tracking-wide text-primary uppercase">Outfit 0{index + 1}</p><h3 className="mt-1 line-clamp-2 font-serif text-sm font-semibold text-ink">{outfit.title}</h3><p className="mt-1 text-[10px] text-muted">{outfit.style} · {outfit.occasion}</p></div>
              <button aria-label={`Xem chi tiết ${outfit.title}`} className="grid size-8 shrink-0 place-items-center rounded-full text-primary transition hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary" onClick={() => requireGuestLogin() || navigate(`/community/${outfit.id}`)} type="button"><ArrowUpRight size={15} /></button>
            </article>
          ))}
        </div>
        <div className="mt-6 text-center">
          <Link className="inline-flex items-center gap-2 text-sm font-semibold text-primary underline decoration-[#d9bdc4] underline-offset-4 transition hover:decoration-primary focus-visible:outline-2 focus-visible:outline-primary" to={session ? "/ai-stylist" : "/login"}>
            Mở khóa toàn bộ gợi ý <ArrowRight size={15} />
          </Link>
        </div>
      </section>

      {/* 3. Community preview */}
      <section className="bg-[#f8f7f6] py-16 sm:py-20" id="community" aria-labelledby="community-title">
        <div className="mx-auto max-w-[1440px] px-5 sm:px-8 lg:px-14">
          <div className="flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
            <div><p className="text-[10px] font-semibold tracking-[0.2em] text-primary uppercase">Community edit · 2026</p><h2 className="mt-2 font-serif text-3xl text-ink sm:text-4xl" id="community-title">Outfit Nổi Bật Hôm Nay</h2><p className="mt-2 text-sm text-muted">Cảm hứng thật từ cộng đồng và những local brand bạn sẽ yêu thích.</p></div>
            <div aria-label="Lọc nguồn bài viết" className="inline-flex w-fit rounded-lg border border-line bg-white p-1" role="group">
              {sourceTabs.map((tab) => <button aria-pressed={sourceFilter === tab.id} className={`rounded-md px-3 py-2 text-[10px] font-medium transition sm:text-xs ${sourceFilter === tab.id ? "bg-primary-soft text-primary" : "text-muted hover:text-ink"}`} key={tab.id} onClick={() => setSourceFilter(tab.id)} type="button">{tab.label}</button>)}
            </div>
          </div>
          {feedError && <div className="mt-5 flex items-center justify-between rounded-lg border border-danger/20 bg-white px-4 py-3 text-xs text-danger" role="alert"><span>{feedError}</span>{!communityIsLive && <button className="font-semibold underline" onClick={() => loadProducts(sourceFilter)} type="button">Thử lại</button>}</div>}
          {feedLoading ? <div aria-live="polite" className="py-20 text-center text-sm text-muted">Đang tải outfit nổi bật…</div> : items.length === 0 ? <div className="mt-8 rounded-xl border border-dashed border-line bg-white p-12 text-center text-sm text-muted">Chưa có outfit cho bộ lọc này. Hãy thử một nguồn khác.</div> : (
            <div className="mt-8 columns-1 gap-5 sm:columns-2 lg:columns-4">
              {items.map((outfit) => <OutfitCard key={outfit.id} isSaved={isCommunitySaved(outfit)} onOpen={handleOpenPost} onProduct={handleProduct} onSave={handleSave} outfit={outfit} />)}
            </div>
          )}
          <div className="mt-5 text-center"><Link className="inline-flex items-center gap-2 rounded-md border border-line bg-white px-5 py-3 text-xs font-semibold text-ink transition hover:border-primary hover:text-primary focus-visible:outline-2 focus-visible:outline-primary" to="/community">Xem bảng tin cộng đồng <ArrowRight size={14} /></Link></div>
        </div>
      </section>

      {/* 4. How it works */}
      <section className="mx-auto max-w-[1440px] px-5 py-16 sm:px-8 sm:py-20 lg:px-14" aria-labelledby="how-title">
        <div className="mx-auto max-w-2xl text-center"><p className="text-[10px] font-semibold tracking-[0.2em] text-primary uppercase">A better way to get dressed</p><h2 className="mt-3 font-serif text-3xl text-ink sm:text-4xl" id="how-title">Phong cách đẹp bắt đầu từ bạn</h2><p className="mt-3 text-sm leading-6 text-muted">Từ hồ sơ cá nhân đến outfit phù hợp — đơn giản trong ba bước.</p></div>
        <div className="mt-10 grid gap-4 md:grid-cols-3">
          {howItWorks.map((step) => <article className="group rounded-xl border border-line bg-white p-6 transition hover:-translate-y-1 hover:border-[#dfc8ce] hover:shadow-[0_15px_40px_rgba(46,25,31,0.08)] sm:p-8" key={step.number}><span className="font-serif text-4xl text-[#dbc5cb] transition group-hover:text-primary">{step.number}</span><div className="my-5 h-px w-12 bg-[#d8c0c7] transition group-hover:w-20 group-hover:bg-primary" /><h3 className="font-serif text-xl font-semibold text-ink">{step.title}</h3><p className="mt-3 text-sm leading-6 text-muted">{step.description}</p></article>)}
        </div>
      </section>

      {/* 5. Merchant callout; shared footer remains in UserLayout */}
      <section className="px-5 pb-16 sm:px-8 sm:pb-20 lg:px-14">
        <div className="relative mx-auto flex max-w-[1440px] flex-col gap-7 overflow-hidden rounded-2xl bg-[#f5ebed] px-6 py-9 sm:px-10 sm:py-12 lg:flex-row lg:items-center lg:justify-between lg:px-14">
          <div aria-hidden="true" className="pointer-events-none absolute -right-10 -bottom-36 size-96 rounded-full border border-primary/10" />
          <div className="relative max-w-2xl"><p className="text-[10px] font-semibold tracking-[0.18em] text-primary uppercase">For independent labels</p><h2 className="mt-3 font-serif text-2xl leading-snug text-ink sm:text-3xl">Bạn là thương hiệu thời trang?</h2><p className="mt-3 text-sm leading-6 text-muted">Mở Studio Nhà bán hàng để tiếp cận đúng khách hàng mục tiêu thông qua AI.</p></div>
          <Link className="relative inline-flex shrink-0 items-center justify-center gap-2 rounded-md bg-primary px-5 py-3 text-sm font-semibold text-white transition hover:-translate-y-0.5 hover:bg-primary/90 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4" to={session ? "/merchant" : "/login"}>Tìm hiểu Studio Nhà bán hàng <ArrowRight size={15} /></Link>
        </div>
      </section>

      {modalOpen && <GuestLoginModal location={location} onClose={() => setModalOpen(false)} />}
    </div>
  );
}
