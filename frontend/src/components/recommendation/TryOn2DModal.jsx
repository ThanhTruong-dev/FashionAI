import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Box,
  Check,
  Download,
  ExternalLink,
  ImagePlus,
  KeyRound,
  RefreshCw,
  Shirt,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import Badge from "../common/Badge";
import Button from "../common/Button";
import {
  generateTryOn2D,
  getStoredHfToken,
  getTryOn2DStatus,
  isLocalTryOn2DStatus,
  isGenerativeTryOn2DResult,
  setStoredHfToken,
  TRY_ON_2D_CACHE_VERSION,
} from "../../services/tryOnService";

const CATEGORY_OPTIONS = [
  { value: "auto", label: "Tự động theo sản phẩm" },
  { value: "upper", label: "Áo (Thân trên)" },
  { value: "lower", label: "Quần / Chân váy (Thân dưới)" },
  { value: "dress", label: "Đầm liền (Toàn thân)" },
];

const STAGE_LABELS = {
  starting: "Đang khởi động tác vụ",
  preflight: "Đang kiểm tra mô hình",
  loading_model: "Đang nạp mô hình mặc thử",
  generating: "Đang chuẩn bị ảnh",
  sampling: "Đang tạo ảnh mặc thử",
  complete: "Đang hoàn tất ảnh",
};

function elapsedLabel(seconds = 0) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0));
  const minutes = Math.floor(total / 60);
  return minutes ? `${minutes} phút ${total % 60} giây` : `${total} giây`;
}

const SLOT_LABELS = {
  upper: "Áo · Vùng thân trên",
  lower: "Quần/Chân váy · Vùng thân dưới",
  dress: "Đầm liền · Toàn thân",
};

// Bộ nhớ đệm trong phiên để mở lại cùng sản phẩm không tốn thêm hạn mức GPU
const tryOnSessionCache = new Map();
const blobIdentity = new WeakMap();
let nextBlobIdentity = 1;

function sourceKey(source) {
  if (!source) return "none";
  if (source instanceof Blob) {
    if (!blobIdentity.has(source)) blobIdentity.set(source, nextBlobIdentity++);
    const file = source;
    return `blob:${blobIdentity.get(source)}:${file.name || "image"}:${file.size}:${file.lastModified || 0}`;
  }
  return `url:${String(source)}`;
}

export default function TryOn2DModal({
  isOpen,
  onClose,
  outfit,
  initialPersonImage,
  onSwitchTo3D = null,
}) {
  const [personFile, setPersonFile] = useState(initialPersonImage || null);
  const [customGarmentFile, setCustomGarmentFile] = useState(null);
  const [category, setCategory] = useState("auto");
  const [loading, setLoading] = useState(false);
  const [serviceStatus, setServiceStatus] = useState(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [statusError, setStatusError] = useState("");
  const [progress, setProgress] = useState(null);
  const [error, setError] = useState("");
  const [tryOnResult, setTryOnResult] = useState(null);
  const [showWarpedOverlay, setShowWarpedOverlay] = useState(false);
  const [showOriginal, setShowOriginal] = useState(false);
  const [hfTokenInput, setHfTokenInput] = useState(() => getStoredHfToken());
  const [showTokenBox, setShowTokenBox] = useState(false);

  const personInputRef = useRef(null);
  const garmentInputRef = useRef(null);
  const requestControllerRef = useRef(null);
  const requestIdRef = useRef(0);

  const garmentSourceUrl = outfit?.image || outfit?.image_url || outfit?.items?.[0]?.imageUrl || outfit?.items?.[0]?.image_url || null;
  const cacheKey = (selectedPerson = personFile, selectedGarment = customGarmentFile, selectedCategory = category) =>
    `${TRY_ON_2D_CACHE_VERSION}:${outfit?.id || "outfit"}:${sourceKey(selectedPerson)}:${sourceKey(selectedGarment || garmentSourceUrl)}:${selectedCategory || "auto"}`;

  function invalidateRequest() {
    requestIdRef.current += 1;
    requestControllerRef.current?.abort();
    requestControllerRef.current = null;
  }

  useEffect(() => {
    invalidateRequest();
    setTryOnResult(null);
    setLoading(false);
    setProgress(null);
    setPersonFile(initialPersonImage || null);
  }, [initialPersonImage]);

  useEffect(() => {
    setProgress(null);
    if (!isOpen) {
      invalidateRequest();
      setError("");
      setCustomGarmentFile(null);
      setCategory("auto");
      setShowWarpedOverlay(false);
      setShowOriginal(false);
      setTryOnResult(null);
      setLoading(false);
    } else if (outfit?.id) {
      invalidateRequest();
      setTryOnResult(null);
      setError("");
      setCustomGarmentFile(null);
      setCategory("auto");
      setShowWarpedOverlay(false);
      setShowOriginal(false);
      setLoading(false);
    }
  }, [isOpen, outfit?.id]);

  useEffect(() => () => invalidateRequest(), []);

  useEffect(() => {
    if (!isOpen) return;
    const controller = new AbortController();
    setStatusLoading(true);
    setServiceStatus(null);
    setStatusError("");
    getTryOn2DStatus({ signal: controller.signal }).then((status) => {
      if (!controller.signal.aborted) setServiceStatus(status);
    }).catch((err) => {
      if (!controller.signal.aborted) setStatusError(err.message);
    }).finally(() => {
      if (!controller.signal.aborted) setStatusLoading(false);
    });
    return () => controller.abort();
  }, [isOpen]);

  const personPreviewUrl = useMemo(() => {
    if (!(personFile instanceof Blob)) return null;
    return URL.createObjectURL(personFile);
  }, [personFile]);

  const customGarmentPreviewUrl = useMemo(() => {
    if (!(customGarmentFile instanceof Blob)) return null;
    return URL.createObjectURL(customGarmentFile);
  }, [customGarmentFile]);

  useEffect(() => {
    return () => {
      if (personPreviewUrl) URL.revokeObjectURL(personPreviewUrl);
    };
  }, [personPreviewUrl]);

  useEffect(() => {
    return () => {
      if (customGarmentPreviewUrl) URL.revokeObjectURL(customGarmentPreviewUrl);
    };
  }, [customGarmentPreviewUrl]);

  const garmentDisplayUrl = customGarmentPreviewUrl || garmentSourceUrl;
  const garmentHintName = [outfit?.title, outfit?.category, outfit?.items?.[0]?.category]
    .filter(Boolean)
    .join(" ");

  async function runTryOn(
    selectedPerson = personFile,
    selectedGarment = customGarmentFile,
    selectedCategory = category,
    overrideToken = hfTokenInput,
  ) {
    if (!(selectedPerson instanceof Blob)) {
      setError("Bạn chưa tải ảnh người dùng. Hãy chọn ảnh chụp thẳng của bạn ở khung bên trái để mặc thử.");
      return;
    }
    if (!(selectedGarment instanceof Blob) && !garmentSourceUrl) {
      setError("Sản phẩm này chưa có ảnh trong catalog. Bạn có thể tải ảnh trang phục lên để thử.");
      return;
    }

    tryOnSessionCache.delete(cacheKey(selectedPerson, selectedGarment, selectedCategory));
    setLoading(true);
    setProgress(null);
    setTryOnResult(null);
    setError("");
    setShowWarpedOverlay(false);
    setShowOriginal(false);
    invalidateRequest();
    const requestId = requestIdRef.current;
    const controller = new AbortController();
    requestControllerRef.current = controller;
    try {
      const cleanToken = (overrideToken || "").trim();
      setStoredHfToken(cleanToken);
      const data = await generateTryOn2D({
        personImage: selectedPerson,
        garmentImage: selectedGarment,
        garmentImageUrl: selectedGarment ? null : garmentSourceUrl,
        category: selectedCategory,
        garmentName: garmentHintName,
        hfToken: cleanToken,
        signal: controller.signal,
        onProgress: (job) => {
          if (requestId === requestIdRef.current && !controller.signal.aborted) setProgress(job);
        },
      });
      if (requestId !== requestIdRef.current || controller.signal.aborted) return;
      setTryOnResult(data);
      if (outfit?.id) {
        tryOnSessionCache.set(cacheKey(selectedPerson, selectedGarment, selectedCategory), data);
        // Base64 results can be large; keep only the most recent previews.
        while (tryOnSessionCache.size > 12) tryOnSessionCache.delete(tryOnSessionCache.keys().next().value);
      }
    } catch (err) {
      if (controller.signal.aborted || requestId !== requestIdRef.current) return;
      const msg = err.message || "Không thể tạo ảnh mặc thử AI.";
      setError(msg);
      if (!isLocalTryOn2DStatus(serviceStatus) && (msg.includes("Hugging Face") || msg.includes("HF Token") || msg.includes("GPU"))) {
        setShowTokenBox(true);
      }
    } finally {
      if (requestId === requestIdRef.current) {
        requestControllerRef.current = null;
        setLoading(false);
      }
    }
  }

  // Changing inputs cancels old requests and may restore a local preview.
  // Uploading to an external provider always requires an explicit button click.
  useEffect(() => {
    invalidateRequest();
    setTryOnResult(null);
    setError("");
    setLoading(false);
    setShowWarpedOverlay(false);
    setShowOriginal(false);
    setProgress(null);
    if (!isOpen || !outfit || !(personFile instanceof Blob) || (!customGarmentFile && !garmentSourceUrl)) return;
    const cached = tryOnSessionCache.get(cacheKey());
    if (isGenerativeTryOn2DResult(cached)) {
      setTryOnResult(cached);
    } else {
      tryOnSessionCache.delete(cacheKey());
    }
    return () => invalidateRequest();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isOpen, outfit?.id, personFile, garmentSourceUrl, customGarmentFile, category]);

  if (!isOpen || !outfit) return null;

  function handlePersonFileChange(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    invalidateRequest();
    setPersonFile(file);
    setTryOnResult(null);
    setError("");
    e.target.value = "";
  }

  function handleGarmentFileChange(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    invalidateRequest();
    setCustomGarmentFile(file);
    setTryOnResult(null);
    setError("");
    e.target.value = "";
  }

  function handleCategoryChange(nextCategory) {
    invalidateRequest();
    setCategory(nextCategory);
    setTryOnResult(null);
    setShowWarpedOverlay(false);
    setError("");
  }

  function handleSaveTokenAndRun() {
    setStoredHfToken(hfTokenInput);
    setShowTokenBox(false);
    runTryOn(personFile, customGarmentFile, category, hfTokenInput);
  }

  function handleDownload() {
    if (!tryOnResult?.result_image_base64) return;
    const link = document.createElement("a");
    link.href = `data:image/png;base64,${tryOnResult.result_image_base64}`;
    link.download = `fashionai-tryon-2d-${outfit.rank || 1}.png`;
    link.click();
  }

  const outputSrc = tryOnResult
    ? showOriginal ? personPreviewUrl : `data:image/png;base64,${
        showWarpedOverlay && tryOnResult.warped_garment_base64 ? tryOnResult.warped_garment_base64 : tryOnResult.result_image_base64
      }`
    : null;

  const hasSavedToken = Boolean(hfTokenInput.trim());
  const localProcessing = isLocalTryOn2DStatus(serviceStatus) || Boolean(progress);
  const totalSteps = Math.max(0, Number(progress?.total_steps) || 0);
  const completedSteps = Math.max(0, Math.min(totalSteps, Number(progress?.completed_steps) || 0));

  function cancelTryOn() {
    invalidateRequest();
    setLoading(false);
    setProgress(null);
    setError("");
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-labelledby="tryon-2d-title"
    >
      <div className="max-h-[92vh] w-full max-w-5xl overflow-y-auto rounded-2xl border border-line bg-white p-5 shadow-xl sm:p-6">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-line pb-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="primary" className="bg-primary/10 text-primary">
                <Sparkles size={13} className="mr-1 inline" />
                Mặc thử 2D
              </Badge>
              {tryOnResult?.category_used && (
                <Badge className="border-emerald-200 bg-emerald-50 text-xs text-emerald-700">
                  {SLOT_LABELS[tryOnResult.category_used] || tryOnResult.category_used}
                </Badge>
              )}
              {tryOnResult && (
                <Badge className="border-sky-200 bg-sky-50 text-xs text-sky-700">
                  Ảnh mặc thử AI
                </Badge>
              )}
            </div>
            <h2 id="tryon-2d-title" className="mt-1.5 text-xl font-bold text-ink">
              Mặc thử: {outfit.title}
            </h2>
          </div>
          <div className="flex items-center gap-2">
            {onSwitchTo3D && (
              <Button
                variant="outline"
                size="sm"
                icon={<Box size={14} />}
                onClick={onSwitchTo3D}
                disabled={loading}
              >
                Chuyển sang 3D 360°
              </Button>
            )}
            <button
              type="button"
              onClick={() => { invalidateRequest(); onClose(); }}
              className="rounded-lg p-1.5 text-muted transition hover:bg-neutral-100 hover:text-ink"
              aria-label="Đóng cửa sổ mặc thử"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        <p id="tryon-upload-notice" className="mt-4 text-xs leading-relaxed text-muted">
          {statusLoading ? "Đang kiểm tra dịch vụ xử lý ảnh…" : localProcessing
            ? "Ảnh được xử lý bằng mô hình mặc thử trên máy này. Chạy trên CPU có thể mất nhiều phút; bạn có thể theo dõi tiến độ hoặc hủy tác vụ."
            : statusError || "Ảnh của bạn và ảnh trang phục được gửi tới dịch vụ thử đồ trên Hugging Face (FASHN, IDM-VTON hoặc OOTDiffusion) khi bạn bấm ‘Tạo ảnh mặc thử’."}
        </p>

        {/* Thanh điều khiển vùng trang phục & nút chạy lại */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl bg-neutral-50 p-3 border border-line">
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor="tryon-slot-select" className="text-xs font-semibold text-ink">
              Vùng trang phục:
            </label>
            <select
              id="tryon-slot-select"
              value={category}
              onChange={(e) => handleCategoryChange(e.target.value)}
              className="rounded-lg border border-line bg-white px-3 py-1.5 text-xs font-medium text-ink focus:border-primary focus:outline-none"
            >
              {CATEGORY_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>
            {!localProcessing && !statusLoading && <button
              type="button"
              onClick={() => setShowTokenBox((prev) => !prev)}
              className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition ${
                hasSavedToken
                  ? "border-emerald-300 bg-emerald-50 text-emerald-700"
                  : "border-line bg-white text-muted hover:text-ink"
              }`}
            >
              <KeyRound size={13} />
              {hasSavedToken ? "Kết nối đã lưu" : "Tùy chọn kết nối"}
            </button>}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              ref={personInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="hidden"
              onChange={handlePersonFileChange}
            />
            <input
              ref={garmentInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="hidden"
              onChange={handleGarmentFileChange}
            />
            <Button
              variant="outline"
              size="sm"
              icon={<ImagePlus size={14} />}
              onClick={() => personInputRef.current?.click()}
            >
              {personFile ? "Đổi ảnh của bạn" : "Tải ảnh của bạn"}
            </Button>
            <Button
              variant="outline"
              size="sm"
              icon={<Upload size={14} />}
              onClick={() => garmentInputRef.current?.click()}
            >
              Đổi ảnh trang phục
            </Button>
            <Button
              size="sm"
              icon={<RefreshCw size={14} />}
              loading={loading}
              disabled={statusLoading}
              aria-describedby="tryon-upload-notice"
              onClick={() => runTryOn(personFile, customGarmentFile, category, hfTokenInput)}
            >
              Tạo ảnh mặc thử
            </Button>
          </div>
        </div>

        {/* Ô nhập nhanh Hugging Face Access Token miễn phí ngay trên giao diện */}
        {showTokenBox && !localProcessing && !statusLoading && (
          <div className="mt-3 rounded-xl border border-indigo-200 bg-indigo-50/70 p-3.5 text-xs text-indigo-950">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold">
                Kết nối Hugging Face (tùy chọn)
              </p>
              <a
                href="https://huggingface.co/settings/tokens"
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 font-semibold text-primary underline"
              >
                Lấy mã hf_... tại đây <ExternalLink size={12} />
              </a>
            </div>
            <p className="mt-1 text-[11px] text-indigo-900/80">
              Token dùng để xác thực khi nhà cung cấp yêu cầu đăng nhập, không bảo đảm có GPU hoặc đủ hạn mức xử lý. Token được lưu trong trình duyệt này; để trống rồi lưu để xóa kết nối.
            </p>
            <div className="mt-2.5 flex flex-wrap items-center gap-2">
              <input
                type="password"
                value={hfTokenInput}
                onChange={(e) => setHfTokenInput(e.target.value)}
                placeholder="Dán mã hf_xxxxxxxxxxxxxxxxxxxxxxxx vào đây..."
                className="min-w-0 flex-1 rounded-lg border border-indigo-200 bg-white px-3 py-1.5 text-xs text-ink focus:border-primary focus:outline-none"
                autoComplete="off"
                aria-label="Hugging Face access token"
              />
              <Button
                size="sm"
                icon={<Check size={14} />}
                loading={loading}
                onClick={handleSaveTokenAndRun}
              >
                Lưu & Tạo ảnh mặc thử
              </Button>
            </div>
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="mt-4 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800"
          >
            <AlertTriangle size={16} className="mt-0.5 shrink-0 text-red-600" />
            <div className="min-w-0 flex-1">
              <p>{error}</p>
              <button
                type="button"
                onClick={() => runTryOn(personFile, customGarmentFile, category, hfTokenInput)}
                className="mt-2 inline-flex items-center gap-1 font-semibold underline"
                disabled={loading}
              >
                <RefreshCw size={12} /> Thử lại
              </button>
            </div>
          </div>
        )}

        {/* Lưới 3 cột: Ảnh người dùng -> Ảnh sản phẩm -> Ảnh kết quả mặc thử 2D */}
        <div className="mt-5 grid items-start gap-4 md:grid-cols-[1fr_1fr_1.35fr]">
          {/* Cột 1: Ảnh gốc người dùng */}
          <div className="flex flex-col rounded-xl border border-line bg-neutral-50/60 p-3">
            <span className="mb-2 text-xs font-semibold text-muted">
              1. Ảnh của bạn {initialPersonImage && personFile === initialPersonImage ? "(Từ bước gợi ý)" : ""}
            </span>
            {personPreviewUrl ? (
              <img
                src={personPreviewUrl}
                alt="Ảnh gốc của người dùng"
                className="aspect-3/4 w-full rounded-lg bg-white object-contain"
              />
            ) : (
              <button
                type="button"
                onClick={() => personInputRef.current?.click()}
                className="grid aspect-3/4 w-full place-items-center rounded-lg border-2 border-dashed border-primary/40 bg-white p-4 text-center text-xs text-muted transition hover:border-primary hover:text-primary"
              >
                <div>
                  <ImagePlus size={28} className="mx-auto mb-2 text-primary" />
                  <p className="font-semibold text-ink">Chưa có ảnh toàn thân</p>
                  <p className="mt-1">Bấm vào đây để chọn ảnh đứng thẳng của bạn</p>
                </div>
              </button>
            )}
          </div>

          {/* Cột 2: Ảnh sản phẩm gợi ý */}
          <div className="flex flex-col rounded-xl border border-line bg-neutral-50/60 p-3">
            <span className="mb-2 text-xs font-semibold text-muted">
              2. Sản phẩm AI gợi ý
            </span>
            {garmentDisplayUrl ? (
              <img
                src={garmentDisplayUrl}
                alt={outfit.title}
                className="aspect-3/4 w-full rounded-lg bg-white object-contain"
              />
            ) : (
              <button
                type="button"
                onClick={() => garmentInputRef.current?.click()}
                className="grid aspect-3/4 w-full place-items-center rounded-lg border-2 border-dashed border-line bg-white p-4 text-center text-xs text-muted hover:border-primary"
              >
                <div>
                  <Shirt size={28} className="mx-auto mb-2 text-muted" />
                  <p>Sản phẩm chưa có ảnh catalog. Bấm để tải ảnh trang phục.</p>
                </div>
              </button>
            )}
          </div>

          {/* Cột 3: Kết quả Mặc thử 2D */}
          <div className="flex flex-col rounded-xl border-2 border-primary/30 bg-primary-soft/20 p-3">
            <div className="mb-2 flex items-center justify-between gap-2">
              <span className="text-xs font-bold text-primary">
                3. Kết quả Mặc thử 2D
              </span>
            </div>

            {tryOnResult && !loading && personPreviewUrl && (
              <div className="mb-3 grid grid-cols-2 rounded-lg bg-white p-1 text-xs shadow-xs" aria-label="So sánh ảnh">
                <button type="button" aria-pressed={!showOriginal} onClick={() => { setShowOriginal(false); setShowWarpedOverlay(false); }} className={`rounded-md px-3 py-1.5 font-medium ${!showOriginal ? "bg-primary text-white" : "text-muted hover:text-ink"}`}>Mặc thử</button>
                <button type="button" aria-pressed={showOriginal} onClick={() => { setShowOriginal(true); setShowWarpedOverlay(false); }} className={`rounded-md px-3 py-1.5 font-medium ${showOriginal ? "bg-primary text-white" : "text-muted hover:text-ink"}`}>Ảnh gốc</button>
              </div>
            )}

            {loading ? (
              <div className="grid aspect-3/4 w-full place-items-center rounded-lg bg-white p-6 text-center">
                <div>
                  <div className="mx-auto mb-3 h-9 w-9 animate-spin rounded-full border-3 border-primary border-t-transparent" />
                  <p className="text-xs font-semibold text-ink" role="status">
                    {progress?.status === "queued" ? "Đang chờ xử lý" : STAGE_LABELS[progress?.stage] || "Đang chuẩn bị ảnh mặc thử…"}
                  </p>
                  {localProcessing ? <>
                    <p className="mt-2 text-[11px] text-muted">
                      {totalSteps > 0 ? `Bước ${completedSteps}/${totalSteps} · ` : ""}Đã chờ {elapsedLabel(progress?.elapsed_seconds)}
                    </p>
                    {totalSteps > 0 && <progress className="mt-2 h-2 w-full accent-primary" max={totalSteps} value={completedSteps} aria-label="Tiến độ tạo ảnh mặc thử" />}
                    <p className="mt-2 text-[11px] leading-relaxed text-muted">
                      Mô hình đang chạy trên CPU của máy. Mỗi bước có thể mất vài phút; hãy giữ cửa sổ này mở để nhận ảnh.
                    </p>
                  </> : <p className="mt-1 text-[11px] text-muted">
                    Thời gian chờ phụ thuộc hàng đợi và GPU của nhà cung cấp.
                  </p>}
                  <button type="button" onClick={cancelTryOn} className="mt-3 rounded-md border border-line px-3 py-1.5 text-xs font-semibold text-ink hover:bg-neutral-50">
                    Hủy tác vụ
                  </button>
                </div>
              </div>
            ) : outputSrc ? (
              <img
                src={outputSrc}
                alt={showOriginal ? "Ảnh gốc để so sánh" : showWarpedOverlay ? "Vùng ảnh được xử lý" : `Ảnh mặc thử AI cho ${outfit.title}`}
                className="aspect-3/4 w-full rounded-lg bg-white object-contain p-1 shadow-xs"
              />
            ) : (
              <div className="grid aspect-3/4 w-full place-items-center rounded-lg bg-white p-5 text-center text-xs text-muted">
                <p>
                  {personFile
                    ? "Bấm 'Tạo ảnh mặc thử' để tạo ảnh mặc thử 2D."
                    : "Hãy tải ảnh của bạn ở cột 1 để tạo ảnh mặc thử AI."}
                </p>
              </div>
            )}

            {tryOnResult && !loading && (
              <div className="mt-3 space-y-3">
                <p className="text-[11px] leading-relaxed text-muted">
                  Ảnh hỗ trợ hình dung phối đồ; độ vừa vặn và chất liệu thực tế có thể khác.
                </p>
                <Button
                  variant="outline"
                  size="sm"
                  fullWidth
                  icon={<Download size={14} />}
                  onClick={handleDownload}
                >
                  Tải ảnh về máy
                </Button>
              </div>
            )}
          </div>
        </div>

        {tryOnResult && (
          <details className="mt-4 rounded-xl border border-line bg-neutral-50/70 p-3 text-[11px] text-muted">
            <summary className="cursor-pointer font-semibold text-ink">Chi tiết phương pháp và lưu ý</summary>
            <div className="mt-2 space-y-1.5">
              {tryOnResult.model_version && <p>Phương pháp: {tryOnResult.model_version}</p>}
              {tryOnResult.garment_extraction_mode && <p>Cách tạo ảnh: {tryOnResult.garment_extraction_mode}</p>}
              {tryOnResult.inference_ms != null && <p>Thời gian xử lý: {(tryOnResult.inference_ms / 1000).toFixed(2)} giây</p>}
              {tryOnResult.warped_garment_base64 && <button type="button" onClick={() => { setShowOriginal(false); setShowWarpedOverlay((value) => !value); }} className="font-medium text-primary underline">{showWarpedOverlay ? "Xem ảnh mặc thử" : "Xem vùng ảnh được xử lý"}</button>}
              {tryOnResult.warnings?.map((warning, index) => <p key={index}>• {warning}</p>)}
            </div>
          </details>
        )}
      </div>
    </div>
  );
}
