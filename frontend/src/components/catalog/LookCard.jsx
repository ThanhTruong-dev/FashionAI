import { normalizeAppAssetUrl } from "../../services/communityService";
import { externalProductUrl } from "./CatalogProductCard";

export default function LookCard({ look, children }) {
  return (
    <article className="overflow-hidden rounded-xl border border-line bg-white">
      <div className="relative">
        <img className="block w-full" src={normalizeAppAssetUrl(look.imageUrl)} alt={look.title} loading="lazy" />
        {look.pins.map((pin, index) => (
          <span key={pin.productId} aria-hidden="true"
            className="absolute grid size-6 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-primary text-xs text-white ring-2 ring-white"
            style={{ left: `${pin.x * 100}%`, top: `${pin.y * 100}%` }}>
            {index + 1}
          </span>
        ))}
      </div>
      <div className="space-y-2 p-4">
        <h3 className="break-words font-semibold">{look.title}</h3>
        {look.caption && <p className="whitespace-pre-wrap break-words text-sm text-muted">{look.caption}</p>}
        {look.pins.length > 0 && (
          <ol className="list-decimal space-y-1 pl-5 text-sm">
            {look.pins.map(({ productId, product }) => {
              const link = externalProductUrl(product.storeUrl);
              return <li key={productId}>{link
                ? <a className="text-primary underline" href={link} target="_blank" rel="noreferrer">{product.name}</a>
                : product.name}</li>;
            })}
          </ol>
        )}
        {children}
      </div>
    </article>
  );
}
