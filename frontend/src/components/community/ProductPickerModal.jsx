import { useEffect, useMemo, useState } from "react";
import { Search, X } from "lucide-react";
import Button from "../common/Button";
import formatPrice from "../../utils/formatPrice";

export default function ProductPickerModal({
  open,
  products,
  selectedIds,
  onToggle,
  onClose,
}) {
  const [query, setQuery] = useState("");

  useEffect(() => {
    if (!open) return undefined;
    function handleKeyDown(event) {
      if (event.key === "Escape") onClose();
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose, open]);

  const filteredProducts = useMemo(() => {
    const normalizedQuery = query.trim().toLocaleLowerCase("vi");
    return products.filter((product) =>
      `${product.name} ${product.category} ${product.brand}`
        .toLocaleLowerCase("vi")
        .includes(normalizedQuery),
    );
  }, [products, query]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 grid place-items-center bg-black/45 p-3 sm:p-6"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="product-picker-title"
        className="flex max-h-[90svh] w-full max-w-xl flex-col rounded-lg bg-white"
      >
        <div className="flex items-center justify-between border-b border-line px-5 py-4">
          <div>
            <h2 id="product-picker-title" className="text-base font-semibold">
              Gắn sản phẩm
            </h2>
            <p className="mt-1 text-xs text-muted">
              Danh sách sản phẩm minh họa
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="grid size-10 place-items-center rounded-md text-neutral hover:bg-neutral-soft focus-visible:outline-2 focus-visible:outline-primary"
            aria-label="Đóng danh sách sản phẩm"
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>
        <div className="p-4">
          <label className="relative block">
            <span className="sr-only">Tìm sản phẩm</span>
            <Search
              size={16}
              className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted"
              aria-hidden="true"
            />
            <input
              autoFocus
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Tìm tên, danh mục hoặc thương hiệu..."
              className="w-full rounded-md border border-line py-2.5 pl-9 pr-3 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary-soft"
            />
          </label>
        </div>
        <ul className="min-h-0 flex-1 divide-y divide-divider overflow-y-auto px-4">
          {filteredProducts.map((product) => {
            const isSelected = selectedIds.includes(product.id);
            return (
              <li
                key={product.id}
                className="flex items-center gap-3 py-3"
              >
                <span className="grid size-12 shrink-0 place-items-center rounded-md bg-neutral-soft text-xs font-semibold text-neutral">
                  {product.category}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium">
                    {product.name}
                  </span>
                  <span className="mt-1 block text-xs text-muted">
                    {product.brand} · {formatPrice(product.price)}
                  </span>
                </span>
                <Button
                  variant={isSelected ? "outline" : "primary"}
                  size="sm"
                  onClick={() => onToggle(product.id)}
                  aria-pressed={isSelected}
                >
                  {isSelected ? "Bỏ chọn" : "Thêm"}
                </Button>
              </li>
            );
          })}
          {filteredProducts.length === 0 && (
            <li className="py-10 text-center text-sm text-muted">
              Không tìm thấy sản phẩm phù hợp.
            </li>
          )}
        </ul>
        <div className="flex items-center justify-between gap-3 border-t border-line px-5 py-4">
          <span className="text-xs text-muted">
            Đã chọn {selectedIds.length} sản phẩm
          </span>
          <Button variant="outline" size="sm" onClick={onClose}>
            Xong
          </Button>
        </div>
      </section>
    </div>
  );
}
