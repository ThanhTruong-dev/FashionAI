import { useEffect, useRef, useState } from "react";
import { ImagePlus, Star, Trash2 } from "lucide-react";

const MAX_IMAGES = 5;
const MAX_FILE_SIZE = 5 * 1024 * 1024;
const ACCEPTED_TYPES = ["image/jpeg", "image/png", "image/webp"];

export default function OutfitImageUploader({ images, onChange, error }) {
  const inputRef = useRef(null);
  const objectUrls = useRef(new Set());
  const [dragging, setDragging] = useState(false);
  const [uploadError, setUploadError] = useState("");

  useEffect(
    () => () =>
      objectUrls.current.forEach((url) => URL.revokeObjectURL(url)),
    [],
  );

  function addFiles(fileList) {
    const files = Array.from(fileList || []);
    if (!files.length) return;
    setUploadError("");
    const accepted = [];
    for (const file of files) {
      if (!ACCEPTED_TYPES.includes(file.type)) {
        setUploadError("Chỉ hỗ trợ ảnh JPG, PNG hoặc WEBP.");
        continue;
      }
      if (file.size > MAX_FILE_SIZE) {
        setUploadError("Mỗi ảnh cần có dung lượng tối đa 5 MB.");
        continue;
      }
      accepted.push(file);
    }

    const remaining = Math.max(0, MAX_IMAGES - images.length);
    const selected = accepted.slice(0, remaining);
    if (accepted.length > remaining)
      setUploadError(`Bạn chỉ có thể tải tối đa ${MAX_IMAGES} ảnh.`);
    if (selected.length) {
        const newImages = selected.map((file) => {
          const url = URL.createObjectURL(file);
          objectUrls.current.add(url);
          return {
            id: `${file.name}-${file.lastModified}-${crypto.randomUUID()}`,
            file,
            url,
          };
        });
        onChange((current) => [
          ...current,
          ...newImages,
        ]);
    }
  }

  function removeImage(imageId) {
    const image = images.find((item) => item.id === imageId);
    if (image) {
      URL.revokeObjectURL(image.url);
      objectUrls.current.delete(image.url);
    }
    onChange((current) => {
      const remaining = current.filter((item) => item.id !== imageId);
      if (current.find((item) => item.id === imageId)?.isCover && remaining[0])
        remaining[0] = { ...remaining[0], isCover: true };
      return remaining;
    });
  }

  function setCover(imageId) {
    onChange((current) =>
      current.map((image) => ({ ...image, isCover: image.id === imageId })),
    );
  }

  const cover = images.find((image) => image.isCover) || images[0];

  return (
    <section aria-labelledby="image-section-title">
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 id="image-section-title" className="text-sm font-semibold">
          Ảnh trang phục <span className="text-danger">*</span>
        </h2>
        <span className="text-xs text-muted">{images.length}/{MAX_IMAGES}</span>
      </div>
      <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(180px,0.9fr)]">
        <div className="relative overflow-hidden rounded-md border border-line bg-neutral-soft">
          {cover ? (
            <img
              src={cover.url}
              alt="Ảnh bìa outfit"
              className="aspect-[4/3] w-full object-cover"
            />
          ) : (
            <div className="grid aspect-[4/3] place-items-center px-4 text-center text-xs leading-5 text-muted">
              Ảnh bìa outfit sẽ hiển thị tại đây
            </div>
          )}
          {cover && (
            <span className="absolute bottom-2 left-2 rounded bg-white/90 px-2 py-1 text-[10px] font-medium text-ink">
              Ảnh bìa
            </span>
          )}
        </div>
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            addFiles(event.dataTransfer.files);
          }}
          disabled={images.length >= MAX_IMAGES}
          className={`flex min-h-36 flex-col items-center justify-center gap-2 rounded-md border border-dashed px-4 py-5 text-center transition focus-visible:outline-2 focus-visible:outline-primary disabled:cursor-not-allowed disabled:opacity-50 ${dragging ? "border-primary bg-primary-soft" : "border-line bg-cream hover:border-primary"}`}
        >
          <ImagePlus size={22} className="text-primary" aria-hidden="true" />
          <span className="text-xs font-semibold">
            Kéo ảnh vào đây hoặc chọn ảnh
          </span>
          <span className="text-[11px] leading-5 text-muted">
            JPG, PNG, WEBP · Tối đa 5 MB mỗi ảnh
          </span>
        </button>
      </div>
      <input
        ref={inputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        multiple
        className="sr-only"
        onChange={(event) => {
          addFiles(event.target.files);
          event.target.value = "";
        }}
        aria-label="Chọn ảnh outfit"
      />
      {images.length > 0 && (
        <ul className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-5">
          {images.map((image, index) => (
            <li
              key={image.id}
              className="group relative overflow-hidden rounded-md border border-line"
            >
              <img
                src={image.url}
                alt={`Ảnh outfit ${index + 1}`}
                className="aspect-square w-full object-cover"
              />
              <button
                type="button"
                onClick={() => setCover(image.id)}
                className={`absolute bottom-1 left-1 grid size-8 place-items-center rounded bg-white/90 focus-visible:outline-2 focus-visible:outline-primary ${cover?.id === image.id ? "text-primary" : "text-neutral"}`}
                aria-label={
                  cover?.id === image.id
                    ? "Ảnh bìa hiện tại"
                    : `Đặt ảnh ${index + 1} làm ảnh bìa`
                }
                aria-pressed={cover?.id === image.id}
              >
                <Star
                  size={15}
                  fill={cover?.id === image.id ? "currentColor" : "none"}
                  aria-hidden="true"
                />
              </button>
              <button
                type="button"
                onClick={() => removeImage(image.id)}
                className="absolute right-1 top-1 grid size-8 place-items-center rounded bg-white/90 text-danger focus-visible:outline-2 focus-visible:outline-primary"
                aria-label={`Xóa ảnh ${index + 1}`}
              >
                <Trash2 size={15} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
      {(error || uploadError) && (
        <p className="mt-2 text-xs text-danger" role="alert">
          {uploadError || error}
        </p>
      )}
    </section>
  );
}
