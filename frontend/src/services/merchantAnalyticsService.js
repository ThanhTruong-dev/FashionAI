import apiClient from "./api";

export function getMerchantMarketingAnalytics(params) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => { if (value !== undefined && value !== null && value !== "") query.set(key, String(value)); });
  return apiClient.get(`/merchants/analytics/marketing?${query}`).then((response) => response.data);
}

export function exportMerchantMarketingReport(payload) {
  return apiClient.post("/merchants/analytics/marketing/export", payload).then((response) => response.data);
}
