import apiClient from "./api";
import { isRealApi } from "../config/features";
import { normalizeAppAssetUrl } from "./communityService";

/**
 * Dữ liệu Mock Lịch sử gợi ý AI (dùng khi tắt Feature Flag)
 */
export const mockHistoryItems = [
  {
    id: 101,
    created_at: "2026-10-25T08:30:00Z",
    status: "completed",
    image_path: null,
    body_shape: "hourglass",
    item_count: 3,
    preferences_summary: "Minimalist · Đi làm · 500k-1.200k",
  },
  {
    id: 102,
    created_at: "2026-10-28T14:15:00Z",
    status: "completed",
    image_path: "/uploads/mock_pose.jpg",
    body_shape: "rectangle",
    item_count: 4,
    preferences_summary: "Smart casual · Đi chơi · 800k-1.500k",
  },
];

/**
 * Lấy danh sách lịch sử phân tích & gợi ý AI của người dùng.
 * @param {object} params
 * @param {number} [params.page=1]
 * @param {number} [params.pageSize=20]
 */
export async function getRecommendationHistory(params = {}) {
  if (!isRealApi("HISTORY_API")) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    return {
      items: mockHistoryItems,
      page: params.page || 1,
      page_size: params.pageSize || 20,
      total_count: mockHistoryItems.length,
      total_pages: 1,
      isMock: true,
    };
  }

  // GỌI API THẬT — KHÔNG TỰ ĐỘNG FALLBACK KHI LỖI
  const page = params.page || 1;
  const pageSize = params.pageSize || 20;
  const response = await apiClient.get(`/recommendations/history?page=${page}&page_size=${pageSize}`);
  const rawItems = response.data?.items || [];
  const normalizedItems = rawItems.map((item) => ({
    ...item,
    id: item.request_id || item.id,
    item_count: item.total_items ?? item.item_count ?? 0,
    body_shape: item.predicted_shape || item.body_shape || "Tự động",
  }));

  return {
    ...response.data,
    items: normalizedItems,
    isMock: false,
  };
}

/**
 * Lấy chi tiết một lần phân tích & gợi ý AI lịch sử.
 * @param {number} id - Request ID / Run ID
 */
export async function getRecommendationHistoryDetail(id) {
  if (!isRealApi("HISTORY_API")) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    const item = mockHistoryItems.find((h) => h.id === Number(id)) || mockHistoryItems[0];
    return {
      id: item.id,
      created_at: item.created_at,
      status: item.status,
      body_shape: item.body_shape,
      items: [
        {
          product_id: 1,
          name: "Sơ mi Cotton Essential",
          price: 329000,
          category: "Áo",
          rank: 1,
          score: 0.95,
          reason: "Phù hợp phong cách Minimalist",
        },
      ],
      isMock: true,
    };
  }

  // GỌI API THẬT
  const response = await apiClient.get(`/recommendations/history/${id}`);
  const data = response.data;
  return {
    ...data,
    id: data.request_id || data.run_id || data.id,
    items: Array.isArray(data?.items)
      ? data.items.map((item) => ({
          ...item,
          image_url: normalizeAppAssetUrl(item.image_url || item.imageUrl || null),
        }))
      : data?.items,
    isMock: false,
  };
}

