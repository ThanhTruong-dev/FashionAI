import CampaignStatusBadge from "./CampaignStatusBadge";
import formatPrice from "../../utils/formatPrice";

const formatDate = (val) => {
  if (!val) return "—";
  try {
    const d = new Date(`${val}T00:00:00`);
    return isNaN(d.getTime()) ? val : d.toLocaleDateString("vi-VN");
  } catch {
    return val;
  }
};

export default function CampaignTable({ campaigns = [] }) {
  return (
    <section className="mb-5 overflow-hidden rounded-lg border border-line bg-white">
      <div className="flex items-center justify-between gap-3 px-4 py-3.5"><h2 className="text-sm font-semibold">Chiến dịch của bạn</h2><span className="rounded bg-neutral-soft px-2 py-1 text-[9px] text-muted">Dữ liệu mẫu - 01/09/2026</span></div>
      <div className="overflow-x-auto"><table className="w-full min-w-[720px] border-collapse text-left text-[10px]"><thead className="bg-table text-[9px] font-semibold text-muted"><tr>{["Chiến dịch / lịch chạy", "Vị trí", "Ngân sách", "Hiển thị / Nhấp", "CTR", "Trạng thái"].map((heading) => <th key={heading} className="px-4 py-2.5">{heading}</th>)}</tr></thead>
        <tbody>{(campaigns || []).map((campaign) => { const budgetPercent = campaign.budget > 0 ? Math.min(100, (campaign.spentBudget / campaign.budget) * 100) : 0; return <tr key={campaign.id} className="border-t border-divider"><td className="px-4 py-2.5"><strong className="block text-[10px] text-ink">{campaign.name}</strong><span className="text-[9px] text-muted">{formatDate(campaign.startDate)} – {formatDate(campaign.endDate)}</span><span className="mt-1 block text-[9px] text-muted">{campaign.boostTier} boost</span></td><td className="px-4 py-2.5">{campaign.placement}</td><td className="min-w-40 px-4 py-2.5"><span className="block whitespace-nowrap">{formatPrice(campaign.spentBudget || 0)} / {formatPrice(campaign.budget || 0)}</span><span className="mt-1 block h-1.5 overflow-hidden rounded-full bg-neutral-soft"><span className="block h-full rounded-full bg-primary" style={{ width: `${budgetPercent}%` }} /></span></td><td className="px-4 py-2.5">{campaign.impressions} / {campaign.clicks}</td><td className="px-4 py-2.5">{campaign.ctr}</td><td className="px-4 py-2.5"><CampaignStatusBadge>{campaign.status}</CampaignStatusBadge></td></tr>; })}</tbody>
      </table></div>
      <p className="px-4 py-3 text-[9px] text-muted">Số lượt nhấp là nhấp “Mở cửa hàng”, không phải số đơn hàng. Các chiến dịch chưa chạy không có chỉ số.</p>
    </section>
  );
}
