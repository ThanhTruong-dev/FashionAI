import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ArrowUpRight,
  CheckCircle2,
  Clock3,
  FileSearch,
  ShieldCheck,
  Trash2,
  XCircle,
} from "lucide-react";
import AdminCard from "../../components/admin/AdminCard";
import DataTable from "../../components/admin/DataTable";
import StatCard from "../../components/admin/StatCard";
import StatusBadge from "../../components/admin/StatusBadge";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import Select from "../../components/common/Select";
import { communityCreators } from "../../mocks/communityData";
import { readCommunityState } from "../../services/communityStateService";
import {
  getModerationReports,
  resolveModerationReport,
  updateModerationReport,
} from "../../services/moderationService";

const reportTabs = [
  "Chờ xử lý",
  "Đang xem xét",
  "Cần ngữ cảnh",
  "Đã xử lý hôm nay",
];
const contentTypeOptions = [
  { value: "all", label: "Tất cả nội dung" },
  { value: "post", label: "Bài đăng" },
  { value: "comment", label: "Bình luận" },
];
const decisionNotesPlaceholder =
  "Ghi rõ lý do xử lý, không liên quan toàn bài đăng…";
const dateTimeFormat = new Intl.DateTimeFormat("vi-VN", {
  day: "2-digit",
  month: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
});

function isResolvedToday(report) {
  if (!report.resolvedAt) return false;
  const resolvedAt = new Date(report.resolvedAt);
  const today = new Date();
  return (
    resolvedAt.getFullYear() === today.getFullYear() &&
    resolvedAt.getMonth() === today.getMonth() &&
    resolvedAt.getDate() === today.getDate()
  );
}

function getReportContent(report, posts) {
  const post = posts.find((item) => item.id === report.postId);
  const comment = post
    ? findComment(post.comments || [], report.targetId)
    : null;
  const isComment = report.targetType === "comment";
  const postAuthor = communityCreators.find(
    (creator) => creator.id === post?.authorId,
  );
  const commentAuthor = communityCreators.find(
    (creator) => creator.id === comment?.authorId,
  );
  return {
    post,
    comment,
    title: isComment
      ? comment?.text || report.targetText || "Bình luận đã bị gỡ"
      : post?.title || report.postTitle || report.targetText || "Bài đăng",
    authorName:
      report.authorName ||
      (isComment ? commentAuthor?.name : postAuthor?.name) ||
      report.postAuthorName ||
      "Chưa rõ tác giả",
    image:
      post?.images?.find((image) => image.id === post.coverPhotoId)?.dataUrl ||
      post?.images?.[0]?.dataUrl ||
      post?.image ||
      report.postImage,
  };
}

function findComment(comments, commentId) {
  for (const comment of comments) {
    if (comment.id === commentId) return comment;
    const reply = findComment(comment.replies || [], commentId);
    if (reply) return reply;
  }
  return null;
}

export default function AdminModerationPage() {
  const [reports, setReports] = useState([]);
  const [posts, setPosts] = useState([]);
  const [status, setStatus] = useState("loading");
  const [error, setError] = useState("");
  const [activeTab, setActiveTab] = useState(reportTabs[0]);
  const [selectedReportId, setSelectedReportId] = useState("");
  const [contentType, setContentType] = useState("all");
  const [reasonFilter, setReasonFilter] = useState("all");
  const [search, setSearch] = useState("");
  const [evidenceChecked, setEvidenceChecked] = useState(false);
  const [policyChecked, setPolicyChecked] = useState(false);
  const [confirmRemoval, setConfirmRemoval] = useState(false);
  const [decisionNotes, setDecisionNotes] = useState("");
  const [decisionMode, setDecisionMode] = useState("");
  const [pageNotice, setPageNotice] = useState("");

  const loadData = useCallback(() => {
    try {
      setReports(getModerationReports());
      const community = readCommunityState();
      setPosts(community?.posts || []);
      setError("");
      setStatus("ready");
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Không thể tải dữ liệu kiểm duyệt.",
      );
      setStatus("error");
    }
  }, []);

  // Keep the Admin review screen synchronized with reports and community changes.
  // oxlint-disable react/set-state-in-effect
  useEffect(() => {
    loadData();
    window.addEventListener("fashionai-moderation-reports-updated", loadData);
    window.addEventListener("fashionai-community-state-updated", loadData);
    window.addEventListener("storage", loadData);
    return () => {
      window.removeEventListener(
        "fashionai-moderation-reports-updated",
        loadData,
      );
      window.removeEventListener("fashionai-community-state-updated", loadData);
      window.removeEventListener("storage", loadData);
    };
  }, [loadData]);
  // oxlint-enable react/set-state-in-effect

  const selectedReport = reports.find(
    (report) => report.id === selectedReportId,
  );
  const selectedContent = selectedReport
    ? getReportContent(selectedReport, posts)
    : null;

  const reasons = useMemo(
    () => [
      { value: "all", label: "Tất cả lý do" },
      ...Array.from(new Set(reports.map((report) => report.reason))).map(
        (reason) => ({ value: reason, label: reason }),
      ),
    ],
    [reports],
  );

  const statusCounts = {
    pending: reports.filter((report) => report.status === "Chờ xử lý").length,
    reviewing: reports.filter((report) => report.status === "Đang xem xét")
      .length,
    context: reports.filter((report) => report.status === "Cần ngữ cảnh")
      .length,
    resolved: reports.filter(
      (report) => report.status === "Đã xử lý" && isResolvedToday(report),
    ).length,
  };

  const filteredReports = reports.filter((report) => {
    const tabMatches =
      activeTab === "Đã xử lý hôm nay"
        ? report.status === "Đã xử lý" && isResolvedToday(report)
        : report.status === activeTab;
    if (!tabMatches) return false;
    if (contentType !== "all" && report.targetType !== contentType)
      return false;
    if (reasonFilter !== "all" && report.reason !== reasonFilter) return false;
    const normalizedSearch = search.trim().toLocaleLowerCase("vi");
    if (!normalizedSearch) return true;
    const searchable = [
      report.id,
      report.reporterName,
      report.reporterHandle,
      report.authorName,
      report.targetText,
      report.postTitle,
    ]
      .join(" ")
      .toLocaleLowerCase("vi");
    return searchable.includes(normalizedSearch);
  });

  const columns = [
    {
      key: "subject",
      label: "Mã / nội dung",
      render: (report) => {
        const content = getReportContent(report, posts);
        return (
          <div className="min-w-[155px]">
            <p className="font-semibold text-ink">{report.id}</p>
            <p className="mt-1 line-clamp-2 text-muted">{content.title}</p>
          </div>
        );
      },
    },
    {
      key: "targetType",
      label: "Loại",
      render: (report) =>
        report.targetType === "comment" ? "Bình luận" : "Bài đăng",
    },
    { key: "reason", label: "Lý do" },
    {
      key: "reporterName",
      label: "Người báo cáo",
      render: (report) => report.reporterName || "Minh Anh",
    },
    {
      key: "createdAt",
      label: "Thời điểm",
      render: (report) => dateTimeFormat.format(new Date(report.createdAt)),
    },
    {
      key: "status",
      label: "Trạng thái",
      render: (report) => <StatusBadge status={report.status} />,
    },
  ];

  function resetDecisionState() {
    setEvidenceChecked(false);
    setPolicyChecked(false);
    setConfirmRemoval(false);
    setDecisionNotes("");
    setDecisionMode("");
  }

  function selectReport(report) {
    setSelectedReportId(report.id);
    resetDecisionState();
    setPageNotice("");
  }

  function startReview() {
    if (!selectedReport || selectedReport.status !== "Chờ xử lý") return;
    try {
      const updated = updateModerationReport(selectedReport.id, {
        status: "Đang xem xét",
      });
      setReports((current) =>
        current.map((report) => (report.id === updated.id ? updated : report)),
      );
      setActiveTab("Đang xem xét");
      setPageNotice("Báo cáo đã chuyển sang trạng thái đang xem xét.");
    } catch (updateError) {
      setError(
        updateError instanceof Error
          ? updateError.message
          : "Không thể cập nhật trạng thái báo cáo.",
      );
      setStatus("error");
    }
  }

  function requestContext() {
    if (!selectedReport) return;
    try {
      const updated = updateModerationReport(selectedReport.id, {
        status: "Cần ngữ cảnh",
        moderatorNotes: decisionNotes.trim(),
      });
      setReports((current) =>
        current.map((report) => (report.id === updated.id ? updated : report)),
      );
      setActiveTab("Cần ngữ cảnh");
      setPageNotice("Báo cáo đã được chuyển sang mục cần ngữ cảnh.");
      resetDecisionState();
    } catch (updateError) {
      setError(
        updateError instanceof Error
          ? updateError.message
          : "Không thể cập nhật trạng thái báo cáo.",
      );
      setStatus("error");
    }
  }

  function finalizeDecision(decision) {
    if (!selectedReport) return;
    const notes = decisionNotes.trim();
    if (!evidenceChecked || !policyChecked) {
      setPageNotice("Hãy xác nhận đã kiểm tra bằng chứng và quy định.");
      return;
    }
    if (!notes) {
      setPageNotice("Vui lòng nhập lý do xử lý trước khi xác nhận.");
      return;
    }
    if (decision === "removed" && !confirmRemoval) {
      setPageNotice("Cần xác nhận trước khi gỡ nội dung công khai.");
      return;
    }

    try {
      const updated = resolveModerationReport(
        selectedReport.id,
        decision,
        notes,
      );
      setReports((current) =>
        current.map((report) => (report.id === updated.id ? updated : report)),
      );
      const community = readCommunityState();
      setPosts(community?.posts || []);
      setActiveTab("Đã xử lý hôm nay");
      setPageNotice(
        decision === "removed"
          ? "Đã gỡ nội dung khỏi giao diện cộng đồng."
          : "Đã bác báo cáo. Nội dung vẫn hiển thị công khai.",
      );
      resetDecisionState();
    } catch (decisionError) {
      setPageNotice(
        decisionError instanceof Error
          ? decisionError.message
          : "Không thể lưu quyết định kiểm duyệt.",
      );
    }
  }

  function cancelDecision() {
    resetDecisionState();
    setPageNotice("");
  }

  return (
    <div className="space-y-5">
      <header>
        <p className="text-[10px] font-semibold uppercase tracking-wide text-primary">
          Quản lý an toàn cộng đồng
        </p>
        <h1 className="mt-1 font-serif text-2xl font-bold">
          Kiểm duyệt nội dung
        </h1>
        <p className="mt-1 text-xs text-muted">
          Xem xét báo cáo, kiểm tra ngữ cảnh và lưu quyết định kiểm duyệt demo.
        </p>
      </header>

      {status === "loading" && (
        <AdminCard title="Đang tải dữ liệu">
          <p className="py-4 text-xs text-muted">Đang tải báo cáo…</p>
        </AdminCard>
      )}
      {status === "error" && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-md border border-danger/20 bg-danger/5 p-3 text-xs text-danger"
        >
          <AlertCircle size={16} className="mt-0.5 shrink-0" />
          {error}
        </div>
      )}

      {status === "ready" && (
        <>
          <section
            aria-label="Thống kê báo cáo"
            className="grid grid-cols-2 gap-3 xl:grid-cols-4"
          >
            <StatCard
              label="Chờ xử lý"
              value={statusCounts.pending}
              note="Chưa được xem xét"
            />
            <StatCard
              label="Đang xem xét"
              value={statusCounts.reviewing}
              note="Đang kiểm tra bằng chứng"
            />
            <StatCard
              label="Cần ngữ cảnh"
              value={statusCounts.context}
              note="Chờ thông tin bổ sung"
            />
            <StatCard
              label="Đã xử lý hôm nay"
              value={statusCounts.resolved}
              note="Đã có quyết định"
            />
          </section>

          <AdminCard
            title="Hàng đợi báo cáo"
            action={
              <span className="inline-flex items-center gap-1.5 text-[10px] text-muted">
                <ShieldCheck size={14} aria-hidden="true" />
                Mô phỏng Frontend · lưu trên thiết bị
              </span>
            }
          >
            <div className="mb-4 flex gap-1 overflow-x-auto border-b border-line">
              {reportTabs.map((tab) => (
                <button
                  type="button"
                  key={tab}
                  onClick={() => setActiveTab(tab)}
                  aria-pressed={activeTab === tab}
                  className={`shrink-0 border-b-2 px-3 py-2.5 text-[10px] font-semibold transition ${activeTab === tab ? "border-primary text-primary" : "border-transparent text-muted hover:text-ink"}`}
                >
                  {tab}
                  <span className="ml-1.5 text-[9px]">
                    {tab === "Chờ xử lý"
                      ? statusCounts.pending
                      : tab === "Đang xem xét"
                        ? statusCounts.reviewing
                        : tab === "Cần ngữ cảnh"
                          ? statusCounts.context
                          : statusCounts.resolved}
                  </span>
                </button>
              ))}
            </div>

            <div className="mb-4 grid gap-3 md:grid-cols-3">
              <Select
                label="Loại nội dung"
                value={contentType}
                onChange={(event) => setContentType(event.target.value)}
                options={contentTypeOptions}
              />
              <Select
                label="Lý do báo cáo"
                value={reasonFilter}
                onChange={(event) => setReasonFilter(event.target.value)}
                options={reasons}
              />
              <Input
                label="Tìm báo cáo"
                placeholder="Mã, tác giả, người báo cáo"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
              />
            </div>

            {filteredReports.length ? (
              <DataTable
                columns={columns}
                rows={filteredReports}
                onRowClick={selectReport}
                selectedRowKey={selectedReportId}
              />
            ) : (
              <div className="rounded-md border border-dashed border-line py-8 text-center">
                <FileSearch
                  size={23}
                  className="mx-auto mb-2 text-muted"
                  aria-hidden="true"
                />
                <p className="text-xs font-semibold text-ink">
                  Không có báo cáo phù hợp
                </p>
                <p className="mt-1 text-[10px] text-muted">
                  Báo cáo mới từ trang chi tiết sẽ xuất hiện trong hàng đợi này.
                </p>
              </div>
            )}
          </AdminCard>

          {selectedReport && selectedContent && (
            <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1.3fr)_minmax(300px,0.8fr)]">
              <AdminCard
                title={`${selectedReport.id} · Bằng chứng & ngữ cảnh`}
                action={<StatusBadge status={selectedReport.status} />}
              >
                <div className="grid gap-4 sm:grid-cols-[140px_minmax(0,1fr)]">
                  {selectedContent.image ? (
                    <img
                      src={selectedContent.image}
                      alt="Nội dung hình ảnh được báo cáo"
                      className="aspect-[4/5] w-full rounded-md bg-neutral-soft object-cover"
                    />
                  ) : (
                    <div className="grid aspect-[4/5] place-items-center rounded-md bg-neutral-soft text-center text-[10px] text-muted">
                      Không có ảnh đính kèm
                    </div>
                  )}
                  <div className="space-y-2.5 text-[10px]">
                    <div>
                      <p className="text-muted">
                        {selectedReport.targetType === "comment"
                          ? "Bài đăng liên quan"
                          : "Bài đăng bị báo cáo"}
                      </p>
                      <p className="mt-0.5 text-xs font-semibold text-ink">
                        {selectedReport.postTitle ||
                          selectedContent.post?.title ||
                          "Nội dung bài đăng"}
                      </p>
                    </div>
                    <p className="text-muted">
                      Tác giả:{" "}
                      <span className="font-medium text-ink">
                        {selectedContent.authorName}
                      </span>
                    </p>
                    <p className="text-muted">
                      Thời điểm báo cáo:{" "}
                      <span className="text-ink">
                        {dateTimeFormat.format(
                          new Date(selectedReport.createdAt),
                        )}
                      </span>
                    </p>
                    <p className="text-muted">
                      Lý do:{" "}
                      <span className="font-medium text-ink">
                        {selectedReport.reason}
                      </span>
                    </p>
                    {selectedReport.details && (
                      <p className="leading-5 text-muted">
                        Ghi chú người báo cáo: {selectedReport.details}
                      </p>
                    )}
                    <Link
                      to={`/community/${selectedReport.postId}`}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-semibold text-primary hover:underline"
                    >
                      Mở ngữ cảnh bài đăng
                      <ArrowUpRight size={12} aria-hidden="true" />
                    </Link>
                  </div>
                </div>

                {selectedReport.targetType === "comment" && (
                  <div className="mt-4 rounded-md border border-primary/15 bg-primary-soft/60 p-3">
                    <p className="text-[9px] font-semibold uppercase tracking-wide text-primary">
                      Bình luận bị báo cáo
                    </p>
                    <blockquote className="mt-1.5 text-xs leading-5 text-ink">
                      {selectedContent.comment?.text ||
                        selectedReport.targetText ||
                        "Bình luận đã bị gỡ khỏi bài đăng."}
                    </blockquote>
                  </div>
                )}

                <div className="mt-4 border-t border-line pt-3">
                  <h3 className="mb-2 flex items-center gap-1.5 text-xs font-semibold">
                    <FileSearch
                      size={14}
                      className="text-primary"
                      aria-hidden="true"
                    />
                    Bằng chứng kiểm tra
                  </h3>
                  <ul className="mb-3 list-disc space-y-1 pl-4 text-[10px] leading-4 text-muted">
                    <li>Đọc nội dung bị báo cáo cùng ngữ cảnh liên quan.</li>
                    <li>Đối chiếu lý do báo cáo với quy định cộng đồng.</li>
                    <li>
                      Người báo cáo: {selectedReport.reporterName || "Minh Anh"}
                      {selectedReport.reporterHandle
                        ? ` · ${selectedReport.reporterHandle}`
                        : ""}
                    </li>
                  </ul>
                  <label className="mb-2 flex items-start gap-2 text-[10px] leading-4">
                    <input
                      type="checkbox"
                      checked={evidenceChecked}
                      onChange={(event) =>
                        setEvidenceChecked(event.target.checked)
                      }
                      className="mt-0.5 size-3.5 shrink-0 accent-primary"
                    />
                    Tôi đã xem nội dung và ngữ cảnh của báo cáo.
                  </label>
                  <label className="flex items-start gap-2 text-[10px] leading-4">
                    <input
                      type="checkbox"
                      checked={policyChecked}
                      onChange={(event) =>
                        setPolicyChecked(event.target.checked)
                      }
                      className="mt-0.5 size-3.5 shrink-0 accent-primary"
                    />
                    Tôi đã đối chiếu nội dung với quy định cộng đồng.
                  </label>
                </div>
              </AdminCard>

              <div className="space-y-4">
                <AdminCard title="Quyết định kiểm duyệt">
                  {selectedReport.status === "Đã xử lý" ? (
                    <ResolvedDecision report={selectedReport} />
                  ) : (
                    <>
                      <label
                        htmlFor="moderation-notes"
                        className="mb-2 block text-[10px] font-semibold text-ink"
                      >
                        Lý do xử lý
                      </label>
                      <textarea
                        id="moderation-notes"
                        value={decisionNotes}
                        onChange={(event) => {
                          setDecisionNotes(event.target.value);
                          setPageNotice("");
                        }}
                        maxLength={1000}
                        placeholder={decisionNotesPlaceholder}
                        className="min-h-24 w-full rounded-md border border-line bg-white px-3 py-2.5 text-[10px] leading-5 outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
                      />
                      <div className="mt-3 flex flex-wrap gap-2">
                        <Button
                          variant="outline"
                          size="sm"
                          icon={<XCircle size={13} aria-hidden="true" />}
                          onClick={() => setDecisionMode("dismiss")}
                        >
                          Bác báo cáo
                        </Button>
                        <Button
                          size="sm"
                          icon={<Trash2 size={13} aria-hidden="true" />}
                          onClick={() => setDecisionMode("remove")}
                        >
                          {selectedReport.targetType === "comment"
                            ? "Gỡ bình luận"
                            : "Gỡ bài đăng"}
                        </Button>
                        {selectedReport.status === "Chờ xử lý" && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={startReview}
                          >
                            Bắt đầu xem xét
                          </Button>
                        )}
                        {selectedReport.status !== "Cần ngữ cảnh" && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={requestContext}
                          >
                            Cần ngữ cảnh
                          </Button>
                        )}
                      </div>

                      {decisionMode && (
                        <div className="mt-4 border-t border-line pt-3">
                          <p className="text-[9px] font-semibold uppercase tracking-wide text-primary">
                            {decisionMode === "remove"
                              ? "Xác nhận trước khi gỡ"
                              : "Xác nhận bác báo cáo"}
                          </p>
                          {decisionMode === "remove" && (
                            <>
                              <p className="mt-1 text-[10px] leading-4 text-muted">
                                Chỉ gỡ{" "}
                                {selectedReport.targetType === "comment"
                                  ? "bình luận bị báo cáo"
                                  : "bài đăng bị báo cáo"}
                                . Thao tác sẽ cập nhật giao diện cộng đồng trên
                                thiết bị này.
                              </p>
                              <label className="mt-3 flex items-start gap-2 text-[10px] leading-4">
                                <input
                                  type="checkbox"
                                  checked={confirmRemoval}
                                  onChange={(event) =>
                                    setConfirmRemoval(event.target.checked)
                                  }
                                  className="mt-0.5 size-3.5 shrink-0 accent-primary"
                                />
                                Xác nhận nội dung vi phạm và đồng ý gỡ khỏi cộng
                                đồng.
                              </label>
                            </>
                          )}
                          <div className="mt-3 flex flex-wrap gap-2">
                            <Button
                              size="sm"
                              disabled={
                                !evidenceChecked ||
                                !policyChecked ||
                                !decisionNotes.trim() ||
                                (decisionMode === "remove" && !confirmRemoval)
                              }
                              onClick={() =>
                                finalizeDecision(
                                  decisionMode === "remove"
                                    ? "removed"
                                    : "dismissed",
                                )
                              }
                            >
                              {decisionMode === "remove"
                                ? "Xác nhận gỡ"
                                : "Xác nhận bác báo cáo"}
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={cancelDecision}
                            >
                              Hủy
                            </Button>
                          </div>
                        </div>
                      )}

                      {pageNotice && (
                        <p
                          role="status"
                          className="mt-3 flex items-start gap-1.5 text-[10px] leading-4 text-warning"
                        >
                          <AlertCircle size={13} className="mt-0.5 shrink-0" />
                          {pageNotice}
                        </p>
                      )}
                    </>
                  )}
                </AdminCard>

                {selectedReport.status === "Đã xử lý" && (
                  <AdminCard title="Trạng thái thay thế sau quyết định">
                    <ResolvedDecision report={selectedReport} />
                  </AdminCard>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

function ResolvedDecision({ report }) {
  return (
    <div className="rounded-md border border-success/20 bg-success-soft p-3">
      <p className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-success">
        <CheckCircle2 size={14} aria-hidden="true" />
        Trạng thái thay thế · đã xử lý
      </p>
      <p className="mt-2 text-xs font-semibold text-ink">
        {report.decisionLabel || "Đã xử lý báo cáo"}
      </p>
      <p className="mt-1 text-[10px] leading-4 text-muted">
        {report.id} · Lý do: {report.reason}
      </p>
      {report.moderatorNotes && (
        <p className="mt-2 text-[10px] leading-5 text-ink">
          {report.moderatorNotes}
        </p>
      )}
      {report.resolvedAt && (
        <p className="mt-2 flex items-center gap-1 text-[9px] text-muted">
          <Clock3 size={11} aria-hidden="true" />
          {dateTimeFormat.format(new Date(report.resolvedAt))}
        </p>
      )}
    </div>
  );
}
