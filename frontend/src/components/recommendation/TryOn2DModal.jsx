import { useEffect, useMemo, useRef, useState } from "react";
import { Download, ImagePlus, LoaderCircle, Sparkles, X } from "lucide-react";
import Button from "../common/Button";
import { generateTryOn2D } from "../../services/tryOnService";
import { normalizeAppAssetUrl } from "../../services/communityService";

const CATEGORY_OPTIONS = [
  { value: "auto", label: "Tự động nhận diện theo sản phẩm" },
  { value: "upper_body", label: "Áo / Thân trên" },
  { value: "lower_body", label: "Quần / Chân váy" },
  { value: "dresses", label: "Đầm / Váy liền thân" },
];

export default function TryOn2DModal({
  isOpen,
  onClose,
  outfit,
  initialPersonImage = null,
}) {
  const fileInputRef = useRef(null);
  const [personFile, setPersonFile] = useState(
    () => (initialPersonImage instanceof File || initialPersonImage instanceof Blob ? initialPersonImage : null),
  );
  const [category, setCategory] = useState("auto");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [resultData, setResultData] = useState(null);
  const [prevModalKey, setPrevModalKey] = useState("");

  const currentModalKey = isOpen ? `${outfit?.id ?? ""}` : "";
  if (isOpen && currentModalKey !== prevModalKey) {
    setPrevModalKey(currentModalKey);
    setError("");
    setResultData(null);
    setCategory("auto");
    setPersonFile(initialPersonImage instanceof File || initialPersonImage instanceof Blob ? initialPersonImage : null);
  } else if (!isOpen && prevModalKey !== "") {
    setPrevModalKey("");
  }

  const personPreviewUrl = useMemo(() => {
    if (!(personFile instanceof File || personFile instanceof Blob)) return "";
    return URL.createObjectURL(personFile);
  }, [personFile]);

  const garmentUrl =
    normalizeAppAssetUrl(
      outfit?.image ||
        outfit?.image_url ||
        outfit?.items?.[0]?.imageUrl ||
        outfit?.items?.[0]?.image_url ||
        null,
    ) || "";
  const garmentName = outfit?.title || outfit?.items?.[0]?.name || "Trang phục gợi ý";

  useEffect(() => {
    if (!personPreviewUrl) return undefined;
    return () => URL.revokeObjectURL(personPreviewUrl);
  }, [personPreviewUrl]);

  useEffect(() => {
    if (!isOpen) return undefined;
    const handleKeyDown = (event) => {
      if (event.key === "Escape" && !loading) onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, loading, onClose]);

  if (!isOpen || !outfit) return null;

  function handleSelectPersonFile(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      setError("Chỉ hỗ trợ ảnh JPG, PNG hoặc WebP.");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setError("Dung lượng ảnh tối đa là 10 MB.");
      return;
    }
    setError("");
    setResultData(null);
    setPersonFile(file);
  }

  async function handleRunTryOn() {
    if (!personFile) {
      setError("Vui lòng chọn ảnh dáng người của bạn để ghép trang phục.");
      return;
    }
    if (!garmentUrl) {
      setError("Sản phẩm này chưa có ảnh để ghép thử đồ 2D.");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const res = await generateTryOn2D({
        personImage: personFile,
        garmentImageUrl: garmentUrl,
        category,
        garmentName,
      });
      setResultData(res);
    } catch (err) {
      setError(err.message || "Không thể ghép ảnh mặc thử 2D.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/60 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="tryon-2d-title"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget && !loading) onClose();
      }}
    >
      <div className="flex max-h-[92vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl border border-line bg-white shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-line px-6 py-4">
          <div>
            <p className="text-[10px] font-semibold tracking-widest text-primary uppercase">
              Mặc thử ảo 2D AI
            </p>
            <h2 id="tryon-2d-title" className="font-serif text-xl font-bold text-ink">
              Mặc thử 2D: {garmentName}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={loading}
            aria-label="Đóng cửa sổ mặc thử 2D"
            className="grid size-9 place-items-center rounded-full border border-line text-muted transition hover:bg-neutral-soft hover:text-ink disabled:opacity-50"
          >
            <X size={17} />
          </button>
        </div>

        {/* Body */}
        <div className="overflow-y-auto p-6">
          <div className="grid gap-5 md:grid-cols-3">
            {/* 1. Ảnh dáng người dùng */}
            <div className="flex flex-col rounded-xl border border-line bg-cream/40 p-3.5">
              <div className="mb-2 flex items-center justify-between">
                <span className="text-xs font-semibold text-ink">01. Ảnh dáng của bạn</span>
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={loading}
                  className="text-[11px] font-semibold text-primary hover:underline"
                >
                  {personPreviewUrl ? "Đổi ảnh khác" : "+ Tải ảnh lên"}
                </button>
              </div>
              <input
                ref={fileInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="sr-only"
                onChange={handleSelectPersonFile}
              />
              {personPreviewUrl ? (
                <img
                  src={personPreviewUrl}
                  alt="Ảnh dáng của bạn"
                  className="aspect-3/4 w-full rounded-lg border border-line bg-white object-cover"
                />
              ) : (
                <button
                  type="button"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={loading}
                  className="flex aspect-3/4 w-full flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-primary/40 bg-primary-soft/30 p-4 text-center text-xs text-muted transition hover:bg-primary-soft/60"
                >
                  <ImagePlus size={26} className="text-primary" />
                  <span className="font-semibold text-ink">Chọn ảnh toàn thân của bạn</span>
                  <span className="text-[11px]">JPG, PNG, WebP · Tối đa 10 MB</span>
                </button>
              )}
            </div>

            {/* 2. Ảnh trang phục được chọn */}
            <div className="flex flex-col rounded-xl border border-line bg-cream/40 p-3.5">
              <div className="mb-2 flex items-center justify-between">
                <span className="text-xs font-semibold text-ink">02. Bộ đồ được chọn</span>
                <span className="rounded bg-primary-soft px-2 py-0.5 text-[10px] font-semibold text-primary">
                  Outfit gợi ý
                </span>
              </div>
              {garmentUrl ? (
                <img
                  src={garmentUrl}
                  alt={garmentName}
                  className="aspect-3/4 w-full rounded-lg border border-line bg-white object-cover"
                />
              ) : (
                <div className="grid aspect-3/4 w-full place-items-center rounded-lg border border-line bg-neutral-soft p-4 text-center text-xs text-muted">
                  Sản phẩm chưa có ảnh
                </div>
              )}
              <div className="mt-3">
                <label className="block text-[11px] font-semibold text-ink">
                  Vùng trang phục ghép
                  <select
                    value={category}
                    onChange={(e) => setCategory(e.target.value)}
                    disabled={loading}
                    className="mt-1 block w-full rounded-md border border-line bg-white px-2.5 py-1.5 text-xs font-normal text-ink"
                  >
                    {CATEGORY_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>
                        {opt.label}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
            </div>

            {/* 3. Kết quả AI ghép trang phục */}
            <div className="flex flex-col rounded-xl border border-primary/30 bg-primary-soft/20 p-3.5">
              <div className="mb-2 flex items-center justify-between">
                <span className="text-xs font-semibold text-primary">03. Kết quả mặc thử 2D</span>
                {resultData?.elapsed_ms && (
                  <span className="text-[10px] text-muted">
                    {(resultData.elapsed_ms / 1000).toFixed(1)}s
                  </span>
                )}
              </div>
              {resultData?.result_image_data_url ? (
                <img
                  src={resultData.result_image_data_url}
                  alt={`Kết quả mặc thử ${garmentName}`}
                  className="aspect-3/4 w-full rounded-lg border border-line bg-white object-cover"
                />
              ) : (
                <div className="flex aspect-3/4 w-full flex-col items-center justify-center gap-2.5 rounded-lg border border-dashed border-line bg-white/80 p-4 text-center text-xs text-muted">
                  {loading ? (
                    <>
                      <LoaderCircle size={28} className="animate-spin text-primary" />
                      <span className="font-semibold text-ink">Đang ghép trang phục lên ảnh của bạn…</span>
                    </>
                  ) : (
                    <>
                      <Sparkles size={24} className="text-primary" />
                      <span>Nhấn &ldquo;Ghép trang phục 2D&rdquo; để xem bạn mặc bộ đồ này</span>
                    </>
                  )}
                </div>
              )}
              {resultData?.result_image_data_url && (
                <a
                  href={resultData.result_image_data_url}
                  download={`fashionai-tryon-2d-${outfit.id || "result"}.jpg`}
                  className="mt-3 inline-flex items-center justify-center gap-1.5 rounded-md border border-primary bg-white px-3 py-1.5 text-xs font-semibold text-primary transition hover:bg-primary-soft"
                >
                  <Download size={14} /> Tải ảnh kết quả về máy
                </a>
              )}
            </div>
          </div>

          {error && (
            <div
              role="alert"
              className="mt-4 rounded-lg border border-danger/30 bg-danger/5 px-4 py-3 text-xs text-danger"
            >
              {error}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-cream/30 px-6 py-4">
          <p className="text-[11px] text-muted">
            Mặc thử trang phục trực tiếp trên ảnh toàn thân của bạn bằng FashionAI.
          </p>
          <div className="flex items-center gap-2.5">
            <Button variant="outline" size="sm" onClick={onClose} disabled={loading}>
              Đóng
            </Button>
            <Button
              size="sm"
              loading={loading}
              disabled={loading || !personFile || !garmentUrl}
              icon={<Sparkles size={15} />}
              onClick={handleRunTryOn}
            >
              {resultData ? "Ghép lại 2D" : "Ghép trang phục 2D"}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
