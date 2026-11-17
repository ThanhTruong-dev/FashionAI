import apiClient from "./api";
import { tryOnError } from "./tryOnErrors";

export const HF_TOKEN_STORAGE_KEY = "fashionai_hf_token";
export const TRY_ON_2D_CACHE_VERSION = "generative-v3";

const GENERATIVE_EXTRACTION_MODES = new Set([
  "diffusion_inpaint_auto",
  "yolov8_mask_diffusion_inpaint",
  "mmdit_maskless_vton",
  "ootdiffusion_dresscode",
  "fashn_api_v1_6",
  "fashn_local_v1_5",
]);

export function isGenerativeTryOn2DResult(data) {
  return Boolean(
    data &&
    GENERATIVE_EXTRACTION_MODES.has(data.garment_extraction_mode) &&
    data.is_local_fallback !== true &&
    typeof data.result_image_base64 === "string" &&
    data.result_image_base64.trim(),
  );
}

function requireGenerativeResult(data) {
  if (!isGenerativeTryOn2DResult(data)) {
    const error = new Error("Dịch vụ chưa trả về ảnh mặc thử từ mô hình tạo sinh. Hãy thử lại khi nhà cung cấp/GPU sẵn sàng; ảnh của bạn và trang phục vẫn được giữ để thử lại.");
    error.code = "TRY_ON_2D_GENERATIVE_REQUIRED";
    throw error;
  }
  return data;
}

export function getStoredHfToken() {
  try {
    return (localStorage.getItem(HF_TOKEN_STORAGE_KEY) || "").trim();
  } catch {
    return "";
  }
}

export function setStoredHfToken(token) {
  try {
    const clean = (token || "").trim();
    if (clean) {
      localStorage.setItem(HF_TOKEN_STORAGE_KEY, clean);
    } else {
      localStorage.removeItem(HF_TOKEN_STORAGE_KEY);
    }
  } catch {
    // Ignore storage errors in private mode
  }
}

/**
 * Kiểm tra trạng thái sẵn sàng của model Virtual Try-On pre-trained.
 */
export async function getTryOn2DStatus({ signal } = {}) {
  try {
    const { data } = await apiClient.get("/recommendations/try-on-2d/status", { signal });
    return data;
  } catch (error) {
    if (signal?.aborted) throw error;
    throw tryOnError(error, "2D");
  }
}

export function isLocalTryOn2DStatus(status) {
  return status?.validation_metrics?.local_runtime_configured === true;
}

function cancelledError() {
  return Object.assign(new Error("Đã hủy tác vụ mặc thử."), { code: "ERR_CANCELED", name: "CanceledError" });
}

function waitForNextPoll(signal) {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) { reject(cancelledError()); return; }
    const onAbort = () => {
      clearTimeout(timer);
      reject(cancelledError());
    };
    const timer = setTimeout(() => {
      signal?.removeEventListener("abort", onAbort);
      resolve();
    }, 1500);
    signal?.addEventListener("abort", onAbort, { once: true });
  });
}

function awaitWithAbort(promise, signal) {
  if (!signal) return promise;
  return new Promise((resolve, reject) => {
    const onAbort = () => reject(cancelledError());
    promise.then((value) => {
      signal.removeEventListener("abort", onAbort);
      resolve(value);
    }, (error) => {
      signal.removeEventListener("abort", onAbort);
      reject(error);
    });
    if (signal.aborted) onAbort();
    else signal.addEventListener("abort", onAbort, { once: true });
  });
}

async function generateLocalTryOn(formData, signal, onProgress) {
  if (signal?.aborted) throw cancelledError();
  let jobId;
  let finished = false;
  let cancellationSent = false;
  const cancelJob = () => {
    if (!jobId || finished || cancellationSent) return;
    cancellationSent = true;
    // The caller's signal is already aborted; cancellation needs its own request.
    void apiClient.delete(`/recommendations/try-on-2d/jobs/${jobId}`, { timeout: 10000 }).catch(() => {});
  };
  signal?.addEventListener("abort", cancelJob, { once: true });
  try {
    // Let the short submission finish even if the modal closes, so its job ID
    // remains available for cancellation instead of leaving an orphan CPU task.
    const submission = apiClient.post("/recommendations/try-on-2d/jobs", formData, {
      headers: { "Content-Type": "multipart/form-data" }, timeout: 30000,
    }).then(({ data: job }) => {
      if (!/^[a-f0-9]{32}$/.test(job?.job_id || "")) {
        throw Object.assign(new Error("Dịch vụ chưa trả về mã tác vụ mặc thử hợp lệ."), { code: "TRY_ON_2D_INVALID_JOB" });
      }
      jobId = job.job_id;
      if (signal?.aborted) cancelJob();
      return job;
    });
    let job = await awaitWithAbort(submission, signal);
    while (true) {
      if (signal?.aborted) { cancelJob(); throw cancelledError(); }
      onProgress?.(job);
      if (job.status === "succeeded") {
        finished = true;
        return requireGenerativeResult(job.result);
      }
      if (job.status === "failed" || job.status === "cancelled") {
        finished = true;
        throw Object.assign(new Error(job.message || "Không thể hoàn tất tác vụ mặc thử. Vui lòng thử lại."), {
          code: job.status === "cancelled" ? "ERR_CANCELED" : "TRY_ON_2D_JOB_FAILED",
        });
      }
      if (job.status !== "queued" && job.status !== "running") {
        throw Object.assign(new Error("Dịch vụ trả về trạng thái tác vụ không hợp lệ."), { code: "TRY_ON_2D_INVALID_JOB" });
      }
      await waitForNextPoll(signal);
      ({ data: job } = await apiClient.get(`/recommendations/try-on-2d/jobs/${jobId}`, { timeout: 30000, signal }));
    }
  } finally {
    signal?.removeEventListener("abort", cancelJob);
    // Stop abandoned CPU work after cancellation or a failed polling connection.
    if (!finished) cancelJob();
  }
}
/**
 * Gửi ảnh người dùng + ảnh sản phẩm gợi ý lên Backend .NET -> FastAPI.
 * Chỉ chấp nhận kết quả từ provider mặc thử tạo sinh đã được nhận diện.
 */
export async function generateTryOn2D({
  personImage,
  garmentImage = null,
  garmentImageUrl = null,
  category = "auto",
  garmentName = "",
  hfToken = "",
  signal,
  onProgress,
}) {
  if (!(personImage instanceof Blob)) {
    throw new Error("Vui lòng chọn ảnh toàn thân của bạn để mặc thử 2D.");
  }
  if (!(garmentImage instanceof Blob) && !garmentImageUrl) {
    throw new Error("Sản phẩm này chưa có ảnh. Vui lòng chọn ảnh trang phục để ghép thử.");
  }

  const formData = new FormData();
  const personName = personImage.name || "person.jpg";
  formData.append("personImage", personImage, personName);

  if (garmentImage instanceof Blob) {
    formData.append("garmentImage", garmentImage, garmentImage.name || "garment.jpg");
  } else if (garmentImageUrl) {
    formData.append("garmentImageUrl", garmentImageUrl);
  }

  formData.append("category", category || "auto");
  if (garmentName) {
    formData.append("garmentName", garmentName);
  }

  const resolvedToken = (hfToken || getStoredHfToken()).trim();
  try {
    const status = await getTryOn2DStatus({ signal });
    if (isLocalTryOn2DStatus(status)) {
      return await generateLocalTryOn(formData, signal, onProgress);
    }
    if (resolvedToken) formData.append("hfToken", resolvedToken);
    const { data } = await apiClient.post("/recommendations/try-on-2d", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 160000,
      signal,
    });
    return requireGenerativeResult(data);
  } catch (error) {
    if (signal?.aborted || error.code === "ERR_CANCELED" || error.code?.startsWith("TRY_ON_2D_")) throw error;
    throw tryOnError(error, "2D");
  }
}

