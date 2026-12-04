import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowLeft,
  CheckCircle2,
  ExternalLink,
  Grid,
  Heart,
  Store,
  UserCheck,
  UserRound,
  UserRoundPlus,
  X,
} from "lucide-react";
import { Link, Navigate, useParams } from "react-router-dom";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import { useCommunity } from "../../contexts/CommunityContext";
import { useAuth } from "../../hooks/useAuth";
import {
  communityIsLive,
  emptyImage,
  getFollowers,
  getFollowing,
  getFollowStatus,
  getPosts,
  getPublicProfile,
  isCurrentUserId,
  normalizeImageUrl,
  postView,
} from "../../services/communityService";
import formatPrice from "../../utils/formatPrice";
import { trackCampaignClick, trackCampaignImpression } from "../../services/campaignService";

export default function CommunityCreatorProfilePage() {
  const { creatorId } = useParams();
  const { session } = useAuth();
  const { creators, posts: contextPosts, followingIds, toggleFollow } = useCommunity();

  const isSelf = isCurrentUserId(session, creatorId);
  const numericCreatorId = /^\d+$/.test(String(creatorId || "").trim())
    ? Number(String(creatorId).trim())
    : null;

  const [publicProfile, setPublicProfile] = useState(null);
  const [profilePosts, setProfilePosts] = useState([]);
  const [followers, setFollowers] = useState([]);
  const [following, setFollowing] = useState([]);
  const [followersLoaded, setFollowersLoaded] = useState(false);
  const [followingLoaded, setFollowingLoaded] = useState(false);
  const [isFollowingState, setIsFollowingState] = useState(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [activeTab, setActiveTab] = useState("posts");
  const [followModal, setFollowModal] = useState(null); // "followers" | "following" | null
  const [avatarPreviewOpen, setAvatarPreviewOpen] = useState(false);
  const [togglingFollow, setTogglingFollow] = useState(false);

  const fallbackCreator = useMemo(
    () => creators.find((item) => String(item.id) === String(creatorId)) || null,
    [creators, creatorId],
  );
  const hasFallbackCreatorRef = useRef(Boolean(fallbackCreator));
  useEffect(() => {
    hasFallbackCreatorRef.current = Boolean(fallbackCreator);
  }, [fallbackCreator]);
  const fallbackPosts = useMemo(
    () => contextPosts.filter((post) => String(post.authorId) === String(creatorId)),
    [contextPosts, creatorId],
  );

  useEffect(() => {
    if (!avatarPreviewOpen) return undefined;
    function handleKeyDown(event) {
      if (event.key === "Escape") setAvatarPreviewOpen(false);
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [avatarPreviewOpen]);

  useEffect(() => {
    if (isSelf) return undefined;
    let active = true;

    const timer = window.setTimeout(() => {
      if (!active) return;
      setActiveTab("posts");
      setFollowModal(null);
      setAvatarPreviewOpen(false);
      setNotFound(false);

      if (!communityIsLive() || numericCreatorId === null) {
        setPublicProfile(null);
        setProfilePosts([]);
        setFollowers([]);
        setFollowing([]);
        setFollowersLoaded(false);
        setFollowingLoaded(false);
        setIsFollowingState(null);
        setLoading(false);
        return;
      }

      setLoading(true);
      setFollowersLoaded(false);
      setFollowingLoaded(false);
      Promise.allSettled([
        getPublicProfile(numericCreatorId),
        getPosts(1, numericCreatorId),
        getFollowers(numericCreatorId),
        getFollowing(numericCreatorId),
        getFollowStatus(numericCreatorId),
      ]).then(([profileRes, postsRes, followersRes, followingRes, statusRes]) => {
        if (!active) return;

        if (profileRes.status === "fulfilled" && profileRes.value) {
          setPublicProfile(profileRes.value);
          setNotFound(false);
        } else {
          setPublicProfile(null);
          const statusCode = profileRes.reason?.response?.status;
          if (statusCode === 404 && !hasFallbackCreatorRef.current) {
            setNotFound(true);
          }
      }

      if (postsRes.status === "fulfilled" && Array.isArray(postsRes.value?.items)) {
        const fetched = postsRes.value.items
          .filter((p) => String(p.authorId) === String(numericCreatorId))
          .map(postView);
        setProfilePosts(fetched);
      } else {
        setProfilePosts([]);
      }

      if (followersRes.status === "fulfilled" && Array.isArray(followersRes.value)) {
        setFollowers(followersRes.value);
        setFollowersLoaded(true);
      } else {
        setFollowers([]);
      }

      if (followingRes.status === "fulfilled" && Array.isArray(followingRes.value)) {
        setFollowing(followingRes.value);
        setFollowingLoaded(true);
      } else {
        setFollowing([]);
      }

      if (statusRes.status === "fulfilled" && typeof statusRes.value?.isFollowing === "boolean") {
        setIsFollowingState(statusRes.value.isFollowing);
      } else {
        setIsFollowingState(null);
      }

      setLoading(false);
    });
    }, 0);

      return () => {
        active = false;
        window.clearTimeout(timer);
      };
    }, [creatorId, numericCreatorId, isSelf, session?.id]);

  useEffect(() => {
    if (isSelf || activeTab !== "shop-products" || !Array.isArray(publicProfile?.products)) return;
    publicProfile.products.forEach((product) => {
      if (product?.isSponsored && product?.activeCampaignId && Number(product?.id) > 0) {
        trackCampaignImpression(product.activeCampaignId, product.id).catch(() => {});
      }
    });
  }, [isSelf, activeTab, publicProfile?.products]);

  if (isSelf) return <Navigate to="/profile" replace />;

  const profile = publicProfile
    ? {
        id: String(publicProfile.userId),
        name: publicProfile.displayName || publicProfile.username || `Người dùng #${publicProfile.userId}`,
        username: publicProfile.username || `user${publicProfile.userId}`,
        bio: publicProfile.bio || "",
        avatar: publicProfile.avatarUrl ? normalizeImageUrl(publicProfile.avatarUrl) : "",
        emailVerified: Boolean(publicProfile.emailVerified),
        isMerchant: Boolean(publicProfile.isMerchant),
        shopName: publicProfile.shopName || "",
        products: Array.isArray(publicProfile.products) ? publicProfile.products : [],
      }
    : fallbackCreator
      ? {
          id: String(fallbackCreator.id),
          name: fallbackCreator.name,
          username: String(fallbackCreator.handle || `user${fallbackCreator.id}`).replace(/^@/, ""),
          bio: fallbackCreator.bio || "",
          avatar: fallbackCreator.avatar && fallbackCreator.avatar !== emptyImage ? fallbackCreator.avatar : "",
          emailVerified: false,
          isMerchant: false,
          shopName: "",
          products: [],
        }
      : null;

  const displayedPosts = profilePosts.length > 0 ? profilePosts : fallbackPosts;
  const shopProducts = profile?.products || [];
  const isMerchant = Boolean(profile?.isMerchant);
  const isFollowing = isFollowingState !== null
    ? isFollowingState
    : Boolean(profile && followingIds.includes(profile.id));

  const visibleTabs = isMerchant
    ? [
        { id: "posts", label: "Bài đăng", icon: Grid },
        { id: "shop-products", label: "Sản phẩm của shop", icon: Store },
      ]
    : [{ id: "posts", label: "Bài đăng", icon: Grid }];

  async function handleToggleFollow() {
    if (!profile || togglingFollow) return;
    setTogglingFollow(true);
    const nextFollowing = !isFollowing;
    setIsFollowingState(nextFollowing);
    try {
      await toggleFollow(profile.id);
      if (communityIsLive() && numericCreatorId !== null) {
        const [freshFollowers, freshStatus] = await Promise.allSettled([
          getFollowers(numericCreatorId),
          getFollowStatus(numericCreatorId),
        ]);
        if (freshFollowers.status === "fulfilled" && Array.isArray(freshFollowers.value)) {
          setFollowers(freshFollowers.value);
        }
        if (freshStatus.status === "fulfilled" && typeof freshStatus.value?.isFollowing === "boolean") {
          setIsFollowingState(freshStatus.value.isFollowing);
        }
      }
    } catch {
      setIsFollowingState(!nextFollowing);
    } finally {
      setTogglingFollow(false);
    }
  }

  if (loading && !profile) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-12 sm:px-6 lg:px-8">
        <p role="status" className="text-sm text-muted">Đang tải trang cá nhân…</p>
      </div>
    );
  }

  if (notFound || !profile) {
    return (
      <div className="mx-auto w-full max-w-5xl px-4 py-10 sm:px-6 lg:px-8">
        <Link to="/community" className="inline-flex items-center gap-2 text-sm text-primary hover:underline">
          <ArrowLeft size={16} aria-hidden="true" />
          Quay lại cộng đồng
        </Link>
        <Card className="mt-6 py-12 text-center">
          <h1 className="font-serif text-2xl font-bold text-ink">Không tìm thấy trang cá nhân</h1>
          <p className="mt-2 text-sm text-muted">Người dùng này có thể không còn hoạt động hoặc đã bị khóa.</p>
        </Card>
      </div>
    );
  }

  const followersCount = followersLoaded ? followers.length : (publicProfile?.followersCount ?? 0);
  const followingCount = followingLoaded ? following.length : (publicProfile?.followingCount ?? 0);
  const postsCount = Math.max(displayedPosts.length, publicProfile?.postsCount ?? 0);

  return (
    <div className="mx-auto w-full max-w-5xl px-4 py-6 sm:px-6 lg:px-8">
      <div className="mb-4">
        <Link
          to="/community"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-primary hover:underline"
        >
          <ArrowLeft size={15} aria-hidden="true" />
          Quay lại cộng đồng
        </Link>
      </div>

      {/* ========================================================================= */}
      {/* TIKTOK STYLE PUBLIC PROFILE HEADER (ĐỒNG BỘ VỚI TRANG CÁ NHÂN CỦA MÌNH) */}
      {/* ========================================================================= */}
      <section className="rounded-2xl border border-line bg-white p-6 shadow-sm sm:p-8">
        <div className="flex flex-col items-center text-center sm:flex-row sm:items-start sm:gap-8 sm:text-left">
          {/* Avatar (chỉ xem phóng to, không có nút đổi ảnh) */}
          <div className="relative shrink-0">
            <div className="size-24 overflow-hidden rounded-full border-4 border-primary/10 bg-neutral-soft shadow-inner sm:size-28">
              {profile.avatar ? (
                <button
                  type="button"
                  onClick={() => setAvatarPreviewOpen(true)}
                  aria-label="Xem ảnh đại diện kích thước lớn"
                  className="block size-full cursor-zoom-in focus-visible:outline-2 focus-visible:outline-primary"
                >
                  <img
                    src={profile.avatar}
                    alt={`Ảnh đại diện ${profile.name}`}
                    className="size-full object-cover"
                    onError={(e) => { e.currentTarget.src = emptyImage; }}
                  />
                </button>
              ) : (
                <div className="grid size-full place-items-center bg-primary-soft font-serif text-3xl font-bold text-primary">
                  {profile.name.charAt(0).toLocaleUpperCase("vi") || <UserRound size={32} />}
                </div>
              )}
            </div>
          </div>

          {/* User Details & Stats */}
          <div className="mt-4 min-w-0 flex-1 sm:mt-0">
            <div className="flex flex-wrap items-center justify-center gap-2 sm:justify-start">
              <h1 className="font-serif text-2xl font-bold text-ink sm:text-3xl">
                {profile.name}
              </h1>
              {profile.emailVerified && (
                <span title="Tài khoản đã xác minh email" className="text-primary">
                  <CheckCircle2 size={18} className="fill-primary text-white" />
                </span>
              )}
              {isMerchant && (
                profile.shopName
                  ? <Link to={`/shops/${profile.id}`} className="inline-flex items-center gap-1 rounded border border-primary/20 bg-primary-soft px-2 py-0.5 text-[11px] font-semibold text-primary hover:underline">
                      <Store size={12} /> {profile.shopName}
                    </Link>
                  : <Badge variant="neutral">Nhà bán hàng</Badge>
              )}
            </div>

            <p className="mt-1 text-xs font-semibold text-muted">
              @{profile.username}
            </p>

            {profile.bio ? (
              <p className="mt-2 max-w-xl text-xs leading-relaxed text-ink/80">
                {profile.bio}
              </p>
            ) : (
              <p className="mt-2 max-w-xl text-xs leading-relaxed text-muted">
                Chưa có tiểu sử cá nhân.
              </p>
            )}

            {/* Horizontal Stats Bar */}
            <div className="mt-4 flex items-center justify-center gap-6 border-y border-line/60 py-3 sm:justify-start sm:gap-8">
              <button
                type="button"
                onClick={() => setActiveTab("posts")}
                className="group text-center focus-visible:outline-none"
              >
                <span className="block text-base font-bold text-ink group-hover:text-primary">
                  {postsCount}
                </span>
                <span className="text-[11px] uppercase tracking-wider text-muted">
                  Bài đăng
                </span>
              </button>

              <button
                type="button"
                onClick={() => setFollowModal("followers")}
                className="group text-center focus-visible:outline-none"
              >
                <span className="block text-base font-bold text-ink group-hover:text-primary">
                  {followersCount}
                </span>
                <span className="text-[11px] uppercase tracking-wider text-muted">
                  Người theo dõi
                </span>
              </button>

              <button
                type="button"
                onClick={() => setFollowModal("following")}
                className="group text-center focus-visible:outline-none"
              >
                <span className="block text-base font-bold text-ink group-hover:text-primary">
                  {followingCount}
                </span>
                <span className="text-[11px] uppercase tracking-wider text-muted">
                  Đang theo dõi
                </span>
              </button>
            </div>

            {/* Public Quick Action Button */}
            <div className="mt-4 flex flex-wrap items-center justify-center gap-2.5 sm:justify-start">
              <Button
                type="button"
                size="sm"
                variant={isFollowing ? "outline" : "primary"}
                icon={isFollowing ? <UserCheck size={14} aria-hidden="true" /> : <UserRoundPlus size={14} aria-hidden="true" />}
                onClick={handleToggleFollow}
                disabled={togglingFollow}
              >
                {isFollowing ? "Đang theo dõi" : "Theo dõi"}
              </Button>

              {isMerchant && (
                <Button
                  type="button"
                  size="sm"
                  variant={activeTab === "shop-products" ? "primary" : "outline"}
                  icon={<Store size={13} aria-hidden="true" />}
                  onClick={() => setActiveTab("shop-products")}
                >
                  Xem sản phẩm của shop ({shopProducts.length})
                </Button>
              )}
            </div>
          </div>
        </div>
      </section>

      {/* ========================================================================= */}
      {/* TIKTOK STYLE NAVIGATION TABS (CHỈ HIỆN CÁC MỤC CÔNG KHAI) */}
      {/* ========================================================================= */}
      <nav
        role="tablist"
        className="mt-6 flex gap-1 overflow-x-auto border-b border-line sm:gap-2"
        aria-label="Mục trang cá nhân"
      >
        {visibleTabs.map((tab) => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              onClick={() => setActiveTab(tab.id)}
              className={`inline-flex items-center gap-1.5 whitespace-nowrap border-b-2 px-3 py-3 text-xs font-semibold transition ${
                isActive
                  ? "border-primary text-primary"
                  : "border-transparent text-muted hover:border-line hover:text-ink"
              }`}
            >
              <Icon size={14} />
              <span>{tab.label}</span>
              {tab.id === "posts" && displayedPosts.length > 0 && (
                <span className="rounded-full bg-neutral-soft px-1.5 py-0.2 text-[10px] text-muted">
                  {displayedPosts.length}
                </span>
              )}
              {tab.id === "shop-products" && shopProducts.length > 0 && (
                <span className="rounded-full bg-primary-soft px-1.5 py-0.2 text-[10px] font-semibold text-primary">
                  {shopProducts.length}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      {/* ========================================================================= */}
      {/* TAB CONTENT: BÀI ĐĂNG (LƯỚI ẢNH 3 CỘT GIỐNG TRANG CÁ NHÂN CỦA MÌNH) */}
      {/* ========================================================================= */}
      {activeTab === "posts" && (
        <div className="mt-6">
          {displayedPosts.length === 0 ? (
            <Card className="py-12 text-center">
              <Grid size={36} className="mx-auto mb-2 text-muted/60" />
              <h3 className="text-sm font-semibold text-ink">Chưa có bài đăng nào</h3>
              <p className="mx-auto mt-1 max-w-sm text-xs text-muted">
                {profile.name} chưa chia sẻ bài đăng công khai nào trên cộng đồng FashionAI.
              </p>
            </Card>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4">
              {displayedPosts.map((post) => (
                <Link
                  key={post.id}
                  to={`/community/${post.id}`}
                  className="group relative aspect-[3/4] overflow-hidden rounded-xl border border-line bg-neutral-soft shadow-sm"
                >
                  <img
                    src={post.image || emptyImage}
                    alt={post.title || `Bài đăng của ${profile.name}`}
                    className="size-full object-cover transition duration-300 group-hover:scale-105"
                    onError={(e) => { e.currentTarget.src = emptyImage; }}
                  />
                  {post.status === "pending_review" && <span className="absolute left-2 top-2 rounded-full bg-amber-100 px-2 py-1 text-[10px] font-semibold text-amber-900">Chờ duyệt</span>}
                  {post.status === "rejected" && <span className="absolute left-2 top-2 rounded-full bg-red-100 px-2 py-1 text-[10px] font-semibold text-red-800">Bị từ chối</span>}
                  <div className="absolute inset-0 flex flex-col justify-end bg-gradient-to-t from-black/60 via-transparent to-transparent p-3 text-white opacity-0 transition group-hover:opacity-100">
                    <p className="truncate text-xs font-semibold">{post.title || post.caption || "Bài đăng cộng đồng"}</p>
                    <div className="mt-1 flex items-center gap-3 text-[11px]">
                      <span className="flex items-center gap-1">
                        <Heart size={12} fill="white" /> {post.likeCount || 0}
                      </span>
                    </div>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* TAB CONTENT: SẢN PHẨM CỦA SHOP (CHỈ HIỆN NẾU NGƯỜI NÀY LÀ NHÀ BÁN HÀNG) */}
      {/* ========================================================================= */}
      {isMerchant && activeTab === "shop-products" && (
        <div className="mt-6">
          <div className="mb-4">
            <h2 className="font-serif text-lg font-bold text-ink">
              Sản phẩm của {profile.shopName || profile.name}
            </h2>
            <p className="text-xs text-muted">
              Các sản phẩm đang mở bán từ cửa hàng này trên FashionAI.
            </p>
          </div>

          {shopProducts.length === 0 ? (
            <Card className="py-12 text-center">
              <Store size={36} className="mx-auto mb-2 text-muted/60" />
              <h3 className="text-sm font-semibold text-ink">Cửa hàng chưa có sản phẩm nào</h3>
              <p className="mx-auto mt-1 max-w-sm text-xs text-muted">
                Nhà bán hàng này hiện chưa đăng sản phẩm công khai nào.
              </p>
            </Card>
          ) : (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4">
              {shopProducts.map((product) => {
                const img = normalizeImageUrl(product.imageUrl || "");
                const buyUrl = (product.externalUrl || "").trim();
                return (
                  <article
                    key={product.id}
                    className="group flex flex-col overflow-hidden rounded-xl border border-line bg-white shadow-xs transition hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md"
                  >
                    <div className="relative aspect-[4/5] overflow-hidden bg-neutral-soft">
                      <img
                        src={img || emptyImage}
                        alt={product.name}
                        className="size-full object-cover transition duration-300 group-hover:scale-105"
                        loading="lazy"
                        onError={(e) => { e.currentTarget.src = emptyImage; }}
                      />
                      {product.isSponsored && (
                        <span className="absolute top-2 left-2 rounded-full bg-primary px-2 py-0.5 text-[10px] font-semibold text-white shadow-xs">
                          Tài trợ
                        </span>
                      )}
                    </div>
                    <div className="flex flex-1 flex-col p-3">
                      <h3 className="line-clamp-2 text-xs font-semibold text-ink">{product.name}</h3>
                      <p className="mt-1.5 text-sm font-bold text-primary">
                        {product.price != null ? formatPrice(product.price) : "Liên hệ"}
                      </p>
                      <div className="mt-auto flex items-center justify-between gap-2 pt-3">
                        <span className="truncate text-[10px] text-muted">
                          {product.categoryName || product.marketplace || "FashionAI Shop"}
                        </span>
                        {buyUrl && (
                          <a
                            href={buyUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            onClick={() => trackCampaignClick(product.activeCampaignId || null, product.id).catch(() => {})}
                            className="inline-flex shrink-0 items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
                          >
                            Xem <ExternalLink size={11} />
                          </a>
                        )}
                      </div>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* ========================================================================= */}
      {/* FOLLOWERS / FOLLOWING MODAL */}
      {/* ========================================================================= */}
      {followModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
          role="presentation"
          onClick={(e) => { if (e.target === e.currentTarget) setFollowModal(null); }}
        >
          <div className="w-full max-w-sm rounded-xl bg-white p-5 shadow-2xl">
            <div className="flex items-center justify-between border-b border-line pb-3">
              <h3 className="font-serif text-base font-bold text-ink">
                {followModal === "followers" ? "Người theo dõi" : "Đang theo dõi"}
              </h3>
              <button
                type="button"
                onClick={() => setFollowModal(null)}
                className="grid size-7 place-items-center rounded-full text-muted hover:bg-neutral-soft hover:text-ink"
              >
                <X size={16} />
              </button>
            </div>

            <div className="mt-3 max-h-80 divide-y divide-line/60 overflow-y-auto">
              {(followModal === "followers" ? followers : following).length === 0 ? (
                <p className="py-8 text-center text-xs text-muted">
                  {followModal === "followers" ? "Chưa có người theo dõi nào." : "Chưa theo dõi người dùng nào."}
                </p>
              ) : (
                (followModal === "followers" ? followers : following).map((user) => {
                  const uid = user.userId || user.id;
                  const targetPath = isCurrentUserId(session, uid) ? "/profile" : `/profile/${uid}`;
                  return (
                    <Link
                      key={uid}
                      to={targetPath}
                      onClick={() => setFollowModal(null)}
                      className="flex items-center gap-3 py-2.5 transition hover:bg-neutral-soft/60 rounded-lg px-1.5 -mx-1.5"
                    >
                      <img
                        src={normalizeImageUrl(user.avatarUrl)}
                        alt=""
                        className="size-9 rounded-full object-cover"
                        onError={(e) => { e.currentTarget.src = emptyImage; }}
                      />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-xs font-semibold text-ink">
                          {user.displayName || user.name}
                        </p>
                        <p className="truncate text-[11px] text-muted">
                          @{user.username || `user${uid}`}
                        </p>
                      </div>
                    </Link>
                  );
                })
              )}
            </div>
          </div>
        </div>
      )}

      {/* Avatar Zoom Lightbox */}
      {avatarPreviewOpen && profile.avatar && (
        <div
          className="fixed inset-0 z-[60] grid place-items-center bg-black/80 p-4"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) setAvatarPreviewOpen(false);
          }}
        >
          <section
            role="dialog"
            aria-modal="true"
            aria-label={`Ảnh đại diện ${profile.name}`}
            className="relative"
          >
            <button
              type="button"
              onClick={() => setAvatarPreviewOpen(false)}
              aria-label="Đóng ảnh đại diện"
              className="absolute -top-3 -right-3 grid size-9 place-items-center rounded-full bg-white text-ink shadow-lg hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
            >
              <X size={18} aria-hidden="true" />
            </button>
            <img
              src={profile.avatar}
              alt={`Ảnh đại diện ${profile.name}`}
              className="max-h-[85vh] max-w-[90vw] rounded-lg object-contain shadow-2xl"
              onError={(event) => { event.currentTarget.src = emptyImage; }}
            />
          </section>
        </div>
      )}
    </div>
  );
}
