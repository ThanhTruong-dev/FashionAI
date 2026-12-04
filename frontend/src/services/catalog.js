import axios from 'axios';
import api from './api';
const data = response => response.data;
export const discoverProducts = (params = {}, signal) => api.get('/catalog/products', { params, signal }).then(data);
export const suggestProducts = (params = {}, signal) => api.get('/catalog/suggestions', { params, signal }).then(data);
export const getStoreSettings = signal => api.get('/catalog/settings', { signal }).then(data);
export const saveStoreSettings = request => api.put('/catalog/settings', request).then(data);
export const getLooks = signal => api.get('/catalog/looks', { signal }).then(data);
export const saveLook = (request, id) => (id ? api.put(`/catalog/looks/${id}`, request) : api.post('/catalog/looks', request)).then(data);
export const deleteLook = id => api.delete(`/catalog/looks/${id}`);
export const getPublicShop = (ownerId, page, signal) => api.get(`/catalog/shops/${encodeURIComponent(ownerId)}`, { params: { page }, signal }).then(data);
export const getOwnCatalogShop = (page, signal) => api.get("/catalog/shops/mine", { params: { page }, signal }).then(data);
export const updateStock = (id, stock, expectedStock) => api.patch(`/products/${id}/stock`, { stock, expectedStock }).then(data);
export const saveCategory = (request, id) => (id ? api.put(`/categories/${id}`, { ...request, fashionCatalog: true }) : api.post('/categories', { ...request, fashionCatalog: true })).then(data);
export const deleteCategory = id => api.delete(`/categories/${id}`);

export function shopUrl(value) {
  try { const url = new URL(value); return ['http:', 'https:'].includes(url.protocol) ? url.href : null; }
  catch { return null; }
}

export async function imageColor(imageUrl) {
  const { data: blob } = await axios.get(imageUrl, { responseType: 'blob' });
  const bitmap = await createImageBitmap(blob);
  try {
    const canvas = document.createElement('canvas'); canvas.width = canvas.height = 32;
    const context = canvas.getContext('2d');
    if (!context) throw new Error('Trình duyệt không thể phân tích màu ảnh.');
    context.drawImage(bitmap, 0, 0, 32, 32);
    const pixels = context.getImageData(0, 0, 32, 32).data;
    const total = [0, 0, 0]; let count = 0;
    for (let i = 0; i < pixels.length; i += 4) {
      if (pixels[i + 3] < 128 || Math.min(pixels[i], pixels[i + 1], pixels[i + 2]) > 240) continue;
      total.forEach((_, channel) => { total[channel] += pixels[i + channel]; }); count++;
    }
    return '#' + total.map(value => Math.round(count ? value / count : 255).toString(16).padStart(2, '0')).join('');
  } finally { bitmap.close(); }
}
