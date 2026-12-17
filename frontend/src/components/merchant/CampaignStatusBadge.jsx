export default function CampaignStatusBadge({ children }) {
  const key = String(children || "").trim().toLowerCase();
  const labels = {
    active: "Đang chạy",
    scheduled: "Đã lên lịch",
    expired: "Đã hết hạn",
    running: "Đang chạy",
    "đang chạy": "Đang chạy",
    completed: "Hoàn tất",
    "hoàn tất": "Hoàn tất",
    pending_payment: "Chờ thanh toán",
    "chờ thanh toán": "Chờ thanh toán",
    pending_review: "Chờ duyệt",
    "chờ duyệt": "Chờ duyệt",
    draft: "Bản nháp",
    "bản nháp": "Bản nháp",
    rejected: "Từ chối",
    "từ chối": "Từ chối",
    cancelled: "Đã hủy",
    "đã hủy": "Đã hủy",
  };
  const label = labels[key] || children || "—";

  let badgeClass = "border-slate-200 bg-slate-100 text-slate-700";
  let dotClass = "bg-slate-400";

  if (label === "Đang chạy") {
    badgeClass = "border-emerald-300 bg-emerald-50 text-emerald-800 shadow-[0_1px_2px_rgba(16,185,129,0.12)]";
    dotClass = "bg-emerald-500";
  } else if (label === "Hoàn tất") {
    badgeClass = "border-sky-300 bg-sky-50 text-sky-800";
    dotClass = "bg-sky-500";
  } else if (label === "Chờ thanh toán" || label === "Chờ duyệt") {
    badgeClass = "border-amber-300 bg-amber-50 text-amber-800 shadow-[0_1px_2px_rgba(245,158,11,0.12)]";
    dotClass = "bg-amber-500";
  } else if (label === "Từ chối" || label === "Đã hủy") {
    badgeClass = "border-rose-300 bg-rose-50 text-rose-800";
    dotClass = "bg-rose-500";
  }

  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[10px] font-bold tracking-wide ${badgeClass}`}>
      <span className={`size-1.5 rounded-full ${dotClass}`} aria-hidden="true" />
      {label}
    </span>
  );
}
