import { useMemo, useState } from "react";
import { ExternalLink, X } from "lucide-react";
import formatPrice from "../../utils/formatPrice";

function ProductDetails({ product, onClose }) {
  if (!product) return null;
  const category = product.category || "Thời trang";
  const brand = product.brand || "Chưa có thông tin";
  const hasPrice = Number.isFinite(product.price) && product.price >= 0;

  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-black/45 p-4"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="product-detail-title"
        className="relative w-full max-w-md rounded-lg bg-white p-5 sm:p-6"
      >
        <button
          type="button"
          onClick={onClose}
          aria-label="Đóng thông tin sản phẩm"
          className="absolute right-3 top-3 grid size-9 place-items-center rounded text-muted hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
        >
          <X size={18} aria-hidden="true" />
        </button>
        <span className="grid aspect-[16/9] place-items-center rounded-md bg-neutral-soft text-sm text-muted">
          Ảnh sản phẩm minh họa
        </span>
        <h2 id="product-detail-title" className="mt-5 text-lg font-semibold">
          {product.name}
        </h2>
        <p className="mt-2 text-sm text-muted">
          {category} · {brand}
        </p>
        <p className="mt-3 text-base font-semibold text-primary">
          {hasPrice ? formatPrice(product.price) : "Chưa đủ thông tin giá"}
        </p>
        <p className="mt-3 text-xs leading-5 text-muted">
          Thông tin sản phẩm là dữ liệu minh họa từ cộng đồng FashionAI; chưa
          được đồng bộ với cửa hàng.
        </p>
      </section>
    </div>
  );
}

export default function OutfitProductList({ products }) {
  const [selectedProduct, setSelectedProduct] = useState(null);
  const total = useMemo(() => {
    const prices = products
      .map((product) => product.price)
      .filter((price) => Number.isFinite(price) && price >= 0);
    return prices.length ? prices.reduce((sum, price) => sum + price, 0) : null;
  }, [products]);

  return (
    <>
      <section className="rounded-lg border border-line bg-white p-4 sm:p-5">
        <h2 className="text-sm font-semibold">Những món đồ trong outfit</h2>
        {products.length ? (
          <ul className="mt-3 divide-y divide-divider">
            {products.map((product) => (
              <li key={product.id} className="flex items-center gap-3 py-3">
                <span className="grid size-12 shrink-0 place-items-center rounded-md bg-neutral-soft text-[10px] font-medium text-neutral">
                  {product.category || "Sản phẩm"}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-xs font-semibold">
                    {product.name}
                  </span>
                  <span className="mt-1 block truncate text-[11px] text-muted">
                    {product.brand || "Nhãn hàng minh họa"} ·{" "}
                    {Number.isFinite(product.price)
                      ? formatPrice(product.price)
                      : "Chưa có giá"}
                  </span>
                </span>
                <button
                  type="button"
                  onClick={() => setSelectedProduct(product)}
                  className="grid size-9 shrink-0 place-items-center rounded-md text-primary hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary"
                  aria-label={`Xem thông tin ${product.name}`}
                >
                  <ExternalLink size={16} aria-hidden="true" />
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="mt-3 text-sm text-muted">
            Bài đăng chưa gắn sản phẩm.
          </p>
        )}
        <div className="mt-2 flex items-center justify-between border-t border-divider pt-3 text-sm">
          <span className="text-muted">Tổng giá tham khảo</span>
          <strong>{total === null ? "Chưa đủ thông tin giá" : formatPrice(total)}</strong>
        </div>
      </section>
      <ProductDetails
        product={selectedProduct}
        onClose={() => setSelectedProduct(null)}
      />
    </>
  );
}
