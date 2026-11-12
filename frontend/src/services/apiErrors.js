export function errorMessage(error) {
  const body = error?.response?.data;
  if (typeof body?.message === "string") return body.message;
  if (typeof body?.detail === "string") return body.detail;
  if (typeof body?.detail?.message === "string") return body.detail.message;
  const status = error?.response?.status;
  return ({ 400: "Dữ liệu chưa hợp lệ.", 401: "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.", 403: "Bạn không có quyền thực hiện thao tác này.", 404: "Không tìm thấy dữ liệu.", 429: "Bạn thao tác quá nhanh. Vui lòng thử lại sau.", 500: "Máy chủ gặp lỗi. Vui lòng thử lại.", 503: "Dịch vụ tạm thời chưa sẵn sàng." })[status] || error?.message || "Không thể kết nối máy chủ.";
}
export function fieldErrors(error) {
  const errors = error?.response?.data?.errors;
  if (!errors || Array.isArray(errors)) return {};
  return Object.fromEntries(Object.entries(errors).map(([key, value]) => [key.charAt(0).toLowerCase() + key.slice(1), Array.isArray(value) ? value.join(" ") : String(value)]));
}
