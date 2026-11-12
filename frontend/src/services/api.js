import axios from "axios";
import { readSession, clearSession } from "./sessionStore";
import { errorMessage } from "./apiErrors";
const apiClient = axios.create({ baseURL: import.meta.env.VITE_API_BASE_URL || "http://localhost:5000/api/v1", timeout: Number(import.meta.env.VITE_API_TIMEOUT) || 60000 });
apiClient.interceptors.request.use((config) => {
  const token = readSession()?.accessToken;
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});
apiClient.interceptors.response.use((response) => {
  const envelope = response.data;
  if (envelope && typeof envelope.success === "boolean" && "data" in envelope) {
    if (!envelope.success) return Promise.reject(Object.assign(new Error(envelope.message), { response }));
    response.data = envelope.data;
    response.apiMessage = envelope.message;
  }
  return response;
}, (error) => {
  error.message = errorMessage(error);
  if (error.response?.status === 401 && !error.config?.url?.startsWith("/auth/")) {
    clearSession();
    window.dispatchEvent(new Event("fashionai-session-expired"));
  }
  return Promise.reject(error);
});
export default apiClient;
