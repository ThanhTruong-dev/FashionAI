import CampaignStatusBadge from "../CampaignStatusBadge";

const numberFormat = new Intl.NumberFormat("vi-VN");

export default function CampaignAttributionTable({ campaigns = [] }) {
  return (
    <section className="rounded-lg border border-line bg-white p-4">
      <h2 className="mb-3 text-sm font-semibold">Phân bổ theo chiến dịch / nguồn</h2>
      <div className="overflow-x-auto rounded-md border border-line">
        <table className="w-full min-w-[620px] border-collapse text-left text-[10px]">
          <thead className="bg-table text-muted">
            <tr>
              {["Chiến dịch / Nguồn", "Hiển thị", "Nhấp", "CTR", "Trạng thái"].map((label) => (
                <th key={label} scope="col" className="px-3 py-2.5 font-semibold">
                  {label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {campaigns.map((campaign) => (
              <tr key={campaign.id} className="border-t border-divider">
                <th scope="row" className="px-3 py-3 font-medium text-ink">{campaign.name}</th>
                <td className="px-3 py-3">{numberFormat.format(campaign.impressions)}</td>
                <td className="px-3 py-3">{numberFormat.format(campaign.clicks)}</td>
                <td className="px-3 py-3">{campaign.ctr}</td>
                <td className="px-3 py-3">
                  <CampaignStatusBadge>{campaign.status}</CampaignStatusBadge>
                </td>
              </tr>
            ))}
            {!campaigns.length && (
              <tr>
                <td colSpan="5" className="px-3 py-6 text-center text-muted">
                  Chưa có dữ liệu chiến dịch trong kỳ này.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </section>
  );
}
