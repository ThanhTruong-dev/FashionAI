export default function CampaignStatusBadge({ children }) {
  const statusClass = children === "Đang chạy" ? "bg-success-soft text-success" : children === "Chờ duyệt" ? "bg-warning-soft text-warning" : "bg-neutral-soft text-neutral";
  return <span className={`inline-flex whitespace-nowrap rounded px-2 py-1 text-[9px] font-semibold ${statusClass}`}>{children}</span>;
}
