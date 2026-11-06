export default function EstimatedSalesCard({ formula }) {
  return (
    <section className="rounded-lg border border-line bg-white p-4" aria-labelledby="estimated-sales-title">
      <h2 id="estimated-sales-title" className="text-sm font-semibold">Cách đọc doanh số ước tính</h2>
      <p className="mt-4 text-[10px] leading-[1.7] text-ink">{formula?.formula || "Chưa có dữ liệu doanh số ước tính cho kỳ này."}</p>
      <div className="my-3 border-t border-divider" />
      <p className="text-[10px] leading-[1.7] text-ink">{formula?.explanation || "FashionAI chỉ báo cáo các chỉ số có thể xác minh từ nền tảng."}</p>
      <span className="mt-3 inline-flex rounded bg-warning-soft px-2 py-1 text-[9px] font-semibold text-warning">Không có dữ liệu đơn hàng xác minh</span>
      <p className="mt-3 text-[9px] leading-[1.55] text-muted">{formula?.disclaimer || "Không dùng số ước tính này để đối soát doanh thu ngoài nền tảng."}</p>
    </section>
  );
}
