import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Box,
  Camera,
  Pause,
  Play,
  RefreshCw,
  RotateCcw,
  Shirt,
  Sparkles,
  Upload,
  X,
} from "lucide-react";
import Badge from "../common/Badge";
import Button from "../common/Button";
import { generateTryOn3D } from "../../services/tryOn3DService";
import { normalizeAppAssetUrl } from "../../services/communityService";
import {
  BODY_SHAPE_OPTIONS,
  CAMERA_ANGLES,
  CATEGORY_OPTIONS,
  SLOT_LABELS,
  tryOn3DCacheKey,
  tryOn3DSessionCache,
} from "./tryon3d/tryOn3DGeometry";
import { useTryOn3DScene } from "./tryon3d/useTryOn3DScene";

export default function TryOn3DModal({
  isOpen,
  onClose,
  outfit,
  initialBodyShape = "hourglass",
}) {
  const normalizedInitShape = useMemo(() => {
    const key = (initialBodyShape || "hourglass").toLowerCase().trim();
    return BODY_SHAPE_OPTIONS.some((o) => o.value === key) ? key : "hourglass";
  }, [initialBodyShape]);

  const [customGarmentFile, setCustomGarmentFile] = useState(null);
  const [category, setCategory] = useState("auto");
  const [bodyShape, setBodyShape] = useState(normalizedInitShape);
  const [autoRotate, setAutoRotate] = useState(false);
  const [activeAngle, setActiveAngle] = useState(0);
  const [loadingAi, setLoadingAi] = useState(false);
  const [error, setError] = useState("");
  const [tryOn3DData, setTryOn3DData] = useState(null);

  const garmentInputRef = useRef(null);
  const requestControllerRef = useRef(null);
  const requestIdRef = useRef(0);

  const invalidateRequest = useCallback(() => {
    requestIdRef.current += 1;
    requestControllerRef.current?.abort();
    requestControllerRef.current = null;
  }, []);

  useEffect(() => () => invalidateRequest(), [invalidateRequest]);

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect
    setBodyShape(normalizedInitShape);
  }, [normalizedInitShape]);

  const { canvasWrapRef, loadingGlb, snapCameraToAngle, captureSnapshot } = useTryOn3DScene({
    isOpen,
    bodyShape,
    autoRotate,
    setAutoRotate,
    setActiveAngle,
    tryOn3DData,
    onError: setError,
  });

  const customGarmentPreviewUrl = useMemo(() => {
    if (!(customGarmentFile instanceof Blob)) return null;
    return URL.createObjectURL(customGarmentFile);
  }, [customGarmentFile]);

  useEffect(() => {
    return () => {
      if (customGarmentPreviewUrl) URL.revokeObjectURL(customGarmentPreviewUrl);
    };
  }, [customGarmentPreviewUrl]);

  const garmentSourceUrl = normalizeAppAssetUrl(
    outfit?.image ||
      outfit?.image_url ||
      outfit?.items?.[0]?.imageUrl ||
      outfit?.items?.[0]?.image_url ||
      null,
  );

  const garmentDisplayUrl = customGarmentPreviewUrl || garmentSourceUrl;

  const garmentHintName = [
    outfit?.title,
    outfit?.category,
    outfit?.items?.[0]?.name,
    outfit?.items?.[0]?.category,
  ]
    .filter(Boolean)
    .join(" ");

  const runTryOn3D = useCallback(
    async (selectedGarment = customGarmentFile, selectedCat = category, selectedShape = bodyShape) => {
      if (!(selectedGarment instanceof Blob) && !garmentSourceUrl) {
        setError("Sản phẩm chưa có ảnh catalog. Bạn hãy tải ảnh trang phục lên để mặc thử 3D.");
        return;
      }

      setLoadingAi(true);
      setError("");
      invalidateRequest();
      const requestId = requestIdRef.current;
      const controller = new AbortController();
      requestControllerRef.current = controller;
      try {
        const res = await generateTryOn3D({
          garmentImage: selectedGarment,
          garmentImageUrl: selectedGarment ? null : garmentSourceUrl,
          category: selectedCat,
          garmentName: garmentHintName,
          bodyShape: selectedShape,
          signal: controller.signal,
        });
        if (controller.signal.aborted || requestId !== requestIdRef.current) return;
        setTryOn3DData(res);
        tryOn3DSessionCache.set(
          tryOn3DCacheKey(selectedGarment || garmentSourceUrl, selectedCat, selectedShape, garmentHintName),
          res,
        );
        while (tryOn3DSessionCache.size > 8) {
          tryOn3DSessionCache.delete(tryOn3DSessionCache.keys().next().value);
        }
      } catch (err) {
        if (controller.signal.aborted || requestId !== requestIdRef.current) return;
        setError(err.message || "Không thể tạo mô hình mặc thử 3D 360°.");
      } finally {
        if (requestId === requestIdRef.current) {
          requestControllerRef.current = null;
          setLoadingAi(false);
        }
      }
    },
    [bodyShape, category, customGarmentFile, garmentHintName, garmentSourceUrl, invalidateRequest],
  );

  useEffect(() => {
    if (!isOpen) {
      invalidateRequest();
      // oxlint-disable-next-line react/set-state-in-effect
      setError("");
      setLoadingAi(false);
      setTryOn3DData(null);
      setCustomGarmentFile(null);
      setCategory("auto");
      setActiveAngle(0);
      setAutoRotate(false);
    }
  }, [isOpen, invalidateRequest]);

  useEffect(() => {
    invalidateRequest();
    // oxlint-disable-next-line react/set-state-in-effect
    setTryOn3DData(null);
    setLoadingAi(false);
    setError("");
    if (!isOpen || (!customGarmentFile && !garmentSourceUrl)) return;
    const cacheKey = tryOn3DCacheKey(
      customGarmentFile || garmentSourceUrl,
      category,
      bodyShape,
      garmentHintName,
    );
    const cached = tryOn3DSessionCache.get(cacheKey);
    if (cached) {
      setTryOn3DData(cached);
    } else {
      runTryOn3D(customGarmentFile, category, bodyShape);
    }
    return () => invalidateRequest();
  }, [isOpen, customGarmentFile, garmentSourceUrl, category, bodyShape, garmentHintName, runTryOn3D, invalidateRequest]);

  if (!isOpen || !outfit) return null;

  function handleGarmentUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    invalidateRequest();
    setCustomGarmentFile(file);
    setTryOn3DData(null);
    e.target.value = "";
  }

  function handleDownloadSnapshot() {
    captureSnapshot(`fashionai-tryon-3d-${outfit.rank || 1}-${activeAngle}deg.png`);
  }

  const isBusy = loadingAi || loadingGlb;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-3 backdrop-blur-xs sm:p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="tryon-3d-title"
    >
      <div className="max-h-[94vh] w-full max-w-6xl overflow-y-auto rounded-2xl border border-line bg-white p-4 shadow-xl sm:p-6">
        <div className="flex items-start justify-between gap-4 border-b border-line pb-3.5">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="primary" className="bg-primary/10 text-primary">
                <Box size={13} className="mr-1 inline" />
                Mặc thử 3D Nhân vật Hoạt hình · Xoay 360°
              </Badge>
              {tryOn3DData?.category_used && (
                <Badge className="border-emerald-200 bg-emerald-50 text-xs text-emerald-700">
                  {SLOT_LABELS[tryOn3DData.category_used] || tryOn3DData.category_used}
                </Badge>
              )}
              {tryOn3DData?.inference_ms != null && (
                <span className="text-xs text-muted">
                  ⚡ {(tryOn3DData.inference_ms / 1000).toFixed(2)}s · {tryOn3DData.model_version}
                </span>
              )}
            </div>
            <h2 id="tryon-3d-title" className="mt-1.5 text-xl font-bold text-ink">
              Phòng thử đồ 3D 360°: {outfit.title}
            </h2>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => { invalidateRequest(); onClose(); }}
              className="rounded-lg p-1.5 text-muted transition hover:bg-neutral-100 hover:text-ink"
              aria-label="Đóng phòng thử đồ 3D"
            >
              <X size={20} />
            </button>
          </div>
        </div>

        <div className="mt-3.5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-neutral-50 p-3">
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-1.5">
              <label htmlFor="tryon-3d-cat" className="text-xs font-semibold text-ink">
                Kiểu đồ:
              </label>
              <select
                id="tryon-3d-cat"
                value={category}
                onChange={(e) => {
                  const next = e.target.value;
                  invalidateRequest();
                  setCategory(next);
                }}
                disabled={isBusy}
                className="rounded-lg border border-line bg-white px-2.5 py-1.5 text-xs font-medium text-ink focus:border-primary focus:outline-none"
              >
                {CATEGORY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex flex-wrap items-center gap-1">
              <span className="mr-1 text-xs font-semibold text-ink">Dáng nhân vật:</span>
              {BODY_SHAPE_OPTIONS.map((sh) => (
                <button
                  key={sh.value}
                  type="button"
                  onClick={() => { if (sh.value !== bodyShape) { invalidateRequest(); setBodyShape(sh.value); } }}
                  className={`rounded-full px-2.5 py-1 text-[11px] font-medium transition ${
                    bodyShape === sh.value
                      ? "bg-primary text-white shadow-xs"
                      : "border border-line bg-white text-muted hover:border-primary hover:text-ink"
                  }`}
                >
                  {sh.label}
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              ref={garmentInputRef}
              type="file"
              accept="image/jpeg,image/png,image/webp"
              className="hidden"
              onChange={handleGarmentUpload}
            />
            <Button
              variant="outline"
              size="sm"
              icon={<Upload size={14} />}
              onClick={() => garmentInputRef.current?.click()}
              disabled={isBusy}
            >
              Đổi ảnh trang phục
            </Button>
            <Button
              size="sm"
              icon={<RefreshCw size={14} />}
              loading={loadingAi}
              onClick={() => runTryOn3D(customGarmentFile, category, bodyShape)}
            >
              Thử lại 3D
            </Button>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="mt-3 flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-800"
          >
            <AlertTriangle size={16} className="mt-0.5 shrink-0 text-red-600" />
            <span>{error}</span>
          </div>
        )}

        <div className="mt-4 grid gap-4 lg:grid-cols-[290px_1fr]">
          <div className="flex flex-col justify-between rounded-xl border border-line bg-neutral-50/70 p-3.5">
            <div>
              <span className="mb-2 block text-xs font-semibold text-muted">
                Trang phục gốc từ Catalog
              </span>
              {garmentDisplayUrl ? (
                <img
                  src={garmentDisplayUrl}
                  alt={outfit.title}
                  className="aspect-3/4 w-full rounded-lg border border-line bg-white object-contain p-1"
                />
              ) : (
                <button
                  type="button"
                  onClick={() => garmentInputRef.current?.click()}
                  className="grid aspect-3/4 w-full place-items-center rounded-lg border-2 border-dashed border-line bg-white p-4 text-center text-xs text-muted hover:border-primary"
                >
                  <div>
                    <Shirt size={28} className="mx-auto mb-2 text-muted" />
                    <p>Chưa có ảnh sản phẩm. Bấm để tải ảnh áo/đầm.</p>
                  </div>
                </button>
              )}

              {tryOn3DData?.structural_params && (
                <div className="mt-3 space-y-1.5 rounded-lg border border-line bg-white p-3 text-xs">
                  <div className="flex items-center gap-1.5 font-semibold text-primary">
                    <Sparkles size={13} />
                    <span>Thông số khớp 3D tự động</span>
                  </div>
                  <div className="flex justify-between text-muted">
                    <span>Cổ áo:</span>
                    <strong className="text-ink">
                      {tryOn3DData.structural_params.neckline_type === "v_neck"
                        ? "Cổ chữ V (V-Neck)"
                        : tryOn3DData.structural_params.neckline_type === "high"
                          ? "Cổ cao / Cổ thắt nơ"
                          : "Cổ tròn (Round)"}
                    </strong>
                  </div>
                  <div className="flex justify-between text-muted">
                    <span>Tay áo:</span>
                    <strong className="text-ink">
                      {tryOn3DData.structural_params.sleeve_type === "long"
                        ? "Tay dài (Long sleeve)"
                        : tryOn3DData.structural_params.sleeve_type === "three_quarter"
                          ? "Tay lỡ (3/4)"
                          : tryOn3DData.structural_params.sleeve_type === "short"
                            ? "Tay ngắn"
                            : "Sát nách"}
                    </strong>
                  </div>
                  {tryOn3DData.fashionnet_attributes?.pattern && (
                    <div className="flex justify-between text-muted">
                      <span>Họa tiết AI:</span>
                      <strong className="text-ink">
                        {tryOn3DData.fashionnet_attributes.pattern}
                      </strong>
                    </div>
                  )}
                  <div className="flex items-center justify-between pt-1 text-muted">
                    <span>Bảng màu vải:</span>
                    <span className="inline-flex items-center gap-1.5">
                      <span
                        className="inline-block h-3.5 w-3.5 rounded-full border border-black/15"
                        style={{ backgroundColor: tryOn3DData.dominant_color_hex }}
                        title={tryOn3DData.dominant_color_hex}
                      />
                      <span
                        className="inline-block h-3.5 w-3.5 rounded-full border border-black/15"
                        style={{ backgroundColor: tryOn3DData.secondary_color_hex }}
                        title={tryOn3DData.secondary_color_hex}
                      />
                    </span>
                  </div>
                </div>
              )}
            </div>

            <p className="mt-3 text-[11px] leading-relaxed text-muted">
              💡 Mẹo: Giữ chuột trái kéo ngang trên sân khấu 3D để xoay nhân vật đủ{" "}
              <strong>360°</strong>, lăn chuột để phóng to chi tiết ren &amp; nếp vải.
            </p>
          </div>

          <div className="relative flex flex-col rounded-xl border-2 border-primary/25 bg-[#f6f4f7] p-3">
            <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5">
                {CAMERA_ANGLES.map((ang) => (
                  <button
                    key={ang.deg}
                    type="button"
                    onClick={() => snapCameraToAngle(ang.deg)}
                    className={`rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
                      !autoRotate && activeAngle === ang.deg
                        ? "bg-primary text-white shadow-xs"
                        : "border border-line bg-white/90 text-ink hover:border-primary"
                    }`}
                  >
                    {ang.label}
                  </button>
                ))}
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  onClick={() => setAutoRotate((prev) => !prev)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                    autoRotate
                      ? "border-emerald-300 bg-emerald-600 text-white"
                      : "border-line bg-white text-ink hover:border-primary"
                  }`}
                >
                  {autoRotate ? <Pause size={13} /> : <Play size={13} />}
                  {autoRotate ? "Đang xoay 360°" : "Tự động xoay 360°"}
                </button>
                <button
                  type="button"
                  onClick={() => snapCameraToAngle(0)}
                  className="rounded-lg border border-line bg-white p-1.5 text-muted hover:border-primary hover:text-ink"
                  title="Đặt lại góc chính diện 0°"
                >
                  <RotateCcw size={14} />
                </button>
                <button
                  type="button"
                  onClick={handleDownloadSnapshot}
                  disabled={isBusy}
                  className="inline-flex items-center gap-1 rounded-lg border border-line bg-white px-2.5 py-1.5 text-xs font-medium text-ink hover:border-primary"
                  title="Tải ảnh chụp 3D hiện tại"
                >
                  <Camera size={13} />
                  Chụp 3D
                </button>
              </div>
            </div>

            <div className="relative h-[500px] w-full overflow-hidden rounded-xl border border-black/5 bg-gradient-to-b from-[#faf8fb] to-[#ebe7ef] sm:h-[540px]">
              <div
                ref={canvasWrapRef}
                data-testid="tryon-3d-canvas-container"
                className="h-full w-full cursor-grab active:cursor-grabbing"
              />

              {isBusy && (
                <div className="absolute inset-0 flex items-center justify-center bg-white/72 backdrop-blur-[2px]">
                  <div className="rounded-2xl border border-line bg-white px-6 py-4 text-center shadow-md">
                    <div className="mx-auto mb-2.5 h-8 w-8 animate-spin rounded-full border-3 border-primary border-t-transparent" />
                    <p className="text-xs font-semibold text-ink">
                      {loadingGlb
                        ? "Đang tải mô hình nhân vật 3D, vui lòng đợi…"
                        : "Đang mặc thử trang phục lên mẫu 3D, vui lòng đợi…"}
                    </p>
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
