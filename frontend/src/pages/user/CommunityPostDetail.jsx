import { useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import {
  AlertCircle,
  Bookmark,
  CheckCircle2,
  ChevronDown,
  Flag,
  Heart,
  MessageCircle,
  Send,
  Sparkles,
  Store,
  UserRoundPlus,
  X,
} from "lucide-react";
import Badge from "../../components/common/Badge";
import Button from "../../components/common/Button";
import Card from "../../components/common/Card";
import Input from "../../components/common/Input";
import Select from "../../components/common/Select";
import { ProductTile } from "../../components/community/CommunityPostCard";
import { useCommunity } from "../../contexts/CommunityContext";
import { submitModerationReport } from "../../services/moderationService";

const reportReasons = [
  "Spam hoặc nội dung gây hiểu lầm",
  "Ngôn từ xúc phạm hoặc quấy rối",
  "Nội dung không phù hợp",
  "Vi phạm quyền sở hữu hình ảnh",
  "Khác",
];

const formatPrice = (price) => new Intl.NumberFormat("vi-VN").format(price);

function getCommentTime(dateValue) {
  const minutes = Math.max(
    0,
    Math.floor((Date.now() - new Date(dateValue).getTime()) / 60000),
  );
  if (minutes < 1) return "Vừa xong";
  if (minutes < 60) return `${minutes} phút trước`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours} giờ trước`;
  return new Intl.DateTimeFormat("vi-VN", {
    day: "numeric",
    month: "short",
  }).format(new Date(dateValue));
}

function CommentItem({
  comment,
  creators,
  likedCommentIds,
  toggleCommentLike,
  onReply,
  onReport,
  depth = 0,
}) {
  const [replying, setReplying] = useState(false);
  const [replyText, setReplyText] = useState("");
  const author = creators.find((creator) => creator.id === comment.authorId);
  if (!author) return null;

  function submitReply(event) {
    event.preventDefault();
    const text = replyText.trim();
    if (!text) return;
    onReply(comment.id, text);
    setReplyText("");
    setReplying(false);
  }

  const isLiked = likedCommentIds.includes(comment.id);

  return (
    <article className={depth ? "ml-8 border-l border-line pl-3 sm:ml-10" : ""}>
      <div className="flex items-start gap-2.5 py-3">
        <img
          src={author.avatar}
          alt=""
          className="size-8 shrink-0 rounded-full object-cover"
          loading="lazy"
        />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
            <p className="text-xs font-semibold text-ink">
              {author.name}
              {author.id === "current-user" && (
                <span className="font-normal text-muted"> · Tác giả</span>
              )}
            </p>
            <time className="text-[10px] text-muted">
              {getCommentTime(comment.createdAt)}
            </time>
          </div>
          <p className="mt-1 whitespace-pre-wrap text-xs leading-5 text-ink">
            {comment.text}
          </p>
          <div className="mt-1.5 flex flex-wrap items-center gap-3 text-[10px]">
            <button
              type="button"
              onClick={() => toggleCommentLike(comment.id)}
              aria-pressed={isLiked}
              aria-label={isLiked ? "Bỏ thích bình luận" : "Thích bình luận"}
              className={`inline-flex items-center gap-1 hover:text-primary ${isLiked ? "font-semibold text-primary" : "text-muted"}`}
            >
              <Heart
                size={12}
                fill={isLiked ? "currentColor" : "none"}
                aria-hidden="true"
              />
              {isLiked ? "Đã thích" : "Thích"}
              {comment.likeCount ? ` · ${comment.likeCount}` : ""}
            </button>
            {!depth && (
              <button
                type="button"
                onClick={() => setReplying((current) => !current)}
                className="text-muted hover:text-primary"
              >
                Trả lời
              </button>
            )}
            <button
              type="button"
              onClick={() => onReport(comment)}
              className="text-muted hover:text-danger"
            >
              Báo cáo
            </button>
          </div>
          {replying && (
            <form
              onSubmit={submitReply}
              className="mt-3 flex items-start gap-2"
            >
              <Input
                label={`Trả lời ${author.name}`}
                placeholder="Viết câu trả lời…"
                value={replyText}
                onChange={(event) => setReplyText(event.target.value)}
                maxLength={500}
              />
              <Button
                type="submit"
                size="sm"
                className="mt-6 shrink-0"
                icon={<Send size={13} aria-hidden="true" />}
                aria-label="Gửi trả lời"
              >
                Gửi
              </Button>
            </form>
          )}
        </div>
      </div>
      {Array.isArray(comment.replies) &&
        comment.replies.map((reply) => (
          <CommentItem
            key={reply.id}
            comment={reply}
            creators={creators}
            likedCommentIds={likedCommentIds}
            toggleCommentLike={toggleCommentLike}
            onReply={onReply}
            onReport={onReport}
            depth={depth + 1}
          />
        ))}
    </article>
  );
}

function ReportDialog({ reportTarget, onClose, onSubmitted }) {
  const [reason, setReason] = useState(reportReasons[0]);
  const [details, setDetails] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  function submitReport(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      submitModerationReport({
        targetType: reportTarget.targetType,
        targetId: reportTarget.targetId,
        targetText: reportTarget.targetText,
        postId: reportTarget.post.id,
        postTitle: reportTarget.post.title,
        postImage: reportTarget.post.image,
        authorName: reportTarget.targetAuthorName,
        postAuthorName: reportTarget.creator.name,
        reason,
        details: details.trim(),
      });
      onSubmitted();
    } catch (submitError) {
      setError(
        submitError instanceof Error
          ? submitError.message
          : "Không thể gửi báo cáo. Hãy thử lại.",
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !saving) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="report-dialog-title"
        className="w-full max-w-md rounded-lg bg-white p-5 shadow-xl"
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2
              id="report-dialog-title"
              className="font-serif text-xl font-bold"
            >
              Báo cáo{" "}
              {reportTarget.targetType === "comment" ? "bình luận" : "bài đăng"}
            </h2>
            <p className="mt-1 text-xs text-muted">
              Báo cáo sẽ được gửi tới khu vực kiểm duyệt cộng đồng.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={saving}
            aria-label="Đóng biểu mẫu báo cáo"
            className="grid size-8 shrink-0 place-items-center rounded-full border border-line text-muted hover:text-ink"
          >
            <X size={16} />
          </button>
        </div>
        <form onSubmit={submitReport} className="mt-5 space-y-4">
          <Select
            label="Lý do báo cáo"
            options={reportReasons}
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
          <div>
            <label
              htmlFor="report-details"
              className="mb-2 block text-xs font-semibold text-ink"
            >
              Thông tin bổ sung (không bắt buộc)
            </label>
            <textarea
              id="report-details"
              value={details}
              onChange={(event) => setDetails(event.target.value)}
              maxLength={500}
              className="min-h-24 w-full rounded-md border border-line px-3 py-2.5 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
            />
          </div>
          {error && (
            <p
              role="alert"
              className="flex items-start gap-2 text-xs text-danger"
            >
              <AlertCircle size={15} className="mt-0.5 shrink-0" />
              {error}
            </p>
          )}
          <div className="flex justify-end gap-2 border-t border-line pt-4">
            <Button
              type="button"
              variant="outline"
              onClick={onClose}
              disabled={saving}
            >
              Hủy
            </Button>
            <Button type="submit" loading={saving}>
              Gửi báo cáo
            </Button>
          </div>
        </form>
      </section>
    </div>
  );
}

export default function CommunityPostDetail() {
  const { postId } = useParams();
  const location = useLocation();
  const {
    posts,
    creators,
    followingIds,
    likedIds,
    savedIds,
    likedCommentIds,
    status,
    error,
    toggleFollow,
    toggleLike,
    toggleSave,
    addComment,
    addReply,
    toggleCommentLike,
  } = useCommunity();
  const [comment, setComment] = useState("");
  const [commentError, setCommentError] = useState("");
  const [sortOrder, setSortOrder] = useState("newest");
  const [visibleComments, setVisibleComments] = useState(4);
  const [activeProductId, setActiveProductId] = useState("");
  const [reportTarget, setReportTarget] = useState(null);
  const [reportSuccess, setReportSuccess] = useState("");

  const post = posts.find((item) => item.id === postId);
  const creator = creators.find((item) => item.id === post?.authorId);
  const comments = post?.comments || [];
  const sortedComments = [...comments].sort((a, b) =>
    sortOrder === "newest"
      ? new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime()
      : new Date(a.createdAt).getTime() - new Date(b.createdAt).getTime(),
  );
  const visibleCommentItems = sortedComments.slice(0, visibleComments);
  const totalProducts = (post?.products || []).reduce(
    (total, product) => total + product.price,
    0,
  );
  const coverPhoto =
    post?.images?.find((image) => image.id === post.coverPhotoId) ||
    post?.images?.[0];
  const postImage = coverPhoto?.dataUrl || post?.image;
  const productPositions = [
    { left: "24%", top: "27%" },
    { left: "58%", top: "53%" },
    { left: "44%", top: "78%" },
    { left: "72%", top: "36%" },
    { left: "31%", top: "64%" },
    { left: "65%", top: "78%" },
  ];

  if (status === "loading") {
    return (
      <div className="mx-auto max-w-5xl px-5 py-16 text-center text-sm text-muted">
        Đang tải bài viết…
      </div>
    );
  }
  if (status === "error") {
    return (
      <div className="mx-auto max-w-3xl px-5 py-12">
        <Card
          role="alert"
          className="flex items-start gap-3 text-sm text-danger"
        >
          <AlertCircle size={18} />
          {error}
        </Card>
      </div>
    );
  }
  if (!post || !creator) {
    return (
      <div className="mx-auto max-w-3xl px-5 py-12">
        <Card className="text-center">
          <div className="mx-auto mb-3 grid size-11 place-items-center rounded-full bg-neutral-soft text-muted">
            <MessageCircle size={20} aria-hidden="true" />
          </div>
          <h1 className="font-serif text-2xl font-bold">
            Bài đăng không còn khả dụng
          </h1>
          <p className="mt-2 text-sm text-muted">
            Bài viết không tồn tại hoặc đã được gỡ khỏi cộng đồng.
          </p>
          <Button to="/community" variant="outline" className="mt-5">
            Về bảng tin
          </Button>
        </Card>
      </div>
    );
  }

  function submitComment(event) {
    event.preventDefault();
    const text = comment.trim();
    if (!text) {
      setCommentError("Nhập nội dung bình luận trước khi gửi.");
      return;
    }
    addComment(post.id, text);
    setComment("");
    setCommentError("");
    setVisibleComments((current) => Math.max(current, comments.length + 1));
  }

  function submitReply(commentId, text) {
    addReply(post.id, commentId, text);
  }

  function showReportDialog(targetType, target = null) {
    const targetAuthor = target
      ? creators.find((person) => person.id === target.authorId)
      : creator;
    setReportTarget({
      targetType,
      targetId: target?.id || post.id,
      targetText: target?.text || post.caption,
      targetAuthorName: targetAuthor?.name || creator.name,
      post,
      creator,
    });
  }

  function handleReportSubmitted() {
    setReportTarget(null);
    setReportSuccess("Báo cáo đã được gửi tới bộ phận kiểm duyệt.");
  }

  return (
    <div className="mx-auto max-w-[1240px] px-4 py-7 sm:px-7 lg:px-10 lg:py-9">
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div>
          <nav aria-label="Đường dẫn" className="mb-2 text-[10px] text-muted">
            <Link to="/community" className="hover:text-primary">
              Cộng đồng
            </Link>
            <span className="mx-1.5">/</span>
            <span>{post.styles?.[0] || "Outfit"}</span>
          </nav>
          <h1 className="font-serif text-2xl font-bold text-ink sm:text-3xl">
            {post.title}
          </h1>
          <p className="mt-1.5 text-xs text-muted">
            {creator.name} ·{" "}
            {new Intl.DateTimeFormat("vi-VN", {
              day: "numeric",
              month: "long",
              year: "numeric",
            }).format(new Date(post.createdAt))}
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          icon={<Flag size={14} aria-hidden="true" />}
          onClick={() => showReportDialog("post")}
        >
          Báo cáo bài đăng
        </Button>
      </div>

      {location.state?.created && (
        <div
          role="status"
          className="mb-4 rounded-lg border border-success/20 bg-success-soft px-4 py-3 text-sm text-success"
        >
          Bài đăng của bạn đã được tạo thành công.
        </div>
      )}
      {reportSuccess && (
        <div
          role="status"
          className="mb-4 flex items-center gap-2 rounded-lg border border-success/20 bg-success-soft px-4 py-3 text-xs text-success"
        >
          <CheckCircle2 size={16} />
          {reportSuccess}
        </div>
      )}

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.35fr)_minmax(320px,0.9fr)]">
        <div className="space-y-4">
          <Card className="overflow-hidden p-0">
            <div className="relative bg-neutral-soft">
              <img
                src={postImage}
                alt={post.title}
                className="max-h-[78vh] min-h-80 w-full object-contain sm:min-h-[520px]"
              />
              {postImage &&
                post.products.map((product, index) => {
                  const position = product.position || productPositions[index];
                  const active = activeProductId === product.id;
                  return (
                    <div
                      key={product.id}
                      className="absolute z-10 -translate-x-1/2 -translate-y-1/2"
                      style={position}
                    >
                      <button
                        type="button"
                        onClick={() =>
                          setActiveProductId(active ? "" : product.id)
                        }
                        aria-expanded={active}
                        className="flex max-w-[190px] items-center gap-1.5 rounded-md border border-line bg-white/95 px-2 py-1.5 text-left text-[10px] font-semibold text-ink shadow-md backdrop-blur transition hover:border-primary"
                      >
                        <Store size={12} className="shrink-0 text-primary" />
                        <span className="min-w-0 truncate">
                          {product.name} · {formatPrice(product.price)} ₫
                        </span>
                      </button>
                      {active && (
                        <div className="absolute top-full left-0 z-20 mt-2 w-64 rounded-lg border border-line bg-white p-2 shadow-xl">
                          <ProductTile product={product} />
                        </div>
                      )}
                    </div>
                  );
                })}
            </div>
            {post.images?.length > 1 && (
              <div className="flex gap-2 overflow-x-auto border-t border-line p-3">
                {post.images.map((image) => (
                  <img
                    key={image.id}
                    src={image.dataUrl}
                    alt={image.name}
                    className={`size-14 shrink-0 rounded object-cover ${image.id === (coverPhoto?.id || post.coverPhotoId) ? "ring-2 ring-primary" : ""}`}
                  />
                ))}
              </div>
            )}
          </Card>

          <Card id="comments" className="scroll-mt-5 p-4 sm:p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="flex items-center gap-2 text-sm font-semibold">
                <MessageCircle
                  size={17}
                  className="text-primary"
                  aria-hidden="true"
                />
                Bình luận ({post.commentCount})
              </h2>
              <Select
                label="Sắp xếp bình luận"
                value={sortOrder}
                onChange={(event) => setSortOrder(event.target.value)}
                options={[
                  { value: "oldest", label: "Cũ nhất" },
                  { value: "newest", label: "Mới nhất" },
                ]}
                className="flex items-center gap-2 [&_label]:mb-0 [&_label]:whitespace-nowrap [&_label]:text-[10px] [&_select]:w-auto [&_select]:py-1.5 [&_select]:text-[10px]"
              />
            </div>
            <form
              onSubmit={submitComment}
              className="mt-4 flex items-start gap-2"
            >
              <div className="min-w-0 flex-1">
                <Input
                  label="Viết bình luận"
                  placeholder="Chia sẻ suy nghĩ của bạn về outfit này…"
                  value={comment}
                  onChange={(event) => {
                    setComment(event.target.value);
                    if (commentError) setCommentError("");
                  }}
                  error={commentError}
                  maxLength={500}
                />
              </div>
              <Button
                type="submit"
                size="sm"
                className="mt-6 shrink-0"
                icon={<Send size={14} aria-hidden="true" />}
                aria-label="Gửi bình luận"
              >
                Gửi bình luận
              </Button>
            </form>
            {comments.length > 0 ? (
              <div className="mt-3 divide-y divide-line">
                {visibleCommentItems.map((item) => (
                  <CommentItem
                    key={item.id}
                    comment={item}
                    creators={creators}
                    likedCommentIds={likedCommentIds}
                    toggleCommentLike={toggleCommentLike}
                    onReply={submitReply}
                    onReport={(target) => showReportDialog("comment", target)}
                  />
                ))}
              </div>
            ) : (
              <div className="py-8 text-center">
                <MessageCircle
                  size={22}
                  className="mx-auto mb-2 text-muted"
                  aria-hidden="true"
                />
                <p className="text-xs text-muted">
                  Chưa có bình luận. Hãy chia sẻ cảm nhận đầu tiên.
                </p>
              </div>
            )}
            {visibleComments < sortedComments.length && (
              <Button
                variant="outline"
                size="sm"
                className="mt-3"
                onClick={() => setVisibleComments((current) => current + 5)}
                icon={<ChevronDown size={14} aria-hidden="true" />}
              >
                Xem thêm {sortedComments.length - visibleComments} bình luận
              </Button>
            )}
          </Card>
        </div>

        <aside className="space-y-4 lg:sticky lg:top-5">
          <Card className="p-4 sm:p-5">
            <div className="flex items-center gap-3">
              <img
                src={creator.avatar}
                alt=""
                className="size-10 rounded-full object-cover"
              />
              <div className="min-w-0 flex-1">
                <p className="truncate text-xs font-semibold text-ink">
                  {creator.name}
                </p>
                <p className="text-[10px] text-muted">
                  {creator.handle} · {getCommentTime(post.createdAt)}
                </p>
              </div>
              {creator.id !== "current-user" && (
                <Button
                  variant={
                    followingIds.includes(creator.id) ? "outline" : "ghost"
                  }
                  size="sm"
                  icon={<UserRoundPlus size={13} aria-hidden="true" />}
                  onClick={() => toggleFollow(creator.id)}
                  aria-label={`${followingIds.includes(creator.id) ? "Bỏ theo dõi" : "Theo dõi"} ${creator.name}`}
                >
                  {followingIds.includes(creator.id)
                    ? "Đang theo dõi"
                    : "Theo dõi"}
                </Button>
              )}
            </div>
            <h2 className="mt-4 font-serif text-lg font-bold text-ink">
              {post.title}
            </h2>
            <p className="mt-2 whitespace-pre-wrap text-xs leading-5 text-muted">
              {post.caption}
            </p>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {post.styles?.map((style) => (
                <Badge key={style} variant="primary">
                  {style}
                </Badge>
              ))}
              {post.hashtags.map((tag) => (
                <Badge key={tag} variant="neutral">
                  #{tag}
                </Badge>
              ))}
            </div>
            <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-3">
              <Button
                variant={likedIds.includes(post.id) ? "outline" : "ghost"}
                size="sm"
                icon={
                  <Heart
                    size={15}
                    fill={likedIds.includes(post.id) ? "currentColor" : "none"}
                  />
                }
                onClick={() => toggleLike(post.id)}
                aria-pressed={likedIds.includes(post.id)}
                className={likedIds.includes(post.id) ? "text-primary" : ""}
              >
                {likedIds.includes(post.id) ? "Đã thích" : "Thích"} ·{" "}
                {post.likeCount}
              </Button>
              <Button
                variant={savedIds.includes(post.id) ? "outline" : "ghost"}
                size="sm"
                icon={
                  <Bookmark
                    size={15}
                    fill={savedIds.includes(post.id) ? "currentColor" : "none"}
                  />
                }
                onClick={() => toggleSave(post.id)}
                aria-pressed={savedIds.includes(post.id)}
              >
                {savedIds.includes(post.id) ? "Đã lưu" : "Lưu"}
              </Button>
              <span className="ml-auto text-[10px] text-muted">
                {new Intl.DateTimeFormat("vi-VN", {
                  day: "numeric",
                  month: "numeric",
                  year: "numeric",
                }).format(new Date(post.createdAt))}
              </span>
            </div>
          </Card>

          <Card className="p-4 sm:p-5">
            <div className="mb-3 flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-ink">
                Mua các món trong outfit
              </h2>
              <Store size={16} className="text-primary" aria-hidden="true" />
            </div>
            {post.products.length ? (
              <div className="space-y-2.5">
                {post.products.map((product) => (
                  <div
                    key={product.id}
                    className="rounded-md border border-line p-2"
                  >
                    <ProductTile product={product} />
                  </div>
                ))}
              </div>
            ) : (
              <p className="py-4 text-center text-xs text-muted">
                Bài đăng này chưa gắn sản phẩm.
              </p>
            )}
            {post.products.length > 0 && (
              <>
                <div className="mt-3 flex items-center justify-between border-t border-line pt-3 text-xs">
                  <span className="font-semibold">Tổng giá tham khảo</span>
                  <span className="font-bold text-ink">
                    {formatPrice(totalProducts)} ₫
                  </span>
                </div>
                <p className="mt-2 text-[10px] leading-4 text-muted">
                  Giá và tình trạng sản phẩm có thể thay đổi theo cửa hàng. Liên
                  kết mang tính minh họa; một số sản phẩm có thể được tài trợ.
                </p>
              </>
            )}
          </Card>

          <Card className="border-primary/15 bg-primary-soft/60 p-4 sm:p-5">
            <h2 className="text-sm font-semibold text-ink">
              Tìm outfit phù hợp với bạn
            </h2>
            <p className="mt-1.5 text-xs leading-5 text-muted">
              Dùng hồ sơ phong cách để nhận đề xuất theo ngân sách và dịp sử
              dụng.
            </p>
            <Button
              to="/ai-stylist"
              size="sm"
              className="mt-3"
              icon={<Sparkles size={14} aria-hidden="true" />}
            >
              Thử AI Stylist
            </Button>
          </Card>
        </aside>
      </div>

      {reportTarget && (
        <ReportDialog
          reportTarget={reportTarget}
          onClose={() => setReportTarget(null)}
          onSubmitted={handleReportSubmitted}
        />
      )}
    </div>
  );
}
