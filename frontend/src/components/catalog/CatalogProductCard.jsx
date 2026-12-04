import { ImageOff } from "lucide-react";
import { normalizeAppAssetUrl } from "../../services/communityService";

export function externalProductUrl(value) {
  try {
    const url = new URL(value);
    return ["https:", "http:"].includes(url.protocol) ? url.href : "";
  } catch {
    return "";
  }
}

export default function CatalogProductCard({ name, imageUrl, category, description, price, currency = "VND", productUrl }) {
  const link = externalProductUrl(productUrl);
  const image = normalizeAppAssetUrl(imageUrl);
  const priceText = price != null
    ? new Intl.NumberFormat("vi-VN", { style: "currency", currency: /^[A-Z]{3}$/.test(currency) ? currency : "VND" }).format(price)
    : "Chưa có giá";

  return (
    <article className="overflow-hidden rounded-xl border border-line bg-white">
      {image ? (
        <img src={image} alt={name} loading="lazy" className="aspect-[4/3] w-full bg-neutral-soft object-cover" />
      ) : (
        <div role="img" aria-label="Chưa có ảnh sản phẩm" className="grid aspect-[4/3] place-items-center bg-neutral-soft text-muted">
          <ImageOff size={24} aria-hidden="true" />
        </div>
      )}
      <div className="space-y-2 p-4">
        {category && <p className="text-xs text-muted">{category}</p>}
        <h2 className="break-words font-semibold text-ink">{name}</h2>
        {description && <p className="text-sm text-muted">{description}</p>}
        <p className="text-sm font-semibold text-primary">{priceText}</p>
        {link && (
          <a className="inline-block text-sm font-semibold text-primary underline underline-offset-4"
            href={link} target="_blank" rel="noreferrer" aria-label={`Mở trang mua ${name}`}>
            Mở trang mua hàng
          </a>
        )}
      </div>
    </article>
  );
}
