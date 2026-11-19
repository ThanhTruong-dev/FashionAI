import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import AdminIcon from "../../components/admin/AdminIcon";
import StatCard from "../../components/admin/StatCard";
import AdminCard from "../../components/admin/AdminCard";
import DataTable from "../../components/admin/DataTable";
import StatusBadge from "../../components/admin/StatusBadge";
import ProgressRow from "../../components/admin/ProgressRow";
import AdminChart from "../../components/admin/AdminChart";
import Button from "../../components/common/Button";
import {
  reports as mockReports,
  merchants as mockMerchants,
  masterGroups as mockMasterGroups,
  stats as initialMockStats,
  reportStatuses as mockReportStatuses,
  openReportCount as initialOpenReportCount,
} from "../../mocks/admin";
import {
  getAdminOverviewMetrics,
  getAdminChartSeries,
} from "../../services/adminDashboardService";
import { isRealApi } from "../../config/features";
import { RefreshCw, AlertCircle, Database, LoaderCircle, Flame, TriangleAlert } from "lucide-react";
import { analyzeAllProductTrends, getProductTrendSummary } from "../../services/productTrendService";

const buttonClass =
  "inline-flex items-center whitespace-nowrap rounded-[5px] border border-line bg-white px-2.5 py-1.5 text-[11px] font-semibold hover:border-context hover:bg-primary-soft";

const reportColumns = [
  {
    key: "subject",
    label: "Báo cáo",
    render: (report) => `${report.id} · ${report.subject}`,
  },
  { key: "reason", label: "Lý do" },
  { key: "time", label: "Thời điểm" },
  {
    key: "status",
    label: "Trạng thái",
    render: (report) => <StatusBadge status={report.status} />,
  },
];

const merchantColumns = [
  { key: "name", label: "Thương hiệu" },
  { key: "date", label: "Ngày gửi" },
  { key: "check", label: "Kiểm tra tiếp theo" },
  {
    key: "action",
    label: "Thao tác",
    render: (merchant) => (
      <Link
        className="hover:text-primary hover:underline"
        to={`/admin/accounts?merchant=${encodeURIComponent(merchant.name)}`}
      >
        Xét duyệt →
      </Link>
    ),
  },
];

export default function AdminDashboard() {
  const [period, setPeriod] = useState("today");
  const [statsData, setStatsData] = useState(() => isRealApi("ADMIN_DASHBOARD_API") ? [] : initialMockStats);
  const [chartSeries, setChartSeries] = useState([]);
  const [periodDays, setPeriodDays] = useState(7);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [isReal, setIsReal] = useState(false);
  const [trendSummary, setTrendSummary] = useState({ top_hot_products: [], negative_products: [], total_analyzed_products: 0 });
  const [trendLoading, setTrendLoading] = useState(false);
  const [trendMessage, setTrendMessage] = useState("");

  const realApiActive = isRealApi("ADMIN_DASHBOARD_API");

  // Tải dữ liệu Tổng quan (Overview Metrics)
  async function loadOverview() {
    setLoading(true);
    setError("");
    try {
      const data = await getAdminOverviewMetrics();
      setStatsData(data?.stats || []);
      setIsReal(!data?.isMock);
    } catch (err) {
      // KHÔNG TỰ ĐỘNG FALLBACK VỀ MOCK NẾU ĐANG BẬT REAL API
      setError(err.response?.data?.detail || err.message || "Không thể tải dữ liệu Admin Overview.");
    } finally {
      setLoading(false);
    }
  }

  // Tải dữ liệu Biểu đồ chuỗi thời gian (Charts)
  async function loadCharts(days) {
    setLoading(true);
    setError("");
    try {
      const data = await getAdminChartSeries(days);
      setChartSeries(data.daily_series || []);
      setPeriodDays(data.period_days || days);
      setIsReal(!data.isMock);
    } catch (err) {
      setError(err.response?.data?.detail || err.message || "Không thể tải biểu đồ thống kê chuỗi ngày.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadOverview();
  }, [realApiActive]);

  useEffect(() => {
    if (!realApiActive) return;
    getProductTrendSummary().then(setTrendSummary).catch((failure) => setTrendMessage(failure.message || "Không tải được báo cáo xu hướng sản phẩm."));
  }, [realApiActive]);

  async function runTrendAnalysis() {
    setTrendLoading(true); setTrendMessage("");
    try {
      const result = await analyzeAllProductTrends();
      setTrendMessage(`Đã phân tích ${result.analyzed_count} sản phẩm.`);
      setTrendSummary(await getProductTrendSummary());
    } catch (failure) { setTrendMessage(failure.message || "Không thể chạy phân tích sản phẩm."); }
    finally { setTrendLoading(false); }
  }

  useEffect(() => {
    if (period === "week") {
      loadCharts(7);
    } else if (period === "month") {
      loadCharts(30);
    }
  }, [period, realApiActive]);

  return (
    <div>
      <div className="mb-[22px] flex items-center justify-between gap-[18px] max-[450px]:items-start">
        <div>
          <div className="flex items-center gap-2 mb-2">
            <p className="text-[10px] font-bold text-primary">
              ADMIN CONSOLE / OPERATIONS
            </p>
            {realApiActive ? (
              <span className="inline-flex items-center gap-1 rounded bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                <Database size={11} /> CSDL SQL Server (37 Bảng)
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                Dữ liệu mẫu (Mock)
              </span>
            )}
          </div>
          <h1 className="mb-2 font-serif text-[30px] leading-tight font-bold max-[450px]:text-[25px]">
            Tổng quan vận hành
          </h1>
          <p className="text-xs text-muted">
            {isReal
              ? "Số liệu tổng hợp thời gian thực từ Backend C# ASP.NET Core & SQL Server."
              : "09/10/2026 · 09:30 · Toàn bộ số liệu là dữ liệu minh họa."}
          </p>
        </div>

        <div className="flex items-center gap-3">
          <Button
            variant="outline"
            size="sm"
            onClick={() => (period === "today" ? loadOverview() : loadCharts(period === "week" ? 7 : 30))}
            loading={loading}
            icon={<RefreshCw size={13} />}
          >
            Làm mới
          </Button>

          <label>
            <span className="sr-only">Khoảng thời gian</span>
            <select
              className="cursor-pointer rounded-[5px] border border-line bg-white px-[9px] py-[7px] text-[11px] font-medium"
              value={period}
              onChange={(event) => setPeriod(event.target.value)}
            >
              <option value="today">Hôm nay (Tổng quan)</option>
              <option value="week">7 ngày qua (Biểu đồ)</option>
              <option value="month">Tháng này (30 ngày)</option>
            </select>
          </label>
        </div>
      </div>

      {error && (
        <div className="mb-5 flex items-center justify-between rounded-md border border-danger/20 bg-danger/5 p-4 text-xs text-danger" role="alert">
          <div className="flex items-center gap-2">
            <AlertCircle size={16} />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => (period === "today" ? loadOverview() : loadCharts(period === "week" ? 7 : 30))}
            className="underline font-semibold hover:opacity-80"
          >
            Thử lại
          </button>
        </div>
      )}

      {/* Hiển thị Biểu đồ khi chọn 7 ngày qua hoặc Tháng này */}
      {period !== "today" && (
        <div className="mb-6">
          <AdminCard title={`Biểu đồ vận hành hệ thống (${period === "week" ? "7 ngày gần nhất" : "30 ngày gần nhất"})`}>
            {loading ? (
              <div className="flex h-48 items-center justify-center text-xs text-muted">
                Đang truy vấn số liệu theo ngày từ SQL Server...
              </div>
            ) : (
              <AdminChart series={chartSeries} periodDays={periodDays} isMock={!isReal} />
            )}
          </AdminCard>
        </div>
      )}

      {/* 4 Thẻ chỉ số chính */}
      <section
        className="mb-[22px] grid grid-cols-4 gap-3.5 max-[900px]:grid-cols-2"
        aria-label="Chỉ số vận hành"
      >
        {statsData.map((stat) => (
          <StatCard key={stat.label} {...stat} />
        ))}
      </section>

      {!realApiActive && <div className="grid grid-cols-[minmax(0,1.84fr)_minmax(0,1fr)] items-start gap-x-5 gap-y-[22px] max-[1100px]:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)] max-[1100px]:gap-4 max-[900px]:grid-cols-1">
        <AdminCard
          title="Hàng đợi cần chú ý"
          action={
            <Link className={buttonClass} to="/admin/moderation">
              Mở kiểm duyệt →
            </Link>
          }
        >
          <DataTable columns={reportColumns} rows={mockReports} />
          <p className="mt-4 text-[10px] text-muted-note">
            Ưu tiên theo mức độ rủi ro và thời điểm báo cáo; không tự động gỡ
            nội dung.
          </p>
        </AdminCard>

        <AdminCard title={`Trạng thái ${initialOpenReportCount} báo cáo mở`}>
          {mockReportStatuses.map((status) => (
            <ProgressRow
              key={status.label}
              {...status}
              total={initialOpenReportCount}
            />
          ))}
          <div className="mt-4 border-t border-divider pt-4">
            <p className="mb-4 text-[11px] text-muted-note">
              18 tài khoản đang khóa: 16 shopper và 2 merchant.
            </p>
            <Link className={buttonClass} to="/admin/accounts">
              Quản lý tài khoản →
            </Link>
          </div>
        </AdminCard>

        <AdminCard
          title="Nhà bán hàng chờ xác minh"
          action={
            <StatusBadge tone="warning">{mockMerchants.length} hồ sơ</StatusBadge>
          }
        >
          <DataTable
            columns={merchantColumns}
            rows={mockMerchants.slice(0, 3)}
            rowKey="name"
          />
          <Link
            className="mt-4 inline-block text-[10px] text-primary hover:underline"
            to="/admin/accounts"
          >
            Xem tất cả {mockMerchants.length} hồ sơ →
          </Link>
          <p className="mt-4 text-[10px] text-muted-note">
            Merchant: 52 đã xác minh hoạt động + 6 chờ xác minh + 2 đang khóa =
            60.
          </p>
        </AdminCard>

        <AdminCard title="Master Data">
          <p className="mt-4 text-[10px] text-muted-note">
            Phạm vi cấu hình: 3 nhóm dữ liệu danh mục & phong cách.
          </p>
          <div className="mt-5 grid gap-[22px]">
            {mockMasterGroups.map((group) => (
              <div className="flex items-start gap-3" key={group.name}>
                <AdminIcon className="shrink-0" name={group.icon} />
                <div>
                  <strong className="block text-[11px]">{group.name}</strong>
                  <small className="block text-[10px] text-muted-note">
                    {group.count} · Đang hoạt động
                  </small>
                </div>
                <span
                  className="ml-auto whitespace-nowrap text-[11px] text-muted"
                  title="Master Data"
                >
                  Đồng bộ
                </span>
              </div>
            ))}
          </div>
          <p className="mt-4 border-t border-divider pt-4 text-[10px] text-muted-note">
            Dữ liệu nền được kết nối đồng bộ từ SQL Server đảm bảo tính nhất quán của danh mục.
          </p>
        </AdminCard>
      </div>}
      {realApiActive && <section className="mt-6 rounded-xl border border-line bg-white p-5 shadow-sm" aria-labelledby="product-trends-heading">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div><p className="text-[10px] font-bold uppercase tracking-wide text-primary">Intelligence</p><h2 id="product-trends-heading" className="mt-1 font-serif text-xl font-bold">Product Sentiment & Trend Intelligence</h2><p className="mt-1 text-xs text-muted">{trendSummary.total_analyzed_products} sản phẩm đã được phân tích</p></div>
          <button type="button" onClick={runTrendAnalysis} disabled={trendLoading} className="inline-flex items-center gap-2 rounded-md bg-primary px-3 py-2 text-xs font-semibold text-white hover:opacity-90 disabled:opacity-60">{trendLoading ? <LoaderCircle size={14} className="animate-spin" /> : <RefreshCw size={14} />} Chạy phân tích AI ngay</button>
        </div>
        {trendMessage && <p role="status" className="mb-3 text-xs text-muted">{trendMessage}</p>}
        <div className="grid gap-4 lg:grid-cols-2">
          {[["Top Sản phẩm Xu hướng", trendSummary.top_hot_products, Flame], ["Sản phẩm bị cảnh báo tiêu cực", trendSummary.negative_products, TriangleAlert]].map(([title, rows, Icon]) => <div key={title} className="overflow-hidden rounded-lg border border-line"><h3 className="flex items-center gap-2 border-b border-line bg-cream px-3 py-2 text-sm font-semibold"><Icon size={15} className="text-primary" />{title}</h3>{rows.length ? <div className="divide-y divide-divider">{rows.map((row) => <div key={row.product_id} className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1 px-3 py-2.5 text-xs"><strong>{row.product_name}</strong><span className="font-semibold">{row.hotness_score.toFixed(1)} điểm</span><span className="text-muted">Tích cực {row.positive_percentage}% · {row.action_recommendation}</span><span className="self-start rounded bg-primary-soft px-1.5 py-0.5 text-primary">{row.negative_percentage}% tiêu cực</span></div>)}</div> : <p className="px-3 py-5 text-xs text-muted">Chưa có kết quả. Chạy phân tích AI để cập nhật.</p>}</div>)}
        </div>
      </section>}
    </div>
  );
}
