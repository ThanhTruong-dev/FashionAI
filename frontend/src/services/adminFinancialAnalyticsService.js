import apiClient from "./api";

export function getAdminFinancialAnalytics(params, { signal } = {}) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") query.set(key, String(value));
  });
  return apiClient.get(`/admin/financial-analytics?${query}`, { signal }).then((response) => response.data);
}

export function exportAdminFinancialReport(payload) {
  return apiClient.post("/admin/financial-analytics/export", payload).then((response) => response.data);
}
