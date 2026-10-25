import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  Flag,
  Heart,
  MessageCircle,
  MoreHorizontal,
  Share2,
  Sparkles,
  X,
} from "lucide-react";
import Button from "../../components/common/Button";
import OutfitComments from "../../components/community/OutfitComments";
import OutfitGallery from "../../components/community/OutfitGallery";
import OutfitProductList from "../../components/community/OutfitProductList";
import communityPosts, { communityComments } from "../../mocks/community";

function ReportDialog({ open, onClose, onSubmit }) {
  const [reason, setReason] = useState("");
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-black/45 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (reason) onSubmit(reason);
        }}
        role="dialog"
        aria-modal="true"
        aria-labelledby="report-title"
        className="relative w-full max-w-md rounded-lg bg-white p-5 sm:p-6"
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng báo cáo"
          className="absolute right-3 top-3 grid size-9 place-items-center rounded text-muted hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
        >
          <X size={18} aria-hidden="true" />
        </button>
        <h2 id="report-title" className="text-lg font-semibold">
          Báo cáo bài đăng
        </h2>
        <p className="mt-2 text-sm leading-5 text-muted">
          Chọn lý do bạn muốn báo cáo. Đây là bản demo, báo cáo chưa được gửi
          đến máy chủ.
        </p>
        <label className="mt-4 block text-sm font-medium" htmlFor="report-reason">
          Lý do báo cáo
        </label>
        <select
          id="report-reason"
          required
          value={reason}
          onChange={(event) => setReason(event.target.value)}
          className="mt-2 w-full rounded-md border border-line bg-white px-3 py-2.5 text-sm focus-visible:outline-2 focus-visible:outline-primary"
        >
          <option value="">Chọn lý do</option>
          <option value="inappropriate">Nội dung không phù hợp</option>
          <option value="spam">Spam hoặc quảng cáo</option>
          <option value="rights">Vi phạm quyền hình ảnh</option>
          <option value="other">Lý do khác</option>
        </select>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="outline" size="sm" onClick={onClose}>
            Hủy
          </Button>
          <Button size="sm" type="submit">
            Gửi báo cáo
          </Button>
        </div>
      </form>
    </div>
  );
}

export default function OutfitPostDetail() {
  const { postId } = useParams();
  const navigate = useNavigate();
  const post = communityPosts.find((item) => item.id === postId);
  const [likedPosts, setLikedPosts] = useState({});
  const [savedPosts, setSavedPosts] = useState({});
  const [reportOpen, setReportOpen] = useState(false);
  const [notice, setNotice] = useState("");
  const [commentsByPost, setCommentsByPost] = useState({});
  const liked = Boolean(likedPosts[postId]);
  const saved = Boolean(savedPosts[postId]);
  const comments =
    commentsByPost[postId] || (post ? communityComments[post.id] || [] : []);

  const totalComments = useMemo(
    () => (post ? post.comments + comments.length - (communityComments[post.id]?.length || 0) : 0),
    [comments.length, post],
  );

  if (!post) {
    return (
      <div className="mx-auto max-w-2xl px-5 py-20 text-center">
        <p className="text-xs font-semibold tracking-wider text-primary">
          CỘNG ĐỒNG FASHIONAI
        </p>
        <h1 className="mt-3 font-serif text-3xl font-bold">
          Không tìm thấy bài đăng
        </h1>
        <p className="mt-3 text-sm text-muted">
          Bài đăng có thể đã bị xóa hoặc đường dẫn không chính xác.
        </p>
        <Button to="/community" variant="outline" className="mt-6">
          Quay lại cộng đồng
        </Button>
      </div>
    );
  }

  async function sharePost() {
    const shareUrl = `${window.location.origin}/community/${post.id}`;
    try {
      if (navigator.share) {
        await navigator.share({
          title: post.title,
          text: post.description,
          url: shareUrl,
        });
        setNotice("Đã mở tùy chọn chia sẻ.");
      } else if (navigator.clipboard) {
        await navigator.clipboard.writeText(shareUrl);
        setNotice("Đã sao chép liên kết bài đăng.");
      } else {
        setNotice("Trình duyệt này chưa hỗ trợ chia sẻ liên kết.");
      }
    } catch (error) {
      if (error.name !== "AbortError")
        setNotice("Không thể chia sẻ lúc này. Vui lòng thử lại.");
    }
  }

  function addComment(text) {
    setCommentsByPost((current) => ({
      ...current,
      [post.id]: [
        ...(current[post.id] || communityComments[post.id] || []),
        {
          id: `${post.id}-local-${Date.now()}`,
          author: "Minh Anh",
          initials: "MA",
          postedLabel: "Vừa xong",
          text,
        },
      ],
    }));
    setNotice("Bình luận đã được thêm vào giao diện demo, chưa lưu lên máy chủ.");
  }

  return (
    <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
      <nav aria-label="Breadcrumb" className="mb-4 text-xs text-muted">
        <Link to="/community" className="hover:text-primary">
          Cộng đồng
        </Link>
        <span className="mx-2">/</span>
        <span>Outfit</span>
        <span className="mx-2">/</span>
        <span aria-current="page" className="text-ink">
          Chi tiết bài đăng
        </span>
      </nav>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 border-b border-line pb-4">
        <div className="min-w-0">
          <h1 className="font-serif text-2xl font-bold sm:text-3xl">
            {post.title || `Outfit ${post.style}`}
          </h1>
          <div className="mt-2 flex flex-wrap gap-2">
            {[...(post.styles || [post.style]), post.occasion].map((tag) => (
              <span
                key={tag}
                className="rounded-full bg-primary-soft px-2.5 py-1 text-[11px] text-primary"
              >
                {tag}
              </span>
            ))}
          </div>
        </div>
        <button
          type="button"
          onClick={() => setReportOpen(true)}
          className="inline-flex min-h-10 shrink-0 items-center gap-2 rounded-md px-3 text-xs text-muted hover:bg-white hover:text-primary focus-visible:outline-2 focus-visible:outline-primary"
        >
          <Flag size={15} aria-hidden="true" />
          Báo cáo bài đăng
        </button>
      </div>

      {notice && (
        <div
          role="status"
          className="mb-4 flex items-center justify-between gap-3 rounded-md border border-line bg-white px-4 py-3 text-sm"
        >
          <span>{notice}</span>
          <button
            type="button"
            onClick={() => setNotice("")}
            aria-label="Đóng thông báo"
            className="grid size-8 place-items-center rounded text-muted hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
          >
            <X size={16} aria-hidden="true" />
          </button>
        </div>
      )}

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.55fr)_minmax(320px,0.9fr)]">
        <main className="min-w-0">
          <OutfitGallery post={post} />
          <OutfitComments
            comments={comments}
            totalComments={totalComments}
            onSubmit={addComment}
          />
          <button
            type="button"
            onClick={() => navigate("/community")}
            className="mt-4 inline-flex min-h-10 items-center gap-2 px-1 text-xs font-medium text-primary focus-visible:outline-2 focus-visible:outline-primary"
          >
            <ArrowLeft size={15} aria-hidden="true" />
            Quay lại cộng đồng
          </button>
        </main>

        <aside className="space-y-4 lg:sticky lg:top-5">
          <section className="rounded-lg border border-line bg-white p-4 sm:p-5">
            <div className="flex items-center gap-3">
              <span className="grid size-10 shrink-0 place-items-center rounded-full bg-primary-soft text-xs font-semibold text-primary">
                {post.initials}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-sm font-semibold">
                  {post.author}
                </span>
                <span className="mt-1 block text-[11px] text-muted">
                  {post.postedLabel}
                </span>
              </span>
              <button
                type="button"
                onClick={() =>
                  setNotice("Tùy chọn bài đăng chỉ hoạt động ở chế độ demo.")
                }
                className="grid size-9 place-items-center rounded-md text-muted hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
                aria-label="Tùy chọn bài đăng"
              >
                <MoreHorizontal size={19} aria-hidden="true" />
              </button>
            </div>
            <h2 className="mt-4 text-base font-semibold">
              {post.title || `Outfit ${post.style}`}
            </h2>
            <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6 text-neutral">
              {post.description}
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {(post.styles || [post.style]).map((style) => (
                <span
                  key={style}
                  className="rounded-full bg-primary-soft px-2.5 py-1 text-[11px] text-primary"
                >
                  {style}
                </span>
              ))}
              <span className="rounded-full bg-neutral-soft px-2.5 py-1 text-[11px] text-neutral">
                {post.occasion}
              </span>
            </div>
            <div className="mt-4 flex items-center justify-between border-y border-divider py-2">
              <button
                type="button"
                onClick={() =>
                  setLikedPosts((current) => ({
                    ...current,
                    [post.id]: !current[post.id],
                  }))
                }
                aria-pressed={liked}
                className={`inline-flex min-h-10 items-center gap-2 rounded px-2 text-xs focus-visible:outline-2 focus-visible:outline-primary ${liked ? "text-primary" : "text-neutral"}`}
              >
                <Heart
                  size={17}
                  fill={liked ? "currentColor" : "none"}
                  aria-hidden="true"
                />
                {post.likes + Number(liked)} lượt thích
              </button>
              <a
                href="#comments"
                className="inline-flex min-h-10 items-center gap-2 rounded px-2 text-xs text-neutral focus-visible:outline-2 focus-visible:outline-primary"
              >
                <MessageCircle size={17} aria-hidden="true" />
                {totalComments} bình luận
              </a>
            </div>
            <div className="mt-2 flex items-center gap-2">
              <button
                type="button"
                onClick={() =>
                  setSavedPosts((current) => ({
                    ...current,
                    [post.id]: !current[post.id],
                  }))
                }
                aria-pressed={saved}
                className={`inline-flex min-h-10 flex-1 items-center justify-center gap-2 rounded-md border border-line text-xs focus-visible:outline-2 focus-visible:outline-primary ${saved ? "text-primary" : "text-neutral"}`}
              >
                {saved ? (
                  <BookmarkCheck size={16} aria-hidden="true" />
                ) : (
                  <Bookmark size={16} aria-hidden="true" />
                )}
                {saved ? "Đã lưu" : "Lưu outfit"}
              </button>
              <button
                type="button"
                onClick={sharePost}
                className="inline-flex min-h-10 flex-1 items-center justify-center gap-2 rounded-md border border-line text-xs text-neutral focus-visible:outline-2 focus-visible:outline-primary"
              >
                <Share2 size={16} aria-hidden="true" />
                Chia sẻ
              </button>
            </div>
          </section>

          <OutfitProductList products={post.products || []} />

          <section className="rounded-lg border border-line bg-primary-soft p-4">
            <Sparkles size={18} className="text-primary" aria-hidden="true" />
            <h2 className="mt-3 text-sm font-semibold">Thích phong cách này?</h2>
            <p className="mt-2 text-xs leading-5 text-muted">
              Khám phá thêm cách phối đồ phù hợp với phong cách của bạn cùng
              FashionAI Stylist.
            </p>
            <Button
              to="/ai-stylist"
              variant="primary"
              size="sm"
              className="mt-4"
            >
              Khám phá outfit tương tự
            </Button>
            <p className="mt-2 text-[10px] leading-4 text-muted">
              Gợi ý AI hiện dùng dữ liệu mẫu, chưa phân tích outfit thật.
            </p>
          </section>
        </aside>
      </div>

      <ReportDialog
        open={reportOpen}
        onClose={() => setReportOpen(false)}
        onSubmit={() => {
          setReportOpen(false);
          setNotice("Đây là bản demo; báo cáo chưa được gửi lên máy chủ.");
        }}
      />
    </div>
  );
}
