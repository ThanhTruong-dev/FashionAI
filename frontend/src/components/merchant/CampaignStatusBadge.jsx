export default function CampaignStatusBadge({ children }) {
  const labels = { active: "Đang chạy", running: "Đang chạy", completed: "Hoàn tất", pending_review: "Chờ duyệt", draft: "Bản nháp", rejected: "Từ chối", cancelled: "Đã hủy" };
  const label = labels[children] || children;
  const statusClass = ["Đang chạy", "Hoàn tất"].includes(label) ? "bg-success-soft text-success" : label === "Chờ duyệt" ? "bg-warning-soft text-warning" : label === "Từ chối" || label === "Đã hủy" ? "bg-red-50 text-red-700" : "bg-neutral-soft text-neutral";
  return <span className={`inline-flex whitespace-nowrap rounded px-2 py-1 text-[9px] font-semibold ${statusClass}`}>{label}</span>;
}
