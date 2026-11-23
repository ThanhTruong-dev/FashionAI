import { useEffect, useId, useRef, useState } from "react";
import { ImagePlus, Scan, UploadCloud, X } from "lucide-react";
import Card from "../common/Card";
import Badge from "../common/Badge";
import Button from "../common/Button";

export default function ImageUploadBox({
  image,
  onChange,
  isPrivate,
  onPrivacyChange,
  onValidationChange,
  disabled,
}) {
  const [preview, setPreview] = useState("");
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(false);
  const input = useRef(null);
  const validationVersion = useRef(0);
  const inputId = useId();
  const privacyId = useId();
  useEffect(() => {
    const url = image ? URL.createObjectURL(image) : "";
    // Synchronize the external object URL with the file and release it on cleanup.
    // oxlint-disable-next-line react/set-state-in-effect
    setPreview(url);
    return () => {
      if (url) URL.revokeObjectURL(url);
    };
  }, [image]);
  useEffect(
    () => () => {
      validationVersion.current += 1;
    },
    [],
  );

  async function validate(file) {
    if (!file || disabled) return;
    const version = ++validationVersion.current;
    onValidationChange(true);
    let message = "";
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type))
      message = "Chỉ chấp nhận ảnh JPG, PNG hoặc WEBP.";
    else if (file.size > 10 * 1024 * 1024)
      message = "Ảnh không được vượt quá 10MB.";
    else {
      try {
        const bitmap = await createImageBitmap(file);
        bitmap.close();
      } catch {
        message = "Không đọc được ảnh. Vui lòng chọn một ảnh khác.";
      }
    }
    if (version !== validationVersion.current) return;
    setError(message);
    onValidationChange(Boolean(message));
    if (!message) onChange(file);
    if (input.current) input.current.value = "";
  }
  function remove() {
    validationVersion.current += 1;
    setPreview("");
    onChange(null);
    setError("");
    onValidationChange(false);
    if (input.current) input.current.value = "";
  }
  return (
    <Card>
      <div className="mb-4 flex items-center justify-between gap-3">
        <h2 className="text-base font-semibold">01. Thêm ảnh tham khảo</h2>
        <Badge>Tùy chọn</Badge>
      </div>
      <div
        className={`flex min-h-64 flex-col items-center justify-center rounded-lg border border-dashed bg-primary-soft p-6 ${dragging ? "border-primary ring-2 ring-primary-soft" : "border-line"}`}
        onDragOver={(event) => {
          event.preventDefault();
          if (!disabled) setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(event) => {
          event.preventDefault();
          setDragging(false);
          validate(event.dataTransfer.files?.[0]);
        }}
      >
        {image && preview ? (
          <>
            <img
              src={preview}
              alt="Ảnh tham khảo của bạn"
              className="mb-4 max-h-64 max-w-full rounded-md object-contain"
            />
            <p className="mb-3 max-w-full truncate text-xs text-muted">
              {image?.name || "Ảnh tham khảo"}
            </p>
            <Button
              variant="outline"
              size="sm"
              icon={<X size={14} aria-hidden="true" />}
              onClick={remove}
              disabled={disabled}
            >
              Xóa ảnh
            </Button>
          </>
        ) : (
          <>
            <UploadCloud
              className="mb-4 text-primary"
              size={28}
              strokeWidth={1.3}
              aria-hidden="true"
            />
            <p className="mb-2 text-sm font-medium">
              Kéo thả ảnh trang phục vào đây
            </p>
            <p className="mb-4 text-xs text-muted">
              JPG, PNG hoặc WEBP · Tối đa 10 MB
            </p>
            <Button
              variant="outline"
              size="sm"
              icon={<ImagePlus size={14} aria-hidden="true" />}
              onClick={() => input.current?.click()}
              disabled={disabled}
            >
              + Chọn ảnh từ máy tính
            </Button>
          </>
        )}
        <input
          ref={input}
          id={inputId}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          className="sr-only"
          tabIndex={-1}
          aria-label="Chọn ảnh tham khảo"
          disabled={disabled}
          onChange={(event) => validate(event.target.files?.[0])}
        />
      </div>
      {error && (
        <p className="mt-3 text-xs text-danger" role="alert">
          {error}{" "}
          <button
            type="button"
            className="underline focus-visible:outline-2 focus-visible:outline-primary"
            onClick={remove}
            disabled={disabled}
          >
            Bỏ chọn ảnh
          </button>
        </p>
      )}
      <p className="mt-4 text-xs text-muted" role="status">
        {image
          ? "Đã chọn ảnh tham khảo. Ảnh chỉ được xử lý khi bạn tạo đề xuất."
          : "Chưa có ảnh được tải lên. Bạn vẫn có thể tạo đề xuất bằng tiêu chí bên cạnh."}
      </p>
      <div className="mt-4 flex items-start gap-3 text-xs text-muted">
        <Scan size={17} className="shrink-0 text-ink" aria-hidden="true" />
        <p>
          Chụp toàn thân, ánh sáng tự nhiên, không che trang phục. Tránh ảnh
          nhiều người hoặc ảnh chứa dữ liệu nhạy cảm.
        </p>
      </div>
      <div className="mt-5 border-t border-divider pt-4">
        <label
          htmlFor={privacyId}
          className="flex cursor-pointer items-start gap-2 text-xs"
        >
          <input
            id={privacyId}
            type="checkbox"
            checked={isPrivate}
            onChange={(event) => onPrivacyChange(event.target.checked)}
            disabled={disabled}
            className="mt-0.5 size-3.5 accent-primary focus-visible:outline-2 focus-visible:outline-primary"
          />
          Không công khai ảnh này lên cộng đồng
        </label>
        <p className="mt-3 text-xs text-muted">
          Ảnh chỉ phục vụ gợi ý trang phục. Bạn có thể xóa ảnh sau khi nhận kết
          quả.
        </p>
      </div>
    </Card>
  );
}
