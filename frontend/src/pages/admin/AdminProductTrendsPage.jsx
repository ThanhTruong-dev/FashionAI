import { useCallback, useEffect, useState } from "react";
import { AlertCircle, Flame, LoaderCircle, RefreshCw, Sparkles, TriangleAlert } from "lucide-react";
import AdminCard from "../../components/admin/AdminCard";
import StatCard from "../../components/admin/StatCard";
import Button from "../../components/common/Button";
import Input from "../../components/common/Input";
import { formatNumber } from "../../utils/formatPrice";
import {
  analyzeAllProductTrends,
  getProductTrendSummary,
  searchProductTrendAnalyses,
} from "../../services/productTrendService";

function TrendProductList({ items, tone, emptyMessage = "Chưa có kết quả. Nhấn “Chạy phân tích AI ngay” để cập nhật dữ liệu mới nhất." }) {
  if (!items || items.length === 0) {
    return (
      <p className="py-10 text-center text-xs text-muted">
        {emptyMessage}
      </p>
    );
  }

  return (
    <div className="divide-y divide-divider">
      {items.map((row) => {
        const pos = Math.max(0, Math.min(100, Number(row.positive_percentage) || 0));
        const neg = Math.max(0, Math.min(100, Number(row.negative_percentage) || 0));
        const score = Number(row.hotness_score || 0).toFixed(1);
        return (
          <div key={row.product_id} className="space-y-2 py-3.5 first:pt-1 last:pb-1">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <p className="truncate text-xs font-bold text-ink">{row.product_name}</p>
                {row.action_recommendation && (
                  <p className="mt-0.5 text-[11px] text-muted">{row.action_recommendation}</p>
                )}
              </div>
              <div className="shrink-0 text-right">
                <span className="block text-xs font-bold text-ink">{score} điểm</span>
                <span
                  className={`mt-0.5 inline-block rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                    tone === "negative"
                      ? "bg-danger/10 text-danger"
                      : "bg-emerald-50 text-emerald-700"
                  }`}
                >
                  {tone === "negative" ? `${neg}% tiêu cực` : `${pos}% tích cực`}
                </span>
              </div>
            </div>

            {/* Sentiment progress bar */}
            <div className="space-y-1">
              <div className="flex h-1.5 overflow-hidden rounded-full bg-[#efeae7]">
                <div
                  className="h-full bg-emerald-500 transition-all duration-500"
                  style={{ width: `${pos}%` }}
                />
                <div
                  className="h-full bg-rose-600 transition-all duration-500"
                  style={{ width: `${neg}%` }}
                />
              </div>
              <div className="flex items-center justify-between text-[10px] text-muted">
                <span>Tích cực: {pos}%</span>
                <span>Tiêu cực: {neg}%</span>
              </div>
              <p className="text-[10px] text-muted">
                {row.analyzed_comment_count ? `${formatNumber(row.analyzed_comment_count)} bình luận đã phân tích` : "Chưa có bình luận đã phân tích"}
              </p>
            </div>
          </div>
        );
      })}
    </div>
  );
}

const analysisPageSize = 20;
const emptyFilters = { search: "", minNegative: null, page: 1 };

function ProductTrendSearch({ revision }) {
  const [filters, setFilters] = useState(emptyFilters);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();
    searchProductTrendAnalyses({ ...filters, pageSize: analysisPageSize }, controller.signal)
      .then((data) => {
        if (!controller.signal.aborted) setResult(data);
      })
      .catch((failure) => {
        if (!controller.signal.aborted) setError(failure.message);
      });
    return () => controller.abort();
  }, [filters, revision]);

  function load(next) {
    setResult(null);
    setError("");
    setFilters({ ...next });
  }

  return (
    <AdminCard title="Tìm kết quả phân tích">
      <form className="mb-4 flex flex-wrap items-end gap-3" onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        const threshold = form.get("minNegative");
        load({ search: form.get("search").trim(), minNegative: threshold === "" ? null : Number(threshold), page: 1 });
      }} onReset={() => load(emptyFilters)}>
        <Input label="Tên sản phẩm" name="search" type="search" maxLength={150} />
        <Input label="Tỷ lệ tiêu cực tối thiểu (%)" name="minNegative" type="number" min={0} max={100} step="any" />
        <Button type="submit" size="sm">Lọc kết quả</Button>
        <Button type="reset" size="sm" variant="outline">Xóa bộ lọc</Button>
      </form>
      {error && <p role="alert" className="text-xs text-danger">{error}</p>}
      {!result && !error && <p role="status" className="text-xs text-muted">Đang tải kết quả…</p>}
      {result && (
        <>
          <p role="status" className="mb-2 text-xs text-muted">{formatNumber(result.total)} sản phẩm</p>
          <TrendProductList items={result.items} tone="negative" emptyMessage="Không có sản phẩm phù hợp với bộ lọc." />
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <Button size="sm" variant="outline" disabled={filters.page === 1} onClick={() => load({ ...filters, page: filters.page - 1 })}>Trang trước</Button>
            <span className="text-xs">Trang {filters.page}</span>
            <Button size="sm" variant="outline" disabled={filters.page * analysisPageSize >= result.total} onClick={() => load({ ...filters, page: filters.page + 1 })}>Trang sau</Button>
          </div>
        </>
      )}
    </AdminCard>
  );
}

export default function AdminProductTrendsPage() {
  const [summary, setSummary] = useState({
    top_hot_products: [],
    negative_products: [],
    total_analyzed_products: 0,
  });
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError("");
    setRevision((current) => current + 1);
    try {
      const data = await getProductTrendSummary();
      setSummary({
        top_hot_products: Array.isArray(data?.top_hot_products) ? data.top_hot_products : [],
        negative_products: Array.isArray(data?.negative_products) ? data.negative_products : [],
        total_analyzed_products: data?.total_analyzed_products || 0,
      });
    } catch (failure) {
      setError(
        failure?.response?.data?.detail ||
          failure?.message ||
          "Không thể tải báo cáo xu hướng sản phẩm AI.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadSummary();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadSummary]);

  async function handleRunAnalysis() {
    if (running) return;
    setRunning(true);
    setError("");
    setNotice("");
    try {
      const result = await analyzeAllProductTrends();
      setNotice(`Đã hoàn tất phân tích AI cho ${result?.analyzed_count ?? 0} sản phẩm.`);
      await loadSummary();
    } catch (failure) {
      setError(
        failure?.response?.data?.detail ||
          failure?.message ||
          "Không thể chạy phân tích cảm xúc & xu hướng sản phẩm.",
      );
    } finally {
      setRunning(false);
    }
  }

  return (
    <div>
      {/* Header */}
      <div className="mb-[22px] flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="mb-1.5 text-[10px] font-bold tracking-wider text-primary uppercase">
            QUẢN TRỊ HỆ THỐNG · XU HƯỚNG AI
          </p>
          <h1 className="font-serif text-[30px] leading-tight font-bold max-[450px]:text-[24px]">
            Xu hướng &amp; Cảm xúc sản phẩm AI
          </h1>
          <p className="mt-1 text-xs text-muted">
            Phân tích tự động mức độ quan tâm và cảm xúc bình luận tiếng Việt trên từng sản phẩm.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <Button
            variant="outline"
            size="sm"
            onClick={loadSummary}
            loading={loading}
            icon={<RefreshCw size={13} />}
          >
            Làm mới
          </Button>
          <Button
            size="sm"
            onClick={handleRunAnalysis}
            disabled={running}
            icon={running ? <LoaderCircle size={14} className="animate-spin" /> : <Sparkles size={14} />}
          >
            {running ? "Đang phân tích AI…" : "Chạy phân tích AI ngay"}
          </Button>
        </div>
      </div>

      {notice && (
        <div
          role="status"
          className="mb-4 rounded-md border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-800"
        >
          {notice}
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="mb-4 flex items-center justify-between rounded-md border border-danger/20 bg-danger/5 px-4 py-3 text-xs text-danger"
        >
          <span className="flex items-center gap-2">
            <AlertCircle size={15} />
            {error}
          </span>
          <button type="button" onClick={loadSummary} className="font-semibold underline">
            Thử lại
          </button>
        </div>
      )}

      {/* 3 KPI Summary Cards */}
      <section className="mb-5 grid grid-cols-3 gap-3.5 max-[750px]:grid-cols-1" aria-label="Tổng quan xu hướng AI">
        <StatCard
          label="Sản phẩm đã phân tích"
          value={formatNumber(summary.total_analyzed_products)}
          note="Tổng số sản phẩm đã chạy mô hình cảm xúc & độ hot"
        />
        <StatCard
          label="Top sản phẩm xu hướng"
          value={formatNumber(summary.top_hot_products.length)}
          note="Phản hồi tích cực & tương tác nổi bật"
        />
        <StatCard
          label="Cảnh báo phản hồi tiêu cực"
          value={formatNumber(summary.negative_products.length)}
          note="Sản phẩm cần nhà bán hàng / quản trị rà soát"
        />
      </section>

      {/* Two Detailed Panels */}
      <div className="grid gap-5 lg:grid-cols-2">
        <AdminCard
          title={
            <span className="inline-flex items-center gap-2">
              <Flame size={15} className="text-primary" />
              Top Sản phẩm Xu hướng
            </span>
          }
        >
          {loading ? (
            <p className="py-10 text-center text-xs text-muted">Đang tải danh sách sản phẩm xu hướng…</p>
          ) : (
            <TrendProductList items={summary.top_hot_products} tone="positive" />
          )}
        </AdminCard>

        <AdminCard
          title={
            <span className="inline-flex items-center gap-2">
              <TriangleAlert size={15} className="text-danger" />
              Sản phẩm bị cảnh báo tiêu cực
            </span>
          }
        >
          {loading ? (
            <p className="py-10 text-center text-xs text-muted">Đang tải danh sách cảnh báo…</p>
          ) : (
            <TrendProductList items={summary.negative_products} tone="negative" />
          )}
        </AdminCard>
      </div>
      <div className="mt-5">
        <ProductTrendSearch revision={revision} />
      </div>
    </div>
  );
}
