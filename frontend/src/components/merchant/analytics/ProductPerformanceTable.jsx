import { productPerformance } from "../../../mocks/merchantAnalytics";

const numberFormat = new Intl.NumberFormat("vi-VN");

export default function ProductPerformanceTable() {
  return (
    <section className="rounded-lg border border-line bg-white p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><h2 className="text-sm font-semibold">Hiệu quả sản phẩm</h2><p className="text-[9px] text-muted">4 sản phẩm · Tổng cùng kỳ 48.000 / 1.440</p></div>
      <div className="overflow-x-auto rounded-md border border-line">
        <table className="w-full min-w-[620px] border-collapse text-left text-[9px]">
          <thead className="bg-table text-muted"><tr>{["Sản phẩm", "Hiển thị", "Nhấp cửa hàng", "CTR", "Nguồn"].map((label) => <th key={label} scope="col" className="px-3 py-2.5 font-semibold">{label}</th>)}</tr></thead>
          <tbody>{productPerformance.map((product) => <tr key={product.id} className="border-t border-divider"><th scope="row" className="px-3 py-3 font-medium text-ink">{product.name}</th><td className="px-3 py-3">{numberFormat.format(product.impressions)}</td><td className="px-3 py-3">{numberFormat.format(product.clicks)}</td><td className="px-3 py-3">{product.ctr}</td><td className="px-3 py-3">{product.source}</td></tr>)}</tbody>
        </table>
      </div>
    </section>
  );
}
