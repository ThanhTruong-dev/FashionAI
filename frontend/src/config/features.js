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
  // Backend is the default source of truth. Mock mode must be explicitly requested.
  USE_REAL_API: import.meta.env.VITE_USE_REAL_API !== 'false',
  LIVE_MODE: import.meta.env.VITE_USE_REAL_API !== 'false',

  AUTH_API: import.meta.env.VITE_FLAG_AUTH_API !== 'false',
  ACCOUNT_API: import.meta.env.VITE_FLAG_ACCOUNT_API !== 'false',
  COMMUNITY_API: import.meta.env.VITE_FLAG_COMMUNITY_API !== 'false',
  CAMPAIGN_API: import.meta.env.VITE_FLAG_CAMPAIGN_API !== 'false',
  MODERATION_API: import.meta.env.VITE_FLAG_MODERATION_API !== 'false',
  // Granular feature flags
  RECOMMENDATION_API: import.meta.env.VITE_FLAG_RECOMMENDATION_API !== 'false',
  HISTORY_API: import.meta.env.VITE_FLAG_HISTORY_API !== 'false',
  SAVED_OUTFITS_API: import.meta.env.VITE_FLAG_SAVED_OUTFITS_API !== 'false',
  FEEDBACK_API: import.meta.env.VITE_FLAG_FEEDBACK_API !== 'false',
  CATALOG_API: import.meta.env.VITE_FLAG_CATALOG_API !== 'false',
  ADMIN_DASHBOARD_API: import.meta.env.VITE_FLAG_ADMIN_DASHBOARD_API !== 'false',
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
    if (masterOverride !== null) return masterOverride === 'true' && (FEATURES[featureKey] ?? true);
  } catch {
    // Ignore storage issues
  }

  if (!FEATURES.USE_REAL_API) {
    return false;
  }

  return FEATURES[featureKey] ?? true;
}

