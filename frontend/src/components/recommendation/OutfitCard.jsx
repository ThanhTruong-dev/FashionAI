import { useState } from "react";
import { Bookmark, BookmarkCheck, ExternalLink } from "lucide-react";
import Badge from "../common/Badge";
import Button from "../common/Button";
import formatPrice from "../../utils/formatPrice";

export default function OutfitCard({ outfit, budgetMax }) {
  const [saved, setSaved] = useState(false);
  const [imageStage, setImageStage] = useState(0);
  const total = outfit.items.reduce((sum, item) => sum + item.price, 0);
  const overBudget = Math.max(0, outfit.alternative.newTotal - budgetMax);
  // TODO: Replace the seeded generic placeholders with approved outfit photos.
  const image =
    imageStage === 0
      ? outfit.image
      : `https://picsum.photos/seed/outfit${outfit.rank}/600/800`;
  return (
    <article className="flex h-full min-w-0 flex-col rounded-lg border border-line bg-white p-5">
      <div className="mb-4 flex items-center justify-between gap-3">
        <Badge variant="primary">
          TOP {String(outfit.rank).padStart(2, "0")}
        </Badge>
        {outfit.isSponsored ? (
          <Badge>Tài trợ</Badge>
        ) : (
          <span className="text-xs text-muted">Không tài trợ</span>
        )}
      </div>
      {imageStage < 2 ? (
        <img
          src={image}
          onError={() => setImageStage((stage) => stage + 1)}
          alt={outfit.title}
          className="aspect-3/4 w-full rounded-md bg-primary-soft object-cover"
          loading="lazy"
        />
      ) : (
        <div
          className="grid aspect-3/4 place-items-center rounded-md bg-primary-soft p-5 text-center text-sm text-muted"
          role="img"
          aria-label={outfit.title}
        >
          Ảnh minh họa chưa có
        </div>
      )}
      <h2 className="mt-5 text-lg font-semibold">{outfit.title}</h2>
      <ul className="mt-4 space-y-4">
        {outfit.items.map((item) => (
          <li key={item.id}>
            <p className="text-sm">
              {item.name} · {formatPrice(item.price)}
            </p>
            <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs text-muted">{item.source}</span>
              <a
                href={item.shopUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="text-xs text-primary hover:underline focus-visible:outline-2 focus-visible:outline-primary"
              >
                Mở cửa hàng ↗
              </a>
            </div>
          </li>
        ))}
      </ul>
      <div className="mt-5 flex items-center justify-between gap-2">
        <span className="text-sm">Tổng outfit</span>
        <strong className="text-lg text-primary">{formatPrice(total)}</strong>
      </div>
      <div className="mt-5 border-t border-divider pt-4">
        <h3 className="mb-3 text-sm font-semibold">Vì sao phù hợp với bạn?</h3>
        <div className="space-y-3">
          {outfit.reasons.map((reason) => (
            <p className="text-xs leading-relaxed text-muted" key={reason}>
              {reason}
            </p>
          ))}
        </div>
      </div>
      <div className="my-5 border-t border-divider pt-4">
        <h3 className="mb-2 text-sm font-semibold">Lựa chọn thay thế</h3>
        <p className="text-xs leading-relaxed text-muted">
          {outfit.alternative.text}
        </p>
        <p className="mt-2 text-sm text-primary">
          → {formatPrice(outfit.alternative.newTotal)}{" "}
          {overBudget > 0 && (
            <span className="text-xs text-warning">
              (vượt {formatPrice(overBudget)})
            </span>
          )}
        </p>
      </div>
      <div className="mt-auto flex flex-wrap gap-2 pt-2">
        <Button
          variant="outline"
          size="sm"
          icon={
            saved ? (
              <BookmarkCheck size={15} aria-hidden="true" />
            ) : (
              <Bookmark size={15} aria-hidden="true" />
            )
          }
          onClick={() => setSaved((previous) => !previous)}
          aria-pressed={saved}
        >
          {saved ? "Đã lưu outfit" : "Lưu outfit"}
        </Button>
        <a
          href={outfit.items[0]?.shopUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center justify-center gap-2 rounded-md border border-primary bg-primary px-3 py-2 text-xs font-medium text-white transition hover:opacity-90 focus-visible:outline-2 focus-visible:outline-primary focus-visible:outline-offset-4"
        >
          Xem sản phẩm <ExternalLink size={14} aria-hidden="true" />
        </a>
      </div>
    </article>
  );
}
