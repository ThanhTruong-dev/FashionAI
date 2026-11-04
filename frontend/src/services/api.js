import axios from 'axios';

// Đọc URL API từ file .env
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:5005/api/v1';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: Number(import.meta.env.VITE_API_TIMEOUT) || 60000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Tự động gắn Token JWT hoặc Dev Headers vào Header nếu người dùng đã đăng nhập
apiClient.interceptors.request.use(
  (config) => {
    // 1. Bearer Token thật nếu có
    const token = localStorage.getItem('accessToken');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }

    // 2. Thiết lập Header định danh người dùng trong môi trường Development (Backend C#)
    try {
      const demoSession = localStorage.getItem('fashionai_demo_session');
      if (demoSession) {
        const session = JSON.parse(demoSession);
        if (session.id) {
          // Trích xuất số nếu id dạng "user-001" -> 1
          const match = String(session.id).match(/\d+/);
          const numericId = match ? parseInt(match[0], 10) : 1002;
          // Ánh xạ người dùng demo 1 sang tài khoản test tồn tại trong DB (1002)
          config.headers['X-User-Id'] = String(numericId === 1 ? 1002 : numericId);
        }
        if (session.role) {
          config.headers['X-User-Role'] = String(session.role);
        }
      } else {
        // Fallback mặc định cho phiên khách vãng lai/demo tới user 1002 (Admin/Active)
        if (!config.headers['X-User-Id']) {
          config.headers['X-User-Id'] = '1002';
        }
      }
    } catch {
      if (!config.headers['X-User-Id']) {
        config.headers['X-User-Id'] = '1002';
      }
    }

    return config;
  },
  (error) => Promise.reject(error)
);

// Backend v1 returns ApiResponse<T>. Keep feature services focused on their
// business payload while preserving the envelope on non-2xx Axios errors.
apiClient.interceptors.response.use((response) => {
  const envelope = response.data;
  if (envelope && typeof envelope === 'object' && typeof envelope.success === 'boolean' && 'data' in envelope) {
    response.data = envelope.data;
    response.apiMessage = envelope.message;
  }
  return response;
});

export default apiClient;
