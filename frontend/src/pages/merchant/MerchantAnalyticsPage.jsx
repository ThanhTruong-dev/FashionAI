import MerchantFooter from "../../components/merchant/MerchantFooter";
import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import AnalyticsMetricCard from "../../components/merchant/analytics/AnalyticsMetricCard";
import CampaignAttributionTable from "../../components/merchant/analytics/CampaignAttributionTable";
import CtrTrendChart from "../../components/merchant/analytics/CtrTrendChart";
import EstimatedSalesCard from "../../components/merchant/analytics/EstimatedSalesCard";
import ProductPerformanceTable from "../../components/merchant/analytics/ProductPerformanceTable";
import { errorMessage } from "../../services/apiErrors";
import { exportMerchantMarketingReport, getMerchantMarketingAnalytics } from "../../services/merchantAnalyticsService";

const tabs = [
  { id: "overview", label: "Tổng quan" },
  { id: "products", label: "Theo sản phẩm" },
  { id: "campaigns", label: "Theo chiến dịch" },
];

const periods = { october: { from: "2026-10-01", to: "2026-10-10" }, september: { from: "2026-09-01", to: "2026-10-01" } };

export default function MerchantAnalyticsPage() {
  const [activeTab, setActiveTab] = useState("overview");
  const [dateRange, setDateRange] = useState("october");
  const [downloadMessage, setDownloadMessage] = useState("");
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const period = periods[dateRange];

  useEffect(() => {
    let active = true;
    const load = async () => {
      setLoading(true); setLoadError("");
      try {
        const result = await getMerchantMarketingAnalytics({ fromUtc: `${period.from}T00:00:00Z`, toUtc: `${period.to}T00:00:00Z`, tab: activeTab, granularity: "day", page: 1, pageSize: 100 });
        if (active) setAnalytics(result);
      } catch (error) { if (active) { setAnalytics(null); setLoadError(errorMessage(error)); } }
      finally { if (active) setLoading(false); }
    };
    load(); return () => { active = false; };
  }, [activeTab, period.from, period.to]);

  const products = (analytics?.products?.items || []).map((product) => ({ id: product.productId, name: product.productName, impressions: product.impressionsCount || 0, clicks: product.clicksCount || 0, ctr: `${(product.ctrPercent ?? 0).toFixed(2)}%`, source: product.storePlatform || "Store" }));
  const campaigns = (analytics?.campaigns?.items || []).map((campaign) => ({ id: campaign.campaignId, name: campaign.campaignName, impressions: campaign.impressionsCount || 0, clicks: campaign.clicksCount || 0, ctr: `${(campaign.ctrPercent ?? 0).toFixed(2)}%`, status: campaign.status || "—" }));
  const trend = (analytics?.ctrTrend || []).map((point) => ({ date: point.date ? new Date(point.date).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" }) : "—", value: point.ctrPercent ?? 0 }));
  const metrics = [
    { label: "Hiển thị tài trợ", value: new Intl.NumberFormat("vi-VN").format(analytics?.kpis?.sponsoredImpressionsCount || 0), note: "Sponsored impressions" },
    { label: "Nhấp cửa hàng", value: new Intl.NumberFormat("vi-VN").format(analytics?.kpis?.storeClicksCount || 0), note: "Clicks được ghi nhận" },
    { label: "CTR", value: `${(analytics?.kpis?.ctrPercent || 0).toFixed(2)}%`, note: "Clicks / impressions" },
    { label: "Doanh số ước tính", value: `${new Intl.NumberFormat("vi-VN").format(analytics?.kpis?.estimatedRevenueVnd || 0)} ₫`, note: analytics?.kpis?.isRevenueEstimated ? "Ước tính" : "Đã xác minh" },
  ];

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

  const exportReport = async () => {
    try {
      const result = await exportMerchantMarketingReport({ fromUtc: `${period.from}T00:00:00Z`, toUtc: `${period.to}T00:00:00Z`, format: "csv", scope: activeTab === "overview" ? "all" : activeTab });
      const bytes = Uint8Array.from(atob(result.contentBase64), (character) => character.charCodeAt(0));
      const url = URL.createObjectURL(new Blob([bytes], { type: result.contentType || "text/csv" }));
    const downloadLink = document.createElement("a");
    downloadLink.href = url;
      downloadLink.download = result.fileName || `fashionai-analytics-${activeTab}.csv`;
    downloadLink.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
      setDownloadMessage("Đã xuất báo cáo CSV từ dữ liệu Backend.");
    } catch (error) { setDownloadMessage(errorMessage(error)); }
  };

  return (
    <div className="merchant-analytics-page">
      <header className="mb-4 flex items-end justify-between gap-5 max-[620px]:items-start">
        <div>
          <p className="mb-1.5 text-[9px] font-bold tracking-wide text-primary">LINEN STUDIO / ANALYTICS</p>
          <h1 className="font-serif text-[27px] leading-tight font-bold max-[500px]:text-[23px]">Hiệu quả khám phá sản phẩm</h1>
          <p className="mt-1.5 text-[10px] leading-4 text-muted">Hiệu quả hiển thị, nhấp và chiến dịch của cửa hàng theo kỳ đã chọn.</p>
        </div>
        <button type="button" onClick={exportReport} className="inline-flex shrink-0 items-center gap-2 rounded-md border border-line bg-white px-3 py-2 text-[10px] font-semibold text-ink transition hover:border-primary hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary max-[620px]:mt-2"><Download size={14} />Xuất báo cáo</button>
      </header>

      <div className="merchant-analytics-tabs-row">
        <div role="tablist" aria-label="Phạm vi báo cáo" className="flex min-w-0 gap-5 overflow-x-auto border-b border-divider">
          {tabs.map((tab, index) => <button key={tab.id} id={`analytics-tab-${tab.id}`} type="button" role="tab" aria-selected={activeTab === tab.id} aria-controls={`analytics-panel-${tab.id}`} tabIndex={activeTab === tab.id ? 0 : -1} onKeyDown={(event) => handleTabKeyDown(event, index)} onClick={() => { setActiveTab(tab.id); setDownloadMessage(""); }} className={`shrink-0 border-b-2 px-0.5 pb-2 text-[10px] transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 ${activeTab === tab.id ? "border-primary font-semibold text-primary" : "border-transparent text-muted hover:text-ink"}`}>{tab.label}</button>)}
        </div>
        <label className="flex shrink-0 items-center gap-2 text-[9px] font-medium text-muted"><span className="sr-only">Khoảng ngày báo cáo</span><select value={dateRange} onChange={(event) => setDateRange(event.target.value)} className="rounded-md border border-line bg-white px-2.5 py-2 text-[10px] text-ink outline-none hover:border-context focus-visible:ring-2 focus-visible:ring-primary-soft"><option value="october">01/10 – 09/10/2026</option><option value="september">01/09 – 30/09/2026</option></select></label>
      </div>

      {loading && <p role="status" className="mt-3 text-[10px] text-muted">Đang tải dữ liệu phân tích…</p>}
      {loadError && <p role="alert" className="mt-3 rounded-md bg-danger/10 px-3 py-2 text-[10px] text-danger">{loadError}</p>}
      {downloadMessage && <p role="status" className="sr-only">{downloadMessage}</p>}

      <div className="mt-4 grid grid-cols-4 gap-3 merchant-analytics-metrics max-[900px]:grid-cols-2 max-[480px]:grid-cols-1">
        {metrics.map((metric) => <AnalyticsMetricCard key={metric.label} {...metric} />)}
      </div>

      <section id="analytics-panel-overview" role="tabpanel" tabIndex={0} aria-labelledby="analytics-tab-overview" className={`${activeTab === "overview" ? "" : "hidden"} merchant-analytics-overview mt-5`}>
        <div className="merchant-analytics-insights"><CtrTrendChart points={trend} /><EstimatedSalesCard formula={analytics?.formulaExplanation} /></div>
        <div className="mt-5 grid gap-5"><ProductPerformanceTable products={products} totalCount={analytics?.products?.totalCount || 0} /><CampaignAttributionTable campaigns={campaigns} /></div>
      </section>
      <section id="analytics-panel-products" role="tabpanel" tabIndex={0} aria-labelledby="analytics-tab-products" className={`${activeTab === "products" ? "" : "hidden"} mt-5`}><ProductPerformanceTable products={products} totalCount={analytics?.products?.totalCount || 0} /></section>
      <section id="analytics-panel-campaigns" role="tabpanel" tabIndex={0} aria-labelledby="analytics-tab-campaigns" className={`${activeTab === "campaigns" ? "" : "hidden"} mt-5`}><CampaignAttributionTable campaigns={campaigns} /></section>

      <MerchantFooter spacing="mt-8" />
    </div>
  );
}
