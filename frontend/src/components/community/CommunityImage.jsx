import { useState } from "react";

export default function CommunityImage({
  post,
  alt = post.imageAlt,
  className = "",
}) {
  const [failedImage, setFailedImage] = useState("");
  const failed = failedImage === post.image;

  if (failed)
    return (
      <div
        className={`grid place-items-center bg-neutral-soft px-5 text-center text-xs text-muted ${className}`}
        role={alt ? "img" : undefined}
        aria-label={alt || undefined}
        aria-hidden={alt ? undefined : true}
      >
        Chưa tải được ảnh outfit
      </div>
    );

  return (
    <img
      src={post.image}
      alt={alt}
      loading="lazy"
      onError={() => setFailedImage(post.image)}
      className={`bg-neutral-soft ${className}`}
    />
  );
}
