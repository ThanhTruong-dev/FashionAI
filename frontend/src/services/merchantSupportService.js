import api from './api';

export const supportChanged = () => window.dispatchEvent(new Event('merchant-support-changed'));
export const listSupport = (page = 1, signal) => api.get('/merchant-support', { params: { page }, signal }).then(response => response.data);
export const getSupport = (id, beforeMessageId, signal) => api.get(`/merchant-support/${id}`, { params: { beforeMessageId }, signal }).then(response => response.data);
export const createSupport = request => api.post('/merchant-support', request).then(response => response.data);
export const replySupport = (id, content) => api.post(`/merchant-support/${id}/messages`, { content }).then(response => response.data);
export const readSupport = (id, lastReadMessageId, signal) => api.post(`/merchant-support/${id}/read`, { lastReadMessageId }, { signal }).then(response => response.data);
export const setSupportStatus = (id, status) => api.patch(`/merchant-support/${id}/status`, { status }).then(response => response.data);
export const supportNotifications = signal => api.get('/merchant-support/notifications', { signal }).then(response => response.data);
