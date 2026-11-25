import apiClient from "./api";
import { isRealApi } from "../config/features";
import { normalizeAppAssetUrl } from "./communityService";

/**
 * Mock Saved Outfits (giữ nguyên để không xóa mock)
 */
let mockSavedOutfits = [
  {
    id: 1,
    name: "Set đồ công sở mùa thu",
    notes: "Áo sơ mi kết hợp chân váy chữ A thanh lịch",
    run_id: 101,
    created_at: "2026-10-26T10:00:00Z",
    items: [
      {
        id: 1,
        product_id: 1,
        external_product_code: null,
        source: "sql_server",
        name: "Sơ mi Cotton Essential",
        price: 329000,
        marketplace: null,
      },
      {
        id: 2,
        product_id: null,
        external_product_code: "SP_01",
        source: "external",
        name: "Chân váy chữ A dáng suông",
        price: 449000,
        marketplace: "shopee",
      },
    ],
  },
];

function normalizeSavedOutfit(outfit) {
  if (!outfit) return outfit;
  const normalizedPreviewImages = Array.isArray(outfit.preview_images)
    ? outfit.preview_images.map(normalizeAppAssetUrl).filter(Boolean)
    : undefined;
  const normalizedItems = Array.isArray(outfit.items)
    ? outfit.items.map((item) => ({
        ...item,
        image_url: normalizeAppAssetUrl(item.image_url || item.imageUrl || null),
      }))
    : undefined;
  return {
    ...outfit,
    ...(normalizedPreviewImages ? { preview_images: normalizedPreviewImages } : {}),
    ...(normalizedItems ? { items: normalizedItems } : {}),
  };
}

/**
 * Lấy danh sách outfits đã lưu của người dùng.
 * @param {object} params
 * @param {number} [params.page=1]
 * @param {number} [params.pageSize=20]
 */
export async function getSavedOutfits(params = {}) {
  if (!isRealApi("SAVED_OUTFITS_API")) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    return {
      items: mockSavedOutfits,
      page: params.page || 1,
      page_size: params.pageSize || 20,
      total_count: mockSavedOutfits.length,
      total_pages: 1,
      isMock: true,
    };
  }

  // GỌI API THẬT
  const page = params.page || 1;
  const pageSize = params.pageSize || 20;
  const response = await apiClient.get(`/saved-outfits?page=${page}&page_size=${pageSize}`);
  return {
    ...response.data,
    items: Array.isArray(response.data?.items)
      ? response.data.items.map(normalizeSavedOutfit)
      : response.data?.items,
    isMock: false,
  };
}

/**
 * Lấy chi tiết một bộ outfit đã lưu.
 * @param {number} id 
 */
export async function getSavedOutfitDetail(id) {
  if (!isRealApi("SAVED_OUTFITS_API")) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    const item = mockSavedOutfits.find((o) => o.id === Number(id));
    if (!item) throw new Error("Outfit không tồn tại.");
    return { ...item, isMock: true };
  }

  const response = await apiClient.get(`/saved-outfits/${id}`);
  return { ...normalizeSavedOutfit(response.data), isMock: false };
}

/**
 * Lưu bộ trang phục vào danh sách yêu thích.
 * @param {object} payload
 * @param {string} payload.name
 * @param {string} [payload.notes]
 * @param {number} [payload.runId]
 * @param {Array} payload.items
 */
export async function saveOutfit(payload) {
  if (!isRealApi("SAVED_OUTFITS_API")) {
    await new Promise((resolve) => setTimeout(resolve, 400));
    const newOutfit = {
      id: Date.now(),
      name: payload.name,
      notes: payload.notes || "",
      run_id: payload.runId || null,
      created_at: new Date().toISOString(),
      items: payload.items || [],
    };
    mockSavedOutfits.unshift(newOutfit);
    return { ...newOutfit, isMock: true };
  }

  // GỌI API THẬT
  const body = {
    name: payload.name,
    notes: payload.notes || null,
    run_id: payload.runId ? Number(payload.runId) : null,
    items: (payload.items || []).map((item) => {
      const isExternal = Boolean(item.externalProductId || item.externalProductCode) ||
        (item.source && item.source.toLowerCase() !== "sql_server" && !item.source.toLowerCase().includes("cửa hàng"));
      const pId = item.productId || item.product_id;
      const extId = item.externalProductId || item.external_product_id;

      return {
        product_id: (!isExternal && pId && !isNaN(pId)) ? parseInt(pId, 10) : null,
        external_product_id: (isExternal && extId && !isNaN(extId)) ? parseInt(extId, 10) : null,
        external_product_code: item.externalProductCode || item.external_product_code || null,
        source: item.catalogSource === "csv" ? "csv" : isExternal ? "external" : "sql_server",
        marketplace: item.marketplace || null,
        name: item.name,
        price: item.price ? Number(item.price) : null,
        image_url: normalizeAppAssetUrl(item.imageUrl || item.image || item.image_url || null),
        product_url: item.shopUrl || item.productUrl || item.product_url || null,
        category: item.category || null,
      };
    }),
  };

  const response = await apiClient.post("/saved-outfits", body);
  return { ...normalizeSavedOutfit(response.data), isMock: false };
}

/**
 * Đổi tên hoặc ghi chú outfit đã lưu.
 * @param {number} id 
 * @param {object} payload 
 * @param {string} payload.name 
 * @param {string} [payload.notes] 
 */
export async function updateSavedOutfit(id, payload) {
  if (!isRealApi("SAVED_OUTFITS_API")) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    const item = mockSavedOutfits.find((o) => o.id === Number(id));
    if (item) {
      if (payload.name) item.name = payload.name;
      if (payload.notes !== undefined) item.notes = payload.notes;
    }
    return { ...item, isMock: true };
  }

  const response = await apiClient.patch(`/saved-outfits/${id}`, {
    name: payload.name,
    notes: payload.notes,
  });
  return { ...normalizeSavedOutfit(response.data), isMock: false };
}

/**
 * Xóa bộ outfit đã lưu.
 * @param {number} id 
 */
export async function deleteSavedOutfit(id) {
  if (!isRealApi("SAVED_OUTFITS_API")) {
    await new Promise((resolve) => setTimeout(resolve, 300));
    mockSavedOutfits = mockSavedOutfits.filter((o) => o.id !== Number(id));
    return { success: true, isMock: true };
  }

  await apiClient.delete(`/saved-outfits/${id}`);
  return { success: true, isMock: false };
}

