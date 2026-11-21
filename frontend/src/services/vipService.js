import apiClient from "./api";

export const getVipPlans = () => apiClient.get("/vip/plans").then((response) => response.data);
export const getMyAiQuota = () => apiClient.get("/vip/my-quota").then((response) => response.data);
export const createVipPayment = (payload, signal) => apiClient.post("/payments", payload, { signal }).then((response) => response.data);
export const getVipPayment = (id, signal) => apiClient.get(`/payments/${id}`, { signal }).then((response) => response.data);
export const confirmVipDemoPayment = (payload) => apiClient.post("/vip/confirm-demo-payment", payload).then((response) => response.data);
