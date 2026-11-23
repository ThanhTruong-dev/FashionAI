import apiClient from "./api";

export async function getTryOn2DStatus() {
  const response = await apiClient.get("/recommendations/try-on-2d/status");
  return response.data;
}

export async function generateTryOn2D({
  personImage,
  garmentImage = null,
  garmentImageUrl = null,
  category = "auto",
  garmentName = "",
}) {
  if (!(personImage instanceof File || personImage instanceof Blob)) {
    throw new Error("Vui lòng chọn ảnh dáng người của bạn để mặc thử 2D.");
  }
  if (!(garmentImage instanceof File || garmentImage instanceof Blob) && !garmentImageUrl) {
    throw new Error("Sản phẩm này chưa có ảnh trang phục hợp lệ để mặc thử 2D.");
  }

  const formData = new FormData();
  formData.append(
    "personImage",
    personImage,
    personImage.name || "person.jpg",
  );
  if (garmentImage instanceof File || garmentImage instanceof Blob) {
    formData.append(
      "garmentImage",
      garmentImage,
      garmentImage.name || "garment.jpg",
    );
  } else if (garmentImageUrl) {
    formData.append("garmentImageUrl", garmentImageUrl);
  }
  formData.append("category", category || "auto");
  if (garmentName) {
    formData.append("garmentName", garmentName);
  }

  try {
    const response = await apiClient.post("/recommendations/try-on-2d", formData, {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 120000,
    });
    return response.data;
  } catch (err) {
    const msg =
      err.response?.data?.message ||
      err.response?.data?.detail?.message ||
      err.response?.data?.detail ||
      err.message ||
      "Không thể ghép ảnh mặc thử 2D.";
    throw new Error(msg);
  }
}
