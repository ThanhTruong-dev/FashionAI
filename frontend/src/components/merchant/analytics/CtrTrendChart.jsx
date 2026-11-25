export default function CtrTrendChart({ points = [] }) {
  const max = Math.max(1, ...points.map((point) => point.value));
  const chartPoints = points.map((point, index) => `${34 + (points.length < 2 ? 281 : index * 562 / (points.length - 1))},${166 - point.value / max * 126}`).join(" ");
  return (
    <section className="min-w-0 rounded-lg border border-line bg-white p-4" aria-labelledby="ctr-trend-title">
      <div className="flex items-center justify-between gap-3">
        <h2 id="ctr-trend-title" className="text-sm font-semibold">Xu hướng tỷ lệ nhấp</h2>
        <span className="rounded bg-primary-soft px-2 py-1 text-[9px] font-semibold text-primary">CTR theo ngày</span>
      </div>
      <div className="mt-4 min-w-0">
        <svg className="merchant-analytics-chart w-full" viewBox="0 0 620 220" role="img" aria-labelledby="ctr-chart-title ctr-chart-description" preserveAspectRatio="none">
          <title id="ctr-chart-title">Xu hướng CTR theo kỳ đã chọn</title>
          <desc id="ctr-chart-description">Đường CTR lấy từ dữ liệu marketing của merchant.</desc>
          {[40, 88, 136].map((y, index) => <g key={y}><line x1="34" y1={y} x2="596" y2={y} stroke="#e8e2df" strokeWidth="1" /><text x="0" y={y + 4} fill="#807977" fontSize="10">{((max * (3 - index) / 3)).toFixed(1)}%</text></g>)}
          <polyline points={chartPoints} fill="none" stroke="#68182c" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
          {points.map((point, index) => (index === 0 || index === points.length - 1 || index % Math.ceil(points.length / 5) === 0) && <text key={point.date} x={34 + (points.length < 2 ? 281 : index * 562 / (points.length - 1))} y="192" textAnchor="middle" fill="#696260" fontSize="10">{point.date}</text>)}
        </svg>
      </div>
      <p className="mt-1 text-[9px] leading-4 text-muted">CTR tổng được tính theo tổng lượt nhấp / tổng lượt hiển thị, không phải trung bình các ngày.</p>
    </section>
  );
}
