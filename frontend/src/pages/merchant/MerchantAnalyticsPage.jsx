import MerchantFooter from "../../components/merchant/MerchantFooter";
import { useEffect, useState } from "react";
import { Download } from "lucide-react";
import AnalyticsMetricCard from "../../components/merchant/analytics/AnalyticsMetricCard";
import CampaignAttributionTable from "../../components/merchant/analytics/CampaignAttributionTable";
import CtrTrendChart from "../../components/merchant/analytics/CtrTrendChart";
import formatPrice, { formatDate, formatNumber } from "../../utils/formatPrice";
import EstimatedSalesCard from "../../components/merchant/analytics/EstimatedSalesCard";
import ProductPerformanceTable from "../../components/merchant/analytics/ProductPerformanceTable";
import { errorMessage } from "../../services/apiErrors";
import { exportMerchantMarketingReport, getMerchantMarketingAnalytics } from "../../services/merchantAnalyticsService";
import { listProducts } from "../../services/products";
import { Link } from "react-router-dom";

const tabs = [
  { id: "overview", label: "Tổng quan" },
  { id: "products", label: "Theo sản phẩm" },
  { id: "campaigns", label: "Theo chiến dịch" },
];

function ProductStatusPill({ status }) {
  const key = String(status || "").trim().toLowerCase();
  const map = {
    active: { label: "Đang bán", cls: "border-emerald-300 bg-emerald-50 text-emerald-800", dot: "bg-emerald-500" },
    published: { label: "Đang bán", cls: "border-emerald-300 bg-emerald-50 text-emerald-800", dot: "bg-emerald-500" },
    in_stock: { label: "Còn hàng", cls: "border-emerald-300 bg-emerald-50 text-emerald-800", dot: "bg-emerald-500" },
    draft: { label: "Bản nháp", cls: "border-amber-300 bg-amber-50 text-amber-800", dot: "bg-amber-500" },
    pending: { label: "Chờ duyệt", cls: "border-amber-300 bg-amber-50 text-amber-800", dot: "bg-amber-500" },
    low_stock: { label: "Sắp hết hàng", cls: "border-amber-300 bg-amber-50 text-amber-800", dot: "bg-amber-500" },
    out_of_stock: { label: "Hết hàng", cls: "border-rose-300 bg-rose-50 text-rose-800", dot: "bg-rose-500" },
    inactive: { label: "Tạm ẩn", cls: "border-rose-300 bg-rose-50 text-rose-800", dot: "bg-rose-500" },
    hidden: { label: "Đã ẩn", cls: "border-rose-300 bg-rose-50 text-rose-800", dot: "bg-rose-500" },
    archived: { label: "Lưu trữ", cls: "border-slate-300 bg-slate-100 text-slate-700", dot: "bg-slate-400" },
  };
  const item = map[key] || { label: status || "—", cls: "border-primary/30 bg-primary-soft text-primary", dot: "bg-primary" };
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${item.cls}`}>
      <span className={`size-1.5 rounded-full ${item.dot}`} aria-hidden="true" />
      {item.label}
    </span>
  );
}

function reportingPeriods() {
  const now = new Date();
  const end = new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate() + 1));
  const start = new Date(end);
  start.setUTCDate(start.getUTCDate() - 30);
  const previous = new Date(start);
  previous.setUTCDate(previous.getUTCDate() - 30);
  const day = date => date.toISOString().slice(0, 10);
  return {
    recent: { from: day(start), to: day(end), label: "30 ngày gần đây" },
    previous: { from: day(previous), to: day(start), label: "30 ngày trước đó" },
  };
}

export default function MerchantAnalyticsPage() {
  const [activeTab, setActiveTab] = useState("overview");
  const [periods] = useState(reportingPeriods);
  const [dateRange, setDateRange] = useState("recent");
  const [catalogProducts, setCatalogProducts] = useState([]);
  const [catalogError, setCatalogError] = useState("");
  const [downloadMessage, setDownloadMessage] = useState("");
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");
  const period = periods[dateRange];

  useEffect(() => {
    const controller = new AbortController();
    listProducts(controller.signal).then(items => {
      if (!controller.signal.aborted) setCatalogProducts(items);
    }).catch(error => {
      if (!controller.signal.aborted) setCatalogError(errorMessage(error));
    });
    return () => controller.abort();
  }, []);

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
  const trend = (analytics?.ctrTrend || []).map((point) => ({ date: formatDate(point.date, { day: "2-digit", month: "2-digit" }), value: point.ctrPercent ?? 0 }));
  const metrics = [
    { label: "Hiển thị tài trợ", value: formatNumber(analytics?.kpis?.sponsoredImpressionsCount || 0), note: "Lượt hiển thị bài tài trợ" },
    { label: "Nhấp cửa hàng", value: formatNumber(analytics?.kpis?.storeClicksCount || 0), note: "Lượt nhấp được ghi nhận" },
    { label: "Tỷ lệ nhấp (CTR)", value: `${(analytics?.kpis?.ctrPercent || 0).toFixed(2)}%`, note: "Lượt nhấp / lượt hiển thị" },
    { label: "Doanh số ước tính", value: formatPrice(analytics?.kpis?.estimatedRevenueVnd || 0), note: analytics?.kpis?.isRevenueEstimated ? "Ước tính" : "Đã xác minh" },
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
    <div className="merchant-analytics-page min-w-0">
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
        <label className="flex shrink-0 items-center gap-2 text-[9px] font-medium text-muted"><span className="sr-only">Khoảng ngày báo cáo</span><select value={dateRange} onChange={(event) => setDateRange(event.target.value)} className="rounded-md border border-line bg-white px-2.5 py-2 text-[10px] text-ink outline-none hover:border-context focus-visible:ring-2 focus-visible:ring-primary-soft">{Object.entries(periods).map(([id, range]) => <option key={id} value={id}>{range.label}</option>)}</select></label>
      </div>

      {loading && <p role="status" className="mt-3 text-[10px] text-muted">Đang tải dữ liệu phân tích…</p>}
      {loadError && <p role="alert" className="mt-3 rounded-md bg-danger/10 px-3 py-2 text-[10px] text-danger">{loadError}</p>}
      {catalogError && <p role="alert" className="mt-3 rounded-md bg-danger/10 px-3 py-2 text-[10px] text-danger">Không tải được danh mục Studio: {catalogError}</p>}
      {downloadMessage && <p role="status" className="sr-only">{downloadMessage}</p>}

      {(activeTab === "overview" || activeTab === "products") && <section className="mt-5 min-w-0 rounded-lg border border-line bg-white p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2"><h2 className="text-sm font-semibold">Sản phẩm trong Studio ({catalogProducts.length})</h2><Link to="/merchant/products" className="text-xs text-primary hover:underline">Quản lý sản phẩm</Link></div>
        <p className="mb-3 text-xs text-muted">Danh mục hiện tại từ Studio. Các sản phẩm này chưa liên kết với dữ liệu đo lường chiến dịch bên dưới và chưa được tính vào báo cáo CSV.</p>
        <div className="overflow-x-auto"><table className="w-full text-left text-xs"><thead><tr className="border-b border-line"><th className="p-2">Sản phẩm</th><th className="p-2">SKU</th><th className="p-2">Trạng thái</th><th className="p-2">Nền tảng</th></tr></thead><tbody>{catalogProducts.map(product => <tr key={product.id} className="border-b border-line"><td className="p-2 font-medium text-ink">{product.name}</td><td className="p-2 text-muted">{product.sku}</td><td className="p-2"><ProductStatusPill status={product.status} /></td><td className="p-2">{product.marketplace}</td></tr>)}{!catalogProducts.length && !catalogError && <tr><td colSpan={4} className="p-4 text-center text-muted">Chưa có sản phẩm trong Studio.</td></tr>}</tbody></table></div>
      </section>}
      {!loading && !loadError && !(analytics?.campaigns?.totalCount || 0) && <p className="mt-4 text-xs text-muted">Chưa có chiến dịch của tài khoản này để thống kê. <Link to="/merchant/campaigns" className="text-primary underline">Tạo chiến dịch tài trợ</Link></p>}
      {!loading && !loadError && campaigns.length > 0 && !campaigns.some((c) => c.status === "active") && campaigns.some((c) => c.status === "pending_payment") && (
        <div role="status" className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-950">
          <span>
            Bạn có chiến dịch đang ở trạng thái <strong>Chờ thanh toán</strong>. Lượt hiển thị và lượt nhấp cửa hàng chỉ bắt đầu được ghi nhận sau khi thanh toán VietQR thành công và chiến dịch chuyển sang <strong>Đang chạy</strong>.
          </span>
          <Link to="/merchant/campaigns" className="shrink-0 font-semibold text-primary hover:underline">
            Đi đến thanh toán →
          </Link>
        </div>
      )}

      <div className="mt-4 grid grid-cols-4 gap-3 merchant-analytics-metrics max-[900px]:grid-cols-2 max-[480px]:grid-cols-1">
        {metrics.map((metric) => <AnalyticsMetricCard key={metric.label} {...metric} />)}
      </div>

      <section id="analytics-panel-overview" role="tabpanel" tabIndex={0} aria-labelledby="analytics-tab-overview" className={`${activeTab === "overview" ? "" : "hidden"} merchant-analytics-overview mt-5 min-w-0`}>
        <div className="merchant-analytics-insights"><CtrTrendChart points={trend} /><EstimatedSalesCard formula={analytics?.formulaExplanation} /></div>
        <div className="mt-5 grid grid-cols-1 gap-5"><ProductPerformanceTable products={products} totalCount={analytics?.products?.totalCount || 0} /><CampaignAttributionTable campaigns={campaigns} /></div>
      </section>
      <section id="analytics-panel-products" role="tabpanel" tabIndex={0} aria-labelledby="analytics-tab-products" className={`${activeTab === "products" ? "" : "hidden"} mt-5`}><ProductPerformanceTable products={products} totalCount={analytics?.products?.totalCount || 0} /></section>
      <section id="analytics-panel-campaigns" role="tabpanel" tabIndex={0} aria-labelledby="analytics-tab-campaigns" className={`${activeTab === "campaigns" ? "" : "hidden"} mt-5`}><CampaignAttributionTable campaigns={campaigns} /></section>

      <MerchantFooter spacing="mt-8" />
    </div>
  );
}
