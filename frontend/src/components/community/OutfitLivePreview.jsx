import { Bookmark, Heart, MessageCircle } from "lucide-react";
import CommunityImage from "./CommunityImage";
import formatPrice from "../../utils/formatPrice";

export default function OutfitLivePreview({
  title,
  description,
  styles,
  occasion,
  privacy,
  images,
  products,
}) {
  const cover = images.find((image) => image.isCover) || images[0];

  return (
    <section
      className="overflow-hidden rounded-lg border border-line bg-white"
      aria-label="Xem trước bài đăng"
    >
      <div className="border-b border-line px-4 py-3">
        <p className="text-[11px] font-semibold tracking-wide text-primary">
          XEM TRƯỚC BÀI ĐĂNG
        </p>
      </div>
      <div className="flex items-center gap-3 px-4 py-4">
        <span className="grid size-9 place-items-center rounded-full bg-primary-soft font-serif text-sm font-bold text-primary">
          M
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-xs font-semibold">Minh Anh</span>
          <span className="mt-1 block text-[11px] text-muted">
            Vừa xong · {privacy === "public" ? "Công khai" : "Chỉ mình tôi"}
          </span>
        </span>
        <span className="rounded-full bg-neutral-soft px-2 py-1 text-[10px] text-neutral">
          {occasion}
        </span>
      </div>
      {cover ? (
        <CommunityImage
          post={{ image: cover.url, imageAlt: "Ảnh outfit xem trước" }}
          className="aspect-[4/5] w-full object-cover"
        />
      ) : (
        <div className="grid aspect-[4/5] place-items-center bg-neutral-soft px-8 text-center">
          <div>
            <span className="mx-auto grid size-12 place-items-center rounded-full bg-white text-primary">
              <Heart size={20} aria-hidden="true" />
            </span>
            <p className="mt-3 text-sm font-medium">Outfit của bạn sẽ ở đây</p>
            <p className="mt-1 text-xs leading-5 text-muted">
              Thêm ảnh để xem trước bài đăng
            </p>
          </div>
        </div>
      )}
      <div className="p-4">
        <h2 className="text-sm font-semibold">{title.trim() || "Outfit của bạn"}</h2>
        <p className="mt-2 line-clamp-4 whitespace-pre-wrap text-xs leading-5 text-muted">
          {description.trim() || "Mô tả outfit sẽ hiển thị tại đây."}
        </p>
        {styles.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1.5">
            {styles.map((style) => (
              <span
                key={style}
                className="rounded-full bg-primary-soft px-2.5 py-1 text-[10px] text-primary"
              >
                {style}
              </span>
            ))}
          </div>
        )}
        {products.length > 0 && (
          <div className="mt-4 border-t border-divider pt-3">
            <p className="mb-2 text-xs font-semibold">Sản phẩm trong outfit</p>
            <ul className="space-y-2">
              {products.slice(0, 3).map((product) => (
                <li
                  key={product.id}
                  className="flex items-center justify-between gap-2 text-[11px]"
                >
                  <span className="truncate">{product.name}</span>
                  <span className="shrink-0 text-muted">
                    {formatPrice(product.price)}
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}
        <div className="mt-4 flex items-center gap-4 border-t border-divider pt-3 text-muted">
          <span className="inline-flex items-center gap-1.5 text-[11px]">
            <Heart size={15} aria-hidden="true" /> Thích
          </span>
          <span className="inline-flex items-center gap-1.5 text-[11px]">
            <MessageCircle size={15} aria-hidden="true" /> Bình luận
          </span>
          <span className="ml-auto inline-flex items-center gap-1.5 text-[11px]">
            <Bookmark size={15} aria-hidden="true" /> Lưu
          </span>
        </div>
      </div>
    </section>
  );
}
