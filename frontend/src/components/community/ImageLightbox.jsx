import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { Link } from "react-router-dom";
import { ChevronLeft, ChevronRight, ExternalLink, X, ZoomIn, ZoomOut } from "lucide-react";
import { emptyImage } from "../../services/communityService";

export default function ImageLightbox({
  images = [],
  initialIndex = 0,
  title = "",
  postLink = "",
  onIndexChange,
  onClose,
}) {
  const slides = useMemo(
    () =>
      (Array.isArray(images) ? images : [])
        .map((item, idx) => {
          const src = typeof item === "string" ? item : item?.dataUrl || item?.url || "";
          if (!src) return null;
          return {
            id: (typeof item === "object" && item?.id) || `slide-${idx}`,
            src,
            alt: (typeof item === "object" && item?.name) || title || `Ảnh ${idx + 1}`,
          };
        })
        .filter(Boolean),
    [images, title],
  );

  const total = slides.length;
  const clampIndex = useCallback(
    (value) => (total ? ((value % total) + total) % total : 0),
    [total],
  );

  const [index, setIndex] = useState(() => clampIndex(initialIndex));
  const [zoomed, setZoomed] = useState(false);
  const touchStartRef = useRef(null);
  const onCloseRef = useRef(onClose);

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  const goTo = useCallback(
    (next) => {
      if (!total) return;
      const normalized = clampIndex(next);
      setIndex(normalized);
      setZoomed(false);
      onIndexChange?.(normalized);
    },
    [clampIndex, onIndexChange, total],
  );

  useEffect(() => {
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";

    function handleKeyDown(event) {
      if (event.key === "Escape") {
        event.preventDefault();
        onCloseRef.current?.();
      } else if (event.key === "ArrowLeft" && total > 1) {
        event.preventDefault();
        goTo(index - 1);
      } else if (event.key === "ArrowRight" && total > 1) {
        event.preventDefault();
        goTo(index + 1);
      } else if (event.key === "+" || event.key === "=") {
        setZoomed(true);
      } else if (event.key === "-" || event.key === "0") {
        setZoomed(false);
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [goTo, index, total]);

  if (!total) return null;

  const safeIndex = index < total ? index : 0;
  const activeSlide = slides[safeIndex];

  function handleTouchStart(event) {
    if (zoomed || total <= 1 || event.touches.length !== 1) return;
    touchStartRef.current = {
      x: event.touches[0].clientX,
      y: event.touches[0].clientY,
    };
  }

  function handleTouchEnd(event) {
    const start = touchStartRef.current;
    touchStartRef.current = null;
    if (!start || zoomed || total <= 1 || !event.changedTouches?.length) return;
    const dx = event.changedTouches[0].clientX - start.x;
    const dy = event.changedTouches[0].clientY - start.y;
    if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy) * 1.2) {
      goTo(dx > 0 ? safeIndex - 1 : safeIndex + 1);
    }
  }

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title ? `Xem ảnh: ${title}` : "Xem ảnh"}
      className="fixed inset-0 z-[100] flex flex-col bg-black/95 backdrop-blur-xs"
    >
      <div className="flex shrink-0 items-center justify-between gap-3 px-4 py-3 text-white">
        <div className="flex items-center gap-2.5">
          {total > 1 && (
            <span className="rounded-full bg-white/15 px-3 py-1 text-xs font-semibold tabular-nums">
              {safeIndex + 1} / {total}
            </span>
          )}
          {postLink && (
            <Link
              to={postLink}
              onClick={() => onClose?.()}
              className="inline-flex items-center gap-1.5 rounded-full bg-white/15 px-3 py-1 text-xs font-medium text-white transition hover:bg-white/25"
            >
              <ExternalLink size={13} aria-hidden="true" />
              Xem bài viết
            </Link>
          )}
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setZoomed((current) => !current)}
            aria-label={zoomed ? "Thu nhỏ ảnh" : "Phóng to ảnh"}
            title={zoomed ? "Thu nhỏ" : "Phóng to"}
            className="grid size-9 place-items-center rounded-full bg-white/15 text-white transition hover:bg-white/25 focus-visible:outline-2 focus-visible:outline-white"
          >
            {zoomed ? <ZoomOut size={18} /> : <ZoomIn size={18} />}
          </button>
          <button
            type="button"
            onClick={() => onClose?.()}
            aria-label="Đóng xem ảnh"
            title="Đóng (Esc)"
            className="grid size-9 place-items-center rounded-full bg-white/15 text-white transition hover:bg-white/25 focus-visible:outline-2 focus-visible:outline-white"
          >
            <X size={20} />
          </button>
        </div>
      </div>

      <div
        className="relative flex min-h-0 flex-1 items-center justify-center overflow-auto px-3 py-2 sm:px-14"
        onClick={(event) => {
          if (event.target === event.currentTarget) onClose?.();
        }}
        onTouchStart={handleTouchStart}
        onTouchEnd={handleTouchEnd}
      >
        <img
          src={activeSlide.src || emptyImage}
          alt={activeSlide.alt}
          onClick={(event) => {
            event.stopPropagation();
            setZoomed((current) => !current);
          }}
          onError={(event) => {
            event.currentTarget.src = emptyImage;
          }}
          draggable={false}
          className={`max-h-[82vh] max-w-full rounded-sm object-contain transition-transform duration-200 select-none ${
            zoomed ? "scale-175 sm:scale-200 cursor-zoom-out" : "cursor-zoom-in"
          }`}
        />

        {total > 1 && (
          <>
            <button
              type="button"
              onClick={(event) => {
                event.stopPropagation();
                goTo(safeIndex - 1);
              }}
              aria-label="Ảnh trước"
              className="absolute top-1/2 left-3 grid size-10 -translate-y-1/2 place-items-center rounded-full border border-white/15 bg-black/60 text-white shadow-lg transition hover:bg-black/85 focus-visible:outline-2 focus-visible:outline-white sm:left-4 sm:size-11"
            >
              <ChevronLeft size={22} />
            </button>
            <button
              type="button"
              onClick={(event) => {
                event.stopPropagation();
                goTo(safeIndex + 1);
              }}
              aria-label="Ảnh tiếp theo"
              className="absolute top-1/2 right-3 grid size-10 -translate-y-1/2 place-items-center rounded-full border border-white/15 bg-black/60 text-white shadow-lg transition hover:bg-black/85 focus-visible:outline-2 focus-visible:outline-white sm:right-4 sm:size-11"
            >
              <ChevronRight size={22} />
            </button>
          </>
        )}
      </div>

      {total > 1 && (
        <div className="flex shrink-0 justify-center gap-2 overflow-x-auto px-4 py-3">
          {slides.map((slide, slideIdx) => (
            <button
              key={slide.id}
              type="button"
              onClick={() => goTo(slideIdx)}
              aria-label={`Xem ảnh ${slideIdx + 1}`}
              aria-pressed={slideIdx === safeIndex}
              className={`size-12 shrink-0 overflow-hidden rounded-md transition sm:size-14 ${
                slideIdx === safeIndex
                  ? "ring-2 ring-white ring-offset-2 ring-offset-black"
                  : "opacity-55 hover:opacity-90"
              }`}
            >
              <img
                src={slide.src || emptyImage}
                alt={slide.alt}
                onError={(event) => {
                  event.currentTarget.src = emptyImage;
                }}
                className="size-full object-cover"
              />
            </button>
          ))}
        </div>
      )}
    </div>,
    document.body,
  );
}
