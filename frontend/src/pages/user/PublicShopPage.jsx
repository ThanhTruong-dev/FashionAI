import { useEffect, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import CatalogProductCard from "../../components/catalog/CatalogProductCard";
import LookCard from "../../components/catalog/LookCard";
import Button from "../../components/common/Button";
import { getPublicShop } from "../../services/catalog";

export default function PublicShopPage() {
  const { ownerId } = useParams();
  const [query, setQuery] = useSearchParams();
  const page = Math.max(1, Number(query.get("page")) || 1);
  const [result, setResult] = useState(null);

  useEffect(() => {
    const controller = new AbortController();
    getPublicShop(ownerId, page, controller.signal)
      .then((shop) => {
        if (!controller.signal.aborted) setResult({ ownerId, page, shop });
      })
      .catch((error) => {
        if (!controller.signal.aborted) setResult({ ownerId, page, error: error.message });
      });
    return () => controller.abort();
  }, [ownerId, page]);

  const current = result?.ownerId === ownerId && result.page === page ? result : null;
  const shop = current?.shop;
  return (
    <main className="mx-auto max-w-6xl space-y-8 px-4 py-8 sm:px-6">
      {!current && <p role="status">Đang tải cửa hàng…</p>}
      {current?.error && <p role="alert" className="text-sm text-danger">{current.error}</p>}
      {shop && (
        <>
          <h1 className="break-words font-serif text-4xl font-bold">{shop.storeName}</h1>
          <section className="space-y-4" aria-labelledby="shop-looks">
            <h2 id="shop-looks" className="font-serif text-2xl font-bold">Lookbook</h2>
            {shop.looks.length === 0 && <p className="text-muted">Chưa có Lookbook ở trang này.</p>}
            <div className="grid items-start gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {shop.looks.map((look) => <LookCard key={look.id} look={look} />)}
            </div>
            {(page > 1 || shop.hasMoreLooks) && (
              <nav aria-label="Trang Lookbook" className="flex items-center gap-3">
                <Button variant="outline" disabled={page === 1} onClick={() => setQuery({ page: page - 1 })}>Trang trước</Button>
                <span className="text-sm">Trang {page}</span>
                <Button variant="outline" disabled={!shop.hasMoreLooks} onClick={() => setQuery({ page: page + 1 })}>Trang sau</Button>
              </nav>
            )}
          </section>
          <section className="space-y-4" aria-labelledby="shop-products">
            <h2 id="shop-products" className="font-serif text-2xl font-bold">Sản phẩm của shop</h2>
            {shop.products.length === 0 && <p className="text-muted">Chưa có sản phẩm đang bán.</p>}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {shop.products.map((product) => (
                <CatalogProductCard key={product.id} {...product} productUrl={product.storeUrl} />
              ))}
            </div>
          </section>
        </>
      )}
    </main>
  );
}
