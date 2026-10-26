export default function StatusBadge({ status, children, tone }) {
  const variant =
    tone ||
    (status === "Đang xem xét"
      ? "primary"
      : status === "Chờ xử lý"
        ? "warning"
        : "neutral");
  const colors = {
    primary: "bg-primary-soft text-primary",
    warning: "bg-warning-soft text-warning",
    neutral: "bg-neutral-soft text-neutral",
  };
  return (
    <span
      className={`inline-block whitespace-nowrap rounded-[5px] px-2 py-1 text-[10px] font-semibold ${colors[variant] || colors.neutral}`}
    >
      {children ?? status}
    </span>
  );
}
