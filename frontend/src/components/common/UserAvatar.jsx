import { useState } from "react";
import { emptyImage } from "../../services/communityService";

function getInitials(name) {
  const cleaned = String(name || "").trim();
  if (!cleaned) return "?";
  const parts = cleaned.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) {
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }
  return cleaned.slice(0, 1).toUpperCase();
}

export default function UserAvatar({
  src,
  name = "",
  className = "size-10",
  textClassName = "text-xs",
}) {
  const [failedSrc, setFailedSrc] = useState("");
  const cleanSrc = typeof src === "string" ? src.trim() : "";
  const isRealImage = Boolean(cleanSrc) && cleanSrc !== emptyImage && failedSrc !== cleanSrc;

  if (isRealImage) {
    return (
      <img
        src={cleanSrc}
        alt={name}
        className={`${className} rounded-full object-cover`}
        decoding="async"
        loading="lazy"
        onError={() => setFailedSrc(cleanSrc)}
      />
    );
  }

  return (
    <span
      role="img"
      aria-label={name || "Ảnh đại diện"}
      className={`${className} ${textClassName} inline-grid shrink-0 place-items-center rounded-full border border-primary/15 bg-primary-soft font-semibold text-primary select-none`}
    >
      {getInitials(name)}
    </span>
  );
}
