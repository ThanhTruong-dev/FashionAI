import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bookmark,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Flag,
  Heart,
  Images,
  Maximize2,
  MessageCircle,
  Store,
  UserRoundPlus,
} from "lucide-react";
import Badge from "../common/Badge";
import Button from "../common/Button";
import Card from "../common/Card";
import UserAvatar from "../common/UserAvatar";
import ImageLightbox from "./ImageLightbox";
import ReportDialog from "./ReportDialog";
import { useCommunity } from "../../contexts/CommunityContext";
import { useAuth } from "../../hooks/useAuth";
import { emptyImage, isCurrentUserId } from "../../services/communityService";
import { trackCampaignClick, trackCampaignImpression } from "../../services/campaignService";

import formatPrice from "../../utils/formatPrice";

export function ProductTile({ product, campaignId = null }) {
  const rawUrl = (product.shopUrl || product.product_url || product.externalUrl || "").trim();
  const hasShopUrl = Boolean(rawUrl);

  useEffect(() => {
    const numericProductId = Number(product?.id);
    if (campaignId && Number.isInteger(numericProductId) && numericProductId > 0) {
      trackCampaignImpression(campaignId, numericProductId).catch(() => {});
    }
  }, [campaignId, product?.id]);

  const handleProductClick = () => {
    const numericProductId = Number(product?.id);
    if (Number.isInteger(numericProductId) && numericProductId > 0) {
      trackCampaignClick(campaignId, numericProductId).catch(() => {});
    }
  };
  const content = (
    <>
      <img
        src={product.image || emptyImage}
        alt=""
        className="size-14 shrink-0 rounded-md object-cover"
        decoding="async"
        loading="lazy"
        onError={(e) => { e.currentTarget.src = emptyImage; }}
      />
      <span className="min-w-0 flex-1">
        <span className="block truncate text-xs font-medium text-ink">
          {product.name}
        </span>
        <span className="mt-1 block text-xs font-semibold text-primary">
          {product.price == null ? "Chưa có giá" : formatPrice(product.price)}
        </span>
        <span className="mt-0.5 block truncate text-[11px] text-muted">
          {product.shopName}
        </span>
      </span>
      <Store
        size={15}
        className={`shrink-0 ${hasShopUrl ? "text-primary" : "text-muted"}`}
        aria-hidden="true"
      />
    </>
  );

  if (!hasShopUrl) {
    return (
      <div className="flex min-w-0 items-center gap-3 rounded-lg border border-line p-2.5">
        {content}
      </div>
    );
  }

  return (
    <a
      href={rawUrl}
      target="_blank"
      rel="noopener noreferrer"
      onClick={handleProductClick}
      className="flex min-w-0 items-center gap-3 rounded-lg border border-line p-2.5 transition hover:border-primary"
    >
      {content}
    </a>
  );
}

export default function CommunityPostCard({ post, creator, compact = false }) {
  const { session } = useAuth();
  const {
    followingIds,
    likedIds,
    savedIds,
    toggleFollow,
    toggleLike,
    toggleSave,
  } = useCommunity();
  const isFollowing = followingIds.includes(creator.id);
  const isLiked = likedIds.includes(post.id);
  const isSaved = savedIds.includes(post.id);
  const isSelf = isCurrentUserId(session, creator.id);
  const creatorProfileUrl = isSelf ? "/profile" : `/profile/${encodeURIComponent(creator.id)}`;
  const gallery = post.images?.length
    ? post.images
    : [{ id: "cover", dataUrl: post.image || emptyImage }];
  const [activeIndex, setActiveIndex] = useState(0);
  const [lightboxOpen, setLightboxOpen] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const [reportNotice, setReportNotice] = useState("");
  const safeIndex = activeIndex < gallery.length ? activeIndex : 0;
  const activeImage = gallery[safeIndex]?.dataUrl || post.image || emptyImage;
  const hasMultiple = gallery.length > 1;

  return (
    <Card className="overflow-hidden p-0">
      <div className="flex items-center gap-3 px-5 pt-5">
        <Link
          to={creatorProfileUrl}
          className="shrink-0 rounded-full focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4"
          aria-label={`Xem trang cá nhân của ${creator.name}`}
          title={`Xem trang cá nhân của ${creator.name}`}
        >
          <UserAvatar
            src={creator.avatar || post.authorAvatar}
            name={creator.name}
            className="size-10 transition hover:opacity-80"
          />
        </Link>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <Link
              to={creatorProfileUrl}
              className="block w-fit max-w-full truncate rounded-sm text-sm font-semibold text-ink hover:text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
            >
              {creator.name}
            </Link>
            {post.isSponsored && (
              <span className="shrink-0 rounded-full bg-primary-soft px-2 py-0.5 text-[10px] font-semibold tracking-wide text-primary">
                Tài trợ
              </span>
            )}
          </div>
          <p className="text-xs text-muted">
            {creator.handle} ·{" "}
            {new Intl.DateTimeFormat("vi-VN", {
              day: "numeric",
              month: "short",
            }).format(new Date(post.createdAt))}
          </p>
        </div>
        {!isSelf && (
          <Button
            variant={isFollowing ? "outline" : "ghost"}
            size="sm"
            icon={<UserRoundPlus size={14} aria-hidden="true" />}
            onClick={() => toggleFollow(creator.id)}
            aria-label={`${isFollowing ? "Bỏ theo dõi" : "Theo dõi"} ${creator.name}`}
          >
            {isFollowing ? "Đang theo dõi" : "Theo dõi"}
          </Button>
        )}
      </div>

      <div className="relative mt-3 bg-[#f6f3ee]">
        <button
          type="button"
          onClick={() => setLightboxOpen(true)}
          className="group relative block w-full cursor-zoom-in focus-visible:outline-2 focus-visible:outline-primary"
          aria-label={`Xem ảnh rõ hơn: ${post.title}`}
        >
          <img
            src={activeImage}
            alt={post.title}
            className={`block h-auto w-full object-contain ${
              compact ? "max-h-[46vh] sm:max-h-[420px]" : "max-h-[54vh] sm:max-h-[480px]"
            }`}
            decoding="async"
            loading="lazy"
            onError={(e) => { e.currentTarget.src = emptyImage; }}
          />
          <span className="pointer-events-none absolute top-3 left-3 inline-flex items-center gap-1 rounded-full bg-black/55 px-2.5 py-1 text-[11px] font-medium text-white opacity-90 shadow-xs backdrop-blur-xs transition sm:opacity-0 sm:group-hover:opacity-100">
            <Maximize2 size={12} aria-hidden="true" />
            Xem ảnh
          </span>
        </button>

        {hasMultiple && (
          <>
            <span className="pointer-events-none absolute top-3 right-3 inline-flex items-center gap-1 rounded-full bg-ink/75 px-2.5 py-1 text-[11px] font-semibold text-white shadow-sm backdrop-blur-xs">
              <Images size={12} aria-hidden="true" />
              {safeIndex + 1} / {gallery.length}
            </span>
            <button
              type="button"
              onClick={(event) => {
                event.preventDefault();
                event.stopPropagation();
                setActiveIndex((idx) => (idx - 1 + gallery.length) % gallery.length);
              }}
              aria-label="Ảnh trước"
              className="absolute top-1/2 left-3 grid size-9 -translate-y-1/2 place-items-center rounded-full bg-white/90 text-ink shadow-md backdrop-blur-xs transition hover:bg-white hover:text-primary"
            >
              <ChevronLeft size={18} />
            </button>
            <button
              type="button"
              onClick={(event) => {
                event.preventDefault();
                event.stopPropagation();
                setActiveIndex((idx) => (idx + 1) % gallery.length);
              }}
              aria-label="Ảnh tiếp theo"
              className="absolute top-1/2 right-3 grid size-9 -translate-y-1/2 place-items-center rounded-full bg-white/90 text-ink shadow-md backdrop-blur-xs transition hover:bg-white hover:text-primary"
            >
              <ChevronRight size={18} />
            </button>
            <div className="absolute inset-x-0 bottom-3 flex justify-center gap-1.5">
              {gallery.map((img, index) => (
                <button
                  key={img.id || index}
                  type="button"
                  onClick={(event) => {
                    event.preventDefault();
                    event.stopPropagation();
                    setActiveIndex(index);
                  }}
                  aria-label={`Xem ảnh ${index + 1}`}
                  aria-pressed={index === safeIndex}
                  className={`h-2 rounded-full transition-all ${
                    index === safeIndex ? "w-5 bg-primary shadow-sm" : "w-2 bg-white/80 hover:bg-white"
                  }`}
                />
              ))}
            </div>
          </>
        )}
      </div>

      <div className="space-y-2.5 px-5 py-3.5">
        <div>
          <Link
            to={`/community/${post.id}`}
            className="font-serif text-base font-bold text-ink hover:text-primary sm:text-lg"
          >
            {post.title}
          </Link>
          {post.caption && post.caption.trim() !== post.title.trim() && (
            <p className="mt-1 text-sm leading-6 text-muted">{post.caption}</p>
          )}
        </div>

        <div className="flex flex-wrap gap-2">
          {post.hashtags.map((tag) => (
            <Badge key={tag} variant="neutral">
              #{tag}
            </Badge>
          ))}
        </div>

        {post.products.length > 0 && (
          <div className="grid gap-2 sm:grid-cols-2">
            {post.products.map((product) => (
              <ProductTile key={product.id} product={product} campaignId={post.campaignId} />
            ))}
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line pt-3">
          <div className="flex items-center gap-1">
            <Button
              variant="ghost"
              size="sm"
              icon={
                <Heart size={16} fill={isLiked ? "currentColor" : "none"} />
              }
              onClick={() => toggleLike(post.id)}
              aria-pressed={isLiked}
              aria-label={isLiked ? "Bỏ thích bài viết" : "Thích bài viết"}
              className={isLiked ? "text-primary" : ""}
            >
              {post.likeCount}
            </Button>
            <Button
              variant="ghost"
              size="sm"
              icon={<MessageCircle size={16} />}
              to={`/community/${post.id}#comments`}
              aria-label="Mở bình luận"
            >
              {post.commentCount}
            </Button>
          </div>
          <div className="flex items-center gap-1">
            {!isSelf && (
              <Button
                variant="ghost"
                size="sm"
                icon={<Flag size={15} aria-hidden="true" />}
                onClick={() => setReportOpen(true)}
                aria-label="Báo cáo bài viết"
                className="text-muted hover:bg-danger/5 hover:text-danger"
              >
                Báo cáo
              </Button>
            )}
            <Button
              variant="ghost"
              size="sm"
              icon={
                <Bookmark size={16} fill={isSaved ? "currentColor" : "none"} />
              }
              onClick={() => toggleSave(post.id)}
              aria-pressed={isSaved}
              className={isSaved ? "text-primary" : ""}
            >
              {isSaved ? "Đã lưu" : "Lưu bài viết"}
            </Button>
          </div>
        </div>
        {reportNotice && (
          <p
            role="status"
            className="flex items-center gap-1.5 rounded-md border border-success/20 bg-success-soft px-3 py-2 text-xs text-success"
          >
            <CheckCircle2 size={14} className="shrink-0" aria-hidden="true" />
            {reportNotice}
          </p>
        )}
      </div>

      {reportOpen && (
        <ReportDialog
          reportTarget={{
            targetType: "post",
            targetId: post.id,
            targetText: post.caption,
            targetAuthorName: creator.name,
            post,
            creator,
          }}
          onClose={() => setReportOpen(false)}
          onSubmitted={() => {
            setReportOpen(false);
            setReportNotice("Báo cáo đã được gửi tới bộ phận kiểm duyệt.");
          }}
        />
      )}

      {lightboxOpen && (
        <ImageLightbox
          images={gallery}
          initialIndex={safeIndex}
          title={post.title}
          postLink={`/community/${post.id}`}
          onIndexChange={setActiveIndex}
          onClose={() => setLightboxOpen(false)}
        />
      )}
    </Card>
  );
}
