import apiClient from "./api";
import { isRealApi } from "../config/features";
import { stats as mockStats, reports as mockReports, merchants as mockMerchants } from "../mocks/admin";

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
  const response = await apiClient.get("/admin/dashboard/overview", {
    headers: {
      "X-User-Role": "admin",
    },
  });

  const data = response.data;

  // Chuyển đổi dữ liệu 9 nhóm chỉ số từ SQL Server thành các thẻ hiển thị trực quan
  const formattedStats = [
    {
      label: "Tổng người dùng",
      value: data.users?.total_users?.toLocaleString("vi-VN") || "0",
      note: `${data.users?.active_users || 0} đang hoạt động · +${data.users?.new_users_today || 0} hôm nay`,
    },
    {
      label: "Nhà bán hàng (Merchant)",
      value: data.merchants?.total_merchants?.toLocaleString("vi-VN") || "0",
      note: `${data.merchants?.active_merchants || 0} hoạt động · ${data.merchants?.pending_merchants || 0} chờ duyệt`,
    },
    {
      label: "Sản phẩm đang bán",
      value: (data.products?.internal_active + data.products?.external_active)?.toLocaleString("vi-VN") || "0",
      note: `${data.products?.internal_products || 0} nội bộ · ${data.products?.external_products || 0} sàn TMĐT`,
    },
    {
      label: "Lượt AI phân tích & Gợi ý",
      value: (data.ai_service?.total_analysis_requests + data.ai_service?.total_recommendation_runs)?.toLocaleString("vi-VN") || "0",
      note: `${data.ai_service?.completed_analysis_requests || 0} hoàn thành · ${data.ai_credits?.total_credits_used || 0} credits đã dùng`,
    },
  ];

  return {
    raw: data,
    stats: formattedStats,
    reports: mockReports, // Danh sách báo cáo chi tiết vẫn dùng mock danh sách khi chưa có endpoint danh sách
    merchants: mockMerchants,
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
  const response = await apiClient.get(`/admin/dashboard/charts?days=${days}`, {
    headers: {
      "X-User-Role": "admin",
    },
  });

  return {
    ...response.data,
    isMock: false,
  };
}

