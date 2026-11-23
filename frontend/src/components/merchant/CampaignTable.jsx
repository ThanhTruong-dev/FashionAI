import CampaignStatusBadge from "./CampaignStatusBadge";
import formatPrice from "../../utils/formatPrice";

const formatDate = (val) => {
  if (!val) return "—";
  try {
    const raw = String(val);
    const d = raw.includes("T") ? new Date(raw.endsWith("Z") || /[+-]\d\d:\d\d$/.test(raw) ? raw : `${raw}Z`) : new Date(`${raw}T00:00:00`);
    return isNaN(d.getTime()) ? val : d.toLocaleDateString("vi-VN");
  } catch {
    return val;
  }
};

export default function CampaignTable({ campaigns = [], onPayCampaign }) {
  return (
    <section className="mb-5 overflow-hidden rounded-lg border border-line bg-white">
      <div className="flex items-center justify-between gap-3 px-4 py-3.5"><h2 className="text-sm font-semibold">Chiến dịch của bạn</h2><span className="rounded bg-primary-soft px-2 py-1 text-[9px] font-medium text-primary">10k · 20k · 30k / ngày</span></div>
      <div className="overflow-x-auto"><table className="w-full min-w-[760px] border-collapse text-left text-[10px]"><thead className="bg-table text-[9px] font-semibold text-muted"><tr>{["Chiến dịch / lịch chạy", "Vị trí", "Tổng phí", "Hiển thị / Nhấp", "CTR", "Trạng thái", ""].map((heading, idx) => <th key={idx} className="px-4 py-2.5">{heading}</th>)}</tr></thead>
        <tbody>{(campaigns || []).map((campaign) => {
          const canPay = ["draft", "pending_payment", "pending_review"].includes(campaign.status);
          return (
            <tr key={campaign.id} className="border-t border-divider">
              <td className="px-4 py-2.5"><strong className="block text-[10px] text-ink">{campaign.name}</strong><span className="text-[9px] text-muted">{formatDate(campaign.startDate)} – {formatDate(campaign.endDate)}</span><span className="mt-1 block text-[9px] text-muted">{campaign.boostTier} boost</span></td>
              <td className="px-4 py-2.5">{campaign.placement}</td>
              <td className="min-w-28 px-4 py-2.5"><span className="block whitespace-nowrap font-semibold text-ink">{formatPrice(campaign.budget || 0)}</span><span className="text-[9px] text-muted">Trọn gói theo ngày</span></td>
              <td className="px-4 py-2.5">{campaign.impressions} / {campaign.clicks}</td>
              <td className="px-4 py-2.5">{campaign.ctr}</td>
              <td className="px-4 py-2.5"><CampaignStatusBadge>{campaign.status}</CampaignStatusBadge></td>
              <td className="px-4 py-2.5 text-right">
                {canPay && onPayCampaign && (
                  <button
                    type="button"
                    onClick={() => onPayCampaign(campaign)}
                    className="whitespace-nowrap rounded bg-primary px-2.5 py-1.5 text-[9px] font-semibold text-white hover:bg-[#501020]"
                  >
                    Thanh toán
                  </button>
                )}
              </td>
            </tr>
          );
        })}</tbody>
      </table></div>
      <p className="px-4 py-3 text-[9px] text-muted">Số lượt nhấp là lượt người dùng bấm vào sản phẩm tài trợ. Chiến dịch tự động kích hoạt ngay sau khi thanh toán VietQR thành công.</p>
    </section>
  );
}
