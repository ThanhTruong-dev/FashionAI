import { useEffect, useRef, useState } from 'react';
import ProductImage from '../merchant/ProductImage';
import formatPrice from '../../utils/formatPrice';
import { shopUrl, suggestProducts } from '../../services/catalog';

export default function CatalogProductDialog({ product, onClose, onSelect }) {
  const ref = useRef(null);
  const [related, setRelated] = useState([]);
  useEffect(() => {
    const dialog = ref.current;
    dialog.showModal();
    const controller = new AbortController();
    suggestProducts({ productId: product.id }, controller.signal).then(result => setRelated(result.products)).catch(() => {});
    return () => { controller.abort(); dialog.close(); };
  }, [product.id]);
  const url = shopUrl(product.storeUrl);
  return <dialog ref={ref} onCancel={onClose} onClick={event => { if (event.target === ref.current) onClose(); }} className="m-auto max-h-[90vh] w-[min(94vw,760px)] overflow-auto rounded-xl border border-line bg-white p-6 text-ink backdrop:bg-black/50" aria-labelledby="catalog-product-title">
    <button autoFocus onClick={onClose} className="float-right rounded border border-line px-3 py-1" aria-label="Đóng chi tiết">✕</button>
    <div className="mt-4 grid gap-5 sm:grid-cols-2"><ProductImage src={product.imageUrl} alt={product.name} className="aspect-square w-full rounded-lg object-cover" /><div className="min-w-0 break-words"><h2 id="catalog-product-title" className="break-words font-serif text-2xl font-bold">{product.name}</h2><p className="mt-3 text-xl font-bold text-primary">{formatPrice(product.price)}</p><p className="mt-3 whitespace-pre-wrap text-sm text-muted">{product.description}</p><p className="mt-4 text-xs">{product.category} · {product.style}</p><p className="mt-2 text-xs text-muted">{product.stock > 0 ? `Tồn kho: ${product.stock}` : 'Hiện hết hàng tại cửa hàng'}</p><div className="mt-3 flex flex-wrap gap-2">{product.tags.map(tag => <span key={tag} className="max-w-full break-all rounded bg-primary-soft px-2 py-1 text-xs">#{tag}</span>)}</div>{url && <a className="mt-5 inline-block rounded bg-primary px-4 py-3 text-sm text-white" href={url} target="_blank" rel="noopener noreferrer">Xem trên {product.marketplace} ↗</a>}<p className="mt-2 text-xs text-muted">Giá và tình trạng cuối cùng được xác nhận tại nền tảng mua hàng.</p></div></div>
    {!!related.length && <section className="mt-6 border-t border-line pt-4"><h3 className="font-semibold">Gợi ý cùng tag/phong cách</h3><div className="mt-3 flex flex-wrap gap-2">{related.map(item => <button key={item.product.id} className="rounded border border-line px-3 py-2 text-xs" onClick={() => onSelect(item.product)}>{item.product.name}</button>)}</div></section>}
  </dialog>;
}
