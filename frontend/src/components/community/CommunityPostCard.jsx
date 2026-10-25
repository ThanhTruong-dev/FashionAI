import {
  Bookmark,
  BookmarkCheck,
  Heart,
  MessageCircle,
  MoreHorizontal,
  Share2,
} from "lucide-react";
import formatPrice from "../../utils/formatPrice";
import CommunityImage from "./CommunityImage";
import { Link } from "react-router-dom";

export default function CommunityPostCard({
  post,
  liked,
  saved,
  onLike,
  onSave,
  onComment,
  onShare,
  onOpen,
}) {
  return (
    <article
      id={post.id}
      className="overflow-hidden rounded-lg border border-line bg-white"
    >
      <div className="flex items-center gap-3 px-4 py-4 sm:px-5">
        <span className="grid size-10 shrink-0 place-items-center rounded-full bg-primary-soft text-xs font-semibold text-primary">
          {post.initials}
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="truncate text-sm font-semibold">{post.author}</h2>
          <p className="mt-0.5 text-xs text-muted">{post.postedLabel}</p>
        </div>
        <button
          type="button"
          className="grid size-10 place-items-center rounded-full text-muted hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
          aria-label={`Tùy chọn bài đăng của ${post.author}`}
          onClick={onOpen}
        >
          <MoreHorizontal size={20} aria-hidden="true" />
        </button>
      </div>

      <Link
        to={`/community/${post.id}`}
        className="block w-full bg-neutral-soft text-left focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-[-2px]"
        aria-label={`Xem chi tiết outfit: ${post.title || post.description}`}
      >
        <CommunityImage
          post={post}
          className="aspect-[4/5] w-full object-cover object-center"
        />
      </Link>

      <div className="px-4 pb-4 pt-4 sm:px-5">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <span className="rounded-full bg-primary-soft px-2.5 py-1 text-[11px] font-medium text-primary">
            {post.style}
          </span>
          <span className="rounded-full bg-neutral-soft px-2.5 py-1 text-[11px] text-neutral">
            {post.occasion}
          </span>
        </div>
        <Link
          to={`/community/${post.id}`}
          className="block text-sm font-semibold leading-6 text-ink hover:text-primary focus-visible:outline-2 focus-visible:outline-primary"
        >
          {post.title || post.description}
        </Link>
        <p className="mt-1 text-sm leading-6 text-muted">{post.description}</p>

        <div className="mt-4 grid gap-2 sm:grid-cols-2">
          {post.products.slice(0, 2).map((product) => (
            <div
              key={product.id}
              className="flex min-w-0 items-center gap-2 rounded-md border border-line p-2.5"
            >
              <span
                className="grid size-9 shrink-0 place-items-center rounded bg-neutral-soft text-[10px] font-semibold text-neutral"
                aria-hidden="true"
              >
                {product.name.slice(0, 1)}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-xs font-medium">
                  {product.name}
                </span>
                <span className="mt-1 block text-[11px] text-muted">
                  Giá tham khảo · {formatPrice(product.price)}
                </span>
              </span>
            </div>
          ))}
        </div>
        <Link
          to={`/community/${post.id}`}
          className="mt-3 text-xs font-medium text-primary underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-primary"
        >
          Xem outfit và sản phẩm
        </Link>

        <div className="mt-4 flex items-center justify-between border-t border-divider pt-3">
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={onLike}
              aria-label={liked ? "Bỏ thích outfit" : "Thích outfit"}
              aria-pressed={liked}
              className={`inline-flex min-h-10 items-center gap-2 rounded-md px-2 text-xs transition hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary ${liked ? "text-primary" : "text-neutral"}`}
            >
              <Heart
                size={17}
                fill={liked ? "currentColor" : "none"}
                aria-hidden="true"
              />
              {post.likes + Number(liked)}
            </button>
            <button
              type="button"
              onClick={onComment}
              className="inline-flex min-h-10 items-center gap-2 rounded-md px-2 text-xs text-neutral hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
              aria-label={`Xem ${post.comments} bình luận`}
            >
              <MessageCircle size={17} aria-hidden="true" />
              {post.comments}
            </button>
          </div>
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={onShare}
              className="grid size-10 place-items-center rounded-md text-neutral hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
              aria-label="Chia sẻ outfit"
            >
              <Share2 size={17} aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={onSave}
              aria-pressed={saved}
              aria-label={saved ? "Bỏ lưu outfit" : "Lưu outfit"}
              className={`grid size-10 place-items-center rounded-md hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary ${saved ? "text-primary" : "text-neutral"}`}
            >
              {saved ? (
                <BookmarkCheck size={17} aria-hidden="true" />
              ) : (
                <Bookmark size={17} aria-hidden="true" />
              )}
            </button>
          </div>
        </div>
      </div>
    </article>
  );
}
