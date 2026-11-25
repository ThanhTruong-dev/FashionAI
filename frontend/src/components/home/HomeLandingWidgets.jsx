import { useEffect } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, ArrowUpRight, Heart, LockKeyhole, X } from "lucide-react";
import { formatNumber } from "../../utils/formatPrice";

export function BodyScanSilhouette() {
  return (
    <div
      className="relative flex h-34 w-28 shrink-0 flex-col items-center justify-center overflow-hidden rounded-2xl border border-[#e3cbb6] bg-gradient-to-b from-[#fffdfa] via-[#f8efe7] to-[#f1e1d6] p-2 shadow-[inset_0_1px_0_rgba(255,255,255,0.95),0_10px_26px_rgba(100,23,43,0.12)]"
      aria-hidden="true"
    >
      <span className="pointer-events-none absolute top-2 left-2 size-2.5 rounded-tl-[3px] border-t-[1.5px] border-l-[1.5px] border-[#64172b]/45" />
      <span className="pointer-events-none absolute top-2 right-2 size-2.5 rounded-tr-[3px] border-t-[1.5px] border-r-[1.5px] border-[#64172b]/45" />
      <span className="pointer-events-none absolute bottom-2 left-2 size-2.5 rounded-bl-[3px] border-b-[1.5px] border-l-[1.5px] border-[#64172b]/45" />
      <span className="pointer-events-none absolute right-2 bottom-2 size-2.5 rounded-br-[3px] border-r-[1.5px] border-b-[1.5px] border-[#64172b]/45" />

      <div className="pointer-events-none absolute inset-x-3 top-4 bottom-5 rounded-full bg-radial from-[#e7d2b8]/65 via-[#64172b]/10 to-transparent blur-md" />

      <svg viewBox="0 0 100 130" className="relative z-10 h-[108px] w-auto drop-shadow-[0_6px_14px_rgba(100,23,43,0.16)]">
        <defs>
          <linearGradient id="coutureBodiceGrad" x1="0.15" y1="0" x2="0.85" y2="1">
            <stop offset="0%" stopColor="#f3e5d8" />
            <stop offset="45%" stopColor="#dfc2aa" />
            <stop offset="100%" stopColor="#c59c80" />
          </linearGradient>
          <linearGradient id="coutureHighlight" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#ffffff" stopOpacity="0.6" />
            <stop offset="45%" stopColor="#ffffff" stopOpacity="0.05" />
            <stop offset="100%" stopColor="#64172b" stopOpacity="0.12" />
          </linearGradient>
          <linearGradient id="coutureStandGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#8b3148" />
            <stop offset="100%" stopColor="#561325" />
          </linearGradient>
          <linearGradient id="scanBeamGrad" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#64172b" stopOpacity="0" />
            <stop offset="50%" stopColor="#8f2943" stopOpacity="0.85" />
            <stop offset="100%" stopColor="#64172b" stopOpacity="0" />
          </linearGradient>
        </defs>

        <circle cx="50" cy="11.5" r="3" fill="url(#coutureStandGrad)" />
        <path d="M46.5 14.5 L46.5 22 Q50 24 53.5 22 L53.5 14.5 Z" fill="#e5ccb8" stroke="#64172b" strokeOpacity="0.35" strokeWidth="0.8" />
        <line x1="46.2" y1="18.2" x2="53.8" y2="18.2" stroke="#64172b" strokeOpacity="0.45" strokeWidth="0.9" />

        <path
          d="M46 22 C38.5 23 31.5 26 28.5 32 C26.5 37.5 29.5 45.5 33.8 52.5 C36.8 57.5 38.2 62.5 36.2 68.5 C32.6 76.8 26.8 85 28 94.5 C29.2 99.5 38.5 102.5 50 102.5 C61.5 102.5 70.8 99.5 72 94.5 C73.2 85 67.4 76.8 63.8 68.5 C61.8 62.5 63.2 57.5 66.2 52.5 C70.5 45.5 73.5 37.5 71.5 32 C68.5 26 61.5 23 54 22 Z"
          fill="url(#coutureBodiceGrad)"
          stroke="#64172b"
          strokeOpacity="0.42"
          strokeWidth="1"
        />
        <path
          d="M46 22 C38.5 23 31.5 26 28.5 32 C26.5 37.5 29.5 45.5 33.8 52.5 C36.8 57.5 38.2 62.5 36.2 68.5 C32.6 76.8 26.8 85 28 94.5 C29.2 99.5 38.5 102.5 50 102.5 C61.5 102.5 70.8 99.5 72 94.5 C73.2 85 67.4 76.8 63.8 68.5 C61.8 62.5 63.2 57.5 66.2 52.5 C70.5 45.5 73.5 37.5 71.5 32 C68.5 26 61.5 23 54 22 Z"
          fill="url(#coutureHighlight)"
        />

        <path d="M50 23 L50 102" fill="none" stroke="#64172b" strokeOpacity="0.22" strokeWidth="0.7" />
        <path d="M41.5 24 C39.5 40 42.5 54 42.2 64.5 C42 76.5 38.2 90 38.5 101" fill="none" stroke="#64172b" strokeOpacity="0.18" strokeWidth="0.65" />
        <path d="M58.5 24 C60.5 40 57.5 54 57.8 64.5 C58 76.5 61.8 90 61.5 101" fill="none" stroke="#64172b" strokeOpacity="0.18" strokeWidth="0.65" />
        <path d="M36.5 64.5 Q50 68.5 63.5 64.5" fill="none" stroke="#64172b" strokeOpacity="0.72" strokeWidth="1.2" strokeLinecap="round" />

        <line x1="50" y1="102.5" x2="50" y2="118.5" stroke="url(#coutureStandGrad)" strokeWidth="1.8" strokeLinecap="round" />
        <path d="M37 121 Q50 116 63 121" fill="none" stroke="url(#coutureStandGrad)" strokeWidth="1.6" strokeLinecap="round" />

        <ellipse cx="50" cy="44" rx="23.5" ry="4" fill="none" stroke="#64172b" strokeWidth="0.9" strokeOpacity="0.55" strokeDasharray="2.5 2.2" />
        <ellipse cx="50" cy="65" rx="16.5" ry="3.2" fill="none" stroke="#8f2943" strokeWidth="1" strokeOpacity="0.7" strokeDasharray="2.5 2" />
        <ellipse cx="50" cy="89" rx="25" ry="4.4" fill="none" stroke="#64172b" strokeWidth="0.9" strokeOpacity="0.55" strokeDasharray="2.5 2.2" />

        <circle cx="26.5" cy="44" r="1.7" fill="#64172b" />
        <circle cx="73.5" cy="44" r="1.7" fill="#64172b" />
        <circle cx="33.5" cy="65" r="1.8" fill="#8f2943" />
        <circle cx="66.5" cy="65" r="1.8" fill="#8f2943" />
        <circle cx="25" cy="89" r="1.7" fill="#64172b" />
        <circle cx="75" cy="89" r="1.7" fill="#64172b" />

        <g className="animate-fashion-scan">
          <rect x="14" y="61" width="72" height="5" rx="2.5" fill="url(#scanBeamGrad)" opacity="0.22" />
          <line x1="16" y1="63.5" x2="84" y2="63.5" stroke="url(#scanBeamGrad)" strokeWidth="1.35" strokeLinecap="round" />
        </g>
      </svg>

      <span className="relative z-10 mt-0.5 text-[8px] font-bold tracking-[0.2em] text-[#64172b]/80 uppercase">
        AI · 3D Fit
      </span>
    </div>
  );
}

export function GuestLoginModal({ onClose, location }) {
  useEffect(() => {
    const closeOnEscape = (event) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-ink/50 px-4 py-8 backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        aria-labelledby="guest-login-title"
        aria-modal="true"
        className="relative w-full max-w-md rounded-2xl border border-line bg-white p-7 shadow-2xl sm:p-9"
        role="dialog"
      >
        <button
          aria-label="Đóng hộp thoại"
          className="absolute top-4 right-4 rounded-full p-2 text-muted transition hover:bg-neutral-soft hover:text-ink focus-visible:outline-2 focus-visible:outline-primary"
          onClick={onClose}
          type="button"
        >
          <X size={18} />
        </button>
        <div className="mb-5 grid size-12 place-items-center rounded-full bg-primary-soft text-primary">
          <LockKeyhole size={20} />
        </div>
        <p className="mb-2 text-[10px] font-semibold tracking-[0.18em] text-primary uppercase">FashionAI Community</p>
        <h2 className="font-serif text-2xl font-bold text-ink" id="guest-login-title">Lưu lại phong cách bạn yêu thích</h2>
        <p className="mt-3 text-sm leading-6 text-muted">Đăng nhập miễn phí để lưu outfit, xem chi tiết sản phẩm và nhận gợi ý dành riêng cho bạn.</p>
        <div className="mt-7 flex flex-col gap-3 sm:flex-row">
          <Link
            className="inline-flex flex-1 items-center justify-center gap-2 rounded-full bg-primary px-5 py-3 text-sm font-semibold text-white transition hover:bg-[#501020] focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4"
            state={{ from: location }}
            to="/login"
          >
            Đăng nhập <ArrowRight size={15} />
          </Link>
          <Link
            className="inline-flex flex-1 items-center justify-center rounded-full border border-line px-5 py-3 text-sm font-medium text-ink transition hover:bg-cream focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4"
            to="/register"
          >
            Tạo tài khoản
          </Link>
        </div>
      </section>
    </div>
  );
}

export function OutfitCard({ outfit, isSaved, onSave, onProduct, onOpen }) {
  return (
    <article className="group mb-5 break-inside-avoid overflow-hidden rounded-2xl border border-[#e9dfd8] bg-white shadow-[0_4px_18px_rgba(46,25,31,0.045)] transition duration-300 hover:-translate-y-1.5 hover:border-[#d7b5bf] hover:shadow-[0_20px_48px_rgba(100,23,43,0.14)]">
      <div className="relative overflow-hidden bg-[#f6f3ee]">
        <img
          alt={outfit.title}
          className="block h-auto max-h-[480px] w-full object-contain transition duration-700 group-hover:scale-[1.03]"
          decoding="async"
          loading="lazy"
          src={outfit.image}
        />
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#2a0913]/55 via-transparent to-transparent opacity-0 transition duration-300 group-hover:opacity-100" />
        <div className="absolute inset-x-0 top-0 flex items-start justify-between p-3">
          <span className="rounded-full bg-white/92 px-3 py-1.5 text-[10px] font-semibold text-ink shadow-sm backdrop-blur">
            #{outfit.style?.replaceAll(" ", "") || "FashionAI"}
          </span>
          {outfit.sponsored && (
            <span className="rounded-full border border-[#e7d2b8]/60 bg-[#64172b]/90 px-2.5 py-1.5 text-[9px] font-bold tracking-wider text-[#faf7f2] shadow-sm backdrop-blur">
              TÀI TRỢ
            </span>
          )}
        </div>
        <button
          aria-label={isSaved ? "Bỏ lưu outfit" : "Lưu outfit"}
          aria-pressed={isSaved}
          className={`absolute right-3 bottom-3 grid size-10 place-items-center rounded-full border border-white/80 shadow-md backdrop-blur transition focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-2 ${
            isSaved ? "bg-primary text-white" : "bg-white/92 text-ink hover:bg-white hover:text-primary"
          }`}
          onClick={() => onSave(outfit)}
          type="button"
        >
          <Heart size={17} fill={isSaved ? "currentColor" : "none"} />
        </button>
        <button
          type="button"
          onClick={() => (outfit.communityPost ? onOpen(outfit) : onProduct(outfit))}
          className="absolute bottom-3 left-3 inline-flex translate-y-2 items-center gap-1.5 rounded-full bg-[#faf7f2]/95 px-3.5 py-2 text-[11px] font-semibold text-[#64172b] opacity-0 shadow-md backdrop-blur transition duration-300 group-hover:translate-y-0 group-hover:opacity-100 hover:bg-white"
        >
          {outfit.communityPost ? "Xem bài phối" : "Xem nhanh"} <ArrowUpRight size={13} />
        </button>
      </div>
      <div className="p-4 sm:p-5">
        <div className="mb-3 flex items-center gap-2.5">
          <span aria-hidden="true" className="grid size-8 shrink-0 place-items-center rounded-full bg-[#f5e7ea] font-serif text-xs font-bold text-primary">
            {outfit.author?.charAt(0) || "F"}
          </span>
          <span className="min-w-0 flex-1 truncate text-xs font-semibold text-ink">{outfit.author || "FashionAI Studio"}</span>
          <span className="text-[10px] text-muted">#{outfit.style?.replaceAll(" ", "") || "Style"}</span>
        </div>
        <h3 className="line-clamp-2 font-serif text-lg leading-snug text-ink">
          {outfit.communityPost ? (
            <button
              className="text-left transition hover:text-primary focus-visible:outline-2 focus-visible:outline-primary"
              onClick={() => onOpen(outfit)}
              type="button"
            >
              {outfit.title}
            </button>
          ) : (
            outfit.title
          )}
        </h3>
        <div className="mt-4 flex items-center justify-between gap-3 border-t border-divider pt-3">
          <span className="inline-flex items-center gap-1.5 text-xs text-muted">
            <Heart size={13} className="text-primary/70" /> {formatNumber(outfit.likes || 0)}
          </span>
          <button
            className="inline-flex items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-semibold text-primary transition hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary"
            onClick={() => onProduct(outfit)}
            type="button"
          >
            Xem sản phẩm <ArrowUpRight size={13} />
          </button>
        </div>
      </div>
    </article>
  );
}
