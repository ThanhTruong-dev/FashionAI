import { useState } from "react";
import { AlertCircle, X } from "lucide-react";
import Button from "../common/Button";
import Select from "../common/Select";
import { submitModerationReport } from "../../services/moderationService";
import { useAuth } from "../../hooks/useAuth";

const reportReasons = [
  "Spam hoặc nội dung gây hiểu lầm",
  "Ngôn từ xúc phạm hoặc quấy rối",
  "Nội dung không phù hợp",
  "Vi phạm quyền sở hữu hình ảnh",
  "Khác",
];

export default function ReportDialog({ reportTarget, onClose, onSubmitted }) {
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
