import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  ArrowDown,
  ArrowRight,
  Box,
  Scan,
  Shirt,
  Users,
} from "lucide-react";
import { useAuth } from "../../hooks/useAuth";
import { useCommunity } from "../../contexts/CommunityContext";
import { getRecommendationProducts } from "../../services/catalogService";
import { trackCampaignClick, trackCampaignImpression } from "../../services/campaignService";
import { isRealApi } from "../../config/features";
import { guestOccasions, guestOutfits, guestStyles } from "../../mocks/guestLanding";
import heroEditorialImg from "../../assets/images/home-hero-editorial.jpg";
import { readJsonStorage, writeJsonStorage } from "../../utils/storage";
import {
  BodyScanSilhouette,
  GuestLoginModal,
  OutfitCard,
} from "../../components/home/HomeLandingWidgets";
import { bodyShapeGuides } from "../../components/home/bodyShapeGuides";
import HomeStudioAndTryOnSections from "../../components/home/HomeStudioAndTryOnSections";

const sourceTabs = [
  { id: "all", label: "Tất cả", apiValue: "all" },
  { id: "fashionai", label: "Kho FashionAI", apiValue: "sql_server" },
  { id: "marketplace", label: "Shopee / Lazada", apiValue: "external" },
];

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
    const stored = readJsonStorage(`fashionai_saved_catalog_${session?.id || "guest"}`, []);
    return new Set(Array.isArray(stored) ? stored : []);
  });

  useEffect(() => {
    const stored = readJsonStorage(savedStorageKey, []);
    // oxlint-disable-next-line react/set-state-in-effect
    setSavedIds(new Set(Array.isArray(stored) ? stored : []));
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

  useEffect(() => {
    items.forEach((outfit) => {
      const numericProductId = Number(outfit?.productId);
      if (outfit?.sponsored && outfit?.campaignId && Number.isInteger(numericProductId) && numericProductId > 0) {
        trackCampaignImpression(outfit.campaignId, numericProductId).catch(() => {});
      }
    });
  }, [items]);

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
      writeJsonStorage(savedStorageKey, [...next]);
      return next;
    });
  };

  const handleProduct = (outfit) => {
    if (requireGuestLogin()) return;
    const numericProductId = Number(outfit?.productId);
    if (Number.isInteger(numericProductId) && numericProductId > 0) {
      trackCampaignClick(outfit.campaignId, numericProductId).catch(() => {});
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
            fetchPriority="high"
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
                    <img src={floatingHeroCards[0].image} alt={floatingHeroCards[0].title} className="size-full object-cover" decoding="async" />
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
                    <img src={floatingHeroCards[1].image} alt={floatingHeroCards[1].title} className="size-full bg-[#f6f3ee] object-contain" decoding="async" />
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
                    <img src={floatingHeroCards[2].image} alt={floatingHeroCards[2].title} className="size-full object-cover" decoding="async" />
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
                      <img src={floatingHeroCards[0].image} alt="" className="h-28 w-20 object-cover" decoding="async" />
                    </div>
                  )}
                  {floatingHeroCards[3] && (
                    <div className="-ml-4 rotate-6 overflow-hidden rounded-xl border-2 border-white bg-white shadow-lg transition duration-300 hover:z-20 hover:rotate-0">
                      <img src={floatingHeroCards[3].image} alt="" className="h-28 w-20 object-cover" decoding="async" />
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

      <HomeStudioAndTryOnSections
        selectedShapeId={selectedShapeId}
        selectedShape={selectedShape}
        setSelectedShapeId={setSelectedShapeId}
        style={style}
        setStyle={setStyle}
        occasion={occasion}
        setOccasion={setOccasion}
        quizItems={quizItems}
        session={session}
        onOpenQuizOutfit={(outfitId) => requireGuestLogin() || navigate(`/community/${outfitId}`)}
      />

      {modalOpen && <GuestLoginModal location={location} onClose={() => setModalOpen(false)} />}
    </div>
  );
}
