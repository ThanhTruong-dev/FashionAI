import api from './api';
import { normalizeAppAssetUrl } from './communityService';

function normalizeProduct(item) {
  if (!item || typeof item !== 'object') return item;
  const rawImageUrl = item.imageUrl;
  const imageUrl = rawImageUrl && !String(rawImageUrl).startsWith('data:')
    ? (normalizeAppAssetUrl(rawImageUrl) || rawImageUrl)
    : rawImageUrl;
  return { ...item, imageUrl };
}

export function apiError(error) {
  if (error.response?.status === 401) {
    return 'Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại để lưu thay đổi.';
  }
  if (error.response?.status === 403) {
    return 'Tài khoản hiện tại không có quyền thực hiện thao tác này.';
  }
  if (error.response?.status >= 500) {
    return 'Máy chủ gặp lỗi khi xử lý dữ liệu. Vui lòng kiểm tra log backend và cấu hình database.';
  }
  if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
    return 'Máy chủ phản hồi quá lâu. Vui lòng kiểm tra kết nối database và log backend.';
  }
  if (error.response) {
    return error.response.data?.message || `Yêu cầu thất bại (HTTP ${error.response.status}).`;
  }
  return 'Không nhận được phản hồi từ backend. Vui lòng kiểm tra API đang chạy và địa chỉ API.';
}
export async function listProducts(signal) {
  const data = (await api.get('/products/mine', { signal })).data;
  return Array.isArray(data) ? data.map(normalizeProduct) : data;
}
export async function listCategories(signal) {
  const items = [];
  let page = 1, result;
  do {
    result = (await api.get('/categories', { params: { page, pageSize: 100, fashion: true }, signal })).data;
    result = result.data ?? result;
    items.push(...result.items);
    page += 1;
  } while (items.length < result.total);
  return items;
}
export async function saveProduct(product) {
  const { id, ...request } = product;
  const response = id ? await api.put(`/products/${id}`, request) : await api.post('/products', request);
  return normalizeProduct(response.data);
}
export async function deleteProduct(id) { await api.delete(`/products/${id}`); }
