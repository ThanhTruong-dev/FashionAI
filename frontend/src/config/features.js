/**
 * Configuration & Feature Flags
 * Điều khiển việc chuyển đổi giữa Mock Data và Real Backend API cho từng phân hệ.
 * 
 * QUY TẮC QUAN TRỌNG:
 * - Khi isRealApi() trả về true, hệ thống gọi API Backend thật.
 * - Nếu API thật gặp lỗi (network, 4xx, 5xx), KHÔNG ĐƯỢC TỰ ĐỘNG FALLBACK VỀ MOCK.
 *   Lỗi phải được hiển thị rõ ràng trên giao diện để người dùng/tester phát hiện.
 * - Khi isRealApi() trả về false, hệ thống sử dụng dữ liệu Mock nguyên bản.
 */

export const FEATURES = {
  // Master switch
  USE_REAL_API: import.meta.env.VITE_USE_REAL_API === 'true',

  // Granular feature flags
  RECOMMENDATION_API: import.meta.env.VITE_FLAG_RECOMMENDATION_API === 'true',
  HISTORY_API: import.meta.env.VITE_FLAG_HISTORY_API === 'true',
  SAVED_OUTFITS_API: import.meta.env.VITE_FLAG_SAVED_OUTFITS_API === 'true',
  FEEDBACK_API: import.meta.env.VITE_FLAG_FEEDBACK_API === 'true',
  CATALOG_API: import.meta.env.VITE_FLAG_CATALOG_API === 'true',
  ADMIN_DASHBOARD_API: import.meta.env.VITE_FLAG_ADMIN_DASHBOARD_API === 'true',
};

/**
 * Kiểm tra xem một phân hệ cụ thể có đang bật kết nối API thật hay không.
 * @param {'RECOMMENDATION_API' | 'HISTORY_API' | 'SAVED_OUTFITS_API' | 'FEEDBACK_API' | 'CATALOG_API' | 'ADMIN_DASHBOARD_API'} featureKey 
 * @returns {boolean}
 */
export function isRealApi(featureKey) {
  // Cho phép ghi đè nhanh qua localStorage nếu cần test trực tiếp trên trình duyệt
  try {
    const override = localStorage.getItem(`FEATURE_OVERRIDE_${featureKey}`);
    if (override !== null) {
      return override === 'true';
    }
    const masterOverride = localStorage.getItem('FEATURE_OVERRIDE_USE_REAL_API');
    if (masterOverride !== null && masterOverride === 'false') {
      return false;
    }
  } catch {
    // Ignore storage issues
  }

  if (!FEATURES.USE_REAL_API) {
    return false;
  }

  return FEATURES[featureKey] ?? true;
}

