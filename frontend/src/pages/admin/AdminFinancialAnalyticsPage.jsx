import { useEffect, useMemo, useState } from "react";
import { Download, Printer, ReceiptText, Search } from "lucide-react";
import AdminCard from "../../components/admin/AdminCard";
import DataTable from "../../components/admin/DataTable";
import StatCard from "../../components/admin/StatCard";
import StatusBadge from "../../components/admin/StatusBadge";
import Input from "../../components/common/Input";
import Select from "../../components/common/Select";
import RevenueSourceChart from "../../components/admin/financial/RevenueSourceChart";
import RevenueTrendChart from "../../components/admin/financial/RevenueTrendChart";
import TransactionDetailModal from "../../components/admin/financial/TransactionDetailModal";
import { financialPeriodOptions } from "../../mocks/financialAnalytics";
import { errorMessage } from "../../services/apiErrors";
import { exportAdminFinancialReport, getAdminFinancialAnalytics } from "../../services/adminFinancialAnalyticsService";
import formatPrice, { formatNumber } from "../../utils/formatPrice";
const dateFormat = new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" });
const timestampFormat = new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
const tabs = [{ id: "finance", label: "Tổng quan tài chính" }, { id: "ctr", label: "Thống kê CTR" }];
const transactionTypeOptions = ["Tất cả loại", "Quảng cáo", "Đăng ký VIP"];

function isoDate(date) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function getCurrentMonthRange(now = new Date()) {
  const year = now.getFullYear();
  const month = now.getMonth();
  return {
    start: isoDate(new Date(year, month, 1)),
    end: isoDate(new Date(year, month + 1, 0)),
  };
}

function getCurrentQuarterRange(now = new Date()) {
  const year = now.getFullYear();
  const quarterStartMonth = Math.floor(now.getMonth() / 3) * 3;
  return {
    start: isoDate(new Date(year, quarterStartMonth, 1)),
    end: isoDate(new Date(year, quarterStartMonth + 3, 0)),
  };
}

function shiftDate(value, days) {
  const date = new Date(`${value}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

function getRange(period, customStart, customEnd) {
  const now = new Date();
  const today = isoDate(now);
  if (period === "today") return { start: today, end: today };
  if (period === "7days") return { start: shiftDate(today, -6), end: today };
  if (period === "quarter") return getCurrentQuarterRange(now);
  if (period === "custom") return { start: customStart, end: customEnd };
  return getCurrentMonthRange(now);
}

function CtrComparisonChart({ points }) {
  const width = 680;
  const height = 250;
  const left = 60;
  const right = 50;
  const top = 20;
  const bottom = 42;
  const plotWidth = width - left - right;
  const plotHeight = height - top - bottom;
  const maxImpressions = Math.max(1, ...points.map((point) => point.impressions));
  const maxClicks = Math.max(1, ...points.map((point) => point.clicks));
  const x = (index) => left + (points.length <= 1 ? plotWidth / 2 : index / (points.length - 1) * plotWidth);
  const y = (value, max) => top + plotHeight - value / max * plotHeight;
  const path = (key, max) => points.map((point, index) => `${index ? "L" : "M"}${x(index)},${y(point[key], max)}`).join(" ");
  const labelStep = Math.max(1, Math.ceil(points.length / 6));

  return (
    <AdminCard title="Lượt hiển thị & Lượt nhấp quảng cáo" action={<span className="rounded bg-primary-soft px-2 py-1 text-[9px] font-semibold text-primary">THEO NGÀY</span>}>
      <div className="mb-3 flex flex-wrap gap-4 text-[10px] text-muted"><span className="inline-flex items-center gap-1.5"><i className="size-2 rounded-full bg-primary" />Lượt hiển thị</span><span className="inline-flex items-center gap-1.5"><i className="size-2 rounded-full bg-[#bd8b59]" />Lượt nhấp quảng cáo</span></div>
      {points.length ? <div className="overflow-hidden"><svg className="block aspect-[680/250] w-full" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Biểu đồ so sánh impressions và click chuyển hướng">
        {[0, 0.5, 1].map((ratio) => <g key={ratio}><line x1={left} y1={top + plotHeight * (1 - ratio)} x2={width - right} y2={top + plotHeight * (1 - ratio)} stroke="#e8e2df" /><text x={left - 8} y={top + plotHeight * (1 - ratio) + 4} textAnchor="end" fill="#807977" fontSize="9">{formatNumber(Math.round(maxImpressions * ratio))}</text><text x={width - right + 8} y={top + plotHeight * (1 - ratio) + 4} fill="#807977" fontSize="9">{formatNumber(Math.round(maxClicks * ratio))}</text></g>)}
        <path d={path("impressions", maxImpressions)} fill="none" stroke="#68182c" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
        <path d={path("clicks", maxClicks)} fill="none" stroke="#bd8b59" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
        {points.map((point, index) => index % labelStep === 0 || index === points.length - 1 ? <text key={point.date} x={x(index)} y={height - 12} textAnchor={index === 0 ? "start" : index === points.length - 1 ? "end" : "middle"} fill="#696260" fontSize="9">{point.label}</text> : null)}
      </svg></div> : <p className="py-12 text-center text-xs text-muted">Không có dữ liệu CTR trong khoảng thời gian này.</p>}
      <p className="mt-1 text-[9px] leading-4 text-muted">Hai trục tung độc lập: bên trái là lượt hiển thị, bên phải là lượt nhấp quảng cáo.</p>
    </AdminCard>
  );
}

export default function AdminFinancialAnalyticsPage() {
  const [period, setPeriod] = useState("month");
  const [customStart, setCustomStart] = useState(() => getCurrentMonthRange().start);
  const [customEnd, setCustomEnd] = useState(() => getCurrentMonthRange().end);
  const [activeTab, setActiveTab] = useState("finance");
  const [transactionType, setTransactionType] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [selectedTransaction, setSelectedTransaction] = useState(null);
  const [notice, setNotice] = useState("");
  const [analytics, setAnalytics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  const range = useMemo(() => getRange(period, customStart, customEnd), [period, customStart, customEnd]);
  const rangeValid = Boolean(range?.start && range?.end && range.start <= range.end);
  useEffect(() => {
    if (!rangeValid) return undefined;
    const timer = window.setTimeout(async () => {
      setLoading(true); setLoadError("");
      try {
        const data = await getAdminFinancialAnalytics({ fromUtc: `${range.start}T00:00:00Z`, toUtc: `${shiftDate(range.end, 1)}T00:00:00Z`, granularity: "day", tab: activeTab === "ctr" ? "ctr" : "overview", revenueType: transactionType === "Quảng cáo" ? "advertising" : transactionType === "Đăng ký VIP" ? "vip" : "all", search: search.trim() || undefined, page, pageSize: 8 });
        setAnalytics(data);
      } catch (error) { setAnalytics(null); setLoadError(errorMessage(error)); }
      finally { setLoading(false); }
    }, 200);
    return () => window.clearTimeout(timer);
  }, [activeTab, page, range, rangeValid, search, transactionType]);

  const rangeTransactions = (analytics?.transactions?.items || []).map((transaction) => ({
    id: transaction.transactionCode || "—", revenueType: transaction.revenueType === "advertising" ? "Quảng cáo" : "Đăng ký VIP",
    source: transaction.revenueType, payerName: transaction.payerName, payerRole: transaction.payerRole || "—", amount: transaction.amountVnd || 0,
    method: transaction.paymentMethod || "—", status: transaction.status || "—", createdAt: transaction.createdAtUtc,
    campaignId: transaction.campaignId, userId: transaction.vipSubscriptionId,
  }));
  const successfulTransactions = rangeTransactions.filter((transaction) => transaction.status.toLowerCase() === "succeeded" || transaction.status === "Thành công");
  const revenue = analytics?.kpis?.totalRevenueVnd ?? 0;
  const growth = analytics?.kpis?.revenueGrowthPercent ?? null;
  const adRevenue = analytics?.kpis?.advertisingRevenueVnd ?? 0;
  const vipRevenue = analytics?.kpis?.vipSubscriptionRevenueVnd ?? 0;
  const affiliateClicks = analytics?.kpis?.affiliateClicksCount ?? 0;

  const trendPoints = (analytics?.revenueTrend || []).map((point) => {
    const parsed = new Date(point.periodStartUtc);
    return {
      date: point.periodStartUtc,
      label: `${String(parsed.getUTCDate()).padStart(2, "0")}/${String(parsed.getUTCMonth() + 1).padStart(2, "0")}`,
      ads: point.advertisingRevenueVnd || 0,
      vip: point.vipRevenueVnd || 0,
    };
  });

  const revenueSources = (analytics?.revenueBreakdown || []).reduce((values, item) => {
    const src = (item?.source || "").toLowerCase();
    const key = src.includes("vip") ? "vip" : src.includes("feed") ? "feed" : "topN";
    values[key] += item?.revenueVnd || 0; return values;
  }, { feed: 0, topN: 0, vip: 0 });

  const ctrPoints = (analytics?.ctrAnalytics?.trend || []).map((entry) => ({
    date: entry.periodStartUtc, impressions: entry.impressionsCount || 0, clicks: entry.ppcClicksCount || 0,
    label: entry.periodStartUtc ? `${entry.periodStartUtc.slice(8, 10)}/${entry.periodStartUtc.slice(5, 7)}` : "—",
  }));
  const totalImpressions = analytics?.ctrAnalytics?.impressionsCount ?? 0;
  const totalPpcClicks = analytics?.ctrAnalytics?.ppcClicksCount ?? 0;
  const totalCtr = analytics?.ctrAnalytics?.ctrPercent ?? 0;

  const filteredTransactions = rangeTransactions;
  const pageSize = analytics?.transactions?.pageSize || 8;
  const pageCount = Math.max(1, Math.ceil((analytics?.transactions?.totalCount || 0) / pageSize));
  const visibleTransactions = filteredTransactions;

  const merchants = (analytics?.topMerchants || []).map((merchant) => ({ name: merchant.merchantName, spending: merchant.campaignBudgetTotalVnd || 0, campaignCount: merchant.campaignCount, clicks: merchant.ppcClicksCount }));

  const transactionColumns = [
    { key: "id", label: "Mã giao dịch", render: (transaction) => <span className="font-medium text-ink">{transaction.id}</span> },
    { key: "revenueType", label: "Loại doanh thu", render: (transaction) => <StatusBadge tone={transaction.revenueType === "Quảng cáo" ? "primary" : "neutral"}>{transaction.revenueType}</StatusBadge> },
    { key: "payerName", label: "Người thanh toán", render: (transaction) => <span>{transaction.payerName}<small className="mt-0.5 block text-muted">{transaction.payerRole}</small></span> },
    { key: "amount", label: "Số tiền", render: (transaction) => formatPrice(transaction.amount) },
    { key: "method", label: "Phương thức" },
    { key: "status", label: "Trạng thái", render: (transaction) => <StatusBadge tone={transaction.status === "Thành công" ? "primary" : "warning"}>{transaction.status}</StatusBadge> },
    { key: "createdAt", label: "Ngày tạo", render: (transaction) => timestampFormat.format(new Date(transaction.createdAt)) },
    { key: "action", label: "Chi tiết", render: (transaction) => <button type="button" onClick={() => setSelectedTransaction(transaction)} className="whitespace-nowrap font-semibold text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Xem chi tiết</button> },
  ];
  const merchantColumns = [
    { key: "name", label: "Merchant" },
    { key: "spending", label: "Chi tiêu Ads", render: (merchant) => formatPrice(merchant.spending) },
    { key: "campaignCount", label: "Campaign", render: (merchant) => formatNumber(merchant.campaignCount) },
    { key: "clicks", label: "Lượt nhấp QC", render: (merchant) => formatNumber(merchant.clicks) },
  ];

  const exportCsv = async () => {
    try {
      const result = await exportAdminFinancialReport({ fromUtc: `${range.start}T00:00:00Z`, toUtc: `${shiftDate(range.end, 1)}T00:00:00Z`, format: "csv", scope: "all" });
      const bytes = Uint8Array.from(atob(result.contentBase64), (character) => character.charCodeAt(0));
      const url = URL.createObjectURL(new Blob([bytes], { type: result.contentType || "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
      link.download = result.fileName || `fashionai-financial-report-${range.start}-${range.end}.csv`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
      setNotice(`Đã xuất báo cáo kỳ ${dateFormat.format(new Date(`${range.start}T00:00:00`))} – ${dateFormat.format(new Date(`${range.end}T00:00:00`))}.`);
    } catch (error) { setNotice(errorMessage(error)); }
  };

  const growthNote = growth === null ? "Chưa có dữ liệu kỳ trước để so sánh" : `${growth >= 0 ? "↗" : "↘"} ${Math.abs(growth).toFixed(1).replace(".", ",")}% so với kỳ trước`;
  const summaryCards = activeTab === "finance" ? [
    { label: "Tổng doanh thu", value: formatPrice(revenue), note: growthNote },
    { label: "Doanh thu quảng cáo", value: formatPrice(adRevenue), note: "Sponsored Ads · Giao dịch thành công" },
    { label: "Doanh thu đăng ký VIP", value: formatPrice(vipRevenue), note: `${successfulTransactions.filter((item) => item.revenueType === "Đăng ký VIP").length} lượt nâng cấp thành công` },
    { label: "Tổng lượt click chuyển hướng", value: formatNumber(affiliateClicks), note: "Lượt nhấp Mua ngay · Shopee / Lazada" },
  ] : [
    { label: "Tổng lượt hiển thị", value: formatNumber(totalImpressions), note: "Lượt hiển thị bài tài trợ" },
    { label: "Lượt nhấp quảng cáo", value: formatNumber(totalPpcClicks), note: "Nhấp chuyển hướng sang cửa hàng" },
    { label: "Tỷ lệ nhấp (CTR)", value: `${totalCtr.toFixed(2).replace(".", ",")}%`, note: "Lượt nhấp / tổng lượt hiển thị" },
    { label: "Ngày có dữ liệu", value: formatNumber(ctrPoints.length), note: "Dữ liệu CTR minh họa theo ngày" },
  ];

  const changeTab = (tabId) => {
    setActiveTab(tabId);
    setNotice("");
  };

  return (
    <div>
      <header className="mb-4 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="mb-1.5 text-[9px] font-bold tracking-wide text-primary">QUẢN TRỊ / TÀI CHÍNH</p>
          <h1 className="font-serif text-[27px] leading-tight font-bold max-[500px]:text-[23px]">Phân tích tài chính</h1>
          <p className="mt-1.5 text-[10px] leading-4 text-muted">Doanh thu quảng cáo, gói VIP và hiệu quả chuyển hướng trên nền tảng.</p>
        </div>
        <details className="relative">
          <summary className="flex cursor-pointer list-none items-center gap-2 rounded-md border border-line bg-white px-3 py-2 text-[10px] font-semibold text-ink transition hover:border-primary hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary"><Download size={13} aria-hidden="true" />Xuất báo cáo</summary>
          <div className="absolute right-0 z-20 mt-1 grid w-44 gap-1 rounded-md border border-line bg-white p-1.5 shadow-lg">
            <button type="button" onClick={exportCsv} className="flex items-center gap-2 rounded px-2.5 py-2 text-left text-[10px] hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary"><Download size={13} />Tải CSV giao dịch</button>
            <button type="button" onClick={() => window.print()} className="flex items-center gap-2 rounded px-2.5 py-2 text-left text-[10px] hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary"><Printer size={13} />In báo cáo</button>
          </div>
        </details>
      </header>

      <section className="mb-4 flex flex-wrap items-end justify-between gap-3" aria-label="Bộ lọc báo cáo">
        <div className="flex flex-wrap items-end gap-3">
          <Select label="Khoảng thời gian" value={period} onChange={(event) => { setPeriod(event.target.value); setNotice(""); setPage(1); }} options={financialPeriodOptions} className="min-w-40 [&_label]:mb-1.5 [&_label]:text-[10px] [&_select]:py-2 [&_select]:text-[10px]" />
          {period === "custom" && <>
            <Input label="Từ ngày" type="date" value={customStart} onChange={(event) => { setCustomStart(event.target.value); setPage(1); }} className="min-w-36 [&_label]:mb-1.5 [&_label]:text-[10px] [&_input]:py-2 [&_input]:text-[10px]" />
            <Input label="Đến ngày" type="date" value={customEnd} onChange={(event) => { setCustomEnd(event.target.value); setPage(1); }} className="min-w-36 [&_label]:mb-1.5 [&_label]:text-[10px] [&_input]:py-2 [&_input]:text-[10px]" />
          </>}
        </div>
        <span className="text-[9px] text-muted">{rangeValid ? `${dateFormat.format(new Date(`${range.start}T00:00:00`))} – ${dateFormat.format(new Date(`${range.end}T00:00:00`))}` : "Khoảng ngày không hợp lệ"}</span>
      </section>

      {!rangeValid && <p role="alert" className="mb-3 rounded-md bg-warning-soft px-3 py-2 text-[10px] text-warning">Ngày bắt đầu phải nhỏ hơn hoặc bằng ngày kết thúc. Hãy kiểm tra lại bộ lọc.</p>}
      {loadError && <p role="alert" className="mb-3 rounded-md bg-danger/10 px-3 py-2 text-[10px] text-danger">{loadError}</p>}
      {notice && <p role="status" className="mb-3 rounded-md bg-success-soft px-3 py-2 text-[10px] text-success">{notice}</p>}

      <div role="tablist" aria-label="Chế độ phân tích tài chính" className="mb-4 flex gap-5 overflow-x-auto border-b border-divider">
        {tabs.map((tab) => <button key={tab.id} id={`financial-tab-${tab.id}`} type="button" role="tab" aria-selected={activeTab === tab.id} aria-controls={`financial-panel-${tab.id}`} onClick={() => changeTab(tab.id)} className={`shrink-0 border-b-2 px-0.5 pb-2 text-[10px] transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 ${activeTab === tab.id ? "border-primary font-semibold text-primary" : "border-transparent text-muted hover:text-ink"}`}>{tab.label}</button>)}
      </div>

      <section aria-label="Chỉ số tài chính" className="mb-4 grid grid-cols-4 gap-3.5 max-[1050px]:grid-cols-2 max-[480px]:grid-cols-1">
        {summaryCards.map((item) => <StatCard key={item.label} {...item} />)}
      </section>

      {activeTab === "finance" ? <section id="financial-panel-finance" role="tabpanel" tabIndex={0} aria-labelledby="financial-tab-finance">
        <div className="mb-4 grid grid-cols-[minmax(0,1.75fr)_minmax(270px,1fr)] items-start gap-4 max-[1000px]:grid-cols-1">
          <RevenueTrendChart points={trendPoints} />
          <RevenueSourceChart values={revenueSources} />
        </div>

        <div className="mb-4 grid grid-cols-[minmax(0,1.6fr)_minmax(280px,1fr)] items-start gap-4 max-[1000px]:grid-cols-1">
          <AdminCard title="Lịch sử giao dịch doanh thu" action={<span className="inline-flex items-center gap-1 text-[9px] text-muted"><ReceiptText size={12} />{filteredTransactions.length} giao dịch</span>}>
            <div className="mb-3 grid gap-3 sm:grid-cols-[minmax(180px,1.3fr)_minmax(150px,0.7fr)]">
              <div className="relative"><Search size={13} className="pointer-events-none absolute top-[32px] left-2.5 text-muted" aria-hidden="true" /><Input label="Tìm mã giao dịch hoặc người thanh toán" value={search} onChange={(event) => { setSearch(event.target.value); setPage(1); }} placeholder="Ví dụ: FNA-2610 hoặc Linen Studio" className="[&_label]:mb-1.5 [&_label]:text-[9px] [&_input]:py-2 [&_input]:pl-8 [&_input]:text-[10px]" /></div>
              <Select label="Loại doanh thu" value={transactionType} onChange={(event) => { setTransactionType(event.target.value === transactionTypeOptions[0] ? "" : event.target.value); setPage(1); }} options={transactionTypeOptions} className="[&_label]:mb-1.5 [&_label]:text-[9px] [&_select]:py-2 [&_select]:text-[10px]" />
            </div>
            {loading ? <div className="rounded-md border border-dashed border-line px-4 py-8 text-center text-[10px] text-muted">Đang tải giao dịch…</div> : visibleTransactions.length ? <DataTable columns={transactionColumns} rows={visibleTransactions} /> : <div className="rounded-md border border-dashed border-line px-4 py-8 text-center text-[10px] text-muted">Không có giao dịch phù hợp với bộ lọc.</div>}
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[9px] text-muted">
              <span>{analytics?.transactions?.totalCount ? `${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, analytics.transactions.totalCount)} / ${analytics.transactions.totalCount} giao dịch` : "0 giao dịch"}</span>
              <nav aria-label="Phân trang giao dịch" className="flex items-center gap-1"><button type="button" disabled={page <= 1} onClick={() => setPage((current) => Math.max(1, current - 1))} className="rounded px-2 py-1 disabled:opacity-40">←</button><span aria-current="page" className="rounded bg-primary-soft px-2 py-1 font-semibold text-primary">{page} / {pageCount}</span><button type="button" disabled={page >= pageCount} onClick={() => setPage((current) => Math.min(pageCount, current + 1))} className="rounded px-2 py-1 disabled:opacity-40">→</button></nav>
            </div>
          </AdminCard>

          <AdminCard title="Top Merchant chi tiêu quảng cáo" action={<span className="text-[9px] text-muted">Theo kỳ đã chọn</span>}>
            {merchants.length ? <DataTable columns={merchantColumns} rows={merchants} rowKey="name" /> : <p className="rounded-md border border-dashed border-line px-4 py-8 text-center text-[10px] text-muted">Chưa có chi tiêu quảng cáo thành công trong kỳ này.</p>}
            <p className="mt-3 text-[9px] leading-4 text-muted">Xếp hạng theo tổng giao dịch quảng cáo thành công; campaign và clicks lấy từ dữ liệu mẫu liên quan.</p>
          </AdminCard>
        </div>
      </section> : <section id="financial-panel-ctr" role="tabpanel" tabIndex={0} aria-labelledby="financial-tab-ctr" className="grid gap-4">
        <CtrComparisonChart points={ctrPoints} />
        <AdminCard title="Tóm tắt hiệu quả chuyển hướng">
          <div className="grid gap-3 text-[10px] sm:grid-cols-3">
            <p className="rounded-md bg-cream p-3 text-muted">Hiển thị tài trợ<strong className="mt-1 block text-sm text-ink">{formatNumber(totalImpressions)}</strong></p>
            <p className="rounded-md bg-cream p-3 text-muted">Lượt nhấp quảng cáo<strong className="mt-1 block text-sm text-ink">{formatNumber(totalPpcClicks)}</strong></p>
            <p className="rounded-md bg-cream p-3 text-muted">CTR tổng<strong className="mt-1 block text-sm text-ink">{totalCtr.toFixed(2).replace(".", ",")} %</strong></p>
          </div>
          <p className="mt-3 text-[9px] leading-4 text-muted">CTR được tính bằng tổng click chuyển hướng chia cho tổng lượt hiển thị; không dùng trung bình CTR theo ngày.</p>
        </AdminCard>
      </section>}

      {selectedTransaction && <TransactionDetailModal transaction={selectedTransaction} onClose={() => setSelectedTransaction(null)} />}
      <footer className="mt-7 border-t border-divider py-4 text-[9px] text-muted">Dữ liệu được lấy từ API phân tích tài chính theo khoảng thời gian đã chọn.</footer>
    </div>
  );
}
