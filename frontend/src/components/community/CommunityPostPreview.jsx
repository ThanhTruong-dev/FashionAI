import { ImagePlus } from "lucide-react";
import Badge from "../common/Badge";
import { ProductTile } from "./CommunityPostCard";
import getPostTitle from "../../utils/getPostTitle";

export default function CommunityPostPreview({
  currentCreator,
  photos,
  coverPhotoId,
  caption,
  hashtags,
  products,
  style,
  sponsored,
}) {
  const coverPhoto = photos.find((photo) => photo.id === coverPhotoId);
  const title = getPostTitle(caption);

  return (
    <>
      <div className="flex items-center gap-3">
        <img
          src={currentCreator.avatar}
          alt=""
          className="size-10 rounded-full object-cover"
        />
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-semibold text-ink">
            {currentCreator.name}
          </p>
          <p className="text-xs text-muted">
            {currentCreator.handle} · Vừa xong
          </p>
        </div>
        <div className="flex flex-col items-end gap-1">
          {sponsored && <Badge variant="primary">Tài trợ</Badge>}
          <Badge variant="neutral">Bản nháp</Badge>
        </div>
      </div>

      {coverPhoto ? (
        <div className="mt-4 space-y-2">
          <div className="relative overflow-hidden rounded-md bg-[#f6f3ee]">
            <img
              src={coverPhoto.dataUrl}
              alt="Ảnh bìa xem trước"
              className="block max-h-[420px] w-full object-contain"
            />
            {photos.length > 1 && (
              <span className="absolute top-2.5 right-2.5 rounded-full bg-ink/75 px-2.5 py-1 text-[10px] font-semibold text-white backdrop-blur-xs">
                1 / {photos.length} ảnh
              </span>
            )}
          </div>
          {photos.length > 1 && (
            <div className="flex gap-1.5 overflow-x-auto pb-1">
              {photos.map((photo, index) => (
                <img
                  key={photo.id}
                  src={photo.dataUrl}
                  alt={photo.name || `Ảnh ${index + 1}`}
                  className={`size-12 shrink-0 rounded object-cover ${photo.id === coverPhotoId ? "ring-2 ring-primary" : "opacity-80"}`}
                />
              ))}
            </div>
          )}
        </div>
      ) : (
        <div className="mt-4 grid aspect-[4/3] place-items-center rounded-md bg-neutral-soft text-center text-xs text-muted">
          <span>
            <ImagePlus size={22} className="mx-auto mb-2 text-primary" />
            Ảnh bìa sẽ xuất hiện ở đây
          </span>
        </div>
      )}
      <div className="mt-2 flex flex-wrap gap-1.5">
        <Badge variant="primary">{style}</Badge>
        {hashtags.length === 0 && (
          <span className="text-[11px] text-muted">Chưa thêm hashtag</span>
        )}
      </div>

      <div className="mt-3 flex items-center justify-between gap-2">
        <h3 className="min-w-0 truncate text-sm font-semibold">{title}</h3>
        <span className="shrink-0 text-[11px] text-muted">
          {photos.length} ảnh
        </span>
      </div>
      <p className="mt-2 line-clamp-3 whitespace-pre-wrap text-xs leading-5 text-muted">
        {caption || "Nội dung bạn chia sẻ sẽ hiển thị tại đây."}
      </p>
      {hashtags.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {hashtags.map((tag) => (
            <Badge key={tag} variant="neutral">
              #{tag}
            </Badge>
          ))}
        </div>
      )}
      <div className="mt-4 border-t border-line pt-3">
        <p className="mb-2 text-xs font-semibold text-ink">
          Sản phẩm được gắn · {products.length}
        </p>
        {products.length ? (
          <div className="space-y-2">
            {products.map((product) => (
              <ProductTile key={product.id} product={product} />
            ))}
          </div>
        ) : (
          <p className="text-xs text-muted">Chưa gắn sản phẩm nào.</p>
        )}
      </div>
    </>
  );
}
