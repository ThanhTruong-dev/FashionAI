import { Link } from "react-router-dom";
import { Bookmark, Grid, Heart, RefreshCw } from "lucide-react";
import Button from "../common/Button";
import Card from "../common/Card";
import { emptyImage } from "../../services/communityService";

export function ProfilePostsTab({ userPosts }) {
  return (
    <div className="mt-6">
      {userPosts.length === 0 ? (
        <Card className="py-12 text-center">
          <Grid size={36} className="mx-auto mb-2 text-muted/60" />
          <h3 className="font-semibold text-sm text-ink">Chưa có bài đăng nào</h3>
          <p className="mt-1 text-xs text-muted max-w-sm mx-auto">
            Chia sẻ phong cách, outfit thường ngày hoặc kinh nghiệm phối đồ lên cộng đồng FashionAI.
          </p>
          <Button to="/community/create" size="sm" className="mt-4">
            Tạo bài đăng đầu tiên
          </Button>
        </Card>
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 sm:gap-4">
          {userPosts.map((post) => (
            <Link
              key={post.id}
              to={`/community/${post.id}`}
              className="group relative aspect-[3/4] overflow-hidden rounded-xl border border-line bg-neutral-soft shadow-sm"
            >
              <img
                src={post.image || emptyImage}
                alt={post.title}
                className="size-full object-cover transition duration-300 group-hover:scale-105"
                onError={(e) => { e.currentTarget.src = emptyImage; }}
              />
              <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-transparent to-transparent opacity-0 transition group-hover:opacity-100 flex flex-col justify-end p-3 text-white">
                <p className="truncate text-xs font-semibold">{post.title}</p>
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
  );
}

export function ProfileSavedPostsTab({
  savedPosts,
  loadingSavedPosts,
  savedPostsError,
  onReload,
  onUnsavePost,
}) {
  return (
    <div className="mt-6">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h3 className="font-semibold text-sm text-ink">Bài viết đã lưu</h3>
          <p className="text-xs text-muted">
            Các bài viết và outfit thời trang từ cộng đồng bạn đã lưu để xem lại sau.
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          size="sm"
          icon={<RefreshCw size={13} className={loadingSavedPosts ? "animate-spin" : ""} />}
          onClick={onReload}
          loading={loadingSavedPosts}
        >
          Làm mới
        </Button>
      </div>

      {savedPostsError && (
        <div className="mb-4 flex items-center justify-between rounded-lg bg-danger-soft p-3 text-xs text-danger">
          <span>{savedPostsError}</span>
          <button type="button" onClick={onReload} className="underline font-semibold">Thử lại</button>
        </div>
      )}

      {loadingSavedPosts && savedPosts.length === 0 ? (
        <Card className="py-12 text-center text-xs text-muted">
          Đang tải danh sách bài viết đã lưu từ máy chủ...
        </Card>
      ) : savedPosts.length === 0 ? (
        <Card className="py-12 text-center">
          <Bookmark size={36} className="mx-auto mb-2 text-muted/60" />
          <h3 className="font-semibold text-sm text-ink">Chưa có bài viết đã lưu nào</h3>
          <p className="mt-1 text-xs text-muted max-w-sm mx-auto">
            Nhấn biểu tượng "Lưu bài viết" trên bất kỳ bài đăng nào trong cộng đồng để lưu lại tại đây.
          </p>
          <Button to="/community" size="sm" className="mt-4">
            Khám phá cộng đồng
          </Button>
        </Card>
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 sm:gap-4">
          {savedPosts.map((post) => (
            <div
              key={post.id}
              className="group relative aspect-[3/4] overflow-hidden rounded-xl border border-line bg-neutral-soft shadow-sm"
            >
              <Link
                to={`/community/${post.id}`}
                className="absolute inset-0 size-full"
              >
                <img
                  src={post.image || emptyImage}
                  alt={post.title}
                  className="size-full object-cover transition duration-300 group-hover:scale-105"
                  onError={(e) => { e.currentTarget.src = emptyImage; }}
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent opacity-0 transition group-hover:opacity-100 flex flex-col justify-end p-3 text-white">
                  <p className="truncate text-xs font-semibold">{post.title}</p>
                  <div className="mt-1 flex items-center justify-between text-[11px]">
                    <span className="flex items-center gap-1">
                      <Heart size={12} fill="white" /> {post.likeCount || 0}
                    </span>
                    {post.authorName && (
                      <span className="text-[10px] text-white/80 truncate max-w-[100px]">@{post.authorName}</span>
                    )}
                  </div>
                </div>
              </Link>
              <button
                type="button"
                title="Bỏ lưu bài viết"
                onClick={(e) => onUnsavePost(e, post.id)}
                className="absolute top-2 right-2 z-10 rounded-full bg-white/90 p-1.5 text-primary shadow-sm backdrop-blur transition hover:bg-white hover:scale-110 focus:outline-none"
              >
                <Bookmark size={14} fill="currentColor" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
