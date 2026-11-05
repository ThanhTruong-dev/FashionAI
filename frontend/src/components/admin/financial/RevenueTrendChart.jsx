import AdminCard from "../AdminCard";

const number = new Intl.NumberFormat("vi-VN", { notation: "compact", maximumFractionDigits: 1 });

function moneyTick(value) {
  return value >= 1000000 ? `${number.format(value)} ₫` : `${Math.round(value / 1000)}k ₫`;
}

export default function RevenueTrendChart({ points }) {
  const width = 680;
  const height = 250;
  const left = 68;
  const right = 16;
  const top = 20;
  const bottom = 44;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const maxValue = Math.max(1, ...points.flatMap((point) => [point.ads, point.vip]));
  const axisMax = Math.ceil(maxValue / 500000) * 500000 || 500000;
  const x = (index) => left + (points.length <= 1 ? plotWidth / 2 : (index / (points.length - 1)) * plotWidth);
  const y = (value) => top + plotHeight - (value / axisMax) * plotHeight;
  const line = (key) => points.map((point, index) => `${index ? "L" : "M"}${x(index)},${y(point[key])}`).join(" ");
  const labelStep = Math.max(1, Math.ceil(points.length / 6));
  const ticks = [0, axisMax / 2, axisMax];

  return (
    <AdminCard title="Xu hướng doanh thu" action={<span className="rounded bg-primary-soft px-2 py-1 text-[9px] font-semibold text-primary">THEO NGÀY</span>}>
      <div className="mb-3 flex flex-wrap gap-x-4 gap-y-2 text-[10px] text-muted">
        <span className="inline-flex items-center gap-1.5"><i className="size-2 rounded-full bg-primary" />Quảng cáo Boost</span>
        <span className="inline-flex items-center gap-1.5"><i className="size-2 rounded-full bg-[#bd8b59]" />Đăng ký VIP</span>
      </div>
      {points.length ? (
        <div className="min-w-0 overflow-hidden">
          <svg className="block aspect-[680/250] w-full" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Biểu đồ đường doanh thu quảng cáo Boost và gói VIP theo thời gian">
            {ticks.map((tick) => <g key={tick}><line x1={left} y1={y(tick)} x2={width - right} y2={y(tick)} stroke="#e8e2df" strokeWidth="1" /><text x={left - 8} y={y(tick) + 4} textAnchor="end" fill="#807977" fontSize="10">{moneyTick(tick)}</text></g>)}
            <path d={line("ads")} fill="none" stroke="#68182c" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
            <path d={line("vip")} fill="none" stroke="#bd8b59" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
            {points.map((point, index) => index % labelStep === 0 || index === points.length - 1 ? <text key={point.date} x={x(index)} y={height - 12} textAnchor={index === 0 ? "start" : index === points.length - 1 ? "end" : "middle"} fill="#696260" fontSize="9">{point.label}</text> : null)}
          </svg>
        </div>
      ) : <p className="py-12 text-center text-xs text-muted">Chưa có dữ liệu doanh thu trong khoảng thời gian này.</p>}
      <p className="mt-1 text-[9px] leading-4 text-muted">Chỉ tính giao dịch thành công trong dữ liệu minh họa.</p>
    </AdminCard>
  );
}
