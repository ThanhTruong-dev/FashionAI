import apiClient from "./api";

const baseUrl = "/merchants/products";

export function getMerchantProducts({ page = 1, pageSize = 5, search, status, style } = {}) {
  const query = new URLSearchParams({ page: String(page), page_size: String(pageSize) });
  if (search?.trim()) query.set("search", search.trim());
  if (status) query.set("status", status);
  if (style) query.set("style", style);
  return apiClient.get(`${baseUrl}?${query}`).then((response) => response.data);
}

export function createMerchantProduct(payload) { return apiClient.post(baseUrl, payload).then((response) => response.data); }
export function updateMerchantProduct(id, payload) { return apiClient.put(`${baseUrl}/${id}`, payload).then((response) => response.data); }
export function deleteMerchantProduct(id) { return apiClient.delete(`${baseUrl}/${id}`).then((response) => response.data); }
