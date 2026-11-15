const MAX_BYTES = 2 * 1024 * 1024;

// Decode and re-encode rather than trusting a downloaded file's extension/MIME.
// Browser-supported AVIF/JFIF files are converted to the formats accepted by the API.
export default async function readProductImage(file) {
  if (file.size > MAX_BYTES) throw new Error('Ảnh cần có dung lượng tối đa 2 MB.');
  let bitmap;
  try { bitmap = await createImageBitmap(file); }
  catch { throw new Error('Không đọc được ảnh. Hãy chọn tệp ảnh khác hoặc xuất ảnh thành PNG/JPEG.'); }
  try {
    const canvas = document.createElement('canvas');
    const scale = Math.min(1, 2048 / Math.max(bitmap.width, bitmap.height));
    canvas.width = Math.max(1, Math.round(bitmap.width * scale));
    canvas.height = Math.max(1, Math.round(bitmap.height * scale));
    const context = canvas.getContext('2d');
    if (!context) throw new Error('Trình duyệt không thể xử lý ảnh. Vui lòng thử trình duyệt khác.');
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    let blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
    if (!blob || blob.size > MAX_BYTES) blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/webp', 0.85));
    if (!blob || blob.size > MAX_BYTES) throw new Error('Ảnh sau xử lý vẫn lớn hơn 2 MB. Vui lòng chọn ảnh nhỏ hơn.');
    return await new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result));
      reader.onerror = () => reject(new Error('Không thể đọc ảnh. Vui lòng thử lại.'));
      reader.readAsDataURL(blob);
    });
  } finally { bitmap.close(); }
}
