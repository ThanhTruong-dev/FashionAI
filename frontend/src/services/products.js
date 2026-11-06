import api from './api';

export function apiError(error) {
  if (error.response?.status === 401) {
    sessionStorage.removeItem('catalogAccessToken');
    return 'Phiên API đã hết hạn. Vui lòng đăng nhập lại ngay trên trang này để lưu thay đổi.';
  }
  return error.response?.data?.message || 'Không thể kết nối backend. Vui lòng kiểm tra API đang chạy.';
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
