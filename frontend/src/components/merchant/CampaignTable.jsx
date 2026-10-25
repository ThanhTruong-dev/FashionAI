const money = (value) => new Intl.NumberFormat("vi-VN").format(value || 0) + " ₫";

function StatusBadge({ children }) {
  const statusClass = children === "Đang chạy" ? "bg-success-soft text-success" : children === "Chờ duyệt" ? "bg-warning-soft text-warning" : "bg-neutral-soft text-neutral";
  return <span className={`inline-flex whitespace-nowrap rounded px-2 py-1 text-[9px] font-semibold ${statusClass}`}>{children}</span>;
}

export default function CampaignTable({ campaigns }) {
  return (
    <section className="mb-5 overflow-hidden rounded-lg border border-line bg-white">
      <div className="flex items-center justify-between gap-3 px-4 py-3.5"><h2 className="text-sm font-semibold">Chiến dịch của bạn</h2><span className="rounded bg-neutral-soft px-2 py-1 text-[9px] text-muted">Dữ liệu mẫu - 01/09/2026</span></div>
      <div className="overflow-x-auto"><table className="w-full min-w-[720px] border-collapse text-left text-[10px]"><thead className="bg-table text-[9px] font-semibold text-muted"><tr>{["Chiến dịch / lịch chạy", "Vị trí", "Ngân sách", "Hiển thị / Nhấp", "CTR", "Trạng thái"].map((heading) => <th key={heading} className="px-4 py-2.5">{heading}</th>)}</tr></thead>
        <tbody>{campaigns.map((campaign) => <tr key={campaign.id} className="border-t border-divider"><td className="px-4 py-2.5"><strong className="block text-[10px] text-ink">{campaign.name}</strong><span className="text-[9px] text-muted">{new Date(`${campaign.startDate}T00:00:00`).toLocaleDateString("vi-VN")} – {new Date(`${campaign.endDate}T00:00:00`).toLocaleDateString("vi-VN")}</span></td><td className="px-4 py-2.5">{campaign.placement}</td><td className="whitespace-nowrap px-4 py-2.5">{money(campaign.budget)}</td><td className="px-4 py-2.5">{campaign.impressions} / {campaign.clicks}</td><td className="px-4 py-2.5">{campaign.ctr}</td><td className="px-4 py-2.5"><StatusBadge>{campaign.status}</StatusBadge></td></tr>)}</tbody>
      </table></div>
      <p className="px-4 py-3 text-[9px] text-muted">Số lượt nhấp là nhấp “Mở cửa hàng”, không phải số đơn hàng. Các chiến dịch chưa chạy không có chỉ số.</p>
    </section>
  );
}
