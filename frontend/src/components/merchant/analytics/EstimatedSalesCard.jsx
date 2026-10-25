export default function EstimatedSalesCard() {
  return (
    <section className="rounded-lg border border-line bg-white p-4" aria-labelledby="estimated-sales-title">
      <h2 id="estimated-sales-title" className="text-sm font-semibold">Cách đọc doanh số ước tính</h2>
      <p className="mt-4 text-[10px] leading-[1.7] text-ink">1.440 lượt nhấp × tỷ lệ chuyển đổi giả định 5% = 72 đơn ước tính.</p>
      <div className="my-3 border-t border-divider" />
      <p className="text-[10px] leading-[1.7] text-ink">72 × giá trị đơn giả định 400.000 ₫ = 28.800.000 ₫.</p>
      <span className="mt-3 inline-flex rounded bg-warning-soft px-2 py-1 text-[9px] font-semibold text-warning">Không có dữ liệu đơn hàng xác minh</span>
      <p className="mt-3 text-[9px] leading-[1.55] text-muted">FashionAI chỉ ghi nhận hiển thị và nhấp trong sản phẩm. Không dùng số ước tính này để đối soát doanh thu Shopee/Lazada.</p>
    </section>
  );
}
