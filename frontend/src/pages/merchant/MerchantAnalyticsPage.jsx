import { useMemo, useState } from "react";
import { Download } from "lucide-react";
import AnalyticsMetricCard from "../../components/merchant/analytics/AnalyticsMetricCard";
import CampaignAttributionTable from "../../components/merchant/analytics/CampaignAttributionTable";
import CtrTrendChart from "../../components/merchant/analytics/CtrTrendChart";
import EstimatedSalesCard from "../../components/merchant/analytics/EstimatedSalesCard";
import ProductPerformanceTable from "../../components/merchant/analytics/ProductPerformanceTable";
import { analyticsMetrics, campaignAttribution, productPerformance } from "../../mocks/merchantAnalytics";

const tabs = [
  { id: "overview", label: "Tổng quan" },
  { id: "products", label: "Theo sản phẩm" },
  { id: "campaigns", label: "Theo chiến dịch" },
];

function csvCell(value) {
  return `"${String(value).replaceAll('"', '""')}"`;
}

function buildCsv(rows) {
  return rows.map((row) => row.map(csvCell).join(",")).join("\r\n");
}

export default function MerchantAnalyticsPage() {
  const [activeTab, setActiveTab] = useState("overview");
  const [dateRange, setDateRange] = useState("october");
  const [downloadMessage, setDownloadMessage] = useState("");
  const productRows = useMemo(() => [
    ["Sản phẩm", "Hiển thị", "Nhấp cửa hàng", "CTR", "Nguồn"],
    ...productPerformance.map((product) => [product.name, product.impressions, product.clicks, product.ctr, product.source]),
  ], []);
  const campaignRows = useMemo(() => [
    ["Chiến dịch / Nguồn", "Hiển thị", "Nhấp", "CTR", "Trạng thái"],
    ...campaignAttribution.map((campaign) => [campaign.name, campaign.impressions, campaign.clicks, campaign.ctr, campaign.status]),
  ], []);

  const handleTabKeyDown = (event, currentIndex) => {
    const nextIndex = event.key === "ArrowRight" ? (currentIndex + 1) % tabs.length
      : event.key === "ArrowLeft" ? (currentIndex - 1 + tabs.length) % tabs.length
        : event.key === "Home" ? 0
          : event.key === "End" ? tabs.length - 1
            : -1;
    if (nextIndex < 0) return;
    event.preventDefault();
    setActiveTab(tabs[nextIndex].id);
    document.getElementById(`analytics-tab-${tabs[nextIndex].id}`)?.focus();
  };

  const exportReport = () => {
    const rows = activeTab === "products" ? productRows : activeTab === "campaigns" ? campaignRows : [
      ...productRows,
      [],
      ...campaignRows,
    ];
    const csv = `\uFEFF${buildCsv(rows)}`;
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const downloadLink = document.createElement("a");
    downloadLink.href = url;
    downloadLink.download = `fashionai-analytics-${activeTab}-mock.csv`;
    downloadLink.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
    setDownloadMessage("Đã tạo tệp CSV từ dữ liệu minh họa đang hiển thị.");
  };

  return (
    <div className="merchant-analytics-page">
      <header className="mb-4 flex items-end justify-between gap-5 max-[620px]:items-start">
        <div>
          <p className="mb-1.5 text-[9px] font-bold tracking-wide text-primary">LINEN STUDIO / ANALYTICS</p>
          <h1 className="font-serif text-[27px] leading-tight font-bold max-[500px]:text-[23px]">Hiệu quả khám phá sản phẩm</h1>
          <p className="mt-1.5 text-[10px] leading-4 text-muted">Dữ liệu mẫu · 01–09/10/2026 · Không phải báo cáo của một doanh nghiệp đang hoạt động.</p>
        </div>
        <button type="button" onClick={exportReport} className="inline-flex shrink-0 items-center gap-2 rounded-md border border-line bg-white px-3 py-2 text-[10px] font-semibold text-ink transition hover:border-primary hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary max-[620px]:mt-2"><Download size={14} />Xuất báo cáo</button>
      </header>

      <div className="merchant-analytics-tabs-row">
        <div role="tablist" aria-label="Phạm vi báo cáo" className="flex min-w-0 gap-5 overflow-x-auto border-b border-divider">
          {tabs.map((tab, index) => <button key={tab.id} id={`analytics-tab-${tab.id}`} type="button" role="tab" aria-selected={activeTab === tab.id} aria-controls={`analytics-panel-${tab.id}`} tabIndex={activeTab === tab.id ? 0 : -1} onKeyDown={(event) => handleTabKeyDown(event, index)} onClick={() => { setActiveTab(tab.id); setDownloadMessage(""); }} className={`shrink-0 border-b-2 px-0.5 pb-2 text-[10px] transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 ${activeTab === tab.id ? "border-primary font-semibold text-primary" : "border-transparent text-muted hover:text-ink"}`}>{tab.label}</button>)}
        </div>
        <label className="flex shrink-0 items-center gap-2 text-[9px] font-medium text-muted"><span className="sr-only">Khoảng ngày báo cáo</span><select value={dateRange} onChange={(event) => setDateRange(event.target.value)} className="rounded-md border border-line bg-white px-2.5 py-2 text-[10px] text-ink outline-none hover:border-context focus-visible:ring-2 focus-visible:ring-primary-soft"><option value="october">01/10 – 09/10/2026</option><option value="september">01/09 – 30/09/2026</option></select></label>
      </div>

      {dateRange !== "october" && <p role="status" className="mt-3 rounded-md bg-primary-soft px-3 py-2 text-[10px] text-primary">Bộ dữ liệu minh họa chỉ có kỳ 01–09/10/2026; số liệu bên dưới không thay đổi theo khoảng ngày.</p>}
      {downloadMessage && <p role="status" className="sr-only">{downloadMessage}</p>}

      <div className="mt-4 grid grid-cols-4 gap-3 merchant-analytics-metrics max-[900px]:grid-cols-2 max-[480px]:grid-cols-1">
        {analyticsMetrics.map((metric) => <AnalyticsMetricCard key={metric.label} {...metric} />)}
      </div>

      <section id="analytics-panel-overview" role="tabpanel" tabIndex={0} aria-labelledby="analytics-tab-overview" className={`${activeTab === "overview" ? "" : "hidden"} merchant-analytics-overview mt-5`}>
        <div className="merchant-analytics-insights"><CtrTrendChart /><EstimatedSalesCard /></div>
        <div className="mt-5 grid gap-5"><ProductPerformanceTable /><CampaignAttributionTable /></div>
      </section>
      <section id="analytics-panel-products" role="tabpanel" tabIndex={0} aria-labelledby="analytics-tab-products" className={`${activeTab === "products" ? "" : "hidden"} mt-5`}><ProductPerformanceTable /></section>
      <section id="analytics-panel-campaigns" role="tabpanel" tabIndex={0} aria-labelledby="analytics-tab-campaigns" className={`${activeTab === "campaigns" ? "" : "hidden"} mt-5`}><CampaignAttributionTable /></section>

      <footer className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-divider py-4 text-[9px] text-muted">
        <span>© 2026 FashionAI • Thiết kế giao diện minh họa</span>
        <nav aria-label="Thông tin cuối trang" className="flex items-center gap-2"><span>Quyền riêng tư</span><span>·</span><span>Trợ giúp</span><span>·</span><span>Tiếng Việt</span></nav>
      </footer>
    </div>
  );
}
