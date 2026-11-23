import apiClient from "./api";

export function getAdminAccounts({ search, role, userStatus, merchantStatus, page = 1, pageSize = 20 } = {}) {
  const params = new URLSearchParams({ page: String(page), pageSize: String(pageSize) });
  if (search?.trim()) params.set("search", search.trim());
  if (role && role !== "all") params.set("role", role);
  if (userStatus && userStatus !== "all") params.set("userStatus", userStatus);
  if (merchantStatus && merchantStatus !== "all") params.set("merchantStatus", merchantStatus);
  return apiClient.get(`/admin/accounts?${params}`).then((response) => response.data);
}

export function getAdminAccountDetails(userId) {
  return apiClient.get(`/admin/accounts/${userId}`).then((response) => response.data);
}

export function reviewMerchantVerification(merchantId, decision, note = null) {
  return apiClient.post(`/admin/merchants/${merchantId}/verification-review`, { decision, note }).then((response) => response.data);
}

export function changeAdminAccountStatus(userId, action, reason, confirmed = true) {
  return apiClient.put(`/admin/accounts/${userId}/status`, { action, reason, confirmed }).then((response) => response.data);
}

export function createAdminAccount({ displayName, username, email, password }) {
  return apiClient.post("/admin/accounts/admins", { displayName, username, email, password }).then((response) => response.data);
}

export function deleteAdminAccount(userId) {
  return apiClient.delete(`/admin/accounts/admins/${userId}`).then((response) => response.data);
}
