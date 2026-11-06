import axios from 'axios';

// Đọc URL API từ file .env
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:5000/api/v1';

const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: Number(import.meta.env.VITE_API_TIMEOUT) || 10000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Tự động gắn Token JWT vào Header nếu người dùng đã đăng nhập
apiClient.interceptors.request.use(
  (config) => {
    const token = sessionStorage.getItem('catalogAccessToken') || localStorage.getItem('accessToken');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

export default apiClient;
