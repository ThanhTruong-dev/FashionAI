import api from './api';

export function apiError(error) {
  if (error.response?.status === 401) {
    sessionStorage.removeItem('catalogAccessToken');
    return 'Phiên API đã hết hạn. Vui lòng đăng nhập lại ngay trên trang này để lưu thay đổi.';
  }
  if (error.response?.status >= 500) {
    return 'Backend ?ang ch?y nh?ng g?p l?i khi x? l? d? li?u. Vui l?ng ki?m tra log backend v? k?t n?i database.';
  }
  if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
    return 'Backend ph?n h?i qu? l?u. Vui l?ng ki?m tra k?t n?i database v? log backend.';
  }
  if (error.response) {
    return error.response.data?.message || `Y?u c?u th?t b?i (HTTP ${error.response.status}).`;
  }
  return 'Kh?ng nh?n ???c ph?n h?i t? backend. Vui l?ng ki?m tra API ?ang ch?y v? ??a ch? API.';
}
export async function listProducts(signal) {
  return (await api.get('/products', { signal })).data.data;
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
  return response.data.data;
}
export async function deleteProduct(id) { await api.delete(`/products/${id}`); }
