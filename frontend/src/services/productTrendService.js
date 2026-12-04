import apiClient from "./api";

export async function listMerchantProductTrends() {
  return (await apiClient.get("/ai/trends/products")).data;
}
export async function analyzeProductTrend(productId) {
  return (await apiClient.post(`/ai/trends/analyze/${productId}`)).data;
}
export async function getProductTrendSummary() {
  return (await apiClient.get("/ai/trends/summary")).data;
}
export async function searchProductTrendAnalyses(params, signal) {
  return (await apiClient.get("/ai/trends/analyses", { params, signal })).data;
}
export async function analyzeAllProductTrends() {
  return (await apiClient.post("/ai/trends/analyze-all")).data;
}
