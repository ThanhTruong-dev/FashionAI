import { Link } from "react-router-dom";
import {
  Bookmark,
  Heart,
  MessageCircle,
  Store,
  UserRoundPlus,
} from "lucide-react";
import Badge from "../common/Badge";
import Button from "../common/Button";
import Card from "../common/Card";
import { useCommunity } from "../../contexts/CommunityContext";
import { useAuth } from "../../hooks/useAuth";
import { emptyImage } from "../../services/communityService";

import formatPrice from "../../utils/formatPrice";

export function ProductTile({ product }) {
  return (
    <a
      href={product.shopUrl}
      target="_blank"
      rel="noreferrer"
      className="flex min-w-0 items-center gap-3 rounded-lg border border-line p-2.5 transition hover:border-primary"
    >
      <img
        src={product.image || emptyImage}
        alt=""
        className="size-14 shrink-0 rounded-md object-cover"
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
      <Store size={15} className="shrink-0 text-muted" aria-hidden="true" />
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
  const isSelf = creator.id === "current-user" || String(creator.id) === String(session?.id || session?.userId);
  const creatorProfileUrl = isSelf ? "/profile" : `/profile/${encodeURIComponent(creator.id)}`;

  return (
    <Card className="overflow-hidden p-0">
      <div className="flex items-center gap-3 px-5 pt-5">
        <Link
          to={creatorProfileUrl}
          className="shrink-0 rounded-full focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4"
          aria-label={`Xem trang cá nhân của ${creator.name}`}
          title={`Xem trang cá nhân của ${creator.name}`}
        >
          <img
            src={creator.avatar || emptyImage}
            alt={creator.name}
            className="size-10 rounded-full object-cover transition hover:opacity-80"
            loading="lazy"
            onError={(e) => { e.currentTarget.src = emptyImage; }}
          />
        </Link>
        <div className="min-w-0 flex-1">
          <Link
            to={creatorProfileUrl}
            className="block w-fit max-w-full truncate rounded-sm text-sm font-semibold text-ink hover:text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2"
          >
            {creator.name}
          </Link>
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

      <Link
        to={`/community/${post.id}`}
        className="mt-4 block bg-neutral-soft"
        aria-label={`Mở bài viết: ${post.title}`}
      >
        <img
          src={post.image || emptyImage}
          alt={post.title}
          className={`block h-auto w-full object-contain ${compact ? "max-h-[70vh]" : "max-h-[85vh]"}`}
          loading="lazy"
          onError={(e) => { e.currentTarget.src = emptyImage; }}
        />
      </Link>

      <div className="space-y-3 px-5 py-4">
        <div>
          <Link
            to={`/community/${post.id}`}
            className="font-serif text-lg font-bold text-ink hover:text-primary"
          >
            {post.title}
          </Link>
          <p className="mt-1.5 text-sm leading-6 text-muted">{post.caption}</p>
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
              <ProductTile key={product.id} product={product} />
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
    </Card>
  );
}
