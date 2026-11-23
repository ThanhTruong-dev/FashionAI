import getCommentTime from "../../utils/getCommentTime";
import formatPrice from "../../utils/formatPrice";
import CommentItem from "../../components/community/CommentItem";
import { useState, useEffect, useRef } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import {
  AlertCircle,
  Bookmark,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Edit2,
  Flag,
  Heart,
  ImagePlus,
  Images,
  MessageCircle,
  Send,
  Sparkles,
  Store,
  Trash2,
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
import { emptyImage, isCurrentUserId } from "../../services/communityService";
import { submitModerationReport } from "../../services/moderationService";
import { useAuth } from "../../hooks/useAuth";

const reportReasons = [
  "Spam hoặc nội dung gây hiểu lầm",
  "Ngôn từ xúc phạm hoặc quấy rối",
  "Nội dung không phù hợp",
  "Vi phạm quyền sở hữu hình ảnh",
  "Khác",
];


function ReportDialog({ reportTarget, onClose, onSubmitted }) {
  const { session } = useAuth();
  const [reason, setReason] = useState(reportReasons[0]);
  const [details, setDetails] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function submitReport(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      await submitModerationReport({
        reporterId: session?.id || null,
        reporterName: session?.name?.trim() || (session ? "Tài khoản demo chưa có tên" : "Khách (chưa đăng nhập)"),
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

const MAX_EDIT_IMAGES = 6;
const MAX_EDIT_IMAGE_BYTES = 260 * 1024;

async function compressEditImage(file) {
  const bitmap = await createImageBitmap(file);
  try {
    let scale = Math.min(1, 1440 / Math.max(bitmap.width, bitmap.height));
    for (let attempt = 0; attempt < 4; attempt += 1) {
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(bitmap.width * scale));
      canvas.height = Math.max(1, Math.round(bitmap.height * scale));
      const ctx = canvas.getContext("2d");
      if (!ctx) throw new Error("Trình duyệt không thể xử lý ảnh này.");
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      for (const quality of [0.84, 0.74, 0.64, 0.54]) {
        const blob = await new Promise((resolve, reject) => {
          canvas.toBlob(
            (res) => (res ? resolve(res) : reject(new Error("Không thể tối ưu ảnh đã chọn."))),
            "image/jpeg",
            quality,
          );
        });
        if (blob.size <= MAX_EDIT_IMAGE_BYTES) {
          return await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(String(reader.result || ""));
            reader.onerror = () => reject(new Error("Không thể đọc ảnh đã chọn."));
            reader.readAsDataURL(blob);
          });
        }
      }
      scale *= 0.76;
    }
    throw new Error("Ảnh quá lớn sau khi tối ưu. Hãy chọn ảnh nhẹ hơn.");
  } finally {
    bitmap.close();
  }
}

function EditPostDialog({ post, currentImage, onClose, onSaved }) {
  const fileRef = useRef(null);
  const [caption, setCaption] = useState(post.caption || post.title || "");
  const [photos, setPhotos] = useState(() => {
    const existing = (post.images || []).filter((img) => img?.dataUrl && img.dataUrl !== emptyImage);
    if (existing.length > 0) {
      return existing.map((img, idx) => ({ id: img.id || `existing-${idx}`, dataUrl: img.dataUrl }));
    }
    return currentImage && currentImage !== emptyImage
      ? [{ id: "cover-0", dataUrl: currentImage }]
      : [];
  });
  const [photosDirty, setPhotosDirty] = useState(false);
  const [processingPhotos, setProcessingPhotos] = useState(false);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function handleSelectImages(event) {
    let files = Array.from(event.target.files || []);
    event.target.value = "";
    if (!files.length) return;
    const allowed = ["image/jpeg", "image/png", "image/webp"];
    const invalid = files.find((file) => !allowed.includes(file.type) || file.size > 10 * 1024 * 1024);
    if (invalid) {
      setError(!allowed.includes(invalid.type) ? "Chỉ hỗ trợ ảnh JPG, PNG hoặc WebP." : "Mỗi ảnh tối đa 10 MB.");
      return;
    }
    const remaining = MAX_EDIT_IMAGES - photos.length;
    if (remaining <= 0) {
      setError(`Mỗi bài đăng tối đa ${MAX_EDIT_IMAGES} ảnh.`);
      return;
    }
    if (files.length > remaining) files = files.slice(0, remaining);

    setProcessingPhotos(true);
    setError("");
    try {
      const added = await Promise.all(
        files.map(async (file) => ({
          id: `new-${crypto.randomUUID()}`,
          dataUrl: await compressEditImage(file),
        })),
      );
      setPhotos((current) => [...current, ...added]);
      setPhotosDirty(true);
    } catch (err) {
      setError(err?.message || "Không xử lý được ảnh đã chọn.");
    } finally {
      setProcessingPhotos(false);
    }
  }

  function removePhotoAt(index) {
    if (photos.length <= 1) {
      setError("Bài đăng cần giữ lại ít nhất 1 ảnh.");
      return;
    }
    setPhotos((current) => current.filter((_, idx) => idx !== index));
    setPhotosDirty(true);
    setError("");
  }

  function makeCoverAt(index) {
    if (index === 0) return;
    setPhotos((current) => {
      const next = [...current];
      const [picked] = next.splice(index, 1);
      return [picked, ...next];
    });
    setPhotosDirty(true);
  }

  async function submitEdit(event) {
    event.preventDefault();
    const trimmed = caption.trim();
    if (!trimmed) {
      setError("Nội dung bài đăng không được để trống.");
      return;
    }
    if (photosDirty && photos.length === 0) {
      setError("Bài đăng cần ít nhất 1 ảnh.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      await onSaved({
        caption: trimmed,
        ...(photosDirty ? { imageUrls: photos.map((p) => p.dataUrl) } : {}),
      });
      onClose();
    } catch (err) {
      setError(err?.response?.data?.message || err?.message || "Không thể cập nhật bài đăng.");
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
        aria-labelledby="edit-post-dialog-title"
        className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-xl bg-white p-5 shadow-2xl"
      >
        <div className="flex items-start justify-between gap-3 border-b border-line pb-3">
          <div>
            <h2 id="edit-post-dialog-title" className="font-serif text-xl font-bold text-ink">
              Chỉnh sửa bài đăng
            </h2>
            <p className="mt-1 text-xs text-muted">
              Cập nhật nội dung mô tả và quản lý danh sách ảnh (tối đa {MAX_EDIT_IMAGES} ảnh).
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={saving}
            aria-label="Đóng chỉnh sửa bài đăng"
            className="grid size-8 shrink-0 place-items-center rounded-full border border-line text-muted hover:text-ink"
          >
            <X size={16} />
          </button>
        </div>

        <form onSubmit={submitEdit} className="mt-4 space-y-4">
          <div>
            <label htmlFor="edit-post-caption" className="mb-1.5 block text-xs font-semibold text-ink">
              Nội dung bài đăng
            </label>
            <textarea
              id="edit-post-caption"
              value={caption}
              onChange={(event) => setCaption(event.target.value)}
              maxLength={2000}
              rows={4}
              className="w-full rounded-lg border border-line px-3 py-2.5 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
              placeholder="Chia sẻ câu chuyện phối đồ của bạn…"
            />
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs font-semibold text-ink">
                Ảnh bài đăng ({photos.length}/{MAX_EDIT_IMAGES})
              </span>
              {photos.length < MAX_EDIT_IMAGES && (
                <button
                  type="button"
                  onClick={() => fileRef.current?.click()}
                  disabled={saving || processingPhotos}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline disabled:opacity-50"
                >
                  <ImagePlus size={14} aria-hidden="true" />
                  {processingPhotos ? "Đang tối ưu ảnh…" : `Thêm ảnh (còn ${MAX_EDIT_IMAGES - photos.length})`}
                </button>
              )}
            </div>
            <input
              ref={fileRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              onChange={handleSelectImages}
              className="sr-only"
            />
            <div className="grid grid-cols-3 gap-2.5">
              {photos.map((photo, index) => (
                <div
                  key={photo.id}
                  className={`relative overflow-hidden rounded-lg border bg-[#f6f3ee] ${index === 0 ? "border-primary ring-1 ring-primary" : "border-line"}`}
                >
                  <img
                    src={photo.dataUrl}
                    alt={`Ảnh ${index + 1}`}
                    className="aspect-[4/5] w-full object-contain"
                    onError={(e) => { e.currentTarget.src = emptyImage; }}
                  />
                  {index === 0 ? (
                    <span className="absolute top-1.5 left-1.5 rounded bg-primary px-1.5 py-0.5 text-[9px] font-semibold text-white">
                      Ảnh bìa
                    </span>
                  ) : (
                    <button
                      type="button"
                      onClick={() => makeCoverAt(index)}
                      className="absolute top-1.5 left-1.5 rounded bg-white/95 px-1.5 py-0.5 text-[9px] font-semibold text-ink shadow hover:text-primary"
                    >
                      Đặt bìa
                    </button>
                  )}
                  {photos.length > 1 && (
                    <button
                      type="button"
                      onClick={() => removePhotoAt(index)}
                      aria-label={`Xóa ảnh ${index + 1}`}
                      className="absolute top-1.5 right-1.5 grid size-6 place-items-center rounded-full bg-white/95 text-ink shadow hover:text-danger"
                    >
                      <X size={12} />
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>

          {error && (
            <p role="alert" className="flex items-start gap-2 text-xs text-danger">
              <AlertCircle size={15} className="mt-0.5 shrink-0" />
              {error}
            </p>
          )}

          <div className="flex justify-end gap-2 border-t border-line pt-4">
            <Button type="button" variant="outline" onClick={onClose} disabled={saving}>
              Hủy
            </Button>
            <Button type="submit" loading={saving || processingPhotos}>
              Lưu thay đổi
            </Button>
          </div>
        </form>
      </section>
    </div>
  );
}

export default function CommunityPostDetail() {
  const { session } = useAuth();
  const { postId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const {
    loadPost,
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
    editPost,
    removePost,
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
  const [editingPost, setEditingPost] = useState(false);
  const [deletingPost, setDeletingPost] = useState(false);
  const [activeImageIndex, setActiveImageIndex] = useState(0);

  useEffect(() => { if (loadPost) loadPost(postId); }, [loadPost, postId]);
  const post = posts.find((item) => String(item.id) === String(postId));
  const moderationStatus = location.state?.moderationStatus || post?.status;
  const moderationFlags = location.state?.moderationFlags || post?.aiModerationFlags || [];
  const creator = creators.find((item) => String(item.id) === String(post?.authorId)) || (post ? {
    id: String(post.authorId),
    name: post.authorName || `Người dùng #${post.authorId}`,
    handle: `@user${post.authorId}`,
    avatar: emptyImage
  } : null);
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
  const gallery = post?.images?.length
    ? post.images
    : post?.image
      ? [{ id: post.coverPhotoId || "cover", dataUrl: post.image }]
      : [];
  const safeImageIndex = activeImageIndex < gallery.length ? activeImageIndex : 0;
  const activePhoto = gallery[safeImageIndex];
  const postImage = activePhoto?.dataUrl || post?.image;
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

  async function submitComment(event) {
    event.preventDefault();
    const text = comment.trim();
    if (!text) {
      setCommentError("Nhập nội dung bình luận trước khi gửi.");
      return;
    }
    const accepted = await addComment(post.id, text);
    if (loadPost && !accepted) return;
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

  const isOwnPost = isCurrentUserId(session, post.authorId);

  async function handleSavePostEdit(payload) {
    await editPost(post.id, payload);
    setReportSuccess("Đã cập nhật bài đăng thành công.");
  }

  async function handleDeleteOwnPost() {
    if (deletingPost) return;
    if (!window.confirm("Bạn có chắc chắn muốn xóa bài đăng này không? Hành động này không thể hoàn tác.")) return;
    setDeletingPost(true);
    try {
      await removePost(post.id);
      navigate("/community", { replace: true });
    } finally {
      setDeletingPost(false);
    }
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
            <Link
              to={isCurrentUserId(session, creator.id) ? "/profile" : `/profile/${creator.id}`}
              className="font-medium text-ink transition hover:text-primary hover:underline"
            >
              {creator.name}
            </Link>{" "}
            ·{" "}
            {new Intl.DateTimeFormat("vi-VN", {
              day: "numeric",
              month: "long",
              year: "numeric",
            }).format(new Date(post.createdAt))}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {isOwnPost ? (
            <>
              <Button
                variant="outline"
                size="sm"
                icon={<Edit2 size={14} aria-hidden="true" />}
                onClick={() => setEditingPost(true)}
                disabled={deletingPost}
              >
                Sửa bài đăng
              </Button>
              <Button
                variant="outline"
                size="sm"
                icon={<Trash2 size={14} aria-hidden="true" />}
                onClick={handleDeleteOwnPost}
                loading={deletingPost}
                className="border-danger/30 text-danger hover:bg-danger/5"
              >
                Xóa bài đăng
              </Button>
            </>
          ) : (
            <Button
              variant="outline"
              size="sm"
              icon={<Flag size={14} aria-hidden="true" />}
              onClick={() => showReportDialog("post")}
            >
              Báo cáo bài đăng
            </Button>
          )}
        </div>
      </div>

      {moderationStatus === "pending_review" ? (
        <div role="status" className="mb-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          Bài viết đang được hệ thống kiểm duyệt và sẽ hiển thị công khai sau khi Admin xác nhận.
          {moderationFlags.length > 0 && <ul className="mt-2 list-inside list-disc text-xs">{moderationFlags.map((flag) => <li key={flag}>{flag}</li>)}</ul>}
        </div>
      ) : moderationStatus === "rejected" ? (
        <div role="alert" className="mb-4 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-800">
          Bài viết chưa được đăng. Hãy chỉnh sửa nội dung theo lý do bên dưới rồi gửi lại.
          {moderationFlags.length > 0 && <ul className="mt-2 list-inside list-disc text-xs">{moderationFlags.map((flag) => <li key={flag}>{flag}</li>)}</ul>}
        </div>
      ) : location.state?.created ? (
        <div
          role="status"
          className="mb-4 rounded-lg border border-success/20 bg-success-soft px-4 py-3 text-sm text-success"
        >
          Bài đăng của bạn đã được tạo thành công.
        </div>
      ) : null}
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
            <div className="relative bg-[#f6f3ee]">
              <img
                src={postImage || emptyImage}
                alt={post.title}
                onError={(e) => { e.currentTarget.src = emptyImage; }}
                className="max-h-[78vh] min-h-80 w-full object-contain sm:min-h-[520px]"
              />
              {gallery.length > 1 && (
                <>
                  <span className="pointer-events-none absolute top-3 right-3 z-20 inline-flex items-center gap-1 rounded-full bg-ink/75 px-2.5 py-1 text-[11px] font-semibold text-white shadow-sm backdrop-blur-xs">
                    <Images size={12} aria-hidden="true" />
                    {safeImageIndex + 1} / {gallery.length}
                  </span>
                  <button
                    type="button"
                    onClick={() => setActiveImageIndex((idx) => (idx - 1 + gallery.length) % gallery.length)}
                    aria-label="Ảnh trước"
                    className="absolute top-1/2 left-3 z-20 grid size-10 -translate-y-1/2 place-items-center rounded-full bg-white/90 text-ink shadow-md backdrop-blur-xs transition hover:bg-white hover:text-primary"
                  >
                    <ChevronLeft size={20} />
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveImageIndex((idx) => (idx + 1) % gallery.length)}
                    aria-label="Ảnh tiếp theo"
                    className="absolute top-1/2 right-3 z-20 grid size-10 -translate-y-1/2 place-items-center rounded-full bg-white/90 text-ink shadow-md backdrop-blur-xs transition hover:bg-white hover:text-primary"
                  >
                    <ChevronRight size={20} />
                  </button>
                </>
              )}
              {postImage &&
                safeImageIndex === 0 &&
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
                          {product.name} · {formatPrice(product.price)}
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
            {gallery.length > 1 && (
              <div className="flex gap-2 overflow-x-auto border-t border-line bg-white p-3">
                {gallery.map((image, index) => (
                  <button
                    key={image.id || index}
                    type="button"
                    onClick={() => setActiveImageIndex(index)}
                    aria-label={`Xem ảnh ${index + 1} trên ${gallery.length}`}
                    aria-pressed={index === safeImageIndex}
                    className={`relative shrink-0 overflow-hidden rounded-md transition ${
                      index === safeImageIndex
                        ? "ring-2 ring-primary ring-offset-1"
                        : "opacity-70 hover:opacity-100"
                    }`}
                  >
                    <img
                      src={image.dataUrl}
                      alt={image.name || `Ảnh ${index + 1}`}
                      className="size-16 object-cover"
                    />
                  </button>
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
              <Link
                to={isCurrentUserId(session, creator.id) ? "/profile" : `/profile/${creator.id}`}
                className="group flex min-w-0 flex-1 items-center gap-3 rounded-lg focus-visible:outline-2 focus-visible:outline-primary"
              >
                <img
                  src={creator.avatar || emptyImage}
                  alt={creator.name}
                  onError={(e) => { e.currentTarget.src = emptyImage; }}
                  className="size-10 shrink-0 rounded-full object-cover ring-1 ring-transparent transition group-hover:ring-primary/40"
                />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-semibold text-ink transition group-hover:text-primary group-hover:underline">
                    {creator.name}
                  </p>
                  <p className="text-[10px] text-muted">
                    {creator.handle} · {getCommentTime(post.createdAt)}
                  </p>
                </div>
              </Link>
              {!isCurrentUserId(session, creator.id) && (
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
                    {formatPrice(totalProducts)}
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

      {editingPost && (
        <EditPostDialog
          post={post}
          currentImage={postImage}
          onClose={() => setEditingPost(false)}
          onSaved={handleSavePostEdit}
        />
      )}
    </div>
  );
}
