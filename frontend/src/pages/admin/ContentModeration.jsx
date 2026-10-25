import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Check,
  ChevronLeft,
  ChevronRight,
  Clock3,
  FileText,
  Image as ImageIcon,
  MessageSquare,
  RefreshCw,
  Search,
  ShieldCheck,
  X,
} from "lucide-react";
import AdminCard from "../../components/admin/AdminCard";
import DataTable from "../../components/admin/DataTable";
import Button from "../../components/common/Button";
import {
  getModerationItems,
  resolveModerationReport,
  updateModerationItem,
} from "../../services/moderationService";
import formatPrice from "../../utils/formatPrice";

const TABS = [
  { id: "pending", label: "Đang chờ xét duyệt" },
  { id: "review", label: "Cần xem xét" },
  { id: "approved", label: "Đã duyệt" },
  { id: "rejected", label: "Đã từ chối" },
];
const REASONS = [
  "Spam",
  "Nội dung không phù hợp",
  "Hình ảnh vi phạm",
  "Thông tin sai lệch",
  "Khác",
];
const PAGE_SIZE = 5;

const STATUS_LABELS = {
  pending: "Chờ duyệt",
  review: "Cần xem xét",
  approved: "Đã duyệt",
  rejected: "Đã từ chối",
};
const STATUS_TONES = {
  pending: "warning",
  review: "primary",
  approved: "success",
  rejected: "danger",
};

function ModerationStatus({ status }) {
  const tones = {
    warning: "bg-warning-soft text-warning",
    primary: "bg-primary-soft text-primary",
    success: "bg-success-soft text-success",
    danger: "bg-danger/10 text-danger",
  };
  return (
    <span
      className={`inline-flex whitespace-nowrap rounded-[5px] px-2 py-1 text-[10px] font-semibold ${tones[STATUS_TONES[status]]}`}
    >
      {STATUS_LABELS[status]}
    </span>
  );
}

function ModerationFilters({
  contentType,
  setContentType,
  reason,
  setReason,
  query,
  setQuery,
  onClear,
}) {
  const selectClass =
    "min-w-0 rounded-[5px] border border-line bg-white px-2.5 py-2 text-[11px] outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft";
  return (
    <div className="mb-4 grid gap-2.5 md:grid-cols-[minmax(135px,0.8fr)_minmax(160px,1fr)_minmax(200px,1.4fr)_auto]">
      <label className="grid gap-1 text-[10px] font-medium text-muted">
        Loại nội dung
        <select
          className={selectClass}
          value={contentType}
          onChange={(event) => setContentType(event.target.value)}
        >
          <option value="all">Tất cả</option>
          <option value="outfit">Outfit</option>
          <option value="comment">Bình luận</option>
          <option value="reported">Nội dung bị báo cáo</option>
        </select>
      </label>
      <label className="grid gap-1 text-[10px] font-medium text-muted">
        Lý do báo cáo
        <select
          className={selectClass}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
        >
          <option value="">Tất cả lý do</option>
          {REASONS.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </label>
      <label className="grid gap-1 text-[10px] font-medium text-muted">
        Tìm kiếm
        <span className="relative">
          <Search
            size={14}
            aria-hidden="true"
            className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-muted"
          />
          <input
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="ID, tiêu đề, người đăng..."
            className={`${selectClass} w-full pl-8`}
          />
        </span>
      </label>
      <button
        type="button"
        onClick={onClear}
        className="self-end rounded-[5px] px-2.5 py-2 text-[11px] font-medium text-primary hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary"
      >
        Xóa bộ lọc
      </button>
    </div>
  );
}

function ModerationDetail({ item }) {
  if (!item) {
    return (
      <AdminCard title="Chi tiết nội dung">
        <p className="py-10 text-center text-xs text-muted">
          Chọn một mục trong danh sách để xem chi tiết.
        </p>
      </AdminCard>
    );
  }
  return (
    <AdminCard
      title={
        <span className="flex items-center gap-2">
          {item.id} · {item.title}
          {item.reportCount > 0 && (
            <ModerationStatus status="review">
              {item.reportCount} báo cáo
            </ModerationStatus>
          )}
        </span>
      }
      action={<ModerationStatus status={item.status} />}
    >
      {item.type === "outfit" ? (
        <div className="grid gap-3 sm:grid-cols-[92px_minmax(0,1fr)]">
          {item.image ? (
            <img
              src={item.image}
              alt={item.imageAlt || `Outfit ${item.title}`}
              className="aspect-[3/4] w-full rounded-md bg-neutral-soft object-cover"
            />
          ) : (
            <div className="grid aspect-[3/4] place-items-center rounded-md bg-neutral-soft text-muted">
              <ImageIcon size={20} aria-hidden="true" />
            </div>
          )}
          <div className="min-w-0">
            <p className="text-xs font-semibold">{item.author}</p>
            <p className="mt-1 text-[10px] text-muted">
              Gửi lúc {item.submittedAt}
            </p>
            <h3 className="mt-3 text-sm font-semibold">
              {item.title || "Chưa có tiêu đề"}
            </h3>
            <p className="mt-1 whitespace-pre-wrap break-words text-[11px] leading-5 text-neutral">
              {item.description || "Bài đăng chưa có mô tả."}
            </p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {(item.styles || []).map((style) => (
                <span
                  key={style}
                  className="rounded-full bg-primary-soft px-2 py-1 text-[9px] text-primary"
                >
                  {style}
                </span>
              ))}
              {item.occasion && (
                <span className="rounded-full bg-neutral-soft px-2 py-1 text-[9px] text-neutral">
                  {item.occasion}
                </span>
              )}
            </div>
          </div>
        </div>
      ) : (
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold">
            <MessageSquare size={15} aria-hidden="true" />
            Bình luận của {item.author}
          </div>
          <p className="mt-3 rounded-md bg-cream p-3 text-xs leading-5">
            {item.description || "Bình luận không có nội dung."}
          </p>
          <p className="mt-2 text-[10px] text-muted">
            Liên quan đến bài đăng {item.sourcePostId} · {item.submittedAt}
          </p>
        </div>
      )}
      {item.products?.length > 0 && (
        <div className="mt-4 border-t border-divider pt-3">
          <h3 className="text-[11px] font-semibold">
            Sản phẩm gắn với outfit
          </h3>
          <ul className="mt-2 grid gap-2 sm:grid-cols-2">
            {item.products.map((product) => (
              <li
                key={product.id}
                className="flex min-w-0 items-center justify-between gap-2 rounded border border-line px-2.5 py-2 text-[10px]"
              >
                <span className="truncate">{product.name}</span>
                <span className="shrink-0 text-muted">
                  {Number.isFinite(product.price)
                    ? formatPrice(product.price)
                    : "Chưa có giá"}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {item.reportCount > 0 && (
        <div className="mt-4 rounded-md border border-warning/20 bg-warning-soft/40 p-3">
          <h3 className="flex items-center gap-2 text-[11px] font-semibold text-warning">
            <AlertTriangle size={14} aria-hidden="true" />
            Thông tin báo cáo
          </h3>
          <p className="mt-2 text-[10px] leading-5 text-neutral">
            {item.reportCount} lượt báo cáo · Lý do: {item.reportReason}
          </p>
          <p className="text-[10px] text-muted">
            Báo cáo nhận lúc {item.reportTime || "chưa có thời gian"}
          </p>
          <p className="mt-1 text-[10px] font-medium">
            Trạng thái: {item.reportResolved ? "Đã xử lý" : "Chưa xử lý"}
          </p>
        </div>
      )}
      {item.moderationHistory?.length > 0 && (
        <div className="mt-4 border-t border-divider pt-3">
          <h3 className="text-[11px] font-semibold">Lịch sử kiểm duyệt</h3>
          <ul className="mt-2 space-y-2">
            {item.moderationHistory.map((entry, index) => (
              <li
                key={`${entry.action}-${entry.time}-${index}`}
                className="flex gap-2 text-[10px]"
              >
                <Clock3
                  size={13}
                  className="mt-0.5 shrink-0 text-muted"
                  aria-hidden="true"
                />
                <span className="leading-5">
                  <strong>{entry.action}</strong> · {entry.moderator} ·{" "}
                  {entry.time}
                  {entry.note && (
                    <span className="block text-muted">{entry.note}</span>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
      <p className="mt-4 border-t border-divider pt-3 text-[9px] text-muted">
        Nội dung và lịch sử trong trang này là dữ liệu minh họa.
      </p>
    </AdminCard>
  );
}

function RejectConfirmation({ item, note, onNoteChange, onCancel, onConfirm, loading }) {
  if (!item) return null;
  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !loading) onCancel();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="reject-dialog-title"
        className="w-full max-w-md rounded-lg border border-line bg-white p-5"
      >
        <h2 id="reject-dialog-title" className="text-base font-semibold">
          Xác nhận từ chối nội dung
        </h2>
        <p className="mt-2 text-xs leading-5 text-muted">
          Bạn sắp từ chối “{item.title}” ({item.id}). Thao tác này chỉ cập nhật
          trạng thái demo trên frontend.
        </p>
        <label className="mt-4 block text-xs font-semibold" htmlFor="reject-note">
          Lý do từ chối <span className="text-danger">*</span>
        </label>
        <textarea
          id="reject-note"
          value={note}
          onChange={(event) => onNoteChange(event.target.value)}
          maxLength={500}
          rows={3}
          placeholder="Nhập lý do cụ thể để người đăng hiểu..."
          className="mt-2 w-full rounded-md border border-line px-3 py-2 text-xs outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
        />
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="outline" size="sm" onClick={onCancel} disabled={loading}>
            Hủy
          </Button>
          <Button
            size="sm"
            onClick={onConfirm}
            loading={loading}
            disabled={!note.trim()}
          >
            Xác nhận từ chối
          </Button>
        </div>
      </section>
    </div>
  );
}

function ModerationDecisionPanel({
  item,
  note,
  onNoteChange,
  onAction,
  onResolveReport,
  loading,
}) {
  const canReview = item && ["pending", "review"].includes(item.status);
  return (
    <AdminCard title="Quyết định kiểm duyệt">
      {!item ? (
        <p className="py-10 text-center text-xs text-muted">
          Chọn nội dung để xem các thao tác kiểm duyệt.
        </p>
      ) : (
        <>
          <p className="mb-2 text-[10px] text-muted">
            {item.id} · {item.author}
          </p>
          <label
            htmlFor="moderation-note"
            className="mb-1.5 block text-[11px] font-semibold"
          >
            Lý do xử lý
            {item.status !== "approved" && item.status !== "rejected" && (
              <span className="ml-1 text-muted">(bắt buộc khi từ chối/yêu cầu sửa)</span>
            )}
          </label>
          <textarea
            id="moderation-note"
            value={note}
            onChange={(event) => onNoteChange(event.target.value)}
            maxLength={500}
            rows={3}
            placeholder="Nhập lý do duyệt, từ chối hoặc yêu cầu chỉnh sửa nội dung..."
            className="w-full resize-y rounded-md border border-line px-3 py-2.5 text-[11px] leading-5 outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft disabled:bg-neutral-soft"
            disabled={!canReview || loading}
          />
          <p className="mt-1 text-right text-[9px] text-muted">
            {note.length}/500
          </p>

          {item.reportCount > 0 && (
            <div className="mt-3 rounded-md bg-cream p-3">
              <p className="text-[10px] font-semibold">Báo cáo liên quan</p>
              <p className="mt-1 text-[10px] leading-5 text-muted">
                {item.reportReason} · {item.reportCount} lượt
              </p>
              {!item.reportResolved && (
                <Button
                  variant="outline"
                  size="sm"
                  className="mt-2"
                  onClick={onResolveReport}
                  loading={loading}
                >
                  Đã xử lý báo cáo
                </Button>
              )}
            </div>
          )}

          {canReview ? (
            <>
              <div className="mt-4 grid grid-cols-2 gap-2">
                <Button
                  size="sm"
                  onClick={() => onAction("approve")}
                  loading={loading}
                  icon={<Check size={14} aria-hidden="true" />}
                >
                  Duyệt bài
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => onAction("requestChanges")}
                  loading={loading}
                >
                  Yêu cầu chỉnh sửa
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  className="col-span-2 border-danger/30 text-danger hover:bg-danger/10"
                  onClick={() => onAction("reject")}
                  loading={loading}
                >
                  Từ chối bài
                </Button>
              </div>
              {item.status === "review" && (
                <p className="mt-3 text-[10px] leading-5 text-muted">
                  Nội dung đang cần xem xét thêm. Kiểm tra lý do báo cáo và ghi
                  chú trước khi xử lý.
                </p>
              )}
            </>
          ) : (
            <p className="mt-4 rounded-md bg-neutral-soft p-3 text-[10px] leading-5 text-neutral">
              Nội dung đã được xử lý. Không còn thao tác duyệt cho trạng thái
              hiện tại.
            </p>
          )}
          <p className="mt-4 border-t border-divider pt-3 text-[9px] leading-4 text-muted">
            Các thao tác chỉ được mô phỏng trong frontend. Chưa có API kiểm
            duyệt hoặc thông báo đến người đăng.
          </p>
        </>
      )}
    </AdminCard>
  );
}

export default function ContentModeration() {
  const [items, setItems] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [activeTab, setActiveTab] = useState("pending");
  const [contentType, setContentType] = useState("all");
  const [reason, setReason] = useState("");
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(1);
  const [notes, setNotes] = useState({});
  const [rejectingItem, setRejectingItem] = useState(null);
  const [loading, setLoading] = useState(true);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refreshItems = useCallback(async ({ preserveSelection = true } = {}) => {
    setLoading(true);
    setError("");
    try {
      const result = await getModerationItems();
      setItems(result);
      setSelectedId((current) => {
        if (preserveSelection && result.some((item) => item.id === current))
          return current;
        return result.find((item) => item.status === activeTab)?.id || "";
      });
    } catch (loadError) {
      setError(loadError.message || "Không tải được danh sách kiểm duyệt.");
    } finally {
      setLoading(false);
    }
  }, [activeTab]);

  useEffect(() => {
    let active = true;
    getModerationItems()
      .then((result) => {
        if (!active) return;
        setItems(result);
        setSelectedId(
          result.find((item) => item.status === "pending")?.id || "",
        );
      })
      .catch((loadError) => {
        if (active)
          setError(loadError.message || "Không tải được danh sách kiểm duyệt.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const counts = useMemo(
    () =>
      TABS.reduce(
        (result, tab) => ({
          ...result,
          [tab.id]: items.filter((item) => item.status === tab.id).length,
        }),
        {},
      ),
    [items],
  );

  const filteredItems = useMemo(() => {
    const normalizedQuery = query.trim().toLocaleLowerCase("vi");
    return items.filter((item) => {
      const matchesTab = item.status === activeTab;
      const matchesType =
        contentType === "all" ||
        (contentType === "reported"
          ? item.reportCount > 0
          : item.type === contentType);
      const matchesReason = !reason || item.reportReason === reason;
      const haystack = [
        item.id,
        item.title,
        item.description,
        item.author,
        item.reporter,
      ]
        .filter(Boolean)
        .join(" ")
        .toLocaleLowerCase("vi");
      return (
        matchesTab &&
        matchesType &&
        matchesReason &&
        (!normalizedQuery || haystack.includes(normalizedQuery))
      );
    });
  }, [activeTab, contentType, items, query, reason]);

  const pageCount = Math.max(1, Math.ceil(filteredItems.length / PAGE_SIZE));
  const pageItems = filteredItems.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const selectedItem = items.find((item) => item.id === selectedId) || null;
  const currentNote = selectedItem
    ? notes[selectedItem.id] ?? selectedItem.moderationNote ?? ""
    : "";

  function changeTab(tabId) {
    setActiveTab(tabId);
    setPage(1);
    const firstItem = items.find((item) => item.status === tabId);
    setSelectedId(firstItem?.id || "");
  }

  function clearFilters() {
    setContentType("all");
    setReason("");
    setQuery("");
    setPage(1);
  }

  async function performAction(action) {
    if (!selectedItem || actionLoading) return;
    const note = currentNote.trim();
    if (["reject", "requestChanges"].includes(action) && !note) {
      setError(
        action === "reject"
          ? "Vui lòng nhập lý do trước khi từ chối."
          : "Vui lòng nhập ghi chú trước khi yêu cầu chỉnh sửa.",
      );
      return;
    }
    if (action === "reject") {
      setError("");
      setRejectingItem(selectedItem);
      return;
    }
    await commitDecision(action, note);
  }

  async function commitDecision(action, note) {
    if (!selectedItem || actionLoading) return;
    setActionLoading(true);
    setError("");
    try {
      const updated = await updateModerationItem(selectedItem.id, action, note);
      setItems((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setNotes((current) => ({ ...current, [updated.id]: updated.moderationNote }));
      setActiveTab(updated.status);
      setPage(1);
      setNotice(
        `${STATUS_LABELS[updated.status]} · cập nhật trong dữ liệu demo trên frontend.`,
      );
      setRejectingItem(null);
    } catch (actionError) {
      setError(actionError.message || "Không thể cập nhật trạng thái.");
    } finally {
      setActionLoading(false);
    }
  }

  async function resolveReport() {
    if (!selectedItem || actionLoading) return;
    setActionLoading(true);
    setError("");
    try {
      const updated = await resolveModerationReport(selectedItem.id);
      setItems((current) =>
        current.map((item) => (item.id === updated.id ? updated : item)),
      );
      setNotice("Báo cáo được đánh dấu đã xử lý trong dữ liệu demo.");
    } catch (actionError) {
      setError(actionError.message || "Không thể cập nhật báo cáo.");
    } finally {
      setActionLoading(false);
    }
  }

  const columns = [
    {
      key: "id",
      label: "ID / Nội dung",
      render: (item) => (
        <button
          type="button"
          onClick={() => setSelectedId(item.id)}
          className="flex max-w-[290px] items-center gap-2 text-left focus-visible:outline-2 focus-visible:outline-primary"
        >
          {item.image ? (
            <img
              src={item.image}
              alt=""
              className="size-10 shrink-0 rounded bg-neutral-soft object-cover"
            />
          ) : (
            <span className="grid size-10 shrink-0 place-items-center rounded bg-neutral-soft text-muted">
              <MessageSquare size={15} aria-hidden="true" />
            </span>
          )}
          <span className="min-w-0">
            <span className="block font-semibold text-primary">{item.id}</span>
            <span className="block truncate text-[10px] font-semibold text-ink">
              {item.title || "Chưa có tiêu đề"}
            </span>
            <span className="block truncate text-[9px] text-muted">
              {item.description || "Chưa có mô tả"}
            </span>
          </span>
        </button>
      ),
    },
    {
      key: "author",
      label: "Người đăng",
      render: (item) => (
        <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
          <span className="grid size-6 place-items-center rounded-full bg-neutral-soft text-[9px] font-semibold">
            {item.initials}
          </span>
          {item.author}
        </span>
      ),
    },
    {
      key: "reportReason",
      label: "Hạng mục / Báo cáo",
      render: (item) => (
        <span className="inline-flex items-center gap-1">
          {item.type === "comment" ? "Bình luận" : "Outfit"}
          {item.reportCount > 0 && (
            <span className="text-warning">
              · {item.reportReason} ({item.reportCount})
            </span>
          )}
        </span>
      ),
    },
    { key: "submittedAt", label: "Thời gian gửi" },
    {
      key: "status",
      label: "Trạng thái",
      render: (item) => <ModerationStatus status={item.status} />,
    },
    {
      key: "action",
      label: "Thao tác",
      render: (item) => (
        <button
          type="button"
          onClick={() => setSelectedId(item.id)}
          className="whitespace-nowrap font-semibold text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary"
        >
          {selectedId === item.id ? "Đang xem" : "Xem chi tiết"}
        </button>
      ),
    },
  ];

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="mb-2 text-[10px] font-bold text-primary">
            QUẢN TRỊ / KIỂM DUYỆT CỘNG ĐỒNG
          </p>
          <h1 className="font-serif text-[30px] leading-tight font-bold max-[450px]:text-[25px]">
            Kiểm duyệt nội dung
          </h1>
          <p className="mt-2 max-w-3xl text-xs leading-5 text-muted">
            Theo dõi các bài đăng outfit, xử lý nội dung vi phạm và đảm bảo
            chất lượng cộng đồng FashionAI.
          </p>
        </div>
        <Button
          variant="outline"
          size="sm"
          icon={<RefreshCw size={13} aria-hidden="true" />}
          onClick={() => refreshItems()}
          loading={loading}
        >
          Làm mới
        </Button>
      </div>

      <div className="mb-4 flex gap-1 overflow-x-auto border-b border-line">
        {TABS.map((tab) => (
          <button
            type="button"
            key={tab.id}
            onClick={() => changeTab(tab.id)}
            aria-pressed={activeTab === tab.id}
            className={`-mb-px inline-flex shrink-0 items-center gap-2 border-b-2 px-3 py-3 text-[11px] focus-visible:outline-2 focus-visible:outline-primary ${activeTab === tab.id ? "border-primary font-semibold text-primary" : "border-transparent text-muted hover:text-ink"}`}
          >
            {tab.label}
            <span
              className={`rounded-full px-1.5 py-0.5 text-[9px] ${activeTab === tab.id ? "bg-primary-soft text-primary" : "bg-neutral-soft text-neutral"}`}
            >
              {counts[tab.id] || 0}
            </span>
          </button>
        ))}
      </div>

      {notice && (
        <div
          role="status"
          className="mb-4 flex items-center gap-2 rounded-md border border-success/20 bg-success-soft px-3 py-2.5 text-[11px] text-success"
        >
          <ShieldCheck size={15} aria-hidden="true" />
          {notice}
        </div>
      )}
      {error && (
        <div
          role="alert"
          className="mb-4 flex items-center justify-between gap-3 rounded-md border border-danger/20 bg-danger/5 px-3 py-2.5 text-[11px] text-danger"
        >
          <span>{error}</span>
          <button
            type="button"
            onClick={() => setError("")}
            aria-label="Đóng lỗi"
          >
            <X size={14} aria-hidden="true" />
          </button>
        </div>
      )}

      <AdminCard
        title="Danh sách nội dung"
        action={
          <span className="text-[10px] text-muted">
            {filteredItems.length} mục · Dữ liệu demo
          </span>
        }
      >
        <ModerationFilters
          contentType={contentType}
          setContentType={(value) => {
            setContentType(value);
            setPage(1);
          }}
          reason={reason}
          setReason={(value) => {
            setReason(value);
            setPage(1);
          }}
          query={query}
          setQuery={(value) => {
            setQuery(value);
            setPage(1);
          }}
          onClear={clearFilters}
        />
        {loading ? (
          <div className="flex items-center justify-center gap-2 py-12 text-xs text-muted">
            <RefreshCw size={15} className="animate-spin" aria-hidden="true" />
            Đang tải danh sách...
          </div>
        ) : filteredItems.length ? (
          <>
            <DataTable columns={columns} rows={pageItems} />
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[10px] text-muted">
              <span>
                Hiển thị {(page - 1) * PAGE_SIZE + 1}–
                {Math.min(page * PAGE_SIZE, filteredItems.length)} trong{" "}
                {filteredItems.length} mục
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setPage((current) => Math.max(1, current - 1))}
                  disabled={page <= 1}
                  aria-label="Trang trước"
                  className="grid size-8 place-items-center rounded border border-line disabled:opacity-40"
                >
                  <ChevronLeft size={14} aria-hidden="true" />
                </button>
                <span>
                  Trang {page}/{pageCount}
                </span>
                <button
                  type="button"
                  onClick={() =>
                    setPage((current) => Math.min(pageCount, current + 1))
                  }
                  disabled={page >= pageCount}
                  aria-label="Trang tiếp theo"
                  className="grid size-8 place-items-center rounded border border-line disabled:opacity-40"
                >
                  <ChevronRight size={14} aria-hidden="true" />
                </button>
              </div>
            </div>
          </>
        ) : (
          <div className="py-10 text-center">
            <FileText
              size={22}
              className="mx-auto text-muted"
              aria-hidden="true"
            />
            <p className="mt-3 text-xs font-semibold">
              Không tìm thấy nội dung phù hợp
            </p>
            <p className="mt-1 text-[10px] text-muted">
              Thử đổi bộ lọc hoặc từ khóa tìm kiếm.
            </p>
            <button
              type="button"
              onClick={clearFilters}
              className="mt-3 text-[10px] font-semibold text-primary hover:underline"
            >
              Xóa bộ lọc
            </button>
          </div>
        )}
      </AdminCard>

      <div className="mt-5 grid items-start gap-4 xl:grid-cols-[minmax(0,1.25fr)_minmax(300px,0.8fr)]">
        <ModerationDetail item={selectedItem} />
        <ModerationDecisionPanel
          item={selectedItem}
          note={currentNote}
          onNoteChange={(value) =>
            selectedItem &&
            setNotes((current) => ({ ...current, [selectedItem.id]: value }))
          }
          onAction={performAction}
          onResolveReport={resolveReport}
          loading={actionLoading}
        />
      </div>
      {selectedItem && (
        <p className="mt-3 text-[9px] text-muted">
          <AlertTriangle size={12} className="mr-1 inline" aria-hidden="true" />
          Các quyết định kiểm duyệt ở đây chỉ thay đổi dữ liệu demo trong bộ
          nhớ frontend; chưa được ghi lên database hoặc gửi thông báo.
        </p>
      )}

      <RejectConfirmation
        item={rejectingItem}
        note={currentNote}
        onNoteChange={(value) =>
          rejectingItem &&
          setNotes((current) => ({ ...current, [rejectingItem.id]: value }))
        }
        onCancel={() => setRejectingItem(null)}
        onConfirm={() => commitDecision("reject", currentNote)}
        loading={actionLoading}
      />
    </div>
  );
}
