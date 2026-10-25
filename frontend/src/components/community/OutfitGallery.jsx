import { useState } from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import CommunityImage from "./CommunityImage";

export default function OutfitGallery({ post }) {
  const images = post.images?.length
    ? post.images
    : [{ url: post.image, alt: post.imageAlt }];
  const [activeIndex, setActiveIndex] = useState(0);
  const activeImage = images[activeIndex];
  const imagePost = {
    image: typeof activeImage === "string" ? activeImage : activeImage.url,
    imageAlt:
      typeof activeImage === "string"
        ? post.imageAlt
        : activeImage.alt || post.imageAlt,
  };

  function moveImage(direction) {
    setActiveIndex((index) => (index + direction + images.length) % images.length);
  }

  return (
    <section aria-label="Ảnh outfit">
      <div className="relative overflow-hidden rounded-lg border border-line bg-neutral-soft">
        <CommunityImage
          post={imagePost}
          className="max-h-[78svh] min-h-80 w-full object-contain sm:min-h-[560px]"
        />
        {images.length > 1 && (
          <>
            <button
              type="button"
              onClick={() => moveImage(-1)}
              aria-label="Xem ảnh trước"
              className="absolute left-3 top-1/2 grid size-10 -translate-y-1/2 place-items-center rounded-full bg-white/90 text-ink focus-visible:outline-2 focus-visible:outline-primary"
            >
              <ChevronLeft size={20} aria-hidden="true" />
            </button>
            <button
              type="button"
              onClick={() => moveImage(1)}
              aria-label="Xem ảnh tiếp theo"
              className="absolute right-3 top-1/2 grid size-10 -translate-y-1/2 place-items-center rounded-full bg-white/90 text-ink focus-visible:outline-2 focus-visible:outline-primary"
            >
              <ChevronRight size={20} aria-hidden="true" />
            </button>
            <span className="absolute bottom-3 right-3 rounded-full bg-black/60 px-2.5 py-1 text-xs text-white">
              {activeIndex + 1} / {images.length}
            </span>
          </>
        )}
      </div>
      {images.length > 1 && (
        <div className="mt-2 flex gap-2 overflow-x-auto pb-1">
          {images.map((image, index) => (
            <button
              type="button"
              key={typeof image === "string" ? image : image.url}
              onClick={() => setActiveIndex(index)}
              aria-label={`Xem ảnh ${index + 1}`}
              aria-pressed={activeIndex === index}
              className={`shrink-0 overflow-hidden rounded border-2 focus-visible:outline-2 focus-visible:outline-primary ${activeIndex === index ? "border-primary" : "border-transparent"}`}
            >
              <img
                src={typeof image === "string" ? image : image.url}
                alt=""
                className="size-14 object-cover"
              />
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
