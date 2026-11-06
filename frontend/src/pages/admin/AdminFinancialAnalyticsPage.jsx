import { useMemo, useState } from "react";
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
import { affiliateClicksByDay, ctrStatsByDay, financialPeriodOptions, financialTransactions } from "../../mocks/financialAnalytics";

const currency = new Intl.NumberFormat("vi-VN");
const integer = new Intl.NumberFormat("vi-VN");
const dateFormat = new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" });
const timestampFormat = new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit" });
const tabs = [{ id: "finance", label: "Tổng quan tài chính" }, { id: "ctr", label: "Thống kê CTR" }];
const transactionTypeOptions = ["Tất cả loại", "Quảng cáo", "Đăng ký VIP"];

function isoDate(date) {
  return date.toISOString().slice(0, 10);
}

function shiftDate(value, days) {
  const date = new Date(`${value}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return isoDate(date);
}

function getRange(period, customStart, customEnd) {
  const today = "2026-10-31";
  if (period === "today") return { start: today, end: today };
  if (period === "7days") return { start: shiftDate(today, -6), end: today };
  if (period === "quarter") return { start: "2026-10-01", end: "2026-12-31" };
  if (period === "custom") return { start: customStart, end: customEnd };
  return { start: "2026-10-01", end: "2026-10-31" };
}

function getPreviousRange(range, period) {
  if (!range) return null;
  if (period === "month") return { start: "2026-09-01", end: "2026-09-30" };
  if (period === "quarter") return { start: "2026-07-01", end: "2026-09-30" };
  const duration = Math.max(1, Math.round((new Date(`${range.end}T00:00:00Z`) - new Date(`${range.start}T00:00:00Z`)) / 86400000) + 1);
  const end = shiftDate(range.start, -1);
  return { start: shiftDate(end, -(duration - 1)), end };
}

function insideRange(date, range) {
  return Boolean(range && date >= range.start && date <= range.end);
}

function dateSequence(range) {
  if (!range || range.end < range.start) return [];
  const points = [];
  const end = new Date(`${range.end}T00:00:00Z`);
  for (let cursor = new Date(`${range.start}T00:00:00Z`); cursor <= end && points.length < 93; cursor.setUTCDate(cursor.getUTCDate() + 1)) {
    points.push(isoDate(cursor));
  }
  return points;
}

function revenueTotal(transactions) {
  return transactions.reduce((sum, transaction) => sum + (transaction.status === "Thành công" ? transaction.amount : 0), 0);
}

function csvCell(value) {
  return `"${String(value ?? "").replaceAll('"', '""')}"`;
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
    <AdminCard title="Impressions và PPC Clicks" action={<span className="rounded bg-primary-soft px-2 py-1 text-[9px] font-semibold text-primary">THEO NGÀY</span>}>
      <div className="mb-3 flex flex-wrap gap-4 text-[10px] text-muted"><span className="inline-flex items-center gap-1.5"><i className="size-2 rounded-full bg-primary" />Impressions</span><span className="inline-flex items-center gap-1.5"><i className="size-2 rounded-full bg-[#bd8b59]" />PPC Clicks</span></div>
      {points.length ? <div className="overflow-hidden"><svg className="block aspect-[680/250] w-full" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Biểu đồ so sánh impressions và click chuyển hướng">
        {[0, 0.5, 1].map((ratio) => <g key={ratio}><line x1={left} y1={top + plotHeight * (1 - ratio)} x2={width - right} y2={top + plotHeight * (1 - ratio)} stroke="#e8e2df" /><text x={left - 8} y={top + plotHeight * (1 - ratio) + 4} textAnchor="end" fill="#807977" fontSize="9">{integer.format(Math.round(maxImpressions * ratio))}</text><text x={width - right + 8} y={top + plotHeight * (1 - ratio) + 4} fill="#807977" fontSize="9">{integer.format(Math.round(maxClicks * ratio))}</text></g>)}
        <path d={path("impressions", maxImpressions)} fill="none" stroke="#68182c" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
        <path d={path("clicks", maxClicks)} fill="none" stroke="#bd8b59" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" vectorEffect="non-scaling-stroke" />
        {points.map((point, index) => index % labelStep === 0 || index === points.length - 1 ? <text key={point.date} x={x(index)} y={height - 12} textAnchor={index === 0 ? "start" : index === points.length - 1 ? "end" : "middle"} fill="#696260" fontSize="9">{point.label}</text> : null)}
      </svg></div> : <p className="py-12 text-center text-xs text-muted">Không có dữ liệu CTR trong khoảng thời gian này.</p>}
      <p className="mt-1 text-[9px] leading-4 text-muted">Hai trục tung độc lập: bên trái là impressions, bên phải là PPC clicks. Dữ liệu mô phỏng.</p>
    </AdminCard>
  );
}

export default function AdminFinancialAnalyticsPage() {
  const [period, setPeriod] = useState("month");
  const [customStart, setCustomStart] = useState("2026-10-01");
  const [customEnd, setCustomEnd] = useState("2026-10-31");
  const [activeTab, setActiveTab] = useState("finance");
  const [transactionType, setTransactionType] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  const [selectedTransaction, setSelectedTransaction] = useState(null);
  const [notice, setNotice] = useState("");

  const range = useMemo(() => getRange(period, customStart, customEnd), [period, customStart, customEnd]);
  const rangeValid = Boolean(range?.start && range?.end && range.start <= range.end);
  const previousRange = useMemo(() => rangeValid ? getPreviousRange(range, period) : null, [period, range, rangeValid]);
  const rangeTransactions = useMemo(() => financialTransactions.filter((transaction) => insideRange(transaction.createdAt.slice(0, 10), rangeValid ? range : null)), [range, rangeValid]);
  const successfulTransactions = rangeTransactions.filter((transaction) => transaction.status === "Thành công");
  const revenue = revenueTotal(rangeTransactions);
  const previousRevenue = revenueTotal(financialTransactions.filter((transaction) => insideRange(transaction.createdAt.slice(0, 10), previousRange)));
  const growth = previousRevenue ? ((revenue - previousRevenue) / previousRevenue) * 100 : null;
  const adRevenue = revenueTotal(rangeTransactions.filter((transaction) => transaction.revenueType === "Quảng cáo"));
  const vipRevenue = revenueTotal(rangeTransactions.filter((transaction) => transaction.revenueType === "Đăng ký VIP"));
  const affiliateClicks = affiliateClicksByDay.filter((entry) => insideRange(entry.date, rangeValid ? range : null)).reduce((sum, entry) => sum + entry.clicks, 0);
  const dayKeys = useMemo(() => dateSequence(rangeValid ? range : null), [range, rangeValid]);

  const trendPoints = dayKeys.map((date) => {
    const daily = successfulTransactions.filter((transaction) => transaction.createdAt.startsWith(date));
    const parsed = new Date(`${date}T00:00:00Z`);
    return {
      date,
      label: `${String(parsed.getUTCDate()).padStart(2, "0")}/${String(parsed.getUTCMonth() + 1).padStart(2, "0")}`,
      ads: daily.filter((transaction) => transaction.revenueType === "Quảng cáo").reduce((sum, transaction) => sum + transaction.amount, 0),
      vip: daily.filter((transaction) => transaction.revenueType === "Đăng ký VIP").reduce((sum, transaction) => sum + transaction.amount, 0),
    };
  });

  const revenueSources = rangeTransactions.reduce((values, transaction) => {
    if (transaction.status !== "Thành công") return values;
    if (transaction.revenueType === "Đăng ký VIP") values.vip += transaction.amount;
    else if (transaction.source === "In-feed Native Ads") values.feed += transaction.amount;
    else values.topN += transaction.amount;
    return values;
  }, { feed: 0, topN: 0, vip: 0 });

  const ctrPoints = ctrStatsByDay.filter((entry) => insideRange(entry.date, rangeValid ? range : null)).map((entry) => ({
    ...entry,
    label: `${entry.date.slice(8, 10)}/${entry.date.slice(5, 7)}`,
  }));
  const totalImpressions = ctrPoints.reduce((sum, entry) => sum + entry.impressions, 0);
  const totalPpcClicks = ctrPoints.reduce((sum, entry) => sum + entry.clicks, 0);
  const totalCtr = totalImpressions ? totalPpcClicks / totalImpressions * 100 : 0;

  const query = search.trim().toLocaleLowerCase("vi-VN");
  const filteredTransactions = rangeTransactions.filter((transaction) => {
    const matchesType = !transactionType || transaction.revenueType === transactionType;
    const matchesSearch = !query || `${transaction.id} ${transaction.payerName}`.toLocaleLowerCase("vi-VN").includes(query);
    return matchesType && matchesSearch;
  });
  const pageSize = 8;
  const pageCount = Math.max(1, Math.ceil(filteredTransactions.length / pageSize));
  const visibleTransactions = filteredTransactions.slice((page - 1) * pageSize, page * pageSize);

  const merchants = useMemo(() => {
    const merchantMap = new Map();
    rangeTransactions.filter((transaction) => transaction.revenueType === "Quảng cáo" && transaction.status === "Thành công").forEach((transaction) => {
      const merchant = merchantMap.get(transaction.payerName) || { name: transaction.payerName, spending: 0, campaigns: new Set(), clicks: 0 };
      merchant.spending += transaction.amount;
      merchant.campaigns.add(transaction.campaignId);
      merchant.clicks += transaction.clicks || 0;
      merchantMap.set(transaction.payerName, merchant);
    });
    return [...merchantMap.values()].map((merchant) => ({ ...merchant, campaignCount: merchant.campaigns.size })).sort((left, right) => right.spending - left.spending).slice(0, 5);
  }, [rangeTransactions]);

  const transactionColumns = [
    { key: "id", label: "Mã giao dịch", render: (transaction) => <span className="font-medium text-ink">{transaction.id}</span> },
    { key: "revenueType", label: "Loại doanh thu", render: (transaction) => <StatusBadge tone={transaction.revenueType === "Quảng cáo" ? "primary" : "neutral"}>{transaction.revenueType}</StatusBadge> },
    { key: "payerName", label: "Người thanh toán", render: (transaction) => <span>{transaction.payerName}<small className="mt-0.5 block text-muted">{transaction.payerRole}</small></span> },
    { key: "amount", label: "Số tiền", render: (transaction) => `${currency.format(transaction.amount)} ₫` },
    { key: "method", label: "Phương thức" },
    { key: "status", label: "Trạng thái", render: (transaction) => <StatusBadge tone={transaction.status === "Thành công" ? "primary" : "warning"}>{transaction.status}</StatusBadge> },
    { key: "createdAt", label: "Ngày tạo", render: (transaction) => timestampFormat.format(new Date(transaction.createdAt)) },
    { key: "action", label: "Chi tiết", render: (transaction) => <button type="button" onClick={() => setSelectedTransaction(transaction)} className="whitespace-nowrap font-semibold text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary">Xem chi tiết</button> },
  ];
  const merchantColumns = [
    { key: "name", label: "Merchant" },
    { key: "spending", label: "Chi tiêu Ads", render: (merchant) => `${currency.format(merchant.spending)} ₫` },
    { key: "campaignCount", label: "Campaign", render: (merchant) => integer.format(merchant.campaignCount) },
    { key: "clicks", label: "PPC Clicks", render: (merchant) => integer.format(merchant.clicks) },
  ];

  const exportCsv = () => {
    const rows = [
      ["Mã giao dịch", "Loại doanh thu", "Nguồn", "Người thanh toán", "Vai trò", "Số tiền (VND)", "Phương thức", "Trạng thái", "Ngày tạo", "Campaign ID", "User ID"],
      ...rangeTransactions.map((transaction) => [transaction.id, transaction.revenueType, transaction.source, transaction.payerName, transaction.payerRole, transaction.amount, transaction.method, transaction.status, timestampFormat.format(new Date(transaction.createdAt)), transaction.campaignId || "", transaction.userId || ""]),
    ];
    const csv = `\uFEFF${rows.map((row) => row.map(csvCell).join(",")).join("\r\n")}`;
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `fashionai-financial-report-${range.start}-${range.end}.csv`;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
    setNotice(`Đã xuất ${rangeTransactions.length} giao dịch trong kỳ ${dateFormat.format(new Date(`${range.start}T00:00:00`))} – ${dateFormat.format(new Date(`${range.end}T00:00:00`))}.`);
  };

  const growthNote = growth === null ? "Chưa có dữ liệu kỳ trước để so sánh" : `${growth >= 0 ? "↗" : "↘"} ${Math.abs(growth).toFixed(1).replace(".", ",")}% so với kỳ trước`;
  const summaryCards = activeTab === "finance" ? [
    { label: "Tổng doanh thu", value: `${currency.format(revenue)} ₫`, note: growthNote },
    { label: "Doanh thu quảng cáo", value: `${currency.format(adRevenue)} ₫`, note: "Sponsored Ads · Giao dịch thành công" },
    { label: "Doanh thu đăng ký VIP", value: `${currency.format(vipRevenue)} ₫`, note: `${successfulTransactions.filter((item) => item.revenueType === "Đăng ký VIP").length} lượt nâng cấp thành công` },
    { label: "Tổng lượt click chuyển hướng", value: integer.format(affiliateClicks), note: "Lượt nhấp Mua ngay · Shopee / Lazada" },
  ] : [
    { label: "Tổng lượt hiển thị", value: integer.format(totalImpressions), note: "Sponsored impressions" },
    { label: "PPC Clicks", value: integer.format(totalPpcClicks), note: "Nhấp chuyển hướng sang cửa hàng" },
    { label: "CTR tổng", value: `${totalCtr.toFixed(2).replace(".", ",")}%`, note: "Tổng PPC clicks / tổng impressions" },
    { label: "Ngày có dữ liệu", value: integer.format(ctrPoints.length), note: "Dữ liệu CTR minh họa theo ngày" },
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
            {visibleTransactions.length ? <DataTable columns={transactionColumns} rows={visibleTransactions} /> : <div className="rounded-md border border-dashed border-line px-4 py-8 text-center text-[10px] text-muted">Không có giao dịch phù hợp với bộ lọc.</div>}
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[9px] text-muted">
              <span>{filteredTransactions.length ? `${(page - 1) * pageSize + 1}–${Math.min(page * pageSize, filteredTransactions.length)} / ${filteredTransactions.length} giao dịch` : "0 giao dịch"} · Dữ liệu minh họa</span>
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
            <p className="rounded-md bg-cream p-3 text-muted">Impressions tài trợ<strong className="mt-1 block text-sm text-ink">{integer.format(totalImpressions)}</strong></p>
            <p className="rounded-md bg-cream p-3 text-muted">PPC clicks<strong className="mt-1 block text-sm text-ink">{integer.format(totalPpcClicks)}</strong></p>
            <p className="rounded-md bg-cream p-3 text-muted">CTR tổng<strong className="mt-1 block text-sm text-ink">{totalCtr.toFixed(2).replace(".", ",")} %</strong></p>
          </div>
          <p className="mt-3 text-[9px] leading-4 text-muted">CTR được tính bằng tổng click chuyển hướng chia cho tổng lượt hiển thị; không dùng trung bình CTR theo ngày.</p>
        </AdminCard>
      </section>}

      {selectedTransaction && <TransactionDetailModal transaction={selectedTransaction} onClose={() => setSelectedTransaction(null)} />}
      <footer className="mt-7 border-t border-divider py-4 text-[9px] text-muted">Số liệu mô phỏng phục vụ xem trước giao diện · Chưa kết nối API đối soát tài chính.</footer>
    </div>
  );
}
