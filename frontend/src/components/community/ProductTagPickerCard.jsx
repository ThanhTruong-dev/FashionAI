import { X } from "lucide-react";
import Card from "../common/Card";
import Input from "../common/Input";
import { ProductTile } from "./CommunityPostCard";
import CommunityPostPreview from "./CommunityPostPreview";

export function ProductTagPickerCard({
  pendingMerchantNotice,
  productQuery,
  setProductQuery,
  filteredProducts,
  selectedProductIds,
  selectedProducts,
  toggleProduct,
}) {
  return (
    <Card className="space-y-3 p-4 sm:p-5">
      <div>
        <h2 className="text-sm font-semibold text-ink">
          Gắn thẻ sản phẩm
        </h2>
        <p className="mt-1 text-[11px] text-muted">
          Tìm sản phẩm theo tên hoặc cửa hàng đã được xác minh.
        </p>
      </div>
      {pendingMerchantNotice && (
        <div role="status" className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] leading-relaxed text-amber-900">
          Hồ sơ nhà bán hàng của bạn đang chờ Admin xét duyệt nên sản phẩm của cửa hàng chưa hiển thị và chưa thể gắn thẻ vào bài viết cho đến khi được phê duyệt.
        </div>
      )}
      <Input
        label="Tìm sản phẩm"
        placeholder="Tên sản phẩm hoặc cửa hàng"
        value={productQuery}
        onChange={(event) => setProductQuery(event.target.value)}
      />
      <div className="max-h-64 space-y-2 overflow-y-auto">
        {filteredProducts.map((product) => {
          const checked = selectedProductIds.includes(product.id);
          return (
            <div
              key={product.id}
              className="flex items-center gap-2 rounded-md border border-line p-2"
            >
              <input
                type="checkbox"
                checked={checked}
                onChange={() => toggleProduct(product.id)}
                aria-label={`${checked ? "Bỏ gắn" : "Gắn"} ${product.name}`}
                className="size-4 shrink-0 accent-primary"
              />
              <div className="min-w-0 flex-1">
                <ProductTile product={product} />
              </div>
            </div>
          );
        })}
        {!filteredProducts.length && (
          <p className="py-4 text-center text-xs text-muted">
            Không tìm thấy sản phẩm phù hợp.
          </p>
        )}
      </div>
      {selectedProducts.length > 0 && (
        <div className="border-t border-line pt-3">
          <p className="mb-2 text-xs font-semibold text-ink">
            Đã gắn {selectedProducts.length} sản phẩm
          </p>
          <div className="space-y-2">
            {selectedProducts.map((product) => (
              <div key={product.id} className="flex items-center gap-2">
                <div className="min-w-0 flex-1">
                  <ProductTile product={product} />
                </div>
                <button
                  type="button"
                  onClick={() => toggleProduct(product.id)}
                  aria-label={`Bỏ gắn ${product.name}`}
                  className="grid size-8 shrink-0 place-items-center rounded border border-line text-muted hover:text-danger"
                >
                  <X size={14} />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </Card>
  );
}

export function CommunityFullPreviewModal({ open, onClose, previewProps }) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center overflow-y-auto bg-ink/50 p-4"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="community-preview-heading"
        className="my-auto w-full max-w-lg rounded-lg bg-white p-5 shadow-xl"
      >
        <div className="mb-4 flex items-center justify-between gap-3">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-wide text-primary">
              Bản xem trước
            </p>
            <h2
              id="community-preview-heading"
              className="mt-1 font-serif text-lg font-bold"
            >
              Một outfit, một câu chuyện
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="grid size-9 place-items-center rounded-full border border-line text-muted hover:text-ink"
            aria-label="Đóng xem trước"
          >
            <X size={17} />
          </button>
        </div>
        <div className="max-h-[75vh] overflow-y-auto">
          <CommunityPostPreview {...previewProps} />
        </div>
      </section>
    </div>
  );
}
