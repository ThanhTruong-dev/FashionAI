import apiClient from "./api";

const baseUrl = "/admin/master-data";

export function getMasterData(params = {}) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") query.set(key, String(value));
  });
  const suffix = query.size ? `?${query}` : "";
  return apiClient.get(`${baseUrl}${suffix}`).then((response) => response.data);
}

export function createMasterData(payload) {
  return apiClient.post(baseUrl, payload).then((response) => response.data);
}

export function updateMasterData(groupType, id, payload) {
  return apiClient.put(`${baseUrl}/${groupType}/${id}`, payload).then((response) => response.data);
}

export function updateMasterDataStatus(groupType, id, isActive) {
  return apiClient.patch(`${baseUrl}/${groupType}/${id}/status`, { isActive }).then((response) => response.data);
}
