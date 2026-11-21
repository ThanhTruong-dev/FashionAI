import apiClient from "./api";
import { tryOnError } from "./tryOnErrors";

/** Kiểm tra dịch vụ mặc thử qua API FashionAI. */
export async function getTryOn3DStatus({ signal } = {}) {
  try {
    const { data } = await apiClient.get("/recommendations/try-on-3d/status", { signal });
    return data;
  } catch (error) {
    if (signal?.aborted) throw error;
    throw tryOnError(error, "3D");
  }
}

/** Tạo bản đồ chất liệu mặc thử 3D qua Backend .NET -> FastAPI. */
export async function generateTryOn3D({
  garmentImage = null,
  garmentImageUrl = null,
  category = "auto",
  garmentName = "",
  bodyShape = "hourglass",
  signal,
}) {
  if (!(garmentImage instanceof Blob) && !garmentImageUrl) {
    throw new Error(
      "Sản phẩm này chưa có ảnh. Vui lòng tải ảnh trang phục lên để mặc thử 3D.",
    );
  }

  const netForm = new FormData();
  if (garmentImage instanceof Blob) {
    netForm.append("garmentImage", garmentImage, garmentImage.name || "garment.jpg");
  } else if (garmentImageUrl) {
    netForm.append("garmentImageUrl", garmentImageUrl);
  }
  netForm.append("category", category || "auto");
  if (garmentName) netForm.append("garmentName", garmentName);
  if (bodyShape) netForm.append("bodyShape", bodyShape);

  try {
    const { data } = await apiClient.post("/recommendations/try-on-3d", netForm, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 90000,
      signal,
    });
    return data;
  } catch (error) {
    if (signal?.aborted) throw error;
    throw tryOnError(error, "3D");
  }
}
