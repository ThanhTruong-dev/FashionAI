import apiClient from "./api";
import { isRealApi } from "../config/features";

/**
 * Gửi đánh giá Hợp gu / Chưa ưng (isLiked: true -> 5, false -> 1) và góp ý cho kết quả gợi ý AI.
 * @param {object} payload
 * @param {number} payload.runId
 * @param {number} [payload.itemId]
 * @param {boolean} [payload.isLiked] - true: Hợp gu, false: Chưa ưng
 * @param {number} [payload.rating]
 * @param {string} [payload.comment]
 */
export async function submitAiFeedback(payload) {
  const isLiked =
    typeof payload.isLiked === "boolean"
      ? payload.isLiked
      : Number(payload.rating) >= 4;
  const rating = isLiked ? 5 : 1;
  const runId = Number(payload.runId);
  const itemId = payload.itemId ? Number(payload.itemId) : null;
  const comment = payload.comment?.trim() || "";

  if (!isRealApi("FEEDBACK_API")) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    const existing = mockFeedbacks.find(
      (item) => Number(item.run_id) === runId && Number(item.item_id) === Number(itemId),
    );
    if (existing) {
      existing.isLiked = isLiked;
      existing.rating = rating;
      existing.comment = comment;
      return { ...existing, isMock: true };
    }
    const item = {
      id: Date.now(),
      run_id: runId,
      item_id: itemId,
      isLiked,
      rating,
      comment,
      isMock: true,
    };
    mockFeedbacks.push(item);
    return item;
  }

  // GỌI API THẬT — Đồng bộ với GET/PATCH/DELETE /recommendations/feedback
  const body = {
    run_id: runId,
    item_id: itemId,
    isLiked,
    rating,
    comment: comment || null,
  };

  const response = await apiClient.post("/recommendations/feedback", body);
  return { ...response.data, isMock: false };
}

/**
 * Ghi nhận sự kiện telemetry (impression, click, save, dismiss) để phục vụ AI recommendation retraining.
 * @param {object} payload
 * @param {number} payload.runId
 * @param {number} [payload.itemId]
 * @param {'impression' | 'click' | 'save' | 'dismiss'} payload.eventType
 * @param {string} [payload.sessionId]
 * @param {object} [payload.metadata]
 */
export async function recordRecommendationEvent(payload) {
  if (!isRealApi("FEEDBACK_API")) {
    // Chế độ mock: chỉ log console nhẹ nhàng
    return { recorded: true, isMock: true };
  }

  try {
    const body = {
      run_id: Number(payload.runId),
      item_id: payload.itemId ? Number(payload.itemId) : null,
      event_type: payload.eventType,
      session_id: payload.sessionId || null,
      metadata: payload.metadata || {},
    };

    const response = await apiClient.post("/recommendations/events", body);
    return { ...response.data, isMock: false };
  } catch (err) {
    // Telemetry events không nên làm gián đoạn trải nghiệm người dùng nếu mạng chậm
    window.dispatchEvent(new CustomEvent("fashionai-api-warning", { detail: `Không ghi được telemetry: ${err.message}` }));
    return { recorded: false, error: err.message };
  }
}


let mockFeedbacks = [];
export async function getAiFeedbacks(params = {}) {
  if (!isRealApi("FEEDBACK_API")) return { items: mockFeedbacks, isMock: true };
  return (await apiClient.get("/recommendations/feedback", { params: { page: params.page || 1, page_size: params.pageSize || 100, run_id: params.runId } })).data;
}
export async function updateAiFeedback(id, data) {
  if (!isRealApi("FEEDBACK_API")) { const item = mockFeedbacks.find((value) => value.id === id); Object.assign(item || {}, data); return { ...item, id }; }
  return (await apiClient.patch(`/recommendations/feedback/${id}`, data)).data;
}
export async function deleteAiFeedback(id) {
  if (!isRealApi("FEEDBACK_API")) { mockFeedbacks = mockFeedbacks.filter((item) => item.id !== id); return; }
  await apiClient.delete(`/recommendations/feedback/${id}`);
}
