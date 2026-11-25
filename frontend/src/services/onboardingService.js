import api from './api';

export const signInGoogle = (credential, acceptTerms) => api.post('/onboarding/google', { credential, acceptTerms }).then(response => response.data);
export const linkGoogle = credential => api.post('/auth/google/link', { credential }).then(response => response.data);
export const getMerchantContract = signal => api.get('/users/me/merchant-registration/contract', { signal }).then(response => response.data);
export const getMerchantEnrollment = signal => api.get('/users/me/merchant-registration', { signal }).then(response => response.data);
export const enrollMerchant = request => api.post('/users/me/merchant-registration', request).then(response => response.data);

export function getMerchantContractPdfUrl({ shopName = '', legalName = '', contactPhone = '', download = false } = {}) {
  const base = (api.defaults.baseURL || '/api/v1').replace(/\/$/, '');
  const params = new URLSearchParams();
  if (shopName.trim()) params.set('shopName', shopName.trim());
  if (legalName.trim()) params.set('legalName', legalName.trim());
  if (contactPhone.trim()) params.set('contactPhone', contactPhone.trim());
  if (download) params.set('download', 'true');
  const query = params.toString();
  return `${base}/users/me/merchant-registration/contract/pdf${query ? `?${query}` : ''}`;
}
