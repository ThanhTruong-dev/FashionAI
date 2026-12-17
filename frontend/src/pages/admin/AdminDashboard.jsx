import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, ArrowUpRight, RefreshCw } from "lucide-react";
import StatCard from "../../components/admin/StatCard";
import AdminCard from "../../components/admin/AdminCard";
import AdminChart from "../../components/admin/AdminChart";
import Button from "../../components/common/Button";
import { stats as initialMockStats } from "../../mocks/admin";
import {
  getAdminChartSeries,
  getAdminOverviewMetrics,
} from "../../services/adminDashboardService";
import { getAdminFinancialAnalytics } from "../../services/adminFinancialAnalyticsService";
import { listSupport } from "../../services/merchantSupportService";
import { getAllMasterData } from "../../services/masterDataService";
import { getProductTrendSummary } from "../../services/productTrendService";
import { isRealApi } from "../../config/features";
import { formatCompactNumber, formatNumber } from "../../utils/formatPrice";

const linkPillClass =
  "inline-flex items-center gap-1 whitespace-nowrap rounded-full border border-line bg-white px-2.5 py-1 text-[10px] font-semibold text-primary transition hover:border-primary hover:bg-primary-soft";

const supportCategoryLabels = {
  products: "Sản phẩm",
  campaigns: "Chiến dịch QC",
  payments: "Thanh toán",
  account: "Tài khoản / Studio",
  other: "Khác",
};

function isoDate(date) {
  return date.toISOString().slice(0, 10);
}

function shiftDate(days) {
  const d = new Date();
  d.setUTCDate(d.getUTCDate() + days);
  return isoDate(d);
}

function DonutChart({ segments, centerLabel, centerValue, ariaLabel }) {
  const radius = 48;
  const circumference = 2 * Math.PI * radius;
  const total = segments.reduce((sum, s) => sum + Math.max(0, Number(s.value) || 0), 0);
  const nonZero = segments.filter((s) => (Number(s.value) || 0) > 0);

  return (
    <div className="grid items-center gap-4 sm:grid-cols-[136px_minmax(0,1fr)]">
      <svg
        viewBox="0 0 128 128"
        className="mx-auto w-full max-w-[132px]"
        role="img"
        aria-label={ariaLabel}
      >
        <circle
          cx="64"
          cy="64"
          r={radius}
          fill="none"
          stroke="#efeae7"
          strokeWidth="15"
        />
        {total > 0 &&
          nonZero.map((seg, idx) => {
            const val = Number(seg.value) || 0;
            const length = (val / total) * circumference;
            const offset = nonZero
              .slice(0, idx)
              .reduce((sum, prev) => sum + ((Number(prev.value) || 0) / total) * circumference, 0);
            return (
              <circle
                key={seg.label}
                cx="64"
                cy="64"
                r={radius}
                fill="none"
                stroke={seg.color}
                strokeWidth="15"
                strokeDasharray={`${length} ${Math.max(0, circumference - length)}`}
                strokeDashoffset={-offset}
                transform="rotate(-90 64 64)"
              />
            );
          })}
        <text x="64" y="59" textAnchor="middle" fill="#807977" fontSize="8.5">
          {centerLabel}
        </text>
        <text x="64" y="75" textAnchor="middle" fill="#252424" fontSize="13" fontWeight="700">
          {centerValue}
        </text>
      </svg>

      <ul className="grid gap-2">
        {segments.map((seg) => {
          const val = Number(seg.value) || 0;
          const pct = total > 0 ? Math.round((val / total) * 100) : 0;
          return (
            <li key={seg.label} className="flex items-center justify-between gap-2 text-[11px]">
              <span className="flex min-w-0 items-center gap-2 text-muted">
                <i
                  className="size-2.5 shrink-0 rounded-full"
                  style={{ backgroundColor: seg.color }}
                />
                <span className="truncate">{seg.label}</span>
              </span>
              <span className="shrink-0 font-semibold text-ink">
                {seg.displayValue ?? formatNumber(val)}
                <span className="ml-1 font-normal text-muted">({pct}%)</span>
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function HorizontalBarGroup({ rows, maxOverride = null }) {
  const maxVal = Math.max(
    1,
    maxOverride ?? 0,
    ...rows.map((r) => Math.max(0, Number(r.value) || 0)),
  );

  return (
    <div className="space-y-2.5">
      {rows.map((row) => {
        const val = Math.max(0, Number(row.value) || 0);
        const pct = Math.min(100, Math.round((val / maxVal) * 100));
        return (
          <div key={row.label}>
            <div className="mb-1 flex items-center justify-between gap-2 text-[11px]">
              <span className="truncate text-muted">{row.label}</span>
              <span className="shrink-0 font-semibold text-ink">
                {row.displayValue ?? formatNumber(val)}
              </span>
            </div>
            <div className="h-2 overflow-hidden rounded-full bg-[#f1ecea]">
              <div
                className="h-full rounded-full transition-all duration-500"
                style={{
                  width: `${val > 0 ? Math.max(4, pct) : 0}%`,
                  backgroundColor: row.color || "#68182c",
                }}
              />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function MiniRevenueBars({ points }) {
  if (!points || points.length === 0) {
    return (
      <div className="flex h-24 items-center justify-center rounded-lg bg-[#faf7f5] text-[11px] text-muted">
        Chưa có phát sinh doanh thu trong khoảng thời gian này.
      </div>
    );
  }
  const maxTotal = Math.max(1, ...points.map((p) => (p.vip || 0) + (p.ads || 0)));

  return (
    <div>
      <div className="flex h-24 items-end gap-1 rounded-lg bg-[#faf7f5] px-2.5 pt-3 pb-2">
        {points.slice(-14).map((p, idx) => {
          const total = (p.vip || 0) + (p.ads || 0);
          const vipH = Math.round(((p.vip || 0) / maxTotal) * 64);
          const adsH = Math.round(((p.ads || 0) / maxTotal) * 64);
          return (
            <div
              key={p.date || idx}
              className="flex flex-1 flex-col items-center justify-end gap-0.5"
              title={`${p.label}: VIP ${formatCompactNumber(p.vip || 0)} ₫ · QC ${formatCompactNumber(p.ads || 0)} ₫`}
            >
              <div className="flex w-full max-w-[14px] flex-col-reverse overflow-hidden rounded-t">
                {vipH > 0 && <div style={{ height: `${Math.max(3, vipH)}px`, backgroundColor: "#68182c" }} />}
                {adsH > 0 && <div style={{ height: `${Math.max(3, adsH)}px`, backgroundColor: "#bd8b59" }} />}
                {total === 0 && <div className="h-[3px] bg-[#e2dad6]" />}
              </div>
              <span className="text-[8px] font-mono text-muted">{p.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export default function AdminDashboard() {
  const realApiActive = isRealApi("ADMIN_DASHBOARD_API");
  const [days, setDays] = useState(30);
  const [statsData, setStatsData] = useState(() => (realApiActive ? [] : initialMockStats));
  const [rawOverview, setRawOverview] = useState(null);
  const [chartSeries, setChartSeries] = useState([]);
  const [periodDays, setPeriodDays] = useState(30);
  const [financialData, setFinancialData] = useState(null);
  const [supportTickets, setSupportTickets] = useState([]);
  const [masterItems, setMasterItems] = useState([]);
  const [trendSummary, setTrendSummary] = useState({
    top_hot_products: [],
    negative_products: [],
    total_analyzed_products: 0,
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [isReal, setIsReal] = useState(realApiActive);


  const loadAllStats = useCallback(async () => {
    setLoading(true);
    setError("");
    const fromUtc = `${shiftDate(-(days - 1))}T00:00:00Z`;
    const toUtc = `${shiftDate(1)}T00:00:00Z`;

    try {
      const results = await Promise.allSettled([
        getAdminOverviewMetrics(),
        getAdminChartSeries(days),
        realApiActive
          ? getAdminFinancialAnalytics({
              fromUtc,
              toUtc,
              granularity: "day",
              tab: "overview",
              revenueType: "all",
              page: 1,
              pageSize: 1,
            })
          : Promise.resolve(null),
        realApiActive ? listSupport(1) : Promise.resolve({ items: [] }),
        realApiActive ? getAllMasterData() : Promise.resolve({ items: [] }),
        realApiActive ? getProductTrendSummary() : Promise.resolve(null),
      ]);

      const [overviewRes, chartRes, finRes, supportRes, masterRes, trendRes] = results;

      if (overviewRes.status === "fulfilled" && overviewRes.value) {
        setStatsData(overviewRes.value.stats || []);
        setRawOverview(overviewRes.value.raw || null);
        setIsReal(!overviewRes.value.isMock);
      } else if (overviewRes.status === "rejected") {
        setError(
          overviewRes.reason?.response?.data?.detail ||
            overviewRes.reason?.message ||
            "Không thể tải dữ liệu tổng quan hệ thống.",
        );
      }

      if (chartRes.status === "fulfilled" && chartRes.value) {
        setChartSeries(chartRes.value.daily_series || []);
        setPeriodDays(chartRes.value.period_days || days);
      }

      if (finRes.status === "fulfilled" && finRes.value) {
        setFinancialData(finRes.value);
      }

      if (supportRes.status === "fulfilled" && supportRes.value) {
        setSupportTickets(Array.isArray(supportRes.value.items) ? supportRes.value.items : []);
      }

      if (masterRes.status === "fulfilled" && masterRes.value) {
        setMasterItems(Array.isArray(masterRes.value.items) ? masterRes.value.items : []);
      }

      if (trendRes.status === "fulfilled" && trendRes.value) {
        setTrendSummary(trendRes.value);
      }
    } finally {
      setLoading(false);
    }
  }, [days, realApiActive]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadAllStats();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadAllStats]);

  // 1. Users & Merchants data
  const users = useMemo(() => rawOverview?.users || {}, [rawOverview?.users]);
  const merchants = useMemo(() => rawOverview?.merchants || {}, [rawOverview?.merchants]);
  const merchantSegments = useMemo(
    () => [
      { label: "Đang hoạt động", value: merchants.active_merchants || 0, color: "#10b981" },
      { label: "Chờ xét duyệt", value: merchants.pending_merchants || 0, color: "#d97706" },
      { label: "Đang tạm khóa", value: merchants.suspended_merchants || 0, color: "#dc2626" },
    ],
    [merchants],
  );
  const userGrowthBars = useMemo(
    () => [
      { label: "Đang hoạt động", value: users.active_users || 0, color: "#68182c" },
      { label: "Đăng ký mới (30 ngày)", value: users.new_users_last_30_days || 0, color: "#8f2943" },
      { label: "Đăng ký mới (7 ngày)", value: users.new_users_last_7_days || 0, color: "#bd8b59" },
      { label: "Đăng ký mới hôm nay", value: users.new_users_today || 0, color: "#10b981" },
    ],
    [users],
  );

  // 2. Financial data
  const totalRevenue = financialData?.kpis?.totalRevenueVnd ?? 0;
  const vipRevenue = financialData?.kpis?.vipSubscriptionRevenueVnd ?? 0;
  const adRevenue = financialData?.kpis?.advertisingRevenueVnd ?? 0;
  const revenueSegments = useMemo(
    () => [
      {
        label: "Gói VIP & Lượt AI",
        value: vipRevenue,
        displayValue: `${formatCompactNumber(vipRevenue)} ₫`,
        color: "#68182c",
      },
      {
        label: "Quảng cáo Merchant",
        value: adRevenue,
        displayValue: `${formatCompactNumber(adRevenue)} ₫`,
        color: "#bd8b59",
      },
    ],
    [vipRevenue, adRevenue],
  );
  const revenueTrendPoints = useMemo(
    () =>
      (financialData?.revenueTrend || []).map((pt) => {
        const d = new Date(pt.periodStartUtc);
        return {
          date: pt.periodStartUtc,
          label: `${String(d.getUTCDate()).padStart(2, "0")}/${String(d.getUTCMonth() + 1).padStart(2, "0")}`,
          vip: pt.vipRevenueVnd || 0,
          ads: pt.advertisingRevenueVnd || 0,
        };
      }),
    [financialData],
  );

  // 3. Moderation & Community
  const moderation = useMemo(() => rawOverview?.moderation || {}, [rawOverview?.moderation]);
  const community = useMemo(() => rawOverview?.community || {}, [rawOverview?.community]);
  const moderationSegments = useMemo(
    () => [
      { label: "Chờ xử lý", value: moderation.pending_reports || 0, color: "#d97706" },
      { label: "Đã xử lý", value: moderation.resolved_reports || 0, color: "#10b981" },
      { label: "Đã bỏ qua", value: moderation.dismissed_reports || 0, color: "#94a3b8" },
    ],
    [moderation],
  );
  const communityBars = useMemo(
    () => [
      { label: "Bài đăng cộng đồng", value: community.total_posts || 0, color: "#68182c" },
      { label: "Bình luận tương tác", value: community.total_comments || 0, color: "#bd8b59" },
    ],
    [community],
  );

  // 4. Merchant Support Feedback
  const supportStatusSegments = useMemo(() => {
    let open = 0;
    let answered = 0;
    let closed = 0;
    supportTickets.forEach((t) => {
      const st = String(t.status || "").toLowerCase();
      if (st === "open") open += 1;
      else if (st === "answered") answered += 1;
      else closed += 1;
    });
    return [
      { label: "Chờ Admin trả lời", value: open, color: "#d97706" },
      { label: "Admin đã trả lời", value: answered, color: "#6366f1" },
      { label: "Đã đóng", value: closed, color: "#10b981" },
    ];
  }, [supportTickets]);

  const supportCategoryBars = useMemo(() => {
    const counts = { products: 0, campaigns: 0, payments: 0, account: 0, other: 0 };
    supportTickets.forEach((t) => {
      const key = counts[t.category] !== undefined ? t.category : "other";
      counts[key] += 1;
    });
    return Object.entries(supportCategoryLabels).map(([key, label]) => ({
      label,
      value: counts[key],
      color: key === "campaigns" || key === "payments" ? "#bd8b59" : "#68182c",
    }));
  }, [supportTickets]);

  // 5. Products, Campaigns & AI Sentiment
  const products = useMemo(() => rawOverview?.products || {}, [rawOverview?.products]);
  const campaigns = useMemo(() => rawOverview?.campaigns || {}, [rawOverview?.campaigns]);
  const campaignSegments = useMemo(() => {
    const rows = [
      { label: "Đang chạy", value: campaigns.active_campaigns || 0, color: "#10b981" },
      { label: "Chờ thanh toán / Nháp", value: (campaigns.draft_campaigns || 0) + (campaigns.pending_payment_campaigns || 0), color: "#d97706" },
      { label: "Đã lên lịch", value: campaigns.scheduled_campaigns || 0, color: "#0ea5e9" },
      { label: "Đã hết hạn", value: campaigns.expired_campaigns || 0, color: "#bd8b59" },
      { label: "Hoàn tất", value: campaigns.completed_campaigns || 0, color: "#6366f1" },
      { label: "Đã hủy", value: campaigns.cancelled_campaigns || 0, color: "#94a3b8" },
    ];
    const other = (campaigns.total_campaigns || 0) - rows.reduce((sum, row) => sum + row.value, 0);
    if (other > 0) rows.push({ label: "Trạng thái khác", value: other, color: "#68182c" });
    return rows;
  }, [campaigns]);
  const catalogAndSentimentBars = useMemo(() => {
    const hotCount = trendSummary?.top_hot_products?.length || 0;
    const negCount = trendSummary?.negative_products?.length || 0;
    return [
      {
        label: "Sản phẩm nội bộ (đang bán)",
        value: products.internal_active_selling ?? products.internal_products ?? 0,
        displayValue: `${products.internal_active_selling ?? 0}/${products.internal_products ?? 0}`,
        color: "#68182c",
      },
      {
        label: "Sản phẩm sàn TMĐT",
        value: products.external_active_selling ?? products.external_products ?? 0,
        displayValue: `${products.external_active_selling ?? 0}/${products.external_products ?? 0}`,
        color: "#bd8b59",
      },
      {
        label: "Sản phẩm xu hướng tích cực (AI)",
        value: hotCount,
        color: "#10b981",
      },
      {
        label: "Sản phẩm cảnh báo tiêu cực (AI)",
        value: negCount,
        color: "#dc2626",
      },
    ];
  }, [products, trendSummary]);

  // 6. Master Data breakdown
  const masterDataGroups = useMemo(() => {
    const defs = [
      { type: "ProductCategory", label: "Danh mục sản phẩm", color: "#68182c" },
      { type: "StyleTag", label: "Phong cách (Style)", color: "#bd8b59" },
      { type: "Occasion", label: "Dịp sử dụng", color: "#6366f1" },
    ];
    return defs.map((def) => {
      const groupItems = masterItems.filter((item) => item.groupType === def.type);
      const activeCount = groupItems.filter((item) => item.isActive).length;
      return {
        label: def.label,
        value: groupItems.length,
        activeCount,
        inactiveCount: groupItems.length - activeCount,
        displayValue: `${activeCount}/${groupItems.length} đang bật`,
        color: def.color,
      };
    });
  }, [masterItems]);

  const masterTotalActive = masterDataGroups.reduce((s, g) => s + g.activeCount, 0);
  const masterTotalInactive = masterDataGroups.reduce((s, g) => s + g.inactiveCount, 0);

  return (
    <div>
      {/* Header */}
      <div className="mb-[22px] flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="mb-1.5 text-[10px] font-bold tracking-wider text-primary uppercase">
            QUẢN TRỊ HỆ THỐNG · TỔNG QUAN BIỂU ĐỒ
          </p>
          <h1 className="font-serif text-[30px] leading-tight font-bold max-[450px]:text-[24px]">
            Tổng quan hệ thống
          </h1>
          <p className="mt-1 text-xs text-muted">
            Thống kê trực quan bằng biểu đồ toàn bộ phân hệ quản trị FashionAI.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Button
            variant="outline"
            size="sm"
            onClick={loadAllStats}
            loading={loading}
            icon={<RefreshCw size={13} />}
          >
            Làm mới
          </Button>
          <label>
            <span className="sr-only">Khoảng thời gian biểu đồ</span>
            <select
              className="cursor-pointer rounded-[5px] border border-line bg-white px-2.5 py-[7px] text-[11px] font-medium"
              value={days}
              onChange={(event) => setDays(Number(event.target.value))}
            >
              <option value={7}>7 ngày gần nhất</option>
              <option value={30}>30 ngày gần nhất</option>
              <option value={90}>90 ngày gần nhất</option>
            </select>
          </label>
        </div>
      </div>

      {error && (
        <div
          className="mb-5 flex items-center justify-between rounded-md border border-danger/20 bg-danger/5 p-4 text-xs text-danger"
          role="alert"
        >
          <div className="flex items-center gap-2">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={loadAllStats}
            className="font-semibold underline hover:opacity-80"
          >
            Thử lại
          </button>
        </div>
      )}

      {/* 4 KPI Summary Cards */}
      <section
        className="mb-5 grid grid-cols-4 gap-3.5 max-[900px]:grid-cols-2"
        aria-label="Chỉ số tổng quan"
      >
        {statsData.map((stat) => (
          <StatCard key={stat.label} {...stat} />
        ))}
      </section>

      {/* Main Daily Multi-Series Chart */}
      <div className="mb-5">
        <AdminCard
          title={`Biểu đồ xu hướng vận hành (${days} ngày gần nhất)`}
        >
          {loading && chartSeries.length === 0 ? (
            <div className="flex h-48 items-center justify-center text-xs text-muted">
              Đang tải biểu đồ thống kê…
            </div>
          ) : (
            <AdminChart series={chartSeries} periodDays={periodDays} isMock={!isReal} />
          )}
        </AdminCard>
      </div>

      {/* 6 Visual Chart Cards covering EVERY Admin module */}
      <div className="grid gap-5 lg:grid-cols-2">
        {/* 1. Người dùng & Nhà bán hàng */}
        <AdminCard
          title="Người dùng & Nhà bán hàng"
          action={
            <Link className={linkPillClass} to="/admin/accounts">
              Chi tiết <ArrowUpRight size={11} />
            </Link>
          }
        >
          <div className="space-y-5">
            <DonutChart
              segments={merchantSegments}
              centerLabel="Nhà bán hàng"
              centerValue={formatNumber(merchants.total_merchants || 0)}
              ariaLabel="Biểu đồ phân bổ trạng thái nhà bán hàng"
            />
            <div className="border-t border-divider pt-4">
              <p className="mb-2.5 text-[10px] font-bold tracking-wider text-muted uppercase">
                Tăng trưởng người dùng ({formatNumber(users.total_users || 0)} tổng)
              </p>
              <HorizontalBarGroup
                rows={userGrowthBars}
                maxOverride={Math.max(1, users.total_users || 0)}
              />
            </div>
          </div>
        </AdminCard>

        {/* 2. Phân tích tài chính */}
        <AdminCard
          title={`Phân tích tài chính (${days} ngày)`}
          action={
            <Link className={linkPillClass} to="/admin/financial-analytics">
              Chi tiết <ArrowUpRight size={11} />
            </Link>
          }
        >
          <div className="space-y-5">
            <DonutChart
              segments={revenueSegments}
              centerLabel="Tổng thu"
              centerValue={`${formatCompactNumber(totalRevenue)} ₫`}
              ariaLabel="Biểu đồ cơ cấu doanh thu VIP và Quảng cáo"
            />
            <div className="border-t border-divider pt-4">
              <div className="mb-2 flex items-center justify-between text-[10px]">
                <span className="font-bold tracking-wider text-muted uppercase">
                  Xu hướng doanh thu theo ngày
                </span>
                <span className="text-muted">
                  VIP đang dùng: <strong className="text-ink">{rawOverview?.vip_subscriptions?.active_subscriptions || 0}</strong>
                </span>
              </div>
              <MiniRevenueBars points={revenueTrendPoints} />
            </div>
          </div>
        </AdminCard>

        {/* 3. Kiểm duyệt nội dung & Cộng đồng */}
        <AdminCard
          title="Kiểm duyệt nội dung & Cộng đồng"
          action={
            <Link className={linkPillClass} to="/admin/moderation">
              Chi tiết <ArrowUpRight size={11} />
            </Link>
          }
        >
          <div className="space-y-5">
            <DonutChart
              segments={moderationSegments}
              centerLabel="Báo cáo"
              centerValue={formatNumber(moderation.total_reports || 0)}
              ariaLabel="Biểu đồ trạng thái báo cáo kiểm duyệt nội dung"
            />
            <div className="border-t border-divider pt-4">
              <p className="mb-2.5 text-[10px] font-bold tracking-wider text-muted uppercase">
                Tương tác cộng đồng
              </p>
              <HorizontalBarGroup rows={communityBars} />
            </div>
          </div>
        </AdminCard>

        {/* 4. Phản hồi nhà bán hàng */}
        <AdminCard
          title="Phản hồi nhà bán hàng"
          action={
            <Link className={linkPillClass} to="/admin/merchant-feedback">
              Chi tiết <ArrowUpRight size={11} />
            </Link>
          }
        >
          <div className="space-y-5">
            <DonutChart
              segments={supportStatusSegments}
              centerLabel="Yêu cầu"
              centerValue={formatNumber(supportTickets.length)}
              ariaLabel="Biểu đồ trạng thái phản hồi nhà bán hàng"
            />
            <div className="border-t border-divider pt-4">
              <p className="mb-2.5 text-[10px] font-bold tracking-wider text-muted uppercase">
                Phân bổ theo chủ đề hỗ trợ
              </p>
              <HorizontalBarGroup rows={supportCategoryBars} />
            </div>
          </div>
        </AdminCard>

        {/* 5. Chiến dịch quảng cáo, Sản phẩm & Cảm xúc AI */}
        <AdminCard
          title="Chiến dịch tài trợ & Xu hướng AI"
          action={
            <Link className={linkPillClass} to="/admin/product-trends">
              Xu hướng AI <ArrowUpRight size={11} />
            </Link>
          }
        >
          <div className="space-y-5">
            <DonutChart
              segments={campaignSegments}
              centerLabel="Chiến dịch"
              centerValue={formatNumber(campaigns.total_campaigns || 0)}
              ariaLabel="Biểu đồ trạng thái chiến dịch quảng cáo"
            />
            <div className="border-t border-divider pt-4">
              <p className="mb-2.5 text-[10px] font-bold tracking-wider text-muted uppercase">
                Kho sản phẩm & Phân tích cảm xúc AI ({trendSummary?.total_analyzed_products || 0} SP)
              </p>
              <HorizontalBarGroup rows={catalogAndSentimentBars} />
            </div>
          </div>
        </AdminCard>

        {/* 6. Master Data */}
        <AdminCard
          title="Master Data"
          action={
            <Link className={linkPillClass} to="/admin/master-data">
              Chi tiết <ArrowUpRight size={11} />
            </Link>
          }
        >
          <div className="space-y-5">
            <DonutChart
              segments={[
                { label: "Đang kích hoạt", value: masterTotalActive, color: "#10b981" },
                { label: "Đang tạm ẩn", value: masterTotalInactive, color: "#94a3b8" },
              ]}
              centerLabel="Mục dữ liệu"
              centerValue={formatNumber(masterItems.length)}
              ariaLabel="Biểu đồ tỷ lệ mục Master Data đang hoạt động"
            />
            <div className="border-t border-divider pt-4">
              <p className="mb-2.5 text-[10px] font-bold tracking-wider text-muted uppercase">
                Phân bổ theo nhóm danh mục
              </p>
              <HorizontalBarGroup rows={masterDataGroups} />
            </div>
          </div>
        </AdminCard>
      </div>
    </div>
  );
}
