import AdminCard from "../AdminCard";
import { formatCompactNumber } from "../../../utils/formatPrice";

const segments = [
  { key: "feed", label: "Quảng cáo bảng tin", color: "#68182c" },
  { key: "topN", label: "Đẩy bài gợi ý AI", color: "#bd8b59" },
  { key: "vip", label: "Gói VIP", color: "#a9b5a4" },
];
const formatCompactMoney = formatCompactNumber;

export default function RevenueSourceChart({ values }) {
  const amounts = segments.map((segment) => ({ ...segment, value: values[segment.key] || 0 }));
  const total = amounts.reduce((sum, segment) => sum + segment.value, 0);
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const visibleAmounts = amounts.filter((segment) => segment.value > 0);

  return (
    <AdminCard title="Tỷ trọng dòng doanh thu">
      {total > 0 ? (
        <div className="grid items-center gap-4 sm:grid-cols-[160px_minmax(0,1fr)]">
          <svg viewBox="0 0 140 140" className="mx-auto w-full max-w-[150px]" role="img" aria-label={`Tổng doanh thu ${formatCompactMoney(total)} đồng, phân bổ theo nguồn`}>
            {visibleAmounts.map((segment, index) => {
              const length = (segment.value / total) * circumference;
              const currentOffset = visibleAmounts.slice(0, index).reduce((sum, previous) => sum + (previous.value / total) * circumference, 0);
              return <circle key={segment.key} cx="70" cy="70" r={radius} fill="none" stroke={segment.color} strokeWidth="18" strokeDasharray={`${length} ${circumference - length}`} strokeDashoffset={-currentOffset} transform="rotate(-90 70 70)" />;
            })}
            <text x="70" y="66" textAnchor="middle" fill="#807977" fontSize="9">Tổng thu</text>
            <text x="70" y="82" textAnchor="middle" fill="#242424" fontSize="12" fontWeight="700">{formatCompactMoney(total)} ₫</text>
          </svg>
          <ul className="grid gap-3">
            {amounts.map((segment) => <li key={segment.key} className="flex items-start gap-2 text-[10px]"><i className="mt-1 size-2 shrink-0 rounded-full" style={{ backgroundColor: segment.color }} /><span className="min-w-0 flex-1 text-muted">{segment.label}<strong className="mt-0.5 block text-ink">{formatCompactMoney(segment.value)} ₫ <span className="font-normal text-muted">· {total ? ((segment.value / total) * 100).toFixed(1).replace(".", ",") : "0"}%</span></strong></span></li>)}
          </ul>
        </div>
      ) : <p className="py-12 text-center text-xs text-muted">Chưa có dữ liệu để phân bổ doanh thu.</p>}
    </AdminCard>
  );
}
