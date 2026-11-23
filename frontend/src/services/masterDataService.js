import apiClient from "./api";

const baseUrl = "/admin/master-data";
export const MAX_MASTER_DATA_PAGE_SIZE = 100;

export function getMasterData(params = {}) {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") query.set(key, String(value));
  });
  const suffix = query.size ? `?${query}` : "";
  return apiClient.get(`${baseUrl}${suffix}`).then((response) => response.data);
}

/** Fetches every page of admin master data within the backend's 100-item page cap. */
export async function getAllMasterData(params = {}) {
  const items = [];
  let totalCount = null;
  let pageNumber = 1;

  while (true) {
    const page = await getMasterData({ ...params, pageNumber, pageSize: MAX_MASTER_DATA_PAGE_SIZE });
    const pageItems = Array.isArray(page) ? page : page?.items || [];
    items.push(...pageItems);

    if (Array.isArray(page)) break;
    if (typeof page?.totalCount === "number") totalCount = page.totalCount;

    const totalPages = Number(page?.totalPages) || 1;
    if (pageNumber >= totalPages || pageItems.length === 0) break;
    pageNumber += 1;
  }

  return {
    items,
    totalCount: totalCount ?? items.length,
    pageNumber: 1,
    pageSize: MAX_MASTER_DATA_PAGE_SIZE,
    totalPages: 1,
  };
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
