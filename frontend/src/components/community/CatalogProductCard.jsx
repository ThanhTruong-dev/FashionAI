import ProductImage from '../merchant/ProductImage';
import formatPrice from '../../utils/formatPrice';
import { shopUrl } from '../../services/catalog';

export default function CatalogProductCard({ product, onSelect }) {
  const url = shopUrl(product.storeUrl);
  return <article className="min-w-0 overflow-hidden rounded-lg border border-line bg-white">
    <button className="block w-full text-left" onClick={() => onSelect(product)}>
      <ProductImage src={product.imageUrl} alt={product.name} className="aspect-[4/3] w-full object-cover" />
      <div className="p-4"><p className="text-xs text-muted">{product.category} · {product.style}</p><h3 className="mt-2 break-words font-semibold">{product.name}</h3><p className="mt-2 font-bold text-primary">{formatPrice(product.price)}</p><p className="mt-1 text-xs text-muted">{product.stock > 0 ? `Còn ${product.stock} sản phẩm` : 'Hiện hết hàng tại cửa hàng'}</p></div>
    </button>
    <div className="flex items-center justify-between border-t border-line px-4 py-3 text-xs"><button className="font-semibold text-primary underline" onClick={() => onSelect(product)}>Xem chi tiết</button>{url && <a href={url} target="_blank" rel="noopener noreferrer" className="text-primary">Xem trên {product.marketplace} ↗</a>}</div>
  </article>;
}
