import { Link } from "react-router-dom";
import { ExternalLink, Store } from "lucide-react";
import Button from "../common/Button";
import Card from "../common/Card";
import { emptyImage, normalizeImageUrl } from "../../services/communityService";
import formatPrice from "../../utils/formatPrice";
import { trackCampaignClick } from "../../services/campaignService";

export default function ProfileShopProductsTab({
  shopProducts,
  loadingShopProducts,
  shopProductsError,
}) {
  return (
    <div className="mt-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="font-serif text-lg font-bold text-ink">Sản phẩm của cửa hàng</h2>
          <p className="text-xs text-muted">Hiển thị các sản phẩm bạn đang quản lý trong Studio Nhà bán hàng.</p>
        </div>
        <Button to="/merchant/products" size="sm" variant="outline" icon={<Store size={14} />}>
          Quản lý trong Studio
        </Button>
      </div>

      {shopProductsError && (
        <div role="alert" className="mb-4 rounded-lg border border-danger/20 bg-danger/5 px-4 py-3 text-xs text-danger">
          {shopProductsError}
        </div>
      )}

      {loadingShopProducts ? (
        <Card className="py-12 text-center text-xs text-muted">Đang tải sản phẩm của shop…</Card>
      ) : shopProducts.length === 0 ? (
        <Card className="py-12 text-center">
          <Store size={36} className="mx-auto mb-2 text-muted/60" />
          <h3 className="text-sm font-semibold text-ink">Chưa có sản phẩm nào</h3>
          <p className="mx-auto mt-1 max-w-sm text-xs text-muted">
            Thêm sản phẩm trong Studio Nhà bán hàng để hiển thị trên trang cá nhân và gắn thẻ vào bài đăng cộng đồng.
          </p>
          <Button to="/merchant/products" size="sm" className="mt-4">
            Thêm sản phẩm ngay
          </Button>
        </Card>
      ) : (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 sm:gap-4 lg:grid-cols-4">
          {shopProducts.map((product) => {
            const pid = product.id ?? product.productId ?? product.product_id;
            const img = normalizeImageUrl(
              product.imageUrl || product.image_url || product.images?.[0]?.imageUrl || product.images?.[0] || "",
            );
            const buyUrl = (product.externalUrl || product.productUrl || product.product_url || product.shopUrl || "").trim();
            const isActive = String(product.status || "active").toLowerCase() === "active";
            return (
              <article
                key={pid}
                className="group flex flex-col overflow-hidden rounded-xl border border-line bg-white shadow-xs transition hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-md"
              >
                <div className="relative aspect-[4/5] overflow-hidden bg-neutral-soft">
                  <img
                    src={img || emptyImage}
                    alt={product.name}
                    className="size-full object-cover transition duration-300 group-hover:scale-105"
                    loading="lazy"
                    onError={(e) => { e.currentTarget.src = emptyImage; }}
                  />
                  <span
                    className={`absolute top-2 right-2 rounded-full px-2 py-0.5 text-[10px] font-semibold backdrop-blur ${
                      isActive ? "bg-success-soft/95 text-success" : "bg-neutral-soft/95 text-muted"
                    }`}
                  >
                    {isActive ? "Đang bán" : product.status || "Tạm ẩn"}
                  </span>
                </div>
                <div className="flex flex-1 flex-col p-3">
                  <h3 className="line-clamp-2 text-xs font-semibold text-ink">{product.name}</h3>
                  <p className="mt-1.5 text-sm font-bold text-primary">
                    {product.price != null ? formatPrice(product.price) : "Liên hệ"}
                  </p>
                  <div className="mt-auto flex items-center justify-between gap-2 pt-3">
                    <span className="truncate text-[10px] text-muted">
                      {product.categoryName || product.marketplace || "Kho FashionAI"}
                    </span>
                    {buyUrl ? (
                      <a
                        href={buyUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        onClick={() => {
                          if (Number(pid) > 0) trackCampaignClick(product.activeCampaignId || null, pid).catch(() => {});
                        }}
                        className="inline-flex shrink-0 items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
                      >
                        Xem <ExternalLink size={11} />
                      </a>
                    ) : (
                      <Link
                        to="/merchant/products"
                        className="inline-flex shrink-0 items-center gap-1 text-[11px] font-semibold text-primary hover:underline"
                      >
                        Sửa
                      </Link>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
