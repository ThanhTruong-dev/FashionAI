export const MAX_POST_IMAGES = 6;
export const MAX_IMAGE_FILE_BYTES = 10 * 1024 * 1024;
export const MAX_STORED_IMAGE_BYTES = 260 * 1024;

export async function compressPostImage(file, maxBytes = MAX_STORED_IMAGE_BYTES) {
  const bitmap = await createImageBitmap(file);
  try {
    if (bitmap.width * bitmap.height > 50_000_000) {
      throw new Error("Ảnh có độ phân giải quá lớn. Hãy chọn ảnh nhỏ hơn.");
    }

    let scale = Math.min(1, 1440 / Math.max(bitmap.width, bitmap.height));
    for (let attempt = 0; attempt < 4; attempt += 1) {
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(1, Math.round(bitmap.width * scale));
      canvas.height = Math.max(1, Math.round(bitmap.height * scale));
      const context = canvas.getContext("2d");
      if (!context) throw new Error("Trình duyệt không thể xử lý ảnh này.");
      context.fillStyle = "#ffffff";
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);

      for (const quality of [0.84, 0.74, 0.64, 0.54]) {
        const blob = await new Promise((resolve, reject) => {
          canvas.toBlob(
            (result) =>
              result
                ? resolve(result)
                : reject(new Error("Không thể tối ưu ảnh đã chọn.")),
            "image/jpeg",
            quality,
          );
        });
        if (blob.size <= maxBytes) {
          return await new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.onload = () => resolve(String(reader.result || ""));
            reader.onerror = () =>
              reject(new Error("Không thể đọc ảnh đã chọn."));
            reader.readAsDataURL(blob);
          });
        }
      }
      scale *= 0.76;
    }
    throw new Error(
      "Ảnh vẫn quá lớn sau khi tối ưu. Hãy chọn ảnh có độ phân giải thấp hơn.",
    );
  } finally {
    bitmap.close();
  }
}
