import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ExternalLink, Maximize2, MessageSquareWarning } from "lucide-react";
import api from "../../services/api";
import { emptyImage, normalizeImageUrl } from "../../services/communityService";
import { formatDateTime } from "../../utils/formatPrice";
import Button from "../common/Button";
import UserAvatar from "../common/UserAvatar";
import ImageLightbox from "../community/ImageLightbox";
import AdminCard from "./AdminCard";

const REPORT_STATUS_META = {
  pending: { label: "Chờ xử lý", cls: "border-amber-200 bg-amber-50 text-amber-800" },
  resolved: { label: "Đã xử lý", cls: "border-emerald-200 bg-emerald-50 text-emerald-700" },
  dismissed: { label: "Đã bác bỏ", cls: "border-slate-200 bg-slate-100 text-slate-600" },
};

const POST_STATUS_META = {
  active: { label: "Đang hiển thị", cls: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  pending_review: { label: "Chờ duyệt", cls: "bg-amber-50 text-amber-800 border-amber-200" },
  hidden: { label: "Đã ẩn", cls: "bg-slate-100 text-slate-700 border-slate-200" },
  deleted: { label: "Đã gỡ", cls: "bg-red-50 text-red-700 border-red-200" },
  rejected: { label: "Bị từ chối", cls: "bg-red-50 text-red-700 border-red-200" },
};

export default function LiveReportModeration() {
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState("pending");
  const [data, setData] = useState({ items: [], totalPages: 0 });
  const [notes, setNotes] = useState({});
  const [actions, setActions] = useState({});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [lightbox, setLightbox] = useState(null);

  const load = useCallback(async () => {
    setBusy(true);
    setError("");
    try {
      const response = await api.get("/admin/reports", {
        params: { page, page_size: 20, status: status || undefined },
      });
      setData(response.data);
    } catch (failure) {
      setError(failure?.response?.data?.message || failure.message);
    } finally {
      setBusy(false);
    }
  }, [page, status]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      load();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function resolve(report, nextStatus) {
    if (!notes[report.id]?.trim()) {
      setError("Nhập ghi chú xử lý báo cáo.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api.patch(`/admin/reports/${report.id}/resolve`, {
        status: nextStatus,
        action: nextStatus === "dismissed" ? "none" : actions[report.id] || "none",
        note: notes[report.id],
      });
      await load();
    } catch (failure) {
      setError(failure?.response?.data?.message || failure.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AdminCard title="Báo cáo từ cộng đồng">
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <select
          aria-label="Trạng thái báo cáo"
          value={status}
          onChange={(e) => {
            setStatus(e.target.value);
            setPage(1);
          }}
          className="rounded-md border border-line bg-white px-3 py-2 text-xs text-ink"
        >
          <option value="">Tất cả</option>
          <option value="pending">Chờ xử lý</option>
          <option value="resolved">Đã xử lý</option>
          <option value="dismissed">Đã bác bỏ</option>
        </select>
        <Button size="sm" disabled={busy} onClick={load}>
          Làm mới báo cáo
        </Button>
      </div>

      {error && (
        <p role="alert" className="my-3 rounded-md border border-danger/25 bg-danger/10 px-3 py-2 text-xs text-danger">
          {error}
        </p>
      )}
      {busy && (
        <p role="status" className="text-xs text-muted">
          Đang tải…
        </p>
      )}

      <div className="divide-y divide-line">
        {data.items.map((report) => {
          const statusMeta = REPORT_STATUS_META[report.status] || {
            label: report.status,
            cls: "border-line bg-cream text-ink",
          };
          const postStatusMeta = report.postStatus
            ? POST_STATUS_META[report.postStatus] || {
                label: report.postStatus,
                cls: "border-line bg-cream text-ink",
              }
            : null;
          const postImages = (report.postImageUrls || [])
            .map((url) => normalizeImageUrl(url))
            .filter((url) => url && url !== emptyImage);
          const isCommentReport = report.targetType === "comment";

          return (
            <article key={report.id} className="space-y-4 py-5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-bold text-ink">
                    #{report.id} · {report.subject}
                  </span>
                  <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${statusMeta.cls}`}>
                    {statusMeta.label}
                  </span>
                </div>
                {report.postId && (
                  <Link
                    to={`/community/${report.postId}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 rounded-md border border-line bg-white px-2.5 py-1 text-xs font-medium text-primary transition hover:border-primary/40 hover:bg-primary-soft/50"
                  >
                    <ExternalLink size={13} aria-hidden="true" />
                    Mở bài viết gốc
                  </Link>
                )}
              </div>

              <div className="rounded-lg border border-red-200/80 bg-red-50/60 px-3.5 py-2.5 text-xs">
                <div className="flex flex-wrap items-center gap-x-2 gap-y-1 text-red-900">
                  <AlertTriangle size={14} className="shrink-0 text-red-600" aria-hidden="true" />
                  <span className="font-semibold">Lý do báo cáo:</span>
                  <span>{report.reason}</span>
                </div>
                <p className="mt-1 text-[11px] text-red-800/80">
                  Người báo cáo: <span className="font-medium text-red-950">{report.reporterName}</span>
                  {report.reporterEmail ? ` (${report.reporterEmail})` : ""}
                </p>
              </div>

              <div className="rounded-xl border border-line bg-[#FAF8F6] p-4">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line/70 pb-3">
                  <div className="flex min-w-0 items-center gap-2.5">
                    <UserAvatar
                      src={report.authorAvatar ? normalizeImageUrl(report.authorAvatar) : ""}
                      name={report.authorName || "Người dùng"}
                      className="size-9"
                    />
                    <div className="min-w-0">
                      <p className="truncate text-xs font-semibold text-ink">
                        {report.authorName || "Người dùng FashionAI"}
                      </p>
                      <p className="text-[11px] text-muted">
                        {report.postCreatedAt ? `Đăng lúc ${formatDateTime(report.postCreatedAt)}` : report.subject}
                      </p>
                    </div>
                  </div>
                  {postStatusMeta && (
                    <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${postStatusMeta.cls}`}>
                      Bài viết: {postStatusMeta.label}
                    </span>
                  )}
                </div>

                {isCommentReport && report.targetContent && (
                  <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50/80 px-3 py-2.5">
                    <p className="flex items-center gap-1.5 text-[11px] font-semibold text-amber-900">
                      <MessageSquareWarning size={13} aria-hidden="true" />
                      Bình luận bị báo cáo
                    </p>
                    <p className="mt-1 whitespace-pre-wrap text-sm text-ink">{report.targetContent}</p>
                  </div>
                )}

                {report.postCaption && (
                  <div className="mt-3">
                    {isCommentReport && (
                      <p className="mb-1 text-[11px] font-medium text-muted">Nội dung bài viết gốc:</p>
                    )}
                    <p className="whitespace-pre-wrap text-sm leading-6 text-ink">{report.postCaption}</p>
                  </div>
                )}

                {postImages.length > 0 ? (
                  <div
                    className={`mt-3 grid gap-2.5 ${
                      postImages.length === 1
                        ? "grid-cols-1"
                        : postImages.length === 2
                          ? "grid-cols-2"
                          : "grid-cols-2 sm:grid-cols-3"
                    }`}
                  >
                    {postImages.map((imgUrl, idx) => (
                      <button
                        key={`${report.id}-img-${idx}`}
                        type="button"
                        onClick={() =>
                          setLightbox({
                            images: postImages,
                            index: idx,
                            title: report.postCaption || report.subject,
                          })
                        }
                        className="group relative overflow-hidden rounded-lg border border-line bg-[#EFECE8] text-left focus-visible:outline-2 focus-visible:outline-primary"
                        aria-label={`Phóng to ảnh ${idx + 1} của ${report.subject}`}
                      >
                        <img
                          src={imgUrl}
                          alt={`Ảnh ${idx + 1} của ${report.subject}`}
                          onError={(e) => {
                            e.currentTarget.src = emptyImage;
                          }}
                          className={`w-full object-contain ${
                            postImages.length === 1 ? "max-h-[380px]" : "h-48 object-cover"
                          }`}
                        />
                        <span className="pointer-events-none absolute top-2 left-2 inline-flex items-center gap-1 rounded-full bg-black/60 px-2 py-0.5 text-[10px] font-medium text-white opacity-90 transition group-hover:bg-black/80">
                          <Maximize2 size={11} aria-hidden="true" />
                          Xem rõ ảnh
                        </span>
                      </button>
                    ))}
                  </div>
                ) : (
                  <p className="mt-3 text-xs italic text-muted">Bài viết này không có ảnh đính kèm.</p>
                )}
              </div>

              {report.status === "pending" && (
                <div className="space-y-3 rounded-lg border border-line/80 bg-white p-3.5">
                  <label className="block text-xs font-medium text-ink">
                    Ghi chú xử lý
                    <textarea
                      maxLength={2000}
                      rows={2}
                      placeholder="Nhập lý do xử lý hoặc lý do ẩn/gỡ bài đăng…"
                      className="mt-1.5 w-full rounded-md border border-line bg-white p-2.5 text-xs font-normal text-ink outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
                      value={notes[report.id] || ""}
                      onChange={(e) => setNotes({ ...notes, [report.id]: e.target.value })}
                    />
                  </label>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <select
                      aria-label={`Hành động báo cáo ${report.id}`}
                      className="max-w-full rounded-md border border-line bg-white px-3 py-2 text-xs text-ink"
                      value={actions[report.id] || "none"}
                      onChange={(e) => setActions({ ...actions, [report.id]: e.target.value })}
                    >
                      <option value="none">Chỉ cập nhật trạng thái</option>
                      {report.targetType === "post" ? (
                        <>
                          <option value="hide_post">Ẩn bài đăng</option>
                          <option value="delete_post">Gỡ bài đăng</option>
                        </>
                      ) : (
                        <option value="delete_comment">Gỡ bình luận</option>
                      )}
                    </select>
                    <Button size="sm" disabled={busy} onClick={() => resolve(report, "resolved")}>
                      Đã xử lý
                    </Button>
                    <Button variant="outline" size="sm" disabled={busy} onClick={() => resolve(report, "dismissed")}>
                      Bác bỏ báo cáo
                    </Button>
                  </div>
                </div>
              )}
            </article>
          );
        })}
      </div>

      {!busy && !data.items.length && <p className="py-6 text-center text-xs text-muted">Không có báo cáo nào.</p>}

      <div className="mt-4 flex items-center gap-3">
        <Button size="sm" disabled={busy || page <= 1} onClick={() => setPage(page - 1)}>
          Trước
        </Button>
        <span className="text-xs text-muted">
          Trang {page} / {Math.max(1, data.totalPages)}
        </span>
        <Button size="sm" disabled={busy || page >= data.totalPages} onClick={() => setPage(page + 1)}>
          Sau
        </Button>
      </div>

      {lightbox && (
        <ImageLightbox
          images={lightbox.images}
          initialIndex={lightbox.index}
          title={lightbox.title}
          onClose={() => setLightbox(null)}
        />
      )}
    </AdminCard>
  );
}
