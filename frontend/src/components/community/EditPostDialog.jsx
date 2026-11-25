import { useRef, useState } from "react";
import { AlertCircle, ImagePlus, X } from "lucide-react";
import Button from "../common/Button";
import { emptyImage } from "../../services/communityService";
import {
  MAX_IMAGE_FILE_BYTES,
  MAX_POST_IMAGES,
  compressPostImage,
} from "../../utils/compressImage";

export default function EditPostDialog({ post, currentImage, onClose, onSaved }) {
  const fileRef = useRef(null);
  const [caption, setCaption] = useState(post.caption || post.title || "");
  const [photos, setPhotos] = useState(() => {
    const existing = (post.images || []).filter((img) => img?.dataUrl && img.dataUrl !== emptyImage);
    if (existing.length > 0) {
      return existing.map((img, idx) => ({ id: img.id || `existing-${idx}`, dataUrl: img.dataUrl }));
    }
    return currentImage && currentImage !== emptyImage
      ? [{ id: "cover-0", dataUrl: currentImage }]
      : [];
  });
  const [photosDirty, setPhotosDirty] = useState(false);
  const [processingPhotos, setProcessingPhotos] = useState(false);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  async function handleSelectImages(event) {
    let files = Array.from(event.target.files || []);
    event.target.value = "";
    if (!files.length) return;
    const allowed = ["image/jpeg", "image/png", "image/webp"];
    const invalid = files.find((file) => !allowed.includes(file.type) || file.size > MAX_IMAGE_FILE_BYTES);
    if (invalid) {
      setError(!allowed.includes(invalid.type) ? "Chỉ hỗ trợ ảnh JPG, PNG hoặc WebP." : "Mỗi ảnh tối đa 10 MB.");
      return;
    }
    const remaining = MAX_POST_IMAGES - photos.length;
    if (remaining <= 0) {
      setError(`Mỗi bài đăng tối đa ${MAX_POST_IMAGES} ảnh.`);
      return;
    }
    if (files.length > remaining) files = files.slice(0, remaining);

    setProcessingPhotos(true);
    setError("");
    try {
      const added = await Promise.all(
        files.map(async (file) => ({
          id: `new-${crypto.randomUUID()}`,
          dataUrl: await compressPostImage(file),
        })),
      );
      setPhotos((current) => [...current, ...added]);
      setPhotosDirty(true);
    } catch (err) {
      setError(err?.message || "Không xử lý được ảnh đã chọn.");
    } finally {
      setProcessingPhotos(false);
    }
  }

  function removePhotoAt(index) {
    if (photos.length <= 1) {
      setError("Bài đăng cần giữ lại ít nhất 1 ảnh.");
      return;
    }
    setPhotos((current) => current.filter((_, idx) => idx !== index));
    setPhotosDirty(true);
    setError("");
  }

  function makeCoverAt(index) {
    if (index === 0) return;
    setPhotos((current) => {
      const next = [...current];
      const [picked] = next.splice(index, 1);
      return [picked, ...next];
    });
    setPhotosDirty(true);
  }

  async function submitEdit(event) {
    event.preventDefault();
    const trimmed = caption.trim();
    if (!trimmed) {
      setError("Nội dung bài đăng không được để trống.");
      return;
    }
    if (photosDirty && photos.length === 0) {
      setError("Bài đăng cần ít nhất 1 ảnh.");
      return;
    }
    setSaving(true);
    setError("");
    try {
      await onSaved({
        caption: trimmed,
        ...(photosDirty ? { imageUrls: photos.map((p) => p.dataUrl) } : {}),
      });
      onClose();
    } catch (err) {
      setError(err?.response?.data?.message || err?.message || "Không thể cập nhật bài đăng.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !saving) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="edit-post-dialog-title"
        className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-xl bg-white p-5 shadow-2xl"
      >
        <div className="flex items-start justify-between gap-3 border-b border-line pb-3">
          <div>
            <h2 id="edit-post-dialog-title" className="font-serif text-xl font-bold text-ink">
              Chỉnh sửa bài đăng
            </h2>
            <p className="mt-1 text-xs text-muted">
              Cập nhật nội dung mô tả và quản lý danh sách ảnh (tối đa {MAX_POST_IMAGES} ảnh).
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={saving}
            aria-label="Đóng chỉnh sửa bài đăng"
            className="grid size-8 shrink-0 place-items-center rounded-full border border-line text-muted hover:text-ink"
          >
            <X size={16} />
          </button>
        </div>

        <form onSubmit={submitEdit} className="mt-4 space-y-4">
          <div>
            <label htmlFor="edit-post-caption" className="mb-1.5 block text-xs font-semibold text-ink">
              Nội dung bài đăng
            </label>
            <textarea
              id="edit-post-caption"
              value={caption}
              onChange={(event) => setCaption(event.target.value)}
              maxLength={2000}
              rows={4}
              className="w-full rounded-lg border border-line px-3 py-2.5 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
              placeholder="Chia sẻ câu chuyện phối đồ của bạn…"
            />
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <span className="text-xs font-semibold text-ink">
                Ảnh bài đăng ({photos.length}/{MAX_POST_IMAGES})
              </span>
              {photos.length < MAX_POST_IMAGES && (
                <button
                  type="button"
                  onClick={() => fileRef.current?.click()}
                  disabled={saving || processingPhotos}
                  className="inline-flex items-center gap-1 text-xs font-semibold text-primary hover:underline disabled:opacity-50"
                >
                  <ImagePlus size={14} aria-hidden="true" />
                  {processingPhotos ? "Đang tối ưu ảnh…" : `Thêm ảnh (còn ${MAX_POST_IMAGES - photos.length})`}
                </button>
              )}
            </div>
            <input
              ref={fileRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              multiple
              onChange={handleSelectImages}
              className="sr-only"
            />
            <div className="grid grid-cols-3 gap-2.5">
              {photos.map((photo, index) => (
                <div
                  key={photo.id}
                  className={`relative overflow-hidden rounded-lg border bg-[#f6f3ee] ${index === 0 ? "border-primary ring-1 ring-primary" : "border-line"}`}
                >
                  <img
                    src={photo.dataUrl}
                    alt={`Ảnh ${index + 1}`}
                    className="aspect-[4/5] w-full object-contain"
                    onError={(e) => { e.currentTarget.src = emptyImage; }}
                  />
                  {index === 0 ? (
                    <span className="absolute top-1.5 left-1.5 rounded bg-primary px-1.5 py-0.5 text-[9px] font-semibold text-white">
                      Ảnh bìa
                    </span>
                  ) : (
                    <button
                      type="button"
                      onClick={() => makeCoverAt(index)}
                      className="absolute top-1.5 left-1.5 rounded bg-white/95 px-1.5 py-0.5 text-[9px] font-semibold text-ink shadow hover:text-primary"
                    >
                      Đặt bìa
                    </button>
                  )}
                  {photos.length > 1 && (
                    <button
                      type="button"
                      onClick={() => removePhotoAt(index)}
                      aria-label={`Xóa ảnh ${index + 1}`}
                      className="absolute top-1.5 right-1.5 grid size-6 place-items-center rounded-full bg-white/95 text-ink shadow hover:text-danger"
                    >
                      <X size={12} />
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>

          {error && (
            <p role="alert" className="flex items-start gap-2 text-xs text-danger">
              <AlertCircle size={15} className="mt-0.5 shrink-0" />
              {error}
            </p>
          )}

          <div className="flex justify-end gap-2 border-t border-line pt-4">
            <Button type="button" variant="outline" onClick={onClose} disabled={saving}>
              Hủy
            </Button>
            <Button type="submit" loading={saving || processingPhotos}>
              Lưu thay đổi
            </Button>
          </div>
        </form>
      </section>
    </div>
  );
}
