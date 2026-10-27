import { ctrTrend } from "../../../mocks/merchantAnalytics";

const chartPoints = ctrTrend.map((point, index) => {
  const x = 34 + index * 66.5;
  const y = 166 - (point.value - 1) * 36;
  return `${x},${y}`;
}).join(" ");

export default function CtrTrendChart() {
  return (
    <section className="rounded-lg border border-line bg-white p-4" aria-labelledby="ctr-trend-title">
      <div className="flex items-center justify-between gap-3">
        <h2 id="ctr-trend-title" className="text-sm font-semibold">Xu hướng tỷ lệ nhấp</h2>
        <span className="rounded bg-primary-soft px-2 py-1 text-[9px] font-semibold text-primary">CTR theo ngày</span>
      </div>
      <div className="mt-4 min-w-0">
        <svg className="merchant-analytics-chart w-full" viewBox="0 0 620 220" role="img" aria-labelledby="ctr-chart-title ctr-chart-description" preserveAspectRatio="none">
          <title id="ctr-chart-title">Xu hướng CTR từ ngày 01 đến ngày 09 tháng 10</title>
          <desc id="ctr-chart-description">Đường CTR minh họa tăng từ khoảng 1,3 phần trăm lên 4,3 phần trăm qua chín ngày.</desc>
          {[40, 88, 136].map((y, index) => <g key={y}><line x1="34" y1={y} x2="596" y2={y} stroke="#e8e2df" strokeWidth="1" /><text x="0" y={y + 4} fill="#807977" fontSize="10">{4 - index}%</text></g>)}
          <polyline points={chartPoints} fill="none" stroke="#68182c" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
          {[0, 2, 4, 6, 8].map((index) => <text key={ctrTrend[index].date} x={34 + index * 66.5} y="192" textAnchor={index === 0 ? "start" : index === 8 ? "end" : "middle"} fill="#696260" fontSize="10">{ctrTrend[index].date}</text>)}
        </svg>
      </div>
      <p className="mt-1 text-[9px] leading-4 text-muted">Đường xu hướng minh họa · CTR tổng được tính theo tổng lượt nhấp / tổng lượt hiển thị, không phải trung bình các ngày.</p>
    </section>
  );
}
