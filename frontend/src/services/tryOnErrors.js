const GENERIC_SERVER_MESSAGES = new Set([
  "The request is invalid.",
  "Authentication is required.",
  "You do not have permission to perform this action.",
  "The requested resource was not found.",
  "The requested media type is not supported.",
  "The request entity could not be processed.",
  "Too many requests. Please try again later.",
  "The request could not be completed.",
]);
function readableMessage(value) {
  if (typeof value === "string") {
    const text = value.trim();
    // Error identifiers belong in error.code, never in the visible message.
    return text && !GENERIC_SERVER_MESSAGES.has(text) && !/^[a-z][a-z0-9_]*$/.test(text) ? text : "";
  }
  if (value && typeof value === "object") {
    return readableMessage(value.message) || readableMessage(value.detail);
  }
  return "";
}

function errorEntries(errors) {
  if (Array.isArray(errors)) return errors.flatMap(errorEntries);
  if (!errors || typeof errors !== "object" || errors.message || errors.code) return errors ? [errors] : [];
  return Object.values(errors).flatMap(errorEntries);
}

/** Keep the authenticated API's error, including codes carried in ApiResponse.errors. */
export function tryOnError(error, dimension) {
  if (error?.code === "ERR_CANCELED") return error;

  const body = error?.response?.data;
  const status = error?.response?.status;
  const entries = errorEntries(body?.errors);
  const apiCode = body?.detail?.code || body?.code || body?.title || entries
    .map((entry) => typeof entry === "object" ? entry.code : entry)
    .find((entry) => typeof entry === "string" && /^[a-z][a-z0-9_]*$/.test(entry));
  const serverMessage = readableMessage(body?.detail) || entries.map(readableMessage).find(Boolean) || readableMessage(body?.message);
  const timedOut = error?.code === "ECONNABORTED" || error?.code === "ETIMEDOUT" || status === 408 || status === 504;

  let message;
  if (status === 401) {
    message = "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại để mặc thử.";
  } else if (status === 403) {
    message = "Bạn chưa có quyền sử dụng tính năng mặc thử này.";
  } else if (serverMessage) {
    message = serverMessage;
  } else if (timedOut) {
    message = `Quá thời gian chờ tạo kết quả mặc thử ${dimension}. Yêu cầu có thể vẫn đang được xử lý; vui lòng chờ ít phút trước khi thử lại.`;
  } else if (["ERR_INVALID_URL", "ERR_BAD_OPTION", "ERR_BAD_OPTION_VALUE"].includes(error?.code)) {
    message = "Cấu hình kết nối máy chủ FashionAI chưa hợp lệ. Vui lòng kiểm tra địa chỉ API của ứng dụng.";
  } else if (!error?.response) {
    message = "Không kết nối được máy chủ FashionAI. Hãy kiểm tra kết nối mạng và bảo đảm dịch vụ đang chạy, rồi thử lại.";
  } else {
    message = ({
      400: "Dữ liệu mặc thử chưa hợp lệ. Hãy kiểm tra ảnh và thử lại.",
      404: `Máy chủ chưa cung cấp tính năng mặc thử ${dimension}. Vui lòng cập nhật hoặc kiểm tra cấu hình dịch vụ.`,
      413: "Ảnh tải lên quá lớn. Hãy chọn ảnh có dung lượng nhỏ hơn.",
      415: "Định dạng ảnh chưa được hỗ trợ. Hãy chọn ảnh JPEG, PNG hoặc WebP.",
      422: "Không thể xử lý ảnh đã chọn. Hãy chọn ảnh rõ nét và thử lại.",
      429: "Dịch vụ đang có quá nhiều yêu cầu. Vui lòng chờ ít phút rồi thử lại.",
      500: "Máy chủ gặp lỗi khi tạo kết quả mặc thử. Vui lòng thử lại sau.",
      502: "Máy chủ chưa kết nối được dịch vụ xử lý mặc thử. Vui lòng thử lại sau.",
      503: "Dịch vụ mặc thử chưa sẵn sàng. Vui lòng thử lại sau.",
    })[status] || `Không thể tạo kết quả mặc thử ${dimension}. Vui lòng thử lại.`;
  }

  return Object.assign(new Error(message, { cause: error }), {
    code: apiCode || error?.code || `TRY_ON_${dimension}_FAILED`,
    status,
    response: error?.response,
  });
}

