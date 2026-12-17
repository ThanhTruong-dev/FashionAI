import apiClient from "./api";
import { isRealApi } from "../config/features";
import { stats as mockStats, reports as mockReports, merchants as mockMerchants } from "../mocks/admin";
import { formatNumber } from "../utils/formatPrice";

export function getActiveSellingProductCount(products) {
  return products?.active_selling_products
    ?? ((products?.internal_active_selling ?? 0) + (products?.external_active_selling ?? 0));
}

/**
 * Mock chuỗi thống kê theo ngày (dùng khi tắt Feature Flag)
 */
export function generateMockChartSeries(days = 7) {
  const result = [];
  const now = new Date();
  for (let i = days - 1; i >= 0; i--) {
    const d = new Date(now);
    d.setDate(d.getDate() - i);
    const dateStr = d.toISOString().split("T")[0];
    result.push({
      date: dateStr,
      new_users: Math.floor(Math.random() * 8) + 2,
      new_posts: Math.floor(Math.random() * 12) + 3,
      ai_analyses: Math.floor(Math.random() * 15) + 5,
      recommendation_runs: Math.floor(Math.random() * 20) + 10,
      active_campaigns: 4,
    });
  }
  return {
    period_days: days,
    start_date: result[0]?.date,
    end_date: result[result.length - 1]?.date,
    daily_series: result,
    isMock: true,
  };
}

/**
 * Lấy các chỉ số thống kê tổng quan của hệ thống từ 37 bảng SQL Server.
 */
export async function getAdminOverviewMetrics() {
  if (!isRealApi("ADMIN_DASHBOARD_API")) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    return {
      raw: null,
      stats: mockStats,
      reports: mockReports,
      merchants: mockMerchants,
      isMock: true,
    };
  }

  // GỌI API THẬT — KHÔNG TỰ ĐỘNG FALLBACK KHI LỖI
  const response = await apiClient.get("/admin/dashboard/overview", {});

  const data = response.data;

  // Chuyển đổi dữ liệu 9 nhóm chỉ số thành các thẻ hiển thị trực quan
  const formattedStats = [
    {
      label: "Tổng người dùng",
      value: formatNumber(data.users?.total_users || 0),
      note: `${data.users?.active_users || 0} đang hoạt động · +${data.users?.new_users_today || 0} hôm nay`,
    },
    {
      label: "Tài khoản Merchant",
      value: formatNumber(data.merchants?.merchant_accounts ?? 0),
      note: `${formatNumber(data.merchants?.pending_merchants ?? 0)} hồ sơ chờ xác minh`,
    },
    {
      label: "Sản phẩm đang bán",
      value: formatNumber(getActiveSellingProductCount(data.products)),
    },
    {
      label: "Yêu cầu phân tích AI",
      value: formatNumber(data.ai_service?.total_analysis_requests ?? 0),
      note: `${formatNumber(data.ai_service?.completed_analysis_requests ?? 0)} hoàn thành · ${formatNumber(data.ai_credits?.total_credits_used ?? 0)} lượt quota đã dùng`,
    },
  ];

  return {
    raw: data,
    stats: formattedStats,
    reports: [],
    merchants: [],
    isMock: false,
  };
}

/**
 * Lấy dữ liệu biểu đồ thống kê theo chuỗi ngày (7 hoặc 30 ngày) từ SQL Server.
 * @param {number} [days=7]
 */
export async function getAdminChartSeries(days = 7) {
  if (!isRealApi("ADMIN_DASHBOARD_API")) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    return generateMockChartSeries(days);
  }

  // GỌI API THẬT
  const response = await apiClient.get(`/admin/dashboard/charts?days=${days}`, {});

  return {
    ...response.data,
    isMock: false,
  };
}

